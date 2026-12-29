"""Cross-platform read-only drive and disk-image discovery."""

from __future__ import annotations

import json
import os
import platform
import subprocess
from typing import List

from .models import DriveInfo


def discover_drives() -> List[DriveInfo]:
    """Discover local physical/logical drives cleanly without elevating or mutating disks."""
    system = platform.system().lower()
    if system == "linux":
        return _discover_linux_drives()
    if system == "windows":
        return _discover_windows_drives()
    if system == "darwin":
        return _discover_macos_drives()
    return []


def _read_mounts_linux() -> dict[str, str]:
    mounts: dict[str, str] = {}
    try:
        with open("/proc/mounts", "r", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                parts = line.split()
                if len(parts) >= 2:
                    mounts[os.path.realpath(parts[0])] = parts[1]
                    mounts[parts[0]] = parts[1]
    except OSError:
        pass
    return mounts


def _discover_linux_drives() -> List[DriveInfo]:
    drives: List[DriveInfo] = []
    mounts = _read_mounts_linux()

    try:
        proc = subprocess.run(
            ["lsblk", "-J", "-b", "-o", "NAME,PATH,SIZE,TYPE,MOUNTPOINT,FSTYPE,TRAN,MODEL,RM"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            payload = json.loads(proc.stdout)
            for dev in payload.get("blockdevices", []):
                _collect_lsblk_device(dev, mounts, drives)
            if drives:
                return drives
    except (OSError, ValueError, subprocess.SubprocessError):
        pass

    # Fallback: parse /proc/partitions
    try:
        with open("/proc/partitions", "r", encoding="utf-8", errors="ignore") as fh:
            lines = fh.readlines()[2:]
        for line in lines:
            parts = line.split()
            if len(parts) == 4:
                blocks = int(parts[2])
                name = parts[3]
                path = f"/dev/{name}"
                mnt = mounts.get(path, "")
                drives.append(
                    DriveInfo(
                        path=path,
                        name=f"{name} ({mnt})" if mnt else name,
                        size=blocks * 1024,
                        kind="Partition" if any(c.isdigit() for c in name[-2:]) else "Disk",
                        location=mnt or "Block device",
                        mounted=bool(mnt),
                        system=(mnt == "/"),
                    )
                )
    except OSError:
        pass
    return drives


def _collect_lsblk_device(node: dict, mounts: dict[str, str], out: List[DriveInfo]) -> None:
    path = node.get("path") or f"/dev/{node.get('name', 'unknown')}"
    size = int(node.get("size") or 0)
    dev_type = str(node.get("type") or "disk").lower()
    if dev_type == "loop":
        return
    mountpoint = node.get("mountpoint") or mounts.get(path, "") or ""
    fstype = str(node.get("fstype") or "")
    model = str(node.get("model") or "").strip()
    tran = str(node.get("tran") or "").upper()
    encrypted = "crypt" in fstype.lower() or dev_type == "crypt"
    kind = f"{tran} {dev_type.title()}".strip() if tran else dev_type.title()
    label = model or node.get("name") or path
    if fstype:
        label = f"{label} [{fstype}]"

    out.append(
        DriveInfo(
            path=path,
            name=label,
            size=size,
            kind=kind,
            location=mountpoint or "Unmounted",
            mounted=bool(mountpoint),
            encrypted=encrypted,
            system=(mountpoint in ("/", "/boot", "/boot/efi")),
        )
    )
    for child in node.get("children", []) or []:
        _collect_lsblk_device(child, mounts, out)


def _discover_windows_drives() -> List[DriveInfo]:
    drives: List[DriveInfo] = []
    if os.name != "nt":
        return drives
    try:
        import ctypes
        bitmask = ctypes.windll.kernel32.GetLogicalDrives()
        system_drive = os.environ.get("SystemDrive", "C:").upper()
        for i in range(26):
            if bitmask & (1 << i):
                letter = f"{chr(65 + i)}:"
                root = f"{letter}\\"
                drive_type = ctypes.windll.kernel32.GetDriveTypeW(root)
                kind_map = {2: "Removable", 3: "Local Disk", 4: "Network", 5: "Optical", 6: "RAM Disk"}
                free_bytes = ctypes.c_ulonglong(0)
                total_bytes = ctypes.c_ulonglong(0)
                ctypes.windll.kernel32.GetDiskFreeSpaceExW(
                    root, None, ctypes.byref(total_bytes), ctypes.byref(free_bytes)
                )
                drives.append(
                    DriveInfo(
                        path=f"\\\\.\\{letter}",
                        name=f"Volume ({letter})",
                        size=total_bytes.value,
                        kind=kind_map.get(drive_type, "Volume"),
                        location=root,
                        mounted=True,
                        system=(letter.upper() == system_drive),
                    )
                )
    except Exception:
        pass
    return drives


def _discover_macos_drives() -> List[DriveInfo]:
    drives: List[DriveInfo] = []
    try:
        proc = subprocess.run(
            ["diskutil", "list"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        for line in proc.stdout.splitlines():
            line = line.strip()
            if line.startswith("/dev/disk"):
                path = line.split()[0]
                drives.append(DriveInfo(path=path, name=os.path.basename(path), kind="Disk"))
    except (OSError, subprocess.SubprocessError):
        pass
    return drives
