"""Pure-Python signature carver, safe non-overwriting recovery, hex inspector, and demo image builder.

This module complements the Rust `sudo-py-dev/reclaim` engine so Titus Recovery
Software works immediately out-of-the-box on any machine (and in headless CI)
even before compiling the native Rust `titus-reclaim-engine` binary.
"""

from __future__ import annotations

import io
import os
import struct
import threading
import time
import zipfile
from typing import Callable, List, Optional, Tuple

from .models import (
    FoundFile,
    ScanMedia,
    ScanStats,
    ValidationStatus,
    sanitize_recovery_name,
)

MAX_CARVE_BYTES = 64 * 1024 * 1024  # 64 MiB cap per carved candidate (matches reclaim LIMIT)
READ_CHUNK_BYTES = 1024 * 1024


def _classify_zip_bytes(data: bytes) -> str:
    """Inspect ZIP central directory / entries to distinguish docx/xlsx/pptx/jar/apk/epub."""
    try:
        with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
            names = set(zf.namelist())
            if "word/document.xml" in names:
                return "docx"
            if "xl/workbook.xml" in names:
                return "xlsx"
            if "ppt/presentation.xml" in names:
                return "pptx"
            if "AndroidManifest.xml" in names:
                return "apk"
            if "META-INF/MANIFEST.MF" in names:
                return "jar"
            if "mimetype" in names:
                try:
                    mime = zf.read("mimetype").decode("ascii", errors="ignore").strip()
                    if "epub" in mime:
                        return "epub"
                except Exception:
                    pass
            return "zip"
    except Exception:
        return "zip"


def _carve_png(buf: bytes, pos: int) -> Optional[Tuple[int, str, ValidationStatus]]:
    end_marker = b"\x00\x00\x00\x00IEND\xaeB`\x82"
    idx = buf.find(end_marker, pos + 8, min(len(buf), pos + MAX_CARVE_BYTES))
    if idx == -1:
        return None
    size = (idx + len(end_marker)) - pos
    if size < 24:
        return None
    return size, "png", ValidationStatus.IMAGE_DECODED


def _carve_jpg(buf: bytes, pos: int) -> Optional[Tuple[int, str, ValidationStatus]]:
    # Require JPEG SOI + valid marker byte
    if pos + 4 >= len(buf) or buf[pos + 3] not in (0xE0, 0xE1, 0xE2, 0xDB, 0xC0, 0xFE, 0xED):
        return None
    search_end = min(len(buf), pos + MAX_CARVE_BYTES)
    idx = buf.find(b"\xff\xd9", pos + 16, search_end)
    if idx == -1:
        return None
    size = (idx + 2) - pos
    if size < 64:
        return None
    return size, "jpg", ValidationStatus.STRUCTURE_CHECKED


def _carve_gif(buf: bytes, pos: int) -> Optional[Tuple[int, str, ValidationStatus]]:
    search_end = min(len(buf), pos + MAX_CARVE_BYTES)
    idx = buf.find(b"\x00;", pos + 12, search_end)
    if idx == -1:
        return None
    size = (idx + 2) - pos
    if size < 24:
        return None
    return size, "gif", ValidationStatus.IMAGE_DECODED


def _carve_bmp(buf: bytes, pos: int) -> Optional[Tuple[int, str, ValidationStatus]]:
    if pos + 14 > len(buf):
        return None
    file_size = struct.unpack_from("<I", buf, pos + 2)[0]
    reserved = struct.unpack_from("<I", buf, pos + 6)[0]
    data_offset = struct.unpack_from("<I", buf, pos + 10)[0]
    if reserved != 0 or file_size < 26 or file_size > MAX_CARVE_BYTES:
        return None
    if data_offset < 14 or data_offset > file_size or pos + file_size > len(buf):
        return None
    return file_size, "bmp", ValidationStatus.STRUCTURE_CHECKED


def _carve_pdf(buf: bytes, pos: int) -> Optional[Tuple[int, str, ValidationStatus]]:
    search_end = min(len(buf), pos + MAX_CARVE_BYTES)
    # Find %%EOF; handle optional trailing \r\n or \n without swallowing next file
    eof_idx = buf.find(b"%%EOF", pos + 8, search_end)
    if eof_idx == -1:
        return None
    end = eof_idx + 5
    # Check for incremental PDF updates nearby (within 512 bytes) before stopping
    while end < search_end:
        if buf[end:end + 2] == b"\r\n":
            end += 2
        elif buf[end:end + 1] in (b"\n", b"\r"):
            end += 1
        next_obj = buf.find(b"%%EOF", end, min(search_end, end + 4096))
        if next_obj != -1 and b"%PDF-" not in buf[end:next_obj]:
            end = next_obj + 5
            if end < search_end and buf[end:end + 2] == b"\r\n":
                end += 2
            elif end < search_end and buf[end:end + 1] in (b"\n", b"\r"):
                end += 1
            continue
        break
    size = end - pos
    if size < 14:
        return None
    return size, "pdf", ValidationStatus.STRUCTURE_CHECKED


def _carve_riff(buf: bytes, pos: int) -> Optional[Tuple[int, str, ValidationStatus]]:
    if pos + 12 > len(buf):
        return None
    riff_size = struct.unpack_from("<I", buf, pos + 4)[0]
    total = riff_size + 8
    if total < 16 or total > MAX_CARVE_BYTES or pos + total > len(buf):
        return None
    fourcc = buf[pos + 8:pos + 12]
    if fourcc == b"WAVE":
        return total, "wav", ValidationStatus.STRUCTURE_CHECKED
    if fourcc == b"AVI ":
        return total, "avi", ValidationStatus.STRUCTURE_CHECKED
    if fourcc == b"WEBP":
        return total, "webp", ValidationStatus.IMAGE_DECODED
    return None


def _carve_zip(buf: bytes, pos: int) -> Optional[Tuple[int, str, ValidationStatus]]:
    search_end = min(len(buf), pos + MAX_CARVE_BYTES)
    eocd = buf.find(b"PK\x05\x06", pos + 4, search_end)
    if eocd == -1 or eocd + 22 > len(buf):
        return None
    comment_len = struct.unpack_from("<H", buf, eocd + 20)[0]
    end = eocd + 22 + comment_len
    if end > len(buf) or end - pos < 22:
        return None
    kind = _classify_zip_bytes(buf[pos:end])
    return end - pos, kind, ValidationStatus.STRUCTURE_CHECKED


def _carve_mp4(buf: bytes, pos: int) -> Optional[Tuple[int, str, ValidationStatus]]:
    # pos points at 'ftyp' at offset + 4 of the first ISO BMFF box
    if pos < 4 or pos + 12 > len(buf):
        return None
    box_start = pos - 4
    cursor = box_start
    found_mdat_or_moov = False
    while cursor + 8 <= len(buf) and (cursor - box_start) < MAX_CARVE_BYTES:
        box_size = struct.unpack_from(">I", buf, cursor)[0]
        box_type = buf[cursor + 4:cursor + 8]
        if box_size < 8 or not all(32 <= b <= 126 for b in box_type):
            break
        if cursor + box_size > len(buf):
            break
        if box_type in (b"mdat", b"moov"):
            found_mdat_or_moov = True
        cursor += box_size
        if box_type == b"mdat" and found_mdat_or_moov:
            # Continue if moov follows mdat
            if cursor + 8 <= len(buf) and buf[cursor + 4:cursor + 8] == b"moov":
                continue
    total = cursor - box_start
    if total < 24 or not found_mdat_or_moov:
        return None
    return total, "mp4", ValidationStatus.STRUCTURE_CHECKED


def _carve_sqlite(buf: bytes, pos: int) -> Optional[Tuple[int, str, ValidationStatus]]:
    if pos + 32 > len(buf):
        return None
    page_size = struct.unpack_from(">H", buf, pos + 16)[0]
    if page_size == 1:
        page_size = 65536
    page_count = struct.unpack_from(">I", buf, pos + 28)[0]
    if page_size < 512 or page_count == 0:
        return None
    total = page_size * page_count
    if total > MAX_CARVE_BYTES or pos + total > len(buf):
        return None
    return total, "sqlite", ValidationStatus.STRUCTURE_CHECKED


def _carve_gzip(buf: bytes, pos: int) -> Optional[Tuple[int, str, ValidationStatus]]:
    if pos + 18 > len(buf):
        return None
    # Simple bounded scan for a plausible gzip stream ending (up to 4 MiB in Python fallback)
    import zlib
    max_end = min(len(buf), pos + 4 * 1024 * 1024)
    decomp = zlib.decompressobj(16 + zlib.MAX_WBITS)
    try:
        decomp.decompress(buf[pos:max_end])
        if decomp.eof:
            consumed = (max_end - pos) - len(decomp.unused_data)
            if consumed >= 18:
                return consumed, "gz", ValidationStatus.STRUCTURE_CHECKED
    except Exception:
        return None
    return None


def scan_bytes_carve(
    data: bytes,
    media: ScanMedia = ScanMedia.ALL,
    cancel_event: Optional[threading.Event] = None,
    source_path: Optional[str] = None,
    progress_cb: Optional[Callable[[int, int], None]] = None,
    found_cb: Optional[Callable[[FoundFile], None]] = None,
) -> List[FoundFile]:
    """Scan an in-memory byte buffer for file signatures matching `media`."""
    results: List[FoundFile] = []
    total = len(data)
    pos = 0
    found_index = 1

    signatures = (
        (b"\x89PNG\r\n\x1a\n", _carve_png),
        (b"\xff\xd8\xff", _carve_jpg),
        (b"GIF89a", _carve_gif),
        (b"GIF87a", _carve_gif),
        (b"BM", _carve_bmp),
        (b"%PDF-1.", _carve_pdf),
        (b"RIFF", _carve_riff),
        (b"PK\x03\x04", _carve_zip),
        (b"SQLite format 3\x00", _carve_sqlite),
        (b"\x1f\x8b\x08", _carve_gzip),
    )

    last_report = 0
    while pos < total:
        if cancel_event is not None and cancel_event.is_set():
            break

        if progress_cb and (pos - last_report >= 65536 or pos == 0):
            progress_cb(pos, total)
            last_report = pos

        matched = False
        # Fast check for ISO BMFF 'ftyp' at pos+4
        if pos + 8 < total and data[pos + 4:pos + 8] == b"ftyp":
            carved = _carve_mp4(data, pos + 4)
            if carved is not None:
                size, kind, validation = carved
                if media.allows_kind(kind):
                    item = FoundFile(
                        index=found_index,
                        offset=pos,
                        size=size,
                        kind=kind,
                        validation=validation,
                        source_path=source_path,
                    )
                    results.append(item)
                    if found_cb:
                        found_cb(item)
                    found_index += 1
                pos += size
                continue

        for head, handler in signatures:
            if data.startswith(head, pos):
                carved = handler(data, pos)
                if carved is not None:
                    size, kind, validation = carved
                    if media.allows_kind(kind):
                        item = FoundFile(
                            index=found_index,
                            offset=pos,
                            size=size,
                            kind=kind,
                            validation=validation,
                            source_path=source_path,
                        )
                        results.append(item)
                        if found_cb:
                            found_cb(item)
                        found_index += 1
                    pos += max(1, size)
                    matched = True
                    break

        if not matched:
            pos += 1

    if progress_cb:
        progress_cb(min(pos, total), total)
    return results


def get_source_size(source_path: str) -> int:
    """Return byte size of a regular file or seekable block/volume device."""
    if os.path.isfile(source_path):
        return os.path.getsize(source_path)
    try:
        with open(source_path, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            return max(0, fh.tell())
    except OSError:
        return 0


def scan_file_python(
    source_path: str,
    media: ScanMedia = ScanMedia.ALL,
    cancel_event: Optional[threading.Event] = None,
    progress_cb: Optional[Callable[[int, int], None]] = None,
    found_cb: Optional[Callable[[FoundFile], None]] = None,
) -> Tuple[List[FoundFile], ScanStats]:
    """Scan a disk image or raw file using the pure-Python signature carver."""
    start_time = time.monotonic()
    total_size = get_source_size(source_path)
    stats = ScanStats(
        total_bytes=total_size,
        bytes_scanned=0,
        engine_name="Built-in Carver (Python Fallback)",
    )

    is_raw = source_path.startswith("\\\\.\\") or source_path.startswith("/dev/")

    # For regular images up to 128 MiB we can scan with zero boundary split issues directly;
    # for larger files or raw devices we stream in sector-aligned 32 MiB windows.
    if not is_raw and 0 < total_size <= 128 * 1024 * 1024:
        with open(source_path, "rb") as fh:
            buf = fh.read()
        items = scan_bytes_carve(
            buf,
            media=media,
            cancel_event=cancel_event,
            source_path=source_path,
            progress_cb=lambda cur, tot: progress_cb(cur, tot) if progress_cb else None,
            found_cb=found_cb,
        )
        stats.bytes_scanned = total_size if not (cancel_event and cancel_event.is_set()) else stats.bytes_scanned
        stats.found_count = len(items)
        stats.elapsed_seconds = time.monotonic() - start_time
        stats.cancelled = bool(cancel_event and cancel_event.is_set())
        return items, stats

    window_size = 32 * 1024 * 1024
    overlap = 4 * 1024 * 1024
    all_items: List[FoundFile] = []
    seen_offsets = set()
    offset = 0
    next_index = 1

    with open(source_path, "rb", buffering=0 if is_raw else -1) as fh:
        while total_size == 0 or offset < total_size:
            if cancel_event and cancel_event.is_set():
                stats.cancelled = True
                break
            fh.seek(offset)
            chunk = fh.read(window_size)
            if not chunk:
                break
            chunk_items = scan_bytes_carve(
                chunk,
                media=media,
                cancel_event=cancel_event,
                source_path=source_path,
            )
            for it in chunk_items:
                abs_offset = offset + it.offset
                if abs_offset not in seen_offsets:
                    seen_offsets.add(abs_offset)
                    it.offset = abs_offset
                    it.index = next_index
                    next_index += 1
                    all_items.append(it)
                    if found_cb:
                        found_cb(it)
            stats.bytes_scanned = offset + len(chunk)
            if progress_cb:
                progress_cb(stats.bytes_scanned, total_size or stats.bytes_scanned)
            if len(chunk) < window_size or (total_size > 0 and offset + len(chunk) >= total_size):
                break
            offset += window_size - overlap

    stats.found_count = len(all_items)
    stats.elapsed_seconds = time.monotonic() - start_time
    return all_items, stats


def unique_destination_path(dest_dir: str, filename: str) -> str:
    """Return a non-colliding path inside dest_dir without overwriting existing files."""
    safe_name = sanitize_recovery_name(filename)
    candidate = os.path.join(dest_dir, safe_name)
    if not os.path.exists(candidate):
        return candidate

    if "." in safe_name:
        stem, ext = safe_name.rsplit(".", 1)
        dot_ext = f".{ext}"
    else:
        stem, dot_ext = safe_name, ""

    counter = 1
    while counter < 100000:
        numbered = os.path.join(dest_dir, f"{stem} ({counter}){dot_ext}")
        if not os.path.exists(numbered):
            return numbered
        counter += 1
    raise OSError(f"Could not allocate unique destination filename for {safe_name}")


def _is_raw_device(path: str) -> bool:
    return path.startswith("\\\\.\\") or path.startswith("\\\\?\\") or path.startswith("/dev/")


def _read_aligned(src, offset: int, size: int, sector_size: int = 4096) -> bytes:
    """Read `size` bytes at arbitrary `offset` from an open raw handle using sector alignment."""
    aligned_start = (offset // sector_size) * sector_size
    lead = offset - aligned_start
    total_to_read = ((lead + size + sector_size - 1) // sector_size) * sector_size
    src.seek(aligned_start)
    raw = src.read(total_to_read)
    return raw[lead:lead + size]


def recover_item(source_path: str, dest_dir: str, item: FoundFile) -> str:
    """Recover a single FoundFile from source_path into dest_dir safely without overwriting."""
    os.makedirs(dest_dir, exist_ok=True)
    out_path = unique_destination_path(dest_dir, item.display_name)
    tmp_path = f"{out_path}.titus_part"
    raw_dev = _is_raw_device(source_path)

    try:
        if item.resident_data is not None:
            with open(tmp_path, "wb") as dst:
                dst.write(item.resident_data)
            os.replace(tmp_path, out_path)
            item.recovered_path = out_path
            return out_path

        with open(source_path, "rb", buffering=0 if raw_dev else -1) as src, open(tmp_path, "wb") as dst:
            if item.extents:
                written = 0
                for ext_off, ext_len in item.extents:
                    to_read = min(ext_len, max(0, item.size - written))
                    if to_read <= 0:
                        break
                    pos = ext_off
                    remaining = to_read
                    while remaining > 0:
                        step = min(READ_CHUNK_BYTES, remaining)
                        chunk = _read_aligned(src, pos, step) if raw_dev else (src.seek(pos), src.read(step))[1]
                        if not chunk:
                            raise EOFError("Unexpected EOF while reading fragmented file extent")
                        dst.write(chunk)
                        pos += len(chunk)
                        remaining -= len(chunk)
                        written += len(chunk)
            else:
                pos = item.offset
                remaining = item.size
                while remaining > 0:
                    step = min(READ_CHUNK_BYTES, remaining)
                    chunk = _read_aligned(src, pos, step) if raw_dev else (src.seek(pos), src.read(step))[1]
                    if not chunk:
                        raise EOFError("Unexpected EOF while reading carved file range")
                    dst.write(chunk)
                    pos += len(chunk)
                    remaining -= len(chunk)
        os.replace(tmp_path, out_path)
        item.recovered_path = out_path
        return out_path
    except Exception:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise


def read_sector_bytes(source_path: str, offset: int, length: int = 512) -> bytes:
    """Read up to `length` bytes from `source_path` at `offset` (read-only, sector-aligned on raw devices)."""
    if offset < 0 or length <= 0:
        return b""
    raw_dev = _is_raw_device(source_path)
    with open(source_path, "rb", buffering=0 if raw_dev else -1) as fh:
        if raw_dev:
            return _read_aligned(fh, offset, length)
        fh.seek(offset)
        return fh.read(length)


def format_hex_dump(data: bytes, base_offset: int = 0, width: int = 16) -> str:
    """Format bytes as classic Offset | Hex | ASCII inspector lines."""
    if not data:
        return "(no bytes at this offset)"
    lines: List[str] = []
    for rel in range(0, len(data), width):
        chunk = data[rel:rel + width]
        hex_left = " ".join(f"{b:02X}" for b in chunk[:8])
        hex_right = " ".join(f"{b:02X}" for b in chunk[8:])
        hex_col = f"{hex_left:<23}  {hex_right:<23}"
        ascii_col = "".join(chr(b) if 32 <= b <= 126 else "." for b in chunk)
        lines.append(f"{base_offset + rel:08X}  {hex_col}  |{ascii_col}|")
    return "\n".join(lines)


def create_demo_disk_image(output_path: str) -> str:
    """Generate a safe, realistic sample raw disk image (.img) containing valid openable files."""
    import math as _math
    import sqlite3 as _sqlite3
    import struct as _st
    import tempfile as _tf
    import zlib as _zl

    def _make_png(w: int = 64, h: int = 64) -> bytes:
        def _chunk(tag: bytes, payload: bytes) -> bytes:
            return _st.pack(">I", len(payload)) + tag + payload + _st.pack(">I", _zl.crc32(tag + payload) & 0xFFFFFFFF)

        rows = bytearray()
        for y in range(h):
            rows.append(0)
            for x in range(w):
                rows.extend([int(37 + x * 3) % 256, int(99 + y * 2) % 256, 235])
        ihdr = _st.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
        idat = _zl.compress(bytes(rows))
        return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", idat) + _chunk(b"IEND", b"")

    def _make_pdf() -> bytes:
        stream_data = (
            b"BT\n/F1 18 Tf\n72 720 Td\n"
            b"(Titus Recovery Software - Recovered Demo PDF) Tj\n"
            b"0 -28 Td\n/F1 12 Tf\n"
            b"(This PDF was carved cleanly from titus_demo_disk.img.) Tj\nET\n"
        )
        objects = [
            b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
            b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
            b"4 0 obj\n<< /Length " + str(len(stream_data)).encode("ascii") + b" >>\nstream\n" + stream_data + b"endstream\nendobj\n",
            b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        ]
        pdf = bytearray(b"%PDF-1.4\n")
        offsets = []
        for obj in objects:
            offsets.append(len(pdf))
            pdf.extend(obj)
        xref_start = len(pdf)
        pdf.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
        for off in offsets:
            pdf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
        pdf.extend(
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_start}\n%%EOF\n".encode("ascii")
        )
        return bytes(pdf)

    def _make_wav() -> bytes:
        sample_rate = 8000
        num_samples = 2000  # 0.25s 440Hz audible tone
        samples = bytearray()
        for i in range(num_samples):
            val = int(12000 * _math.sin(2 * _math.pi * 440 * i / sample_rate))
            samples.extend(_st.pack("<h", val))
        riff_size = 36 + len(samples)
        return (
            b"RIFF"
            + _st.pack("<I", riff_size)
            + b"WAVEfmt "
            + _st.pack("<IHHIIHH", 16, 1, 1, sample_rate, sample_rate * 2, 2, 16)
            + b"data"
            + _st.pack("<I", len(samples))
            + bytes(samples)
        )

    def _make_docx() -> bytes:
        buf = io.BytesIO()
        content_types = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '</Types>'
        )
        rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="word/document.xml"/>'
            '</Relationships>'
        )
        doc_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:body><w:p><w:r><w:t>'
            'Titus Recovery Software - Verified Demo Word Document'
            '</w:t></w:r></w:p></w:body></w:document>'
        )
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("[Content_Types].xml", content_types)
            zf.writestr("_rels/.rels", rels)
            zf.writestr("word/document.xml", doc_xml)
        return buf.getvalue()

    def _make_sqlite() -> bytes:
        with _tf.NamedTemporaryFile(suffix=".sqlite", delete=False) as tf:
            tmp_db = tf.name
        try:
            conn = _sqlite3.connect(tmp_db)
            conn.execute("CREATE TABLE recovered_notes (id INTEGER PRIMARY KEY, note TEXT)")
            conn.execute("INSERT INTO recovered_notes (note) VALUES ('Titus Recovery Software Demo Record')")
            conn.commit()
            conn.close()
            with open(tmp_db, "rb") as fh:
                return fh.read()
        finally:
            if os.path.exists(tmp_db):
                os.remove(tmp_db)

    pdf_bytes = _make_pdf()
    png_bytes = _make_png(64, 64)
    wav_bytes = _make_wav()
    docx_bytes = _make_docx()
    sqlite_bytes = _make_sqlite()

    img = bytearray(b"\x00" * 4096)
    img[0:512] = b"TITUS-DEMO-DISK-IMAGE-V1".ljust(512, b"\x00")
    for payload in (png_bytes, pdf_bytes, wav_bytes, docx_bytes, sqlite_bytes):
        img.extend(b"\x00" * 512)
        img.extend(payload)
        rem = len(img) % 512
        if rem:
            img.extend(b"\x00" * (512 - rem))
    img.extend(b"\x00" * 2048)

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    with open(output_path, "wb") as fh:
        fh.write(img)
    return output_path
