"""Non-destructive sector-by-sector disk imager with bad-sector retry and zero-fill recovery."""

from __future__ import annotations

from dataclasses import dataclass, field
import os
import threading
import time
from typing import Callable, List, Optional

from .python_carver import _is_raw_device, get_source_size


@dataclass
class DiskImageReport:
    source_path: str
    dest_image_path: str
    total_bytes: int = 0
    bytes_copied: int = 0
    bad_sectors: List[int] = field(default_factory=list)
    zero_sectors: int = 0
    elapsed_seconds: float = 0.0
    cancelled: bool = False

    @property
    def zero_ratio_percent(self) -> float:
        total_sectors = max(1, self.bytes_copied // 512)
        return min(100.0, (self.zero_sectors * 100.0) / total_sectors)


def create_sector_image(
    source_path: str,
    dest_image_path: str,
    block_size: int = 65536,
    sector_size: int = 512,
    max_bytes: Optional[int] = None,
    cancel_event: Optional[threading.Event] = None,
    progress_cb: Optional[Callable[[int, int, int], None]] = None,
) -> DiskImageReport:
    """Clone `source_path` non-destructively into `dest_image_path` sector-by-sector.

    When a multi-sector read fails (e.g. a failing drive bad sector), falls back
    to single-sector reads and zero-fills unreadable sectors while recording
    their offsets instead of aborting the clone.
    """
    if block_size < sector_size or block_size % sector_size != 0:
        block_size = max(sector_size, (block_size // sector_size) * sector_size)

    detected_size = get_source_size(source_path)
    target_total = min(detected_size, max_bytes) if (max_bytes and detected_size > 0) else (max_bytes or detected_size)

    os.makedirs(os.path.dirname(os.path.abspath(dest_image_path)), exist_ok=True)
    tmp_path = f"{dest_image_path}.imaging_part"
    raw_dev = _is_raw_device(source_path)

    report = DiskImageReport(
        source_path=source_path,
        dest_image_path=dest_image_path,
        total_bytes=target_total,
    )
    start = time.monotonic()
    zero_sector_template = b"\x00" * sector_size

    try:
        with open(source_path, "rb", buffering=0 if raw_dev else -1) as src, open(tmp_path, "wb") as dst:
            offset = 0
            while target_total == 0 or offset < target_total:
                if cancel_event and cancel_event.is_set():
                    report.cancelled = True
                    break

                to_read = block_size if target_total == 0 else min(block_size, target_total - offset)
                if raw_dev and to_read % sector_size != 0:
                    to_read = ((to_read + sector_size - 1) // sector_size) * sector_size

                try:
                    src.seek(offset)
                    chunk = src.read(to_read)
                    if not chunk:
                        break
                    dst.write(chunk)
                    # Estimate all-zero sectors (TRIM / unallocated telemetry)
                    for pos in range(0, len(chunk) - sector_size + 1, sector_size):
                        if chunk[pos:pos + sector_size] == zero_sector_template:
                            report.zero_sectors += 1
                    offset += len(chunk)
                    report.bytes_copied = offset
                except OSError:
                    # Bad-sector fallback: step sector-by-sector across this block
                    for sub_off in range(offset, offset + to_read, sector_size):
                        if target_total > 0 and sub_off >= target_total:
                            break
                        if cancel_event and cancel_event.is_set():
                            report.cancelled = True
                            break
                        try:
                            src.seek(sub_off)
                            sec = src.read(sector_size)
                            if not sec:
                                break
                            dst.write(sec)
                            if sec == zero_sector_template:
                                report.zero_sectors += 1
                            offset = sub_off + len(sec)
                        except OSError:
                            report.bad_sectors.append(sub_off)
                            dst.write(zero_sector_template)
                            offset = sub_off + sector_size
                        report.bytes_copied = offset

                if progress_cb:
                    progress_cb(report.bytes_copied, target_total or report.bytes_copied, len(report.bad_sectors))

                if target_total == 0 and len(chunk) < to_read:
                    break

        os.replace(tmp_path, dest_image_path)
    except Exception:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise

    report.elapsed_seconds = time.monotonic() - start
    return report
