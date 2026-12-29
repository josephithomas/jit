"""Virtual RAID assembly (RAID-0, JBOD, RAID-1, RAID-5) for non-destructive recovery."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import os
import threading
from typing import Callable, List, Optional

from .python_carver import _is_raw_device, get_source_size


class RaidLevel(str, Enum):
    RAID0 = "RAID-0 (Striped)"
    JBOD = "JBOD (Linear Span)"
    RAID1 = "RAID-1 (Mirror)"
    RAID5 = "RAID-5 (Left-Symmetric Parity)"


@dataclass
class RaidConfig:
    level: RaidLevel
    members: List[Optional[str]]  # None represents a failed/missing drive in RAID-1 or RAID-5
    stripe_size: int = 65536


def _xor_buffers(buffers: List[bytes]) -> bytes:
    if not buffers:
        return b""
    length = len(buffers[0])
    out = bytearray(length)
    for buf in buffers:
        for i in range(min(length, len(buf))):
            out[i] ^= buf[i]
    return bytes(out)


class VirtualRaidReader:
    """Read-only virtual block stream reconstructing RAID-0, JBOD, RAID-1, and RAID-5."""

    def __init__(self, config: RaidConfig):
        if not config.members:
            raise ValueError("RAID assembly requires at least one disk/image member.")
        if config.stripe_size <= 0:
            raise ValueError("Stripe size must be positive.")

        self.config = config
        self._handles: List[Optional[object]] = []
        self._sizes: List[int] = []
        missing_count = 0

        for path in config.members:
            if path is None or not str(path).strip():
                self._handles.append(None)
                self._sizes.append(0)
                missing_count += 1
            else:
                raw = _is_raw_device(path)
                fh = open(path, "rb", buffering=0 if raw else -1)
                self._handles.append(fh)
                self._sizes.append(get_source_size(path))

        if config.level in (RaidLevel.RAID0, RaidLevel.JBOD) and missing_count > 0:
            self.close()
            raise ValueError(f"{config.level.value} cannot tolerate missing members.")
        if config.level == RaidLevel.RAID5:
            if len(config.members) < 3:
                self.close()
                raise ValueError("RAID-5 requires at least 3 members.")
            if missing_count > 1:
                self.close()
                raise ValueError("RAID-5 can tolerate at most 1 missing member.")
        if config.level == RaidLevel.RAID1 and missing_count >= len(config.members):
            self.close()
            raise ValueError("RAID-1 requires at least 1 healthy member.")

        valid_sizes = [s for s in self._sizes if s > 0]
        self._member_size = min(valid_sizes) if valid_sizes else 0

    def close(self) -> None:
        for fh in self._handles:
            if fh is not None:
                try:
                    fh.close()
                except Exception:
                    pass
        self._handles = []

    def __enter__(self) -> "VirtualRaidReader":
        return self

    def __exit__(self, *_args) -> None:
        self.close()

    @property
    def total_size(self) -> int:
        n = len(self.config.members)
        if self.config.level == RaidLevel.JBOD:
            return sum(self._sizes)
        if self.config.level == RaidLevel.RAID1:
            return max(self._sizes) if self._sizes else 0
        if self.config.level == RaidLevel.RAID0:
            return self._member_size * n
        # RAID-5: 1 parity stripe per row
        stripe = self.config.stripe_size
        rows = self._member_size // stripe
        return rows * stripe * (n - 1)

    def _read_member(self, member_idx: int, offset: int, length: int) -> bytes:
        fh = self._handles[member_idx]
        if fh is None:
            raise OSError(f"Member {member_idx} is missing")
        fh.seek(offset)
        data = fh.read(length)
        if len(data) < length:
            data = data + b"\x00" * (length - len(data))
        return data

    def read_at(self, offset: int, length: int) -> bytes:
        """Read `length` bytes from virtual offset `offset` without modifying physical disks."""
        if offset < 0 or length <= 0 or offset >= self.total_size:
            return b""
        length = min(length, self.total_size - offset)
        out = bytearray()
        cursor = offset
        remaining = length
        stripe = self.config.stripe_size
        n = len(self.config.members)

        while remaining > 0:
            if self.config.level == RaidLevel.JBOD:
                acc = 0
                found_member = False
                for idx, sz in enumerate(self._sizes):
                    if cursor < acc + sz:
                        local_off = cursor - acc
                        take = min(remaining, sz - local_off)
                        out.extend(self._read_member(idx, local_off, take))
                        cursor += take
                        remaining -= take
                        found_member = True
                        break
                    acc += sz
                if not found_member:
                    break

            elif self.config.level == RaidLevel.RAID1:
                take = min(remaining, 65536)
                chunk = None
                for idx in range(n):
                    if self._handles[idx] is not None:
                        try:
                            chunk = self._read_member(idx, cursor, take)
                            break
                        except OSError:
                            continue
                if chunk is None:
                    raise OSError("All RAID-1 mirrors failed to read")
                out.extend(chunk)
                cursor += len(chunk)
                remaining -= len(chunk)

            elif self.config.level == RaidLevel.RAID0:
                stripe_idx = cursor // stripe
                in_stripe = cursor % stripe
                disk_idx = stripe_idx % n
                row = stripe_idx // n
                disk_off = row * stripe + in_stripe
                take = min(remaining, stripe - in_stripe)
                out.extend(self._read_member(disk_idx, disk_off, take))
                cursor += take
                remaining -= take

            elif self.config.level == RaidLevel.RAID5:
                # Left-symmetric RAID-5 layout
                data_disks_per_row = n - 1
                stripe_idx = cursor // stripe
                in_stripe = cursor % stripe
                row = stripe_idx // data_disks_per_row
                col_in_row = stripe_idx % data_disks_per_row
                parity_disk = (n - 1) - (row % n)
                disk_idx = (parity_disk + 1 + col_in_row) % n
                disk_off = row * stripe + in_stripe
                take = min(remaining, stripe - in_stripe)

                if self._handles[disk_idx] is not None:
                    try:
                        out.extend(self._read_member(disk_idx, disk_off, take))
                    except OSError:
                        # Reconstruct via XOR of all other members at the same offset
                        peers = [self._read_member(i, disk_off, take) for i in range(n) if i != disk_idx]
                        out.extend(_xor_buffers(peers))
                else:
                    peers = [self._read_member(i, disk_off, take) for i in range(n) if i != disk_idx]
                    out.extend(_xor_buffers(peers))

                cursor += take
                remaining -= take

        return bytes(out)

    def materialize_image(
        self,
        output_path: str,
        cancel_event: Optional[threading.Event] = None,
        progress_cb: Optional[Callable[[int, int], None]] = None,
    ) -> str:
        """Assemble the virtual RAID into a mountable raw `.img` file for full Reclaim scanning."""
        total = self.total_size
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        tmp_path = f"{output_path}.raid_part"
        chunk_size = max(self.config.stripe_size, 262144)

        try:
            with open(tmp_path, "wb") as dst:
                offset = 0
                while offset < total:
                    if cancel_event and cancel_event.is_set():
                        break
                    data = self.read_at(offset, min(chunk_size, total - offset))
                    if not data:
                        break
                    dst.write(data)
                    offset += len(data)
                    if progress_cb:
                        progress_cb(offset, total)
            os.replace(tmp_path, output_path)
            return output_path
        except Exception:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
            raise
