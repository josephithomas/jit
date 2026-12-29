//! JSON-lines CLI bridge wrapping `sudo-py-dev/reclaim` for Titus Recovery Software.

use reclaim::{Event, Found, ScanMedia, Validation, recover, scan, scan_unused_reader};
use serde_json::json;
use std::{
    env,
    fs::File,
    io::{self, Read, Seek, SeekFrom, Write},
    path::{Path, PathBuf},
    sync::atomic::AtomicBool,
};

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

    let res = if unused_only {
        let mut file = File::open(&source_path).map_err(|e| e.to_string())?;
        let total = file.metadata().map(|m| m.len()).unwrap_or(0);
        scan_unused_reader(&mut file, total, media, &cancel, |ev| {
            emit_event(ev, &mut next_index);
        })
    } else {
        scan(&source_path, &cancel, |ev| {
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
    let mut file = File::open(&source_path).map_err(|e| e.to_string())?;
    file.seek(SeekFrom::Start(offset)).map_err(|e| e.to_string())?;
    let mut buf = vec![0u8; length.min(65536)];
    let n = file.read(&mut buf).map_err(|e| e.to_string())?;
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
    recover(&source_path, Path::new(&dest_path), &found).map_err(|e| e.to_string())?;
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
