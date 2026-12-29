//! JSON-lines CLI bridge wrapping `sudo-py-dev/reclaim` for Titus Recovery Software.

use reclaim::{
    Event, Found, ScanMedia, SourceReader, Validation, recover_reader, scan_reader,
    scan_unused_reader,
};
use serde_json::json;
use std::{
    env,
    fs::File,
    io::{self, Read, Seek, SeekFrom, Write},
    path::{Path, PathBuf},
    sync::atomic::AtomicBool,
};

fn is_raw_device_path(path: &Path) -> bool {
    let s = path.to_string_lossy();
    s.starts_with("\\\\.\\") || s.starts_with("\\\\?\\") || s.starts_with("/dev/")
}

#[cfg(target_os = "windows")]
fn open_source_aligned(path: &Path) -> io::Result<(File, usize, Option<u64>)> {
    use std::os::windows::io::AsRawHandle;
    use windows_sys::Win32::System::{
        IO::DeviceIoControl,
        Ioctl::{FSCTL_ALLOW_EXTENDED_DASD_IO, IOCTL_DISK_GET_LENGTH_INFO},
    };

    let file = File::open(path)?;
    if !is_raw_device_path(path) {
        let size = file.metadata().ok().map(|m| m.len());
        return Ok((file, 1, size));
    }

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
    let size = if ok != 0 && length_bytes > 0 {
        Some(length_bytes as u64)
    } else {
        None
    };

    Ok((file, 4096, size))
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
        Event::Found(found) => {
            let idx = *next_index;
            *next_index += 1;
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
                    "ntfs": ntfs_json,
                    "extents": extents_json,
                })
            );
        }
    }
    let _ = io::stdout().flush();
}

fn cmd_scan(args: &[String]) -> Result<(), String> {
    let mut source: Option<PathBuf> = None;
    let mut media_bits: u8 = ScanMedia::ALL.bits();
    let mut unused_only = false;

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
            format!("Permission denied opening {}: Run Titus Recovery Software as Administrator.", source_path.display())
        } else {
            e.to_string()
        }
    })?;
    let mut reader = SourceReader::new(file, alignment, known_size).map_err(|e| e.to_string())?;

    let res = if unused_only {
        let total = known_size.ok_or_else(|| {
            "Volume size is unknown; unused-space scanning requires a sized volume.".to_string()
        })?;
        scan_unused_reader(&mut reader, total, media, &cancel, |ev| {
            emit_event(ev, &mut next_index);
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
            println!("{}", json!({ "event": "done", "found": next_index.saturating_sub(1) }));
            Ok(())
        }
        Err(e) => {
            println!("{}", json!({ "event": "done", "error": e.to_string() }));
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
    let hex: String = buf.iter().map(|b| format!("{b:02x}")).collect();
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

fn main() {
    let args: Vec<String> = env::args().skip(1).collect();
    let result = match args.first().map(String::as_str) {
        Some("categories") => {
            println!("{}", json!({ "categories": reclaim::FILE_CATEGORIES }));
            Ok(())
        }
        Some("scan") => cmd_scan(&args[1..]),
        Some("inspect") => cmd_inspect(&args[1..]),
        Some("recover-one") => cmd_recover_one(&args[1..]),
        _ => {
            eprintln!("Usage: titus-reclaim-engine <categories|scan|inspect|recover-one> [options]");
            Err("unknown or missing subcommand".to_string())
        }
    };

    if let Err(err) = result {
        eprintln!("{err}");
        std::process::exit(1);
    }
}
