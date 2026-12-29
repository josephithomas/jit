//! JSON-lines CLI bridge wrapping `sudo-py-dev/reclaim` for Titus Recovery Software.

mod ntfs_enrich;

use reclaim::{
    Event, Found, NtfsMetadata, ScanMedia, SourceReader, Validation, recover_reader,
    recover_unique, scan_reader, scan_unused_reader,
};
use serde_json::{Value, json};
use std::{
    env,
    fs::File,
    io::{self, Read, Seek, SeekFrom, Write},
    path::{Path, PathBuf},
    sync::{Arc, atomic::AtomicBool},
};

fn is_raw_device_path(path: &Path) -> bool {
    let s = path.to_string_lossy();
    s.starts_with("\\\\.\\") || s.starts_with("\\\\?\\") || s.starts_with("/dev/")
}

#[cfg(target_os = "windows")]
fn open_source_aligned(path: &Path) -> io::Result<(File, usize, Option<u64>)> {
    use std::os::windows::{
        ffi::OsStrExt,
        io::{AsRawHandle, FromRawHandle},
    };
    use windows_sys::Win32::{
        Foundation::{GENERIC_READ, INVALID_HANDLE_VALUE},
        Storage::FileSystem::{
            CreateFileW, FILE_SHARE_DELETE, FILE_SHARE_READ, FILE_SHARE_WRITE,
            IOCTL_VOLUME_GET_VOLUME_DISK_EXTENTS, OPEN_EXISTING,
        },
        System::{
            IO::DeviceIoControl,
            Ioctl::{
                DISK_EXTENT, DISK_GEOMETRY_EX, FSCTL_ALLOW_EXTENDED_DASD_IO,
                IOCTL_DISK_GET_DRIVE_GEOMETRY_EX, IOCTL_DISK_GET_LENGTH_INFO, VOLUME_DISK_EXTENTS,
            },
        },
    };

    if !is_raw_device_path(path) {
        let file = File::open(path)?;
        let size = file.metadata().ok().map(|m| m.len());
        return Ok((file, 1, size));
    }

    let wide: Vec<u16> = path.as_os_str().encode_wide().chain([0]).collect();
    let handle = unsafe {
        CreateFileW(
            wide.as_ptr(),
            GENERIC_READ,
            FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
            std::ptr::null(),
            OPEN_EXISTING,
            0,
            std::ptr::null_mut(),
        )
    };
    if handle == INVALID_HANDLE_VALUE {
        return Err(io::Error::last_os_error());
    }
    let file = unsafe { File::from_raw_handle(handle) };

    let s = path.to_string_lossy();
    let is_volume_letter = matches!(
        s.as_bytes(),
        [b'\\', b'\\', b'.', b'\\', letter, b':'] if letter.is_ascii_alphabetic()
    );
    if is_volume_letter {
        let mut returned = 0u32;
        let ok = unsafe {
            DeviceIoControl(
                file.as_raw_handle(),
                FSCTL_ALLOW_EXTENDED_DASD_IO,
                std::ptr::null(),
                0,
                std::ptr::null_mut(),
                0,
                &raw mut returned,
                std::ptr::null_mut(),
            )
        };
        if ok == 0 {
            return Err(io::Error::last_os_error());
        }
    }

    let mut size: Option<u64> = None;

    // 1. For logical volumes (\\.\C:), IOCTL_VOLUME_GET_VOLUME_DISK_EXTENTS gives the exact partition length.
    if is_volume_letter {
        let mut ext_buf = vec![0u8; 4096];
        let mut returned = 0u32;
        let ok = unsafe {
            DeviceIoControl(
                file.as_raw_handle(),
                IOCTL_VOLUME_GET_VOLUME_DISK_EXTENTS,
                std::ptr::null(),
                0,
                ext_buf.as_mut_ptr().cast(),
                ext_buf.len() as u32,
                &raw mut returned,
                std::ptr::null_mut(),
            )
        };
        if ok != 0 {
            let count_bytes = ext_buf.get(0..4).and_then(|b| b.try_into().ok()).map(u32::from_le_bytes).unwrap_or(0);
            if count_bytes == 1 {
                let len_off = std::mem::offset_of!(VOLUME_DISK_EXTENTS, Extents)
                    + std::mem::offset_of!(DISK_EXTENT, ExtentLength);
                if let Some(len) = ext_buf
                    .get(len_off..len_off + 8)
                    .and_then(|b| b.try_into().ok())
                    .map(i64::from_le_bytes)
                    && len > 0
                {
                    size = Some(len as u64);
                }
            }
        }
    }

    // 2. Fallback to IOCTL_DISK_GET_LENGTH_INFO.
    if size.is_none() {
        let mut length_bytes: i64 = 0;
        let mut returned = 0u32;
        let ok = unsafe {
            DeviceIoControl(
                file.as_raw_handle(),
                IOCTL_DISK_GET_LENGTH_INFO,
                std::ptr::null(),
                0,
                (&raw mut length_bytes).cast(),
                std::mem::size_of::<i64>() as u32,
                &raw mut returned,
                std::ptr::null_mut(),
            )
        };
        if ok != 0 && length_bytes > 0 {
            size = Some(length_bytes as u64);
        }
    }

    // 3. Query physical/logical sector alignment via IOCTL_DISK_GET_DRIVE_GEOMETRY_EX.
    let mut alignment = 4096usize;
    let mut geom_buf = vec![0u8; 512];
    let mut returned = 0u32;
    let ok_geom = unsafe {
        DeviceIoControl(
            file.as_raw_handle(),
            IOCTL_DISK_GET_DRIVE_GEOMETRY_EX,
            std::ptr::null(),
            0,
            geom_buf.as_mut_ptr().cast(),
            geom_buf.len() as u32,
            &raw mut returned,
            std::ptr::null_mut(),
        )
    };
    if ok_geom != 0 {
        let bps_off = std::mem::offset_of!(DISK_GEOMETRY_EX, Geometry)
            + std::mem::offset_of!(windows_sys::Win32::System::Ioctl::DISK_GEOMETRY, BytesPerSector);
        if let Some(bps) = geom_buf
            .get(bps_off..bps_off + 4)
            .and_then(|b| b.try_into().ok())
            .map(u32::from_le_bytes)
            && (bps as usize).is_power_of_two()
            && (512..=65536).contains(&(bps as usize))
        {
            alignment = bps as usize;
        }
        if size.is_none() {
            let ds_off = std::mem::offset_of!(DISK_GEOMETRY_EX, DiskSize);
            if let Some(ds) = geom_buf
                .get(ds_off..ds_off + 8)
                .and_then(|b| b.try_into().ok())
                .map(i64::from_le_bytes)
                && ds > 0
            {
                size = Some(ds as u64);
            }
        }
    }

    Ok((file, alignment, size))
}

#[cfg(not(target_os = "windows"))]
fn open_source_aligned(path: &Path) -> io::Result<(File, usize, Option<u64>)> {
    let mut file = File::open(path)?;
    if !is_raw_device_path(path) {
        let size = file.metadata().ok().map(|m| m.len());
        return Ok((file, 1, size));
    }
    let size = file.seek(SeekFrom::End(0)).ok().filter(|&n| n > 0);
    let _ = file.seek(SeekFrom::Start(0));
    Ok((file, 4096, size))
}

fn validation_key(v: Validation) -> &'static str {
    match v {
        Validation::ImageDecoded => "ImageDecoded",
        Validation::MetadataChecked => "MetadataChecked",
        Validation::StructureChecked => "StructureChecked",
        Validation::Unverified => "Unverified",
    }
}

fn parse_validation(s: &str) -> Validation {
    match s {
        "ImageDecoded" => Validation::ImageDecoded,
        "MetadataChecked" => Validation::MetadataChecked,
        "StructureChecked" => Validation::StructureChecked,
        _ => Validation::Unverified,
    }
}

fn encode_hex(bytes: &[u8]) -> String {
    let mut out = String::with_capacity(bytes.len() * 2);
    for b in bytes {
        use std::fmt::Write as _;
        let _ = write!(out, "{b:02x}");
    }
    out
}

fn decode_hex(hex: &str) -> Option<Vec<u8>> {
    let clean = hex.trim();
    if clean.len() % 2 != 0 {
        return None;
    }
    let mut out = Vec::with_capacity(clean.len() / 2);
    for i in (0..clean.len()).step_by(2) {
        let byte = u8::from_str_radix(clean.get(i..i + 2)?, 16).ok()?;
        out.push(byte);
    }
    Some(out)
}

fn emit_found_enriched(
    mut found: Found,
    next_index: &mut usize,
    enrich: Option<&ntfs_enrich::EnrichResult>,
) {
    let idx = *next_index;
    *next_index += 1;

    let mut folder_path: Option<String> = None;
    let mut integrity: Option<&'static str> = None;
    if let Some(info) = enrich {
        folder_path = info.folder_path.clone();
        integrity = Some(info.integrity);
        if let Some(ref resolved) = info.resolved_name {
            found.original_name = Some(resolved.clone());
        }
    } else if found.resident_data.is_some() {
        integrity = Some("resident");
    }

    let ntfs_json = found.ntfs.as_ref().map(|m| {
        json!({
            "created": m.created,
            "modified": m.modified,
            "record_changed": m.record_changed,
            "accessed": m.accessed,
            "record_number": m.record_number,
            "sequence_number": m.sequence_number,
        })
    });
    let extents_json = found.extents.as_ref().map(|exts| {
        exts.iter()
            .map(|(off, len)| vec![*off, *len])
            .collect::<Vec<_>>()
    });
    let resident_hex = found.resident_data.as_ref().map(|b| encode_hex(b));
    println!(
        "{}",
        json!({
            "event": "found",
            "index": idx,
            "offset": found.offset,
            "size": found.size,
            "kind": found.kind,
            "validation": validation_key(found.validation),
            "original_name": found.original_name,
            "display_name": found.recovery_name(idx),
            "resident_hex": resident_hex,
            "ntfs": ntfs_json,
            "extents": extents_json,
            "folder_path": folder_path,
            "integrity": integrity,
        })
    );
}

fn emit_event(event: Event, next_index: &mut usize) {
    match event {
        Event::Progress(bytes) => {
            println!("{}", json!({ "event": "progress", "bytes": bytes }));
        }
        Event::UnusedSpace { bytes, filesystem } => {
            println!(
                "{}",
                json!({ "event": "unused_space", "bytes": bytes, "filesystem": filesystem })
            );
        }
        Event::Unreadable { offset, bytes } => {
            println!(
                "{}",
                json!({ "event": "unreadable", "offset": offset, "bytes": bytes })
            );
        }
        Event::Checking { offset, kind, bytes } => {
            println!(
                "{}",
                json!({ "event": "checking", "offset": offset, "kind": kind, "bytes": bytes })
            );
        }
        Event::Found(found) => emit_found_enriched(found, next_index, None),
    }
    let _ = io::stdout().flush();
}

fn cmd_scan(args: &[String]) -> Result<(), String> {
    let mut source: Option<PathBuf> = None;
    let mut media_bits: u8 = ScanMedia::ALL.bits();
    let mut unused_only = false;
    let mut metadata_only = false;

    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--source" => {
                i += 1;
                source = args.get(i).map(PathBuf::from);
            }
            "--media" => {
                i += 1;
                if let Some(val) = args.get(i) {
                    media_bits = val.parse::<u8>().unwrap_or(ScanMedia::ALL.bits());
                }
            }
            "--unused-only" => unused_only = true,
            "--metadata-only" => {
                unused_only = true;
                metadata_only = true;
            }
            _ => {}
        }
        i += 1;
    }

    let source_path = source.ok_or_else(|| "missing --source <path>".to_string())?;
    let media = ScanMedia::from_bits(media_bits);
    let cancel = AtomicBool::new(false);
    let mut next_index = 1usize;

    let (file, alignment, known_size) = open_source_aligned(&source_path).map_err(|e| {
        if e.kind() == io::ErrorKind::PermissionDenied {
            format!(
                "Permission denied opening {}: Run Titus Recovery Software as Administrator.",
                source_path.display()
            )
        } else {
            e.to_string()
        }
    })?;
    let mut reader = SourceReader::new(file, alignment, known_size).map_err(|e| e.to_string())?;
    println!(
        "{}",
        json!({
            "event": "source_info",
            "size": known_size.unwrap_or(0),
            "alignment": alignment,
        })
    );
    let _ = io::stdout().flush();

    let mut intact_count = 0usize;
    let mut trimmed_count = 0usize;
    let mut overwritten_count = 0usize;
    let mut resident_count = 0usize;

    let res = if metadata_only {
        let total = known_size.ok_or_else(|| {
            "Volume size is unknown; quick metadata scanning requires a sized volume.".to_string()
        })?;
        let mut buffered: Vec<Found> = Vec::new();
        let scan_res = scan_unused_reader(&mut reader, total, media, &cancel, |ev| match ev {
            Event::Checking { .. } | Event::Progress(_) => {
                cancel.store(true, std::sync::atomic::Ordering::Relaxed);
            }
            Event::Found(found) => buffered.push(found),
            other => emit_event(other, &mut next_index),
        });
        cancel.store(false, std::sync::atomic::Ordering::Relaxed);
        let ntfs_idx = ntfs_enrich::NtfsIndex::build(&mut reader, total, &cancel);
        for found in buffered {
            let info = ntfs_enrich::enrich_found(&mut reader, ntfs_idx.as_ref(), &found);
            match info.integrity {
                "intact" => intact_count += 1,
                "resident" => resident_count += 1,
                "trimmed" => trimmed_count += 1,
                "overwritten" => overwritten_count += 1,
                _ => {}
            }
            emit_found_enriched(found, &mut next_index, Some(&info));
        }
        let _ = io::stdout().flush();
        scan_res
    } else if unused_only {
        let total = known_size.ok_or_else(|| {
            "Volume size is unknown; unused-space scanning requires a sized volume.".to_string()
        })?;
        let ntfs_idx = ntfs_enrich::NtfsIndex::build(&mut reader, total, &cancel);
        let mut verify_reader = open_source_aligned(&source_path)
            .ok()
            .and_then(|(vf, va, vs)| SourceReader::new(vf, va, vs).ok());
        scan_unused_reader(&mut reader, total, media, &cancel, |ev| match ev {
            Event::Found(found) => {
                let is_fs_meta = found.original_name.is_some() || found.ntfs.is_some();
                if is_fs_meta {
                    if let Some(ref mut vr) = verify_reader {
                        let info = ntfs_enrich::enrich_found(vr, ntfs_idx.as_ref(), &found);
                        match info.integrity {
                            "intact" => intact_count += 1,
                            "resident" => resident_count += 1,
                            "trimmed" => trimmed_count += 1,
                            "overwritten" => overwritten_count += 1,
                            _ => {}
                        }
                        emit_found_enriched(found, &mut next_index, Some(&info));
                        let _ = io::stdout().flush();
                        return;
                    }
                }
                emit_found_enriched(found, &mut next_index, None);
                let _ = io::stdout().flush();
            }
            other => emit_event(other, &mut next_index),
        })
    } else {
        scan_reader(&mut reader, &cancel, |ev| {
            if let Event::Found(ref f) = ev
                && !media.allows_kind(f.kind)
            {
                return;
            }
            emit_event(ev, &mut next_index);
        })
    };

    match res {
        Ok(()) => {
            println!(
                "{}",
                json!({
                    "event": "done",
                    "found": next_index.saturating_sub(1),
                    "metadata_only": metadata_only,
                    "intact": intact_count,
                    "resident": resident_count,
                    "trimmed": trimmed_count,
                    "overwritten": overwritten_count,
                })
            );
            Ok(())
        }
        Err(e) => {
            println!(
                "{}",
                json!({
                    "event": "done",
                    "error": e.to_string(),
                    "unsupported": e.kind() == io::ErrorKind::Unsupported,
                })
            );
            Err(e.to_string())
        }
    }
}

fn cmd_inspect(args: &[String]) -> Result<(), String> {
    let mut source: Option<PathBuf> = None;
    let mut offset: u64 = 0;
    let mut length: usize = 512;

    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--source" => {
                i += 1;
                source = args.get(i).map(PathBuf::from);
            }
            "--offset" => {
                i += 1;
                offset = args.get(i).and_then(|s| s.parse().ok()).unwrap_or(0);
            }
            "--length" => {
                i += 1;
                length = args.get(i).and_then(|s| s.parse().ok()).unwrap_or(512);
            }
            _ => {}
        }
        i += 1;
    }

    let source_path = source.ok_or_else(|| "missing --source <path>".to_string())?;
    let (file, alignment, known_size) = open_source_aligned(&source_path).map_err(|e| e.to_string())?;
    let mut reader = SourceReader::new(file, alignment, known_size).map_err(|e| e.to_string())?;
    reader.seek(SeekFrom::Start(offset)).map_err(|e| e.to_string())?;
    let mut buf = vec![0u8; length.min(65536)];
    let n = reader.read(&mut buf).map_err(|e| e.to_string())?;
    buf.truncate(n);
    let hex = encode_hex(&buf);
    println!("{}", json!({ "offset": offset, "length": n, "hex": hex }));
    Ok(())
}

fn cmd_recover_one(args: &[String]) -> Result<(), String> {
    let mut source: Option<PathBuf> = None;
    let mut dest: Option<PathBuf> = None;
    let mut offset: u64 = 0;
    let mut size: u64 = 0;
    let mut kind = String::from("bin");

    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--source" => {
                i += 1;
                source = args.get(i).map(PathBuf::from);
            }
            "--dest" => {
                i += 1;
                dest = args.get(i).map(PathBuf::from);
            }
            "--offset" => {
                i += 1;
                offset = args.get(i).and_then(|s| s.parse().ok()).unwrap_or(0);
            }
            "--size" => {
                i += 1;
                size = args.get(i).and_then(|s| s.parse().ok()).unwrap_or(0);
            }
            "--kind" => {
                i += 1;
                if let Some(k) = args.get(i) {
                    kind = k.clone();
                }
            }
            _ => {}
        }
        i += 1;
    }

    let source_path = source.ok_or_else(|| "missing --source".to_string())?;
    let dest_path = dest.ok_or_else(|| "missing --dest".to_string())?;
    let static_kind: &'static str = Box::leak(kind.into_boxed_str());
    let found = Found {
        offset,
        size,
        kind: static_kind,
        selected: true,
        validation: Validation::StructureChecked,
        original_name: None,
        resident_data: None,
        ntfs: None,
        extents: None,
    };
    let (file, alignment, known_size) = open_source_aligned(&source_path).map_err(|e| e.to_string())?;
    let mut reader = SourceReader::new(file, alignment, known_size).map_err(|e| e.to_string())?;
    recover_reader(&mut reader, &dest_path, &found).map_err(|e| e.to_string())?;
    println!("{}", json!({ "recovered": dest_path }));
    Ok(())
}

fn cmd_recover_batch(args: &[String]) -> Result<(), String> {
    let mut source: Option<PathBuf> = None;
    let mut dest_dir: Option<PathBuf> = None;

    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--source" => {
                i += 1;
                source = args.get(i).map(PathBuf::from);
            }
            "--dest" => {
                i += 1;
                dest_dir = args.get(i).map(PathBuf::from);
            }
            _ => {}
        }
        i += 1;
    }

    let source_path = source.ok_or_else(|| "missing --source".to_string())?;
    let dest_path = dest_dir.ok_or_else(|| "missing --dest".to_string())?;
    std::fs::create_dir_all(&dest_path).map_err(|e| e.to_string())?;

    let mut stdin_buf = String::new();
    io::stdin().read_to_string(&mut stdin_buf).map_err(|e| e.to_string())?;
    let manifest: Vec<Value> = serde_json::from_str(&stdin_buf).map_err(|e| e.to_string())?;

    let (file, alignment, known_size) = open_source_aligned(&source_path).map_err(|e| {
        if e.kind() == io::ErrorKind::PermissionDenied {
            format!(
                "Permission denied opening {}: Run Titus Recovery Software as Administrator.",
                source_path.display()
            )
        } else {
            e.to_string()
        }
    })?;
    let mut reader = SourceReader::new(file, alignment, known_size).map_err(|e| e.to_string())?;

    for item in manifest {
        let index = item.get("index").and_then(Value::as_u64).unwrap_or(1) as usize;
        let offset = item.get("offset").and_then(Value::as_u64).unwrap_or(0);
        let size = item.get("size").and_then(Value::as_u64).unwrap_or(0);
        let kind_str = item
            .get("kind")
            .and_then(Value::as_str)
            .unwrap_or("bin")
            .to_string();
        let static_kind: &'static str = Box::leak(kind_str.into_boxed_str());
        let val_str = item
            .get("validation")
            .and_then(Value::as_str)
            .unwrap_or("StructureChecked");
        let original_name = item
            .get("original_name")
            .and_then(Value::as_str)
            .map(ToOwned::to_owned);
        let resident_data = item
            .get("resident_hex")
            .and_then(Value::as_str)
            .and_then(decode_hex)
            .map(Arc::<[u8]>::from);
        let extents = item
            .get("extents")
            .and_then(Value::as_array)
            .map(|arr| {
                arr.iter()
                    .filter_map(|pair| {
                        let a = pair.as_array()?;
                        Some((a.first()?.as_u64()?, a.get(1)?.as_u64()?))
                    })
                    .collect::<Vec<_>>()
            })
            .filter(|v| !v.is_empty())
            .map(Arc::<[(u64, u64)]>::from);
        let ntfs = item.get("ntfs").and_then(Value::as_object).map(|m| NtfsMetadata {
            created: m.get("created").and_then(Value::as_i64),
            modified: m.get("modified").and_then(Value::as_i64),
            record_changed: m.get("record_changed").and_then(Value::as_i64),
            accessed: m.get("accessed").and_then(Value::as_i64),
            record_number: m.get("record_number").and_then(Value::as_u64).unwrap_or(0) as u32,
            sequence_number: m.get("sequence_number").and_then(Value::as_u64).unwrap_or(0) as u16,
        });

        let found = Found {
            offset,
            size,
            kind: static_kind,
            selected: true,
            validation: parse_validation(val_str),
            original_name,
            resident_data,
            ntfs,
            extents,
        };
        let label = found.recovery_name(index);
        match recover_unique(&mut reader, &dest_path, &found, index) {
            Ok(out_path) => {
                println!(
                    "{}",
                    json!({
                        "event": "recovered",
                        "index": index,
                        "name": label,
                        "path": out_path,
                    })
                );
            }
            Err(err) => {
                println!(
                    "{}",
                    json!({
                        "event": "failed",
                        "index": index,
                        "name": label,
                        "error": err.to_string(),
                    })
                );
            }
        }
        let _ = io::stdout().flush();
    }

    Ok(())
}

fn cmd_probe(args: &[String]) -> Result<(), String> {
    let mut source: Option<PathBuf> = None;
    let mut i = 0;
    while i < args.len() {
        if args[i] == "--source" {
            i += 1;
            source = args.get(i).map(PathBuf::from);
        }
        i += 1;
    }
    let source_path = source.ok_or_else(|| "missing --source <path>".to_string())?;
    let (file, alignment, known_size) = open_source_aligned(&source_path).map_err(|e| e.to_string())?;
    let total = known_size.unwrap_or(0);
    let mut reader = SourceReader::new(file, alignment, known_size).map_err(|e| e.to_string())?;
    let fs_name = reclaim::partition::filesystem(&mut reader, 0, total.max(2048)).unwrap_or("Unrecognized");

    // Check MBR / Primary GPT / Backup GPT signatures
    let mut sec0 = [0u8; 512];
    let has_mbr_sig = reader.seek(SeekFrom::Start(0)).is_ok()
        && reader.read_exact(&mut sec0).is_ok()
        && sec0[510] == 0x55
        && sec0[511] == 0xAA;

    let mut gpt_hdr = [0u8; 8];
    let has_primary_gpt = reader.seek(SeekFrom::Start(512)).is_ok()
        && reader.read_exact(&mut gpt_hdr).is_ok()
        && &gpt_hdr == b"EFI PART";

    let has_backup_gpt = if total >= 1024 {
        let mut b_hdr = [0u8; 8];
        reader.seek(SeekFrom::Start(total - 512)).is_ok()
            && reader.read_exact(&mut b_hdr).is_ok()
            && &b_hdr == b"EFI PART"
    } else {
        false
    };

    let has_ntfs_backup = if total >= 1024 {
        let mut b_boot = [0u8; 16];
        reader.seek(SeekFrom::Start(total - 512)).is_ok()
            && reader.read_exact(&mut b_boot).is_ok()
            && b_boot.get(3..11) == Some(b"NTFS    ")
    } else {
        false
    };

    println!(
        "{}",
        json!({
            "source": source_path,
            "size": total,
            "filesystem": fs_name,
            "mbr_signature": has_mbr_sig,
            "primary_gpt": has_primary_gpt,
            "backup_gpt": has_backup_gpt,
            "ntfs_backup_boot": has_ntfs_backup,
        })
    );
    Ok(())
}

fn main() {
    let args: Vec<String> = env::args().skip(1).collect();
    let result = match args.first().map(String::as_str) {
        Some("categories") => {
            println!("{}", json!({ "categories": reclaim::FILE_CATEGORIES }));
            Ok(())
        }
        Some("probe") => cmd_probe(&args[1..]),
        Some("scan") => cmd_scan(&args[1..]),
        Some("inspect") => cmd_inspect(&args[1..]),
        Some("recover-one") => cmd_recover_one(&args[1..]),
        Some("recover-batch") => cmd_recover_batch(&args[1..]),
        _ => {
            eprintln!("Usage: titus-reclaim-engine <categories|probe|scan|inspect|recover-one|recover-batch> [options]");
            Err("unknown or missing subcommand".to_string())
        }
    };

    if let Err(err) = result {
        eprintln!("{err}");
        std::process::exit(1);
    }
}
