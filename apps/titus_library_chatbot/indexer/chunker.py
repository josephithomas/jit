"""Simple overlapping character-based chunker."""

from __future__ import annotations

from typing import List


def chunk_text(text: str, chunk_size: int = 700, overlap: int = 120) -> List[str]:
    if not text:
        return []
    text = text.strip()
    if len(text) <= chunk_size:
        return [text]

    chunks: List[str] = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        # Prefer breaking at paragraph or sentence boundary
        if end < len(text):
            for sep in ("\n\n", "\n", ". ", "? ", "! "):
                pos = chunk.rfind(sep)
                if pos > chunk_size // 2:
                    chunk = chunk[: pos + len(sep)]
                    end = start + len(chunk)
                    break
        chunks.append(chunk.strip())
        start = end - overlap
        if start >= len(text):
            break
    return [c for c in chunks if c]
