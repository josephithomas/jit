"""Core data models, categories, validation, and formatting for Titus Recovery Software."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntFlag, Enum
import os
import re
from typing import Dict, List, Optional, Tuple


FILE_CATEGORIES: Tuple[str, ...] = (
    "All files",
    "Pictures",
    "Documents",
    "Archives",
    "Audio",
    "Video",
    "Applications",
    "Icons",
)

_CATEGORY_MAP: Dict[str, int] = {
    # Pictures (1)
    "jpg": 1, "jpeg": 1, "png": 1, "gif": 1, "bmp": 1, "webp": 1, "qoi": 1, "heic": 1,
    # Icons (7)
    "ico": 7,
    # Documents (2)
    "pdf": 2, "docx": 2, "xlsx": 2, "pptx": 2, "docm": 2, "xlsm": 2, "pptm": 2,
    "odt": 2, "ods": 2, "odp": 2, "epub": 2, "ole": 2, "txt": 2, "csv": 2,
    "json": 2, "xml": 2, "md": 2, "html": 2, "log": 2, "sqlite": 2,
    # Archives (3)
    "zip": 3, "7z": 3, "cab": 3, "rar": 3, "tar": 3, "gz": 3, "xar": 3,
    # Audio (4)
    "wav": 4, "rf64": 4, "bw64": 4, "aiff": 4, "aifc": 4, "au": 4,
    "mp3": 4, "ogg": 4, "opus": 4, "mid": 4, "m4a": 4,
    # Video (5)
    "avi": 5, "mp4": 5, "ogv": 5, "mov": 5, "3gp": 5, "mkv": 5, "webm": 5,
    # Applications (6)
    "jar": 6, "apk": 6, "exe": 6, "dll": 6, "elf": 6, "msi": 6, "msp": 6,
    "mst": 6, "deb": 6, "rpm": 6, "dex": 6, "pkg": 6, "swf": 6,
}

_CATEGORY_LABEL_FOR_FILENAME: Dict[int, str] = {
    1: "Image",
    2: "Document",
    3: "Archive",
    4: "Audio",
    5: "Video",
    6: "Application",
    7: "Icon",
}


def category_index(kind: str) -> int:
    """Return the category index (1-7) for a file extension, or 0 for uncategorized."""
    return _CATEGORY_MAP.get(kind.lower().lstrip("."), 0)


def category_name(kind: str) -> str:
    """Return the human-readable category name for a file extension."""
    idx = category_index(kind)
    return FILE_CATEGORIES[idx] if 0 <= idx < len(FILE_CATEGORIES) else "Other"


class ScanMedia(IntFlag):
    """Bitmask of file categories matching reclaim::ScanMedia."""

    NONE = 0
    PICTURES = 1 << 1
    DOCUMENTS = 1 << 2
    ARCHIVES = 1 << 3
    AUDIO = 1 << 4
    VIDEO = 1 << 5
    APPLICATIONS = 1 << 6
    ICONS = 1 << 7
    ALL = 0b1111_1110

    def allows_kind(self, kind: str) -> bool:
        if self == ScanMedia.ALL:
            return True
        idx = category_index(kind)
        if idx == 0:
            return False
        return bool(self & (1 << idx))

    @classmethod
    def from_category_index(cls, idx: int) -> "ScanMedia":
        if idx <= 0 or idx >= len(FILE_CATEGORIES):
            return cls.ALL
        return cls(1 << idx)


class ValidationStatus(str, Enum):
    """Confidence / validation tier matching reclaim::Validation."""

    IMAGE_DECODED = "ImageDecoded"
    METADATA_CHECKED = "MetadataChecked"
    STRUCTURE_CHECKED = "StructureChecked"
    UNVERIFIED = "Unverified"

    @property
    def label(self) -> str:
        return {
            ValidationStatus.IMAGE_DECODED: "Image decoded",
            ValidationStatus.METADATA_CHECKED: "NTFS record checked",
            ValidationStatus.STRUCTURE_CHECKED: "Structure checked",
            ValidationStatus.UNVERIFIED: "Unverified candidate",
        }[self]

    @property
    def confidence_rank(self) -> int:
        return {
            ValidationStatus.IMAGE_DECODED: 4,
            ValidationStatus.METADATA_CHECKED: 4,
            ValidationStatus.STRUCTURE_CHECKED: 3,
            ValidationStatus.UNVERIFIED: 1,
        }[self]


@dataclass
class NtfsMetadata:
    created: Optional[int] = None
    modified: Optional[int] = None
    record_changed: Optional[int] = None
    accessed: Optional[int] = None
    record_number: int = 0
    sequence_number: int = 0


@dataclass
class DriveInfo:
    path: str
    name: str
    size: int = 0
    kind: str = "Disk"
    location: str = ""
    mounted: bool = False
    encrypted: bool = False
    sector_size: int = 512
    phone: bool = False
    unlocked: bool = False
    system: bool = False
    is_image: bool = False

    @property
    def scannable(self) -> bool:
        return not self.encrypted and not self.phone

    @property
    def display_title(self) -> str:
        size_str = format_bytes(self.size) if self.size > 0 else "Unknown size"
        return f"{self.name} ({size_str})"


@dataclass
class FoundFile:
    index: int
    offset: int
    size: int
    kind: str
    validation: ValidationStatus = ValidationStatus.STRUCTURE_CHECKED
    original_name: Optional[str] = None
    selected: bool = False
    ntfs: Optional[NtfsMetadata] = None
    extents: Optional[List[Tuple[int, int]]] = None
    resident_data: Optional[bytes] = None
    source_path: Optional[str] = None
    recovered_path: Optional[str] = None
    folder_path: Optional[str] = None
    integrity: str = ""  # "", "intact", "resident", "trimmed", "overwritten", "nonzero_raw"

    @property
    def category(self) -> str:
        return category_name(self.kind)

    @property
    def display_name(self) -> str:
        if self.original_name:
            return sanitize_recovery_name(self.original_name)
        prefix = _CATEGORY_LABEL_FOR_FILENAME.get(category_index(self.kind), "File")
        ext = self.kind.lower().lstrip(".") or "bin"
        return f"{prefix} {self.index:04d}.{ext}"

    @property
    def offset_hex(self) -> str:
        return f"0x{self.offset:08X}"

    @property
    def recovery_layer(self) -> str:
        if self.original_name or self.ntfs is not None:
            return "FS Metadata"
        return "Raw Carved"

    @property
    def integrity_label(self) -> str:
        return {
            "intact": "Intact (Verified)",
            "resident": "Resident (Exact)",
            "trimmed": "TRIM-Zeroed (Wiped)",
            "overwritten": "Overwritten (Corrupt)",
            "nonzero_raw": "Non-Zero Data",
        }.get(self.integrity, "Verified" if self.validation != ValidationStatus.UNVERIFIED else "Unverified")

    @property
    def is_damaged(self) -> bool:
        return self.integrity in ("trimmed", "overwritten")

    @property
    def fragmentation_label(self) -> str:
        if self.extents and len(self.extents) > 1:
            return f"Fragmented ({len(self.extents)} parts)"
        return "Contiguous"


@dataclass
class ScanStats:
    total_bytes: int = 0
    bytes_scanned: int = 0
    found_count: int = 0
    unreadable_ranges: int = 0
    unused_space_bytes: Optional[int] = None
    filesystem: Optional[str] = None
    elapsed_seconds: float = 0.0
    engine_name: str = "Built-in Carver"
    cancelled: bool = False
    intact_count: int = 0
    resident_count: int = 0
    trimmed_count: int = 0
    overwritten_count: int = 0

    @property
    def progress_percent(self) -> int:
        if self.total_bytes <= 0:
            return 0
        return min(100, max(0, int((self.bytes_scanned * 100) / self.total_bytes)))

    @property
    def throughput_mbps(self) -> float:
        if self.elapsed_seconds <= 0.01:
            return 0.0
        return (self.bytes_scanned / (1024 * 1024)) / self.elapsed_seconds


_SYSTEM_BINARY_KINDS = {"dll", "ole", "elf", "dex", "msp", "mst", "swf", "mui", "cat", "etl"}
_OS_NOISE_PREFIXES = ("api-ms-win-", "ext-ms-win-")


def _is_system_noise(item: FoundFile) -> bool:
    if item.kind.lower() in _SYSTEM_BINARY_KINDS:
        return True
    name_low = item.display_name.lower()
    return name_low.startswith(_OS_NOISE_PREFIXES)


@dataclass
class SearchQuery:
    text: str = ""
    category_index: int = 0  # 0 = All files
    validation_filter: str = "ALL"  # ALL, VALIDATED, INTACT, ImageDecoded, MetadataChecked, StructureChecked, Unverified
    min_size_bytes: int = 0
    sort_by: str = "exact_first"  # exact_first, offset, size_desc, size_asc, name, kind, confidence
    hide_system_and_tiny: bool = False
    hide_damaged: bool = False

    def matches(self, item: FoundFile) -> bool:
        if self.category_index > 0 and category_index(item.kind) != self.category_index:
            return False

        if self.hide_system_and_tiny:
            if _is_system_noise(item) or item.size < 4096:
                return False

        if self.hide_damaged and item.is_damaged:
            return False

        if self.validation_filter == "INTACT":
            if item.is_damaged or item.validation == ValidationStatus.UNVERIFIED:
                return False
        elif self.validation_filter == "VALIDATED":
            if item.validation == ValidationStatus.UNVERIFIED:
                return False
        elif self.validation_filter != "ALL":
            if item.validation.value != self.validation_filter:
                return False

        if self.min_size_bytes > 0 and item.size < self.min_size_bytes:
            return False

        needle = self.text.strip().lower()
        if needle:
            haystack = " ".join(
                [
                    item.display_name.lower(),
                    (item.folder_path or "").lower(),
                    item.kind.lower(),
                    item.category.lower(),
                    item.validation.label.lower(),
                    item.integrity_label.lower(),
                    item.offset_hex.lower(),
                ]
            )
            if needle not in haystack:
                return False
        return True


def _exact_first_key(f: FoundFile):
    is_damaged = f.is_damaged
    is_sys = _is_system_noise(f)
    is_fs = f.recovery_layer == "FS Metadata"
    if is_damaged:
        tier = 4
    elif is_fs and not is_sys:
        tier = 0 if f.integrity in ("intact", "resident", "") else 1
    elif not is_sys and f.validation != ValidationStatus.UNVERIFIED:
        tier = 2
    elif is_fs:
        tier = 3
    else:
        tier = 3
    return (tier, -f.validation.confidence_rank, -f.size, f.offset)


def filter_and_sort_files(items: List[FoundFile], query: SearchQuery) -> List[FoundFile]:
    """Filter found files using SearchQuery and return a sorted copy."""
    filtered = [item for item in items if query.matches(item)]

    if query.sort_by == "exact_first":
        filtered.sort(key=_exact_first_key)
    elif query.sort_by == "size_desc":
        filtered.sort(key=lambda f: (-f.size, f.offset))
    elif query.sort_by == "size_asc":
        filtered.sort(key=lambda f: (f.size, f.offset))
    elif query.sort_by == "name":
        filtered.sort(key=lambda f: (f.display_name.lower(), f.offset))
    elif query.sort_by == "kind":
        filtered.sort(key=lambda f: (f.kind.lower(), f.offset))
    elif query.sort_by == "confidence":
        filtered.sort(key=lambda f: (-f.validation.confidence_rank, -f.size, f.offset))
    else:
        filtered.sort(key=lambda f: (f.offset, f.index))

    return filtered


def parse_recycle_bin_i_file(data: bytes) -> Optional[str]:
    """Extract the original filename from a Windows Recycle Bin $I metadata file."""
    import struct as _st

    if len(data) < 28:
        return None
    version = _st.unpack_from("<Q", data, 0)[0]
    if version == 2 and len(data) >= 30:
        char_len = _st.unpack_from("<I", data, 24)[0]
        raw = data[28:28 + char_len * 2]
        path = raw.decode("utf-16-le", errors="ignore").rstrip("\x00")
    elif version == 1 and len(data) >= 26:
        path = data[24:].decode("utf-16-le", errors="ignore").split("\x00", 1)[0]
    else:
        return None
    if not path:
        return None
    # Return basename regardless of Windows/POSIX host
    return path.replace("\\", "/").rsplit("/", 1)[-1] or None


def resolve_recycle_bin_names(items: List[FoundFile]) -> List[FoundFile]:
    """Match deleted Windows Recycle Bin $I<id> metadata with $R<id> data files."""
    i_map: Dict[str, str] = {}
    for item in items:
        name = item.original_name or ""
        if name.startswith("$I") and item.resident_data:
            stem = name[2:].split(".", 1)[0].upper()
            orig = parse_recycle_bin_i_file(item.resident_data)
            if stem and orig:
                i_map[stem] = orig

    if not i_map:
        return items

    for item in items:
        name = item.original_name or ""
        if name.startswith("$R"):
            stem = name[2:].split(".", 1)[0].upper()
            if stem in i_map:
                item.original_name = i_map[stem]
    return items


_WINDOWS_RESERVED = re.compile(r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])$", re.IGNORECASE)


def sanitize_recovery_name(name: str) -> str:
    """Make a recovered filename safe and portable across Windows/Linux/macOS."""
    cleaned_chars: List[str] = []
    for ch in name:
        code = ord(ch)
        if (
            code < 32
            or ch in '<>:"/\\|?*'
            or ch in "\u061c\u200e\u200f"
            or 0x202A <= code <= 0x202E
            or 0x2066 <= code <= 0x2069
        ):
            cleaned_chars.append("_")
        else:
            cleaned_chars.append(ch)
    cleaned = "".join(cleaned_chars).rstrip(" .")
    if not cleaned:
        return "Recovered file"

    stem = cleaned.split(".", 1)[0]
    if _WINDOWS_RESERVED.match(stem):
        cleaned = f"_{cleaned}"

    if len(cleaned) > 200:
        if "." in cleaned:
            base, ext = cleaned.rsplit(".", 1)
            cleaned = f"{base[:170]}.{ext[:20]}"
        else:
            cleaned = cleaned[:200]
    return cleaned


def format_bytes(size: int) -> str:
    """Human-readable IEC/SI-friendly byte formatter."""
    if size < 0:
        return "0 B"
    units = ("B", "KiB", "MiB", "GiB", "TiB")
    value = float(size)
    for unit in units:
        if value < 1024.0 or unit == units[-1]:
            if unit == "B":
                return f"{int(value)} B"
            return f"{value:.2f} {unit}"
        value /= 1024.0
    return f"{size} B"


def is_same_volume(source_path: str, dest_dir: str) -> bool:
    """Return True if dest_dir appears to reside on the same mount/drive as source_path."""
    if not source_path or not dest_dir:
        return False
    src = os.path.abspath(source_path)
    dst = os.path.abspath(dest_dir)

    if os.name == "nt":
        src_drive = os.path.splitdrive(src)[0].upper()
        dst_drive = os.path.splitdrive(dst)[0].upper()
        if src_drive and dst_drive and src_drive == dst_drive:
            return True
        return False

    # POSIX: compare device IDs of existing ancestor paths or mount prefixes
    def _mount_root(path: str) -> str:
        cur = path
        while cur and not os.path.exists(cur):
            parent = os.path.dirname(cur)
            if parent == cur:
                break
            cur = parent
        if not os.path.exists(cur):
            return "/"
        while cur != "/":
            parent = os.path.dirname(cur)
            if os.path.ismount(cur):
                return cur
            cur = parent
        return "/"

    if src.startswith("/dev/"):
        # Check if dest mount corresponds to this block device via /proc/mounts
        try:
            real_src = os.path.realpath(src)
            dst_mount = _mount_root(dst)
            with open("/proc/mounts", "r", encoding="utf-8", errors="ignore") as fh:
                for line in fh:
                    parts = line.split()
                    if len(parts) >= 2:
                        dev, mnt = parts[0], parts[1]
                        if os.path.realpath(dev) == real_src and mnt == dst_mount:
                            return True
        except OSError:
            pass
        return False

    try:
        src_existing = src if os.path.exists(src) else os.path.dirname(src)
        dst_existing = dst
        while dst_existing and not os.path.exists(dst_existing):
            parent = os.path.dirname(dst_existing)
            if parent == dst_existing:
                break
            dst_existing = parent
        if os.path.exists(src_existing) and os.path.exists(dst_existing):
            return os.stat(src_existing).st_dev == os.stat(dst_existing).st_dev
    except OSError:
        pass
    return False
