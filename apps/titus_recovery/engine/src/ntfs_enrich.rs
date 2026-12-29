//! NTFS MFT directory tree reconstruction, Recycle Bin $I/$R resolution,
//! and pre-recovery byte-level integrity (TRIM / overwrite) verification.

use reclaim::{Found, FoundReader, SourceReader};
use std::{
    collections::{HashMap, HashSet},
    io::{Read, Seek, SeekFrom},
    sync::atomic::{AtomicBool, Ordering},
};

const MAX_DIR_ENTRIES: usize = 250_000;
const MFT_BATCH_BYTES: u64 = 1024 * 1024;

#[derive(Clone, Debug, Default)]
pub struct EnrichResult {
    pub folder_path: Option<String>,
    pub resolved_name: Option<String>,
    pub integrity: &'static str,
}

#[derive(Clone, Debug)]
struct DirEntry {
    parent_rec: u64,
    name: String,
    active: bool,
}

pub struct NtfsIndex {
    dirs: HashMap<u64, DirEntry>,
    record_parents: HashMap<u64, u64>,
    recycle_bin: HashMap<String, (Option<String>, String)>,
}

fn u16_le(b: &[u8], at: usize) -> u16 {
    b.get(at..at + 2)
        .and_then(|s| s.try_into().ok())
        .map(u16::from_le_bytes)
        .unwrap_or(0)
}

fn u32_le(b: &[u8], at: usize) -> u32 {
    b.get(at..at + 4)
        .and_then(|s| s.try_into().ok())
        .map(u32::from_le_bytes)
        .unwrap_or(0)
}

fn u64_le(b: &[u8], at: usize) -> u64 {
    b.get(at..at + 8)
        .and_then(|s| s.try_into().ok())
        .map(u64::from_le_bytes)
        .unwrap_or(0)
}

fn little_var(bytes: &[u8]) -> u64 {
    bytes
        .iter()
        .rev()
        .fold(0u64, |acc, &b| (acc << 8) | u64::from(b))
}

fn read_at_exact(
    reader: &mut SourceReader<impl Read + Seek>,
    offset: u64,
    len: usize,
) -> Option<Vec<u8>> {
    reader.seek(SeekFrom::Start(offset)).ok()?;
    let mut buf = vec![0u8; len];
    let mut filled = 0usize;
    while filled < len {
        match reader.read(&mut buf[filled..]) {
            Ok(0) => break,
            Ok(n) => filled += n,
            Err(_) => return None,
        }
    }
    if filled == len {
        Some(buf)
    } else {
        None
    }
}

fn fix_usa(mut record: Vec<u8>, sector_size: usize) -> Option<Vec<u8>> {
    if record.get(..4) != Some(b"FILE".as_slice()) {
        return None;
    }
    let usa = usize::from(u16_le(&record, 4));
    let count = usize::from(u16_le(&record, 6));
    if count < 2 || usa < 42 || usa + count * 2 > record.len() || sector_size < 512 {
        return None;
    }
    let seq = u16_le(&record, usa);
    if seq == 0 {
        return None;
    }
    for i in 1..count {
        let tail = i * sector_size - 2;
        if tail + 2 > record.len() || u16_le(&record, tail) != seq {
            return None;
        }
        record[tail] = record[usa + i * 2];
        record[tail + 1] = record[usa + i * 2 + 1];
    }
    Some(record)
}

fn parse_run_list(attr: &[u8], cluster_size: u64, total_clusters: u64) -> Option<(u64, Vec<(u64, u64)>)> {
    if attr.len() < 64 {
        return None;
    }
    let size = u64_le(attr, 48);
    let mut p = usize::from(u16_le(attr, 32));
    let mut runs = Vec::new();
    let mut lcn = 0i128;
    while let Some(&tag) = attr.get(p) {
        p += 1;
        if tag == 0 {
            break;
        }
        let n = usize::from(tag & 0x0F);
        let o = usize::from(tag >> 4);
        if n == 0 || n > 8 || o == 0 || o > 8 {
            return None;
        }
        let length = little_var(attr.get(p..p + n)?);
        p += n;
        let raw = attr.get(p..p + o)?;
        p += o;
        let neg = raw.last().is_some_and(|b| b & 0x80 != 0);
        let val = i128::from(little_var(raw));
        let delta = if neg {
            val.checked_sub(1i128.checked_shl(u32::try_from(o * 8).ok()?)?)?
        } else {
            val
        };
        lcn = lcn.checked_add(delta)?;
        let start = u64::try_from(lcn).ok()?;
        if start.saturating_add(length) > total_clusters {
            return None;
        }
        runs.push((start.saturating_mul(cluster_size), length.saturating_mul(cluster_size)));
    }
    if runs.is_empty() {
        None
    } else {
        Some((size, runs))
    }
}

fn stream_read(
    reader: &mut SourceReader<impl Read + Seek>,
    runs: &[(u64, u64)],
    logical_off: u64,
    len: usize,
) -> Option<Vec<u8>> {
    let mut out = Vec::with_capacity(len);
    let mut remaining = len as u64;
    let mut cursor = logical_off;
    let mut run_logical_start = 0u64;

    for &(phys_start, phys_len) in runs {
        let run_logical_end = run_logical_start.saturating_add(phys_len);
        if cursor < run_logical_end && remaining > 0 {
            let offset_in_run = cursor.saturating_sub(run_logical_start);
            let avail = phys_len.saturating_sub(offset_in_run);
            let take = avail.min(remaining) as usize;
            let chunk = read_at_exact(reader, phys_start + offset_in_run, take)?;
            out.extend_from_slice(&chunk);
            remaining -= take as u64;
            cursor += take as u64;
        }
        run_logical_start = run_logical_end;
        if remaining == 0 {
            break;
        }
    }
    if out.len() == len {
        Some(out)
    } else {
        None
    }
}

fn parse_recycle_i_payload(data: &[u8]) -> Option<(Option<String>, String)> {
    if data.len() < 28 {
        return None;
    }
    let version = u64_le(data, 0);
    let path_str = if version == 2 && data.len() >= 30 {
        let chars = u32_le(data, 24) as usize;
        let byte_len = chars.checked_mul(2)?.min(data.len().saturating_sub(28));
        let slice = data.get(28..28 + byte_len)?;
        let utf16: Vec<u16> = slice
            .chunks_exact(2)
            .map(|c| u16::from_le_bytes([c[0], c[1]]))
            .collect();
        String::from_utf16_lossy(&utf16).trim_end_matches('\0').to_string()
    } else if version == 1 && data.len() >= 26 {
        let slice = &data[24..];
        let utf16: Vec<u16> = slice
            .chunks_exact(2)
            .map(|c| u16::from_le_bytes([c[0], c[1]]))
            .take_while(|&u| u != 0)
            .collect();
        String::from_utf16_lossy(&utf16)
    } else {
        return None;
    };

    if path_str.is_empty() {
        return None;
    }
    let normalized = path_str.replace('/', "\\");
    let trimmed = normalized
        .strip_prefix("\\\\?\\")
        .unwrap_or(&normalized);
    let without_drive = if trimmed.len() >= 3 && trimmed.as_bytes()[1] == b':' {
        trimmed[2..].trim_start_matches('\\')
    } else {
        trimmed.trim_start_matches('\\')
    };
    match without_drive.rsplit_once('\\') {
        Some((dir, name)) if !name.is_empty() => Some((
            if dir.is_empty() { None } else { Some(dir.to_string()) },
            name.to_string(),
        )),
        None if !without_drive.is_empty() => Some((None, without_drive.to_string())),
        _ => None,
    }
}

impl NtfsIndex {
    /// Build a compact NTFS directory + Recycle Bin index from `$MFT`.
    /// Returns `None` gracefully for FAT/ext4/raw images.
    pub fn build(
        reader: &mut SourceReader<impl Read + Seek>,
        total_bytes: u64,
        cancel: &AtomicBool,
    ) -> Option<Self> {
        let boot = read_at_exact(reader, 0, 512)?;
        if boot.get(3..11) != Some(b"NTFS    ".as_slice()) {
            return None;
        }
        let sector = u64::from(u16_le(&boot, 11));
        let spc = u64::from(*boot.get(13)?);
        let total_sectors = u64_le(&boot, 40);
        if !matches!(sector, 512 | 4096) || spc == 0 || total_sectors == 0 {
            return None;
        }
        let cluster_size = sector.checked_mul(spc)?;
        let clusters = total_sectors / spc;
        if clusters == 0 || clusters.saturating_mul(cluster_size) > total_bytes.saturating_add(cluster_size) {
            // Still proceed using volume cluster bound from boot sector
        }
        let size_code = boot[64] as i8;
        let record_size = if size_code < 0 {
            1u64.checked_shl(u32::from(size_code.unsigned_abs()))?
        } else {
            u64::from(size_code.unsigned_abs()).checked_mul(cluster_size)?
        };
        if !(1024..=65536).contains(&record_size) || !record_size.is_power_of_two() {
            return None;
        }
        let mft_lcn = u64_le(&boot, 48);
        let mft_rec0 = fix_usa(
            read_at_exact(reader, mft_lcn.checked_mul(cluster_size)?, record_size as usize)?,
            sector as usize,
        )?;
        let mft_first = usize::from(u16_le(&mft_rec0, 20));
        let mft_used = (u32_le(&mft_rec0, 24) as usize).min(mft_rec0.len());
        let mut mft_runs = None;
        let mut mft_size = 0u64;
        let mut at = mft_first;
        while at + 16 <= mft_used {
            let kind = u32_le(&mft_rec0, at);
            if kind == u32::MAX {
                break;
            }
            let len = u32_le(&mft_rec0, at + 4) as usize;
            if len < 24 || at + len > mft_used {
                break;
            }
            if kind == 0x80 && mft_rec0[at + 8] == 1 {
                if let Some((sz, runs)) = parse_run_list(&mft_rec0[at..at + len], cluster_size, clusters.max(1)) {
                    mft_size = sz;
                    mft_runs = Some(runs);
                    break;
                }
            }
            at += len;
        }
        let mft_runs = mft_runs?;
        let total_records = mft_size / record_size;

        let mut dirs: HashMap<u64, DirEntry> = HashMap::new();
        let mut record_parents: HashMap<u64, u64> = HashMap::new();
        let mut recycle_bin: HashMap<String, (Option<String>, String)> = HashMap::new();

        let batch_records = (MFT_BATCH_BYTES / record_size).max(1);
        let mut rec_idx = 0u64;
        while rec_idx < total_records {
            if cancel.load(Ordering::Relaxed) {
                break;
            }
            let count = batch_records.min(total_records - rec_idx);
            let batch_bytes = match stream_read(reader, &mft_runs, rec_idx * record_size, (count * record_size) as usize) {
                Some(b) => b,
                None => {
                    rec_idx += count;
                    continue;
                }
            };
            for (offset_idx, chunk) in batch_bytes.chunks_exact(record_size as usize).enumerate() {
                let rec_num = rec_idx + offset_idx as u64;
                if chunk.get(..4) != Some(b"FILE".as_slice()) {
                    continue;
                }
                let flags = u16_le(chunk, 22);
                let is_dir = (flags & 0x0002) != 0;
                let is_active = (flags & 0x0001) != 0;
                // Parse directories (both active & deleted) and any $I Recycle Bin records
                let Some(record) = fix_usa(chunk.to_vec(), sector as usize) else {
                    continue;
                };
                let first = usize::from(u16_le(&record, 20));
                let used = (u32_le(&record, 24) as usize).min(record.len());
                let mut pos = first;
                let mut best_name: Option<(u8, u64, String)> = None;
                let mut data_payload: Option<Vec<u8>> = None;

                while pos + 16 <= used {
                    let kind = u32_le(&record, pos);
                    if kind == u32::MAX {
                        break;
                    }
                    let len = u32_le(&record, pos + 4) as usize;
                    if len < 24 || pos + len > used {
                        break;
                    }
                    let attr = &record[pos..pos + len];
                    if kind == 0x30 && attr[8] == 0 {
                        let val_at = usize::from(u16_le(attr, 20));
                        let val_len = u32_le(attr, 16) as usize;
                        if val_at >= 24 && val_at + val_len <= len && val_len >= 66 {
                            let val = &attr[val_at..val_at + val_len];
                            let parent_ref = u64_le(val, 0) & 0x0000_FFFF_FFFF_FFFF;
                            let n_chars = usize::from(val[64]);
                            let ns = val[65];
                            if n_chars > 0 && val.len() >= 66 + n_chars * 2 {
                                let utf16: Vec<u16> = val[66..66 + n_chars * 2]
                                    .chunks_exact(2)
                                    .map(|c| u16::from_le_bytes([c[0], c[1]]))
                                    .collect();
                                if let Ok(candidate) = String::from_utf16(&utf16) {
                                    let rank = match ns {
                                        1 | 3 => 3,
                                        0 => 2,
                                        _ => 1,
                                    };
                                    if best_name.as_ref().is_none_or(|(r, _, _)| rank > *r) {
                                        best_name = Some((rank, parent_ref, candidate));
                                    }
                                }
                            }
                        }
                    } else if kind == 0x80 && attr[9] == 0 && !is_dir {
                        if let Some((_, _, ref n)) = best_name {
                            if n.starts_with("$I") && n.len() >= 4 && attr[8] == 0 {
                                let val_at = usize::from(u16_le(attr, 20));
                                let val_len = u32_le(attr, 16) as usize;
                                if val_at >= 24 && val_at + val_len <= len {
                                    data_payload = Some(attr[val_at..val_at + val_len].to_vec());
                                }
                            }
                        }
                    }
                    pos += len;
                }

                if let Some((_, parent_rec, name)) = best_name {
                    if !is_active && !is_dir {
                        record_parents.insert(rec_num, parent_rec);
                    }
                    if is_dir && dirs.len() < MAX_DIR_ENTRIES && name != "." {
                        let replace = dirs
                            .get(&rec_num)
                            .is_none_or(|existing| is_active && !existing.active);
                        if replace {
                            dirs.insert(
                                rec_num,
                                DirEntry {
                                    parent_rec,
                                    name: name.clone(),
                                    active: is_active,
                                },
                            );
                        }
                    }
                    if name.starts_with("$I") && name.len() >= 4 {
                        if let Some(payload) = data_payload {
                            if let Some((orig_dir, orig_name)) = parse_recycle_i_payload(&payload) {
                                let stem = name[2..].split('.').next().unwrap_or("").to_ascii_uppercase();
                                if !stem.is_empty() {
                                    recycle_bin.insert(stem, (orig_dir, orig_name));
                                }
                            }
                        }
                    }
                }
            }
            rec_idx += count;
        }

        Some(Self {
            dirs,
            record_parents,
            recycle_bin,
        })
    }

    pub fn folder_for_record(&self, record_number: u64) -> Option<String> {
        let mut cur = *self.record_parents.get(&record_number)?;
        let mut parts: Vec<String> = Vec::new();
        let mut seen: HashSet<u64> = HashSet::new();
        for _ in 0..32 {
            if cur == 5 || !seen.insert(cur) {
                break;
            }
            let Some(entry) = self.dirs.get(&cur) else {
                break;
            };
            if entry.name == "." {
                break;
            }
            parts.push(entry.name.clone());
            cur = entry.parent_rec;
        }
        if parts.is_empty() {
            None
        } else {
            parts.reverse();
            Some(parts.join("\\"))
        }
    }

    pub fn resolve_recycle_name(&self, name: &str) -> Option<(Option<String>, String)> {
        if !name.starts_with("$R") || name.len() < 4 {
            return None;
        }
        let stem = name[2..].split('.').next().unwrap_or("").to_ascii_uppercase();
        self.recycle_bin.get(&stem).cloned()
    }
}

fn check_pe_intact(head: &[u8]) -> bool {
    if head.len() < 64 || !head.starts_with(b"MZ") {
        return false;
    }
    let e_lfanew = u32_le(head, 60) as usize;
    if !(64..=1024 * 1024).contains(&e_lfanew) || e_lfanew + 24 > head.len() {
        return false;
    }
    if head.get(e_lfanew..e_lfanew + 4) != Some(b"PE\0\0".as_slice()) {
        return false;
    }
    let sections = u16_le(head, e_lfanew + 6);
    let characteristics = u16_le(head, e_lfanew + 22);
    // IMAGE_FILE_EXECUTABLE_IMAGE (0x0002) and reasonable section count
    (1..=96).contains(&sections) && (characteristics & 0x0002) != 0
}

fn is_printable_text(sample: &[u8]) -> bool {
    if sample.is_empty() || sample.contains(&0u8) {
        return false;
    }
    let ok = sample
        .iter()
        .filter(|&&b| matches!(b, b'\t' | b'\n' | b'\r' | 0x20..=0x7E) || b >= 0x80)
        .count();
    ok * 10 >= sample.len() * 8
}

/// Inspect the actual stored bytes of a `Found` item to detect SSD TRIM zeroing
/// or cluster overwrites before the user wastes time recovering broken files.
pub fn verify_found_integrity(reader: &mut SourceReader<impl Read + Seek>, found: &Found) -> &'static str {
    if let Some(ref res) = found.resident_data {
        if res.is_empty() || res.iter().all(|&b| b == 0) {
            return "trimmed";
        }
        return "resident";
    }
    let sample_len = (found.size.min(8192)) as usize;
    if sample_len == 0 {
        return "trimmed";
    }
    let mut fr = match FoundReader::new(reader, found) {
        Ok(r) => r,
        Err(_) => return "overwritten",
    };
    let mut head = Vec::with_capacity(sample_len);
    if fr.by_ref().take(sample_len as u64).read_to_end(&mut head).is_err() || head.is_empty() {
        return "overwritten";
    }

    if head.iter().all(|&b| b == 0) {
        return "trimmed";
    }

    let k = found.kind.to_ascii_lowercase();
    match k.as_str() {
        "exe" | "dll" | "sys" => {
            if check_pe_intact(&head) {
                "intact"
            } else if head.starts_with(b"MZ") && u32_le(&head, 60) >= 8192 {
                // Rare PE header past 8 KiB
                "intact"
            } else {
                "overwritten"
            }
        }
        "docx" | "xlsx" | "pptx" | "docm" | "xlsm" | "pptm" | "zip" | "apk" | "jar" | "odt" | "ods" | "odp" | "epub" => {
            if head.starts_with(b"PK\x03\x04") || head.starts_with(b"PK\x05\x06") {
                "intact"
            } else {
                "overwritten"
            }
        }
        "pdf" => {
            if head.starts_with(b"%PDF-") {
                "intact"
            } else {
                "overwritten"
            }
        }
        "png" => {
            if head.starts_with(b"\x89PNG\r\n\x1a\n") {
                "intact"
            } else {
                "overwritten"
            }
        }
        "jpg" | "jpeg" => {
            if head.starts_with(b"\xff\xd8\xff") {
                "intact"
            } else {
                "overwritten"
            }
        }
        "gif" => {
            if head.starts_with(b"GIF87a") || head.starts_with(b"GIF89a") {
                "intact"
            } else {
                "overwritten"
            }
        }
        "bmp" => {
            if head.starts_with(b"BM") {
                "intact"
            } else {
                "overwritten"
            }
        }
        "webp" | "wav" | "avi" => {
            if head.starts_with(b"RIFF") {
                "intact"
            } else {
                "overwritten"
            }
        }
        "msi" | "doc" | "xls" | "ppt" | "ole" | "msp" | "mst" => {
            if head.starts_with(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1") {
                "intact"
            } else {
                "overwritten"
            }
        }
        "mp4" | "mov" | "m4a" | "m4v" | "3gp" => {
            if head.get(4..8) == Some(b"ftyp".as_slice()) {
                "intact"
            } else {
                "overwritten"
            }
        }
        "rar" => {
            if head.starts_with(b"Rar!\x1a\x07") {
                "intact"
            } else {
                "overwritten"
            }
        }
        "7z" => {
            if head.starts_with(b"7z\xbc\xaf\x27\x1c") {
                "intact"
            } else {
                "overwritten"
            }
        }
        "gz" => {
            if head.starts_with(b"\x1f\x8b\x08") {
                "intact"
            } else {
                "overwritten"
            }
        }
        "txt" | "csv" | "json" | "xml" | "md" | "html" | "log" | "py" | "ini" | "bat" | "ps1" => {
            if is_printable_text(&head) {
                "intact"
            } else {
                "overwritten"
            }
        }
        _ => "nonzero_raw",
    }
}

pub fn enrich_found(
    reader: &mut SourceReader<impl Read + Seek>,
    ntfs_index: Option<&NtfsIndex>,
    found: &Found,
) -> EnrichResult {
    let mut folder_path = None;
    let mut resolved_name = None;

    if let Some(idx) = ntfs_index {
        if let Some(ref orig) = found.original_name {
            if let Some((rb_dir, rb_name)) = idx.resolve_recycle_name(orig) {
                resolved_name = Some(rb_name);
                folder_path = rb_dir;
            }
        }
        if folder_path.is_none() {
            if let Some(ref meta) = found.ntfs {
                folder_path = idx.folder_for_record(u64::from(meta.record_number));
            }
        }
    }

    let integrity = verify_found_integrity(reader, found);
    EnrichResult {
        folder_path,
        resolved_name,
        integrity,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use reclaim::Validation;
    use std::io::Cursor;

    #[test]
    fn parses_recycle_bin_v2_path_into_dir_and_name() {
        let win_path = "C:\\Users\\acer\\Downloads\\MyApp\\tool.exe\0";
        let utf16: Vec<u8> = win_path.encode_utf16().flat_map(u16::to_le_bytes).collect();
        let mut buf = Vec::new();
        buf.extend_from_slice(&2u64.to_le_bytes());
        buf.extend_from_slice(&12345u64.to_le_bytes());
        buf.extend_from_slice(&133500000000000000u64.to_le_bytes());
        buf.extend_from_slice(&(win_path.chars().count() as u32).to_le_bytes());
        buf.extend_from_slice(&utf16);

        let parsed = parse_recycle_i_payload(&buf).unwrap();
        assert_eq!(parsed.0.as_deref(), Some("Users\\acer\\Downloads\\MyApp"));
        assert_eq!(parsed.1, "tool.exe");
    }

    #[test]
    fn detects_intact_pe_vs_trimmed_zeros_vs_overwritten() {
        let mut exe = vec![0u8; 512];
        exe[0] = b'M';
        exe[1] = b'Z';
        exe[60..64].copy_from_slice(&128u32.to_le_bytes());
        exe[128..132].copy_from_slice(b"PE\0\0");
        exe[134..136].copy_from_slice(&3u16.to_le_bytes());
        exe[150..152].copy_from_slice(&0x0002u16.to_le_bytes());

        let zero_block = vec![0u8; 512];
        let overwritten_docx = vec![0xAAu8; 512];

        let mut disk = Vec::new();
        disk.extend_from_slice(&exe);
        disk.extend_from_slice(&zero_block);
        disk.extend_from_slice(&overwritten_docx);
        let len = disk.len() as u64;

        let mut reader = SourceReader::new(Cursor::new(disk), 1, Some(len)).unwrap();

        let intact_item = Found {
            offset: 0,
            size: 512,
            kind: "exe",
            selected: true,
            validation: Validation::MetadataChecked,
            original_name: Some("tool.exe".into()),
            resident_data: None,
            ntfs: None,
            extents: None,
        };
        assert_eq!(verify_found_integrity(&mut reader, &intact_item), "intact");

        let trimmed_item = Found {
            offset: 512,
            size: 512,
            kind: "exe",
            selected: true,
            validation: Validation::MetadataChecked,
            original_name: Some("wiped.exe".into()),
            resident_data: None,
            ntfs: None,
            extents: None,
        };
        assert_eq!(verify_found_integrity(&mut reader, &trimmed_item), "trimmed");

        let damaged_docx = Found {
            offset: 1024,
            size: 512,
            kind: "docx",
            selected: true,
            validation: Validation::MetadataChecked,
            original_name: Some("corrupt.docx".into()),
            resident_data: None,
            ntfs: None,
            extents: None,
        };
        assert_eq!(verify_found_integrity(&mut reader, &damaged_docx), "overwritten");
    }
}
