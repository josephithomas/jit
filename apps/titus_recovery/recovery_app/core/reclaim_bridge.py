"""Unified RecoveryEngine bridging Rust `sudo-py-dev/reclaim` CLI and Python Carver."""

from __future__ import annotations

import csv
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from typing import Callable, List, Optional, Tuple

from .models import (
    DriveInfo,
    FoundFile,
    NtfsMetadata,
    ScanMedia,
    ScanStats,
    ValidationStatus,
    resolve_recycle_bin_names,
    sanitize_recovery_name,
)
from .python_carver import (
    read_sector_bytes,
    recover_item,
    scan_file_python,
)


def find_reclaim_binary() -> Optional[str]:
    """Locate a compiled `titus-reclaim-engine` binary if present."""
    env_bin = os.environ.get("TITUS_RECLAIM_BIN", "").strip()
    if env_bin and os.path.isfile(env_bin) and os.access(env_bin, os.X_OK):
        return env_bin

    candidates: List[str] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.extend([
            os.path.join(meipass, "titus-reclaim-engine.exe"),
            os.path.join(meipass, "titus-reclaim-engine"),
        ])

    exe_dir = os.path.dirname(os.path.abspath(sys.executable))
    candidates.extend([
        os.path.join(exe_dir, "titus-reclaim-engine.exe"),
        os.path.join(exe_dir, "titus-reclaim-engine"),
    ])

    app_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    candidates.extend([
        os.path.join(app_dir, "engine", "target", "release", "titus-reclaim-engine"),
        os.path.join(app_dir, "engine", "target", "release", "titus-reclaim-engine.exe"),
        os.path.join(app_dir, "engine", "target", "debug", "titus-reclaim-engine"),
        os.path.join(app_dir, "engine", "target", "debug", "titus-reclaim-engine.exe"),
    ])
    for path in candidates:
        if os.path.isfile(path) and (os.name == "nt" or os.access(path, os.X_OK)):
            return path

    on_path = shutil.which("titus-reclaim-engine")
    return on_path


def parse_reclaim_json_event(
    line: str,
    next_index: int,
    source_path: Optional[str] = None,
) -> Tuple[Optional[str], object]:
    """Parse one JSON-line event emitted by `titus-reclaim-engine`."""
    payload = json.loads(line)
    kind = payload.get("event")

    if kind == "source_info":
        return "source_info", int(payload.get("size", 0))

    if kind == "progress":
        return "progress", int(payload.get("bytes", 0))

    if kind == "unused_space":
        return "unused_space", (
            int(payload.get("bytes", 0)),
            str(payload.get("filesystem", "Unknown")),
        )

    if kind == "unreadable":
        return "unreadable", (
            int(payload.get("offset", 0)),
            int(payload.get("bytes", 0)),
        )

    if kind == "found":
        val_raw = str(payload.get("validation", "StructureChecked"))
        try:
            validation = ValidationStatus(val_raw)
        except ValueError:
            validation = ValidationStatus.STRUCTURE_CHECKED

        ntfs_raw = payload.get("ntfs")
        ntfs = None
        if isinstance(ntfs_raw, dict):
            ntfs = NtfsMetadata(
                created=ntfs_raw.get("created"),
                modified=ntfs_raw.get("modified"),
                record_changed=ntfs_raw.get("record_changed"),
                accessed=ntfs_raw.get("accessed"),
                record_number=int(ntfs_raw.get("record_number", 0)),
                sequence_number=int(ntfs_raw.get("sequence_number", 0)),
            )

        extents_raw = payload.get("extents")
        extents = None
        if isinstance(extents_raw, list):
            extents = [(int(pair[0]), int(pair[1])) for pair in extents_raw if len(pair) == 2]

        resident_hex = payload.get("resident_hex")
        resident_data = (
            bytes.fromhex(resident_hex)
            if isinstance(resident_hex, str) and resident_hex
            else None
        )

        found = FoundFile(
            index=next_index,
            offset=int(payload.get("offset", 0)),
            size=int(payload.get("size", 0)),
            kind=str(payload.get("kind", "bin")),
            validation=validation,
            original_name=payload.get("original_name"),
            ntfs=ntfs,
            extents=extents,
            resident_data=resident_data,
            source_path=source_path,
            folder_path=payload.get("folder_path"),
            integrity=str(payload.get("integrity") or ""),
        )
        return "found", found

    if kind == "done":
        return "done", payload

    return None, payload


class _UnsupportedUnusedError(RuntimeError):
    pass


class RecoveryEngine:
    """High-level recovery facade backed by `reclaim` Rust CLI or Python Carver fallback."""

    def __init__(self, reclaim_bin: Optional[str] = None, auto_detect: bool = True):
        if reclaim_bin is not None:
            self.reclaim_bin: Optional[str] = reclaim_bin or None
        elif auto_detect:
            self.reclaim_bin = find_reclaim_binary()
        else:
            self.reclaim_bin = None

    @property
    def active_backend_name(self) -> str:
        if self.reclaim_bin:
            return "Reclaim Rust Engine (sudo-py-dev/reclaim)"
        return "Built-in Carver (Python Fallback)"

    def refresh_backend(self) -> str:
        self.reclaim_bin = find_reclaim_binary()
        return self.active_backend_name

    def scan(
        self,
        source_path: str,
        media: ScanMedia = ScanMedia.ALL,
        unused_only: bool = False,
        metadata_only: bool = False,
        total_bytes_hint: int = 0,
        cancel_event: Optional[threading.Event] = None,
        progress_cb: Optional[Callable[[int, int], None]] = None,
        found_cb: Optional[Callable[[FoundFile], None]] = None,
        status_cb: Optional[Callable[[str], None]] = None,
    ) -> Tuple[List[FoundFile], ScanStats]:
        """Run a read-only scan on `source_path` using Rust `reclaim` if available, else Python."""
        if self.reclaim_bin:
            try:
                return self._scan_with_rust(
                    source_path=source_path,
                    media=media,
                    unused_only=unused_only,
                    metadata_only=metadata_only,
                    total_bytes_hint=total_bytes_hint,
                    cancel_event=cancel_event,
                    progress_cb=progress_cb,
                    found_cb=found_cb,
                    status_cb=status_cb,
                )
            except _UnsupportedUnusedError:
                if status_cb:
                    status_cb("No filesystem map at offset 0 — switching to Deep Signature Scan")
                try:
                    return self._scan_with_rust(
                        source_path=source_path,
                        media=media,
                        unused_only=False,
                        metadata_only=False,
                        total_bytes_hint=total_bytes_hint,
                        cancel_event=cancel_event,
                        progress_cb=progress_cb,
                        found_cb=found_cb,
                        status_cb=status_cb,
                    )
                except PermissionError:
                    raise
                except Exception as exc:
                    if status_cb:
                        status_cb(f"Rust engine fallback ({exc}); using built-in carver")
            except PermissionError:
                raise
            except Exception as exc:
                if status_cb:
                    status_cb(f"Rust engine fallback ({exc}); using built-in carver")

        return scan_file_python(
            source_path=source_path,
            media=media,
            cancel_event=cancel_event,
            progress_cb=progress_cb,
            found_cb=found_cb,
        )

    def _scan_with_rust(
        self,
        source_path: str,
        media: ScanMedia,
        unused_only: bool,
        metadata_only: bool,
        total_bytes_hint: int,
        cancel_event: Optional[threading.Event],
        progress_cb: Optional[Callable[[int, int], None]],
        found_cb: Optional[Callable[[FoundFile], None]],
        status_cb: Optional[Callable[[str], None]],
    ) -> Tuple[List[FoundFile], ScanStats]:
        assert self.reclaim_bin is not None
        total_bytes = total_bytes_hint or (os.path.getsize(source_path) if os.path.isfile(source_path) else 0)
        cmd = [
            self.reclaim_bin,
            "scan",
            "--source",
            source_path,
            "--media",
            str(int(media)),
        ]
        if metadata_only:
            cmd.append("--metadata-only")
        elif unused_only:
            cmd.append("--unused-only")

        start_time = time.monotonic()
        stats = ScanStats(
            total_bytes=total_bytes,
            engine_name="Reclaim Rust Engine (sudo-py-dev/reclaim)",
        )
        items: List[FoundFile] = []

        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )

        try:
            assert proc.stdout is not None
            for raw_line in proc.stdout:
                if cancel_event and cancel_event.is_set():
                    proc.terminate()
                    stats.cancelled = True
                    break
                line = raw_line.strip()
                if not line:
                    continue
                ev_type, data = parse_reclaim_json_event(
                    line,
                    next_index=len(items) + 1,
                    source_path=source_path,
                )
                if ev_type == "source_info":
                    sz = int(data)
                    if sz > 0:
                        stats.total_bytes = sz
                elif ev_type == "progress":
                    stats.bytes_scanned = int(data)
                    if progress_cb:
                        progress_cb(stats.bytes_scanned, stats.total_bytes)
                elif ev_type == "unused_space":
                    bytes_val, fs_name = data
                    stats.unused_space_bytes = bytes_val
                    stats.filesystem = fs_name
                    if bytes_val > 0:
                        stats.total_bytes = bytes_val
                    if status_cb:
                        status_cb(f"Scanning {fs_name} metadata & free space ({bytes_val:,} B unallocated)")
                elif ev_type == "unreadable":
                    stats.unreadable_ranges += 1
                elif ev_type == "found":
                    assert isinstance(data, FoundFile)
                    items.append(data)
                    if found_cb:
                        found_cb(data)
                elif ev_type == "done":
                    if isinstance(data, dict):
                        if data.get("error"):
                            if data.get("unsupported"):
                                raise _UnsupportedUnusedError(str(data["error"]))
                            raise RuntimeError(str(data["error"]))
                        stats.intact_count = int(data.get("intact", 0))
                        stats.resident_count = int(data.get("resident", 0))
                        stats.trimmed_count = int(data.get("trimmed", 0))
                        stats.overwritten_count = int(data.get("overwritten", 0))
                        if data.get("metadata_only") and stats.total_bytes > 0:
                            stats.bytes_scanned = stats.total_bytes
        finally:
            try:
                ret = proc.wait(timeout=5)
                err_text = proc.stderr.read().strip() if proc.stderr else ""
            finally:
                if proc.stdout is not None:
                    proc.stdout.close()
                if proc.stderr is not None:
                    proc.stderr.close()
            if ret != 0 and not stats.cancelled and not items:
                low_err = err_text.lower()
                if (
                    "permission denied" in low_err
                    or "access is denied" in low_err
                    or "administrator" in low_err
                    or "os error 5" in low_err
                ):
                    raise PermissionError(err_text)
                if "unused-space scanning" in low_err or "unsupported" in low_err:
                    raise _UnsupportedUnusedError(err_text)
                raise RuntimeError(err_text or f"reclaim engine exited with code {ret}")

        resolve_recycle_bin_names(items)
        stats.found_count = len(items)
        stats.elapsed_seconds = time.monotonic() - start_time
        return items, stats

    def probe_source(self, source_path: str) -> dict:
        """Inspect filesystem, MBR/GPT partition headers, and backup boot sectors (read-only)."""
        if self.reclaim_bin:
            try:
                proc = subprocess.run(
                    [self.reclaim_bin, "probe", "--source", source_path],
                    capture_output=True,
                    text=True,
                    timeout=5,
                    check=False,
                )
                if proc.returncode == 0 and proc.stdout.strip():
                    return json.loads(proc.stdout.strip())
            except Exception:
                pass

        # Pure-Python fallback probe
        from .python_carver import get_source_size, read_sector_bytes
        total = get_source_size(source_path)
        head = read_sector_bytes(source_path, 0, 2048)
        fs_name = "Unrecognized"
        if head[3:11] == b"NTFS    ":
            fs_name = "NTFS"
        elif head[3:11] == b"EXFAT   ":
            fs_name = "exFAT"
        elif len(head) >= 1082 and head[1080:1082] == b"\x53\xef":
            fs_name = "ext2/3/4"
        elif head[32:36] == b"NXSB":
            fs_name = "APFS"
        elif head[:4] == b"XFSB":
            fs_name = "XFS"
        elif b"FAT32" in head[:90]:
            fs_name = "FAT32"

        mbr_sig = len(head) >= 512 and head[510:512] == b"\x55\xaa"
        primary_gpt = len(head) >= 520 and head[512:520] == b"EFI PART"
        tail = read_sector_bytes(source_path, max(0, total - 512), 512) if total >= 1024 else b""
        backup_gpt = tail[:8] == b"EFI PART"
        ntfs_backup = tail[3:11] == b"NTFS    "
        return {
            "source": source_path,
            "size": total,
            "filesystem": fs_name,
            "mbr_signature": mbr_sig,
            "primary_gpt": primary_gpt,
            "backup_gpt": backup_gpt,
            "ntfs_backup_boot": ntfs_backup,
        }

    def recover_items(
        self,
        source_path: str,
        dest_dir: str,
        items: List[FoundFile],
        progress_cb: Optional[Callable[[int, int, str], None]] = None,
        group_by_type: bool = False,
        preserve_folders: bool = False,
    ) -> Tuple[List[str], List[Tuple[str, str]]]:
        """Recover selected items safely into `dest_dir` without overwriting existing files."""
        if (group_by_type or preserve_folders) and items:
            recovered_paths: List[str] = []
            failures: List[Tuple[str, str]] = []
            grouped: dict[str, List[FoundFile]] = {}
            for item in items:
                if preserve_folders and item.folder_path:
                    safe_parts = [
                        sanitize_recovery_name(part)
                        for part in item.folder_path.replace("/", "\\").split("\\")
                        if part and part not in (".", "..") and ":" not in part
                    ]
                    sub = os.path.join(dest_dir, *safe_parts) if safe_parts else dest_dir
                elif group_by_type:
                    if item.recovery_layer == "FS Metadata":
                        sub = os.path.join(dest_dir, "Filesystem_Metadata", item.category)
                    else:
                        ext_dir = (item.kind or "other").lower().lstrip(".")
                        sub = os.path.join(dest_dir, "Orphaned_Carved", ext_dir)
                else:
                    sub = dest_dir
                grouped.setdefault(sub, []).append(item)

            for sub_dir, group_items in grouped.items():
                rec, fail = self.recover_items(
                    source_path=source_path,
                    dest_dir=sub_dir,
                    items=group_items,
                    progress_cb=progress_cb,
                    group_by_type=False,
                    preserve_folders=False,
                )
                recovered_paths.extend(rec)
                failures.extend(fail)
            return recovered_paths, failures

        if self.reclaim_bin and items:
            try:
                return self._recover_with_rust(source_path, dest_dir, items, progress_cb)
            except PermissionError:
                raise
            except Exception:
                pass

        recovered_paths = []
        failures = []
        total = len(items)

        for idx, item in enumerate(items, start=1):
            try:
                out_path = recover_item(source_path, dest_dir, item)
                recovered_paths.append(out_path)
                if progress_cb:
                    progress_cb(idx, total, f"Recovered {os.path.basename(out_path)}")
            except Exception as exc:
                failures.append((item.display_name, str(exc)))
                if progress_cb:
                    progress_cb(idx, total, f"Failed {item.display_name}: {exc}")

        return recovered_paths, failures

    def _recover_with_rust(
        self,
        source_path: str,
        dest_dir: str,
        items: List[FoundFile],
        progress_cb: Optional[Callable[[int, int, str], None]] = None,
    ) -> Tuple[List[str], List[Tuple[str, str]]]:
        assert self.reclaim_bin is not None
        os.makedirs(dest_dir, exist_ok=True)
        manifest = []
        by_index = {}
        for item in items:
            by_index[item.index] = item
            manifest.append({
                "index": item.index,
                "offset": item.offset,
                "size": item.size,
                "kind": item.kind,
                "validation": item.validation.value,
                "original_name": item.original_name,
                "resident_hex": item.resident_data.hex() if item.resident_data else None,
                "extents": [list(p) for p in item.extents] if item.extents else None,
                "ntfs": (
                    {
                        "created": item.ntfs.created,
                        "modified": item.ntfs.modified,
                        "record_changed": item.ntfs.record_changed,
                        "accessed": item.ntfs.accessed,
                        "record_number": item.ntfs.record_number,
                        "sequence_number": item.ntfs.sequence_number,
                    }
                    if item.ntfs
                    else None
                ),
            })

        proc = subprocess.run(
            [self.reclaim_bin, "recover-batch", "--source", source_path, "--dest", dest_dir],
            input=json.dumps(manifest),
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0 and not proc.stdout.strip():
            err_text = proc.stderr.strip()
            low_err = err_text.lower()
            if (
                "permission denied" in low_err
                or "access is denied" in low_err
                or "administrator" in low_err
                or "os error 5" in low_err
            ):
                raise PermissionError(err_text)
            raise RuntimeError(err_text or f"recover-batch exited with {proc.returncode}")

        recovered_paths: List[str] = []
        failures: List[Tuple[str, str]] = []
        total = len(items)
        done_count = 0
        for raw_line in proc.stdout.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            ev = json.loads(line)
            done_count += 1
            if ev.get("event") == "recovered":
                out_path = str(ev.get("path", ""))
                recovered_paths.append(out_path)
                it = by_index.get(int(ev.get("index", -1)))
                if it is not None:
                    it.recovered_path = out_path
                if progress_cb:
                    progress_cb(done_count, total, f"Recovered {os.path.basename(out_path)}")
            elif ev.get("event") == "failed":
                name = str(ev.get("name", "file"))
                err = str(ev.get("error", "recovery error"))
                failures.append((name, err))
                if progress_cb:
                    progress_cb(done_count, total, f"Failed {name}: {err}")

        return recovered_paths, failures

    def inspect_bytes(self, source_path: str, offset: int, length: int = 512) -> bytes:
        if self.reclaim_bin and (source_path.startswith("\\\\.\\") or source_path.startswith("/dev/")):
            try:
                proc = subprocess.run(
                    [
                        self.reclaim_bin,
                        "inspect",
                        "--source",
                        source_path,
                        "--offset",
                        str(offset),
                        "--length",
                        str(length),
                    ],
                    capture_output=True,
                    text=True,
                    timeout=5,
                    check=False,
                )
                if proc.returncode == 0 and proc.stdout.strip():
                    payload = json.loads(proc.stdout.strip())
                    hex_str = payload.get("hex", "")
                    if isinstance(hex_str, str):
                        return bytes.fromhex(hex_str)
            except Exception:
                pass
        return read_sector_bytes(source_path, offset, length)


def export_scan_report_json(
    output_path: str,
    source_path: str,
    items: List[FoundFile],
    stats: ScanStats,
) -> str:
    """Export scan findings and summary metrics to a JSON report."""
    payload = {
        "software": "Titus Recovery Software",
        "engine": stats.engine_name,
        "source": source_path,
        "summary": {
            "total_bytes": stats.total_bytes,
            "bytes_scanned": stats.bytes_scanned,
            "found_count": len(items),
            "unreadable_ranges": stats.unreadable_ranges,
            "filesystem": stats.filesystem,
            "elapsed_seconds": round(stats.elapsed_seconds, 3),
        },
        "files": [
            {
                "index": f.index,
                "name": f.display_name,
                "kind": f.kind,
                "category": f.category,
                "offset": f.offset,
                "offset_hex": f.offset_hex,
                "size": f.size,
                "validation": f.validation.value,
                "validation_label": f.validation.label,
                "original_name": f.original_name,
                "recovered_path": f.recovered_path,
            }
            for f in items
        ],
    }
    with open(output_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
    return output_path


def export_scan_report_csv(output_path: str, items: List[FoundFile]) -> str:
    """Export scan findings to CSV."""
    with open(output_path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["Index", "Name", "Extension", "Category", "Offset", "SizeBytes", "Validation", "RecoveredPath"])
        for f in items:
            writer.writerow([
                f.index,
                f.display_name,
                f.kind,
                f.category,
                f.offset_hex,
                f.size,
                f.validation.label,
                f.recovered_path or "",
            ])
    return output_path
