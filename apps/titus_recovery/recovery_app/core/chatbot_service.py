"""Context-aware AI Recovery Chatbot service for Titus Recovery Software.

Uses `agent_core.providers.free_providers.FreeAIProviderRouter` when any free LLM
provider (FreeLLMAPI, Gemini, Groq, OpenRouter, GitHub Models, Ollama) is
configured, and always provides a fast, deterministic offline Recovery Advisor
fallback so the built-in chatbot works even without internet or API keys.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import os
import sys
from typing import Any, Dict, List, Optional

from .models import (
    DriveInfo,
    FoundFile,
    ScanStats,
    ValidationStatus,
    format_bytes,
    is_same_volume,
)


def _import_free_router():
    """Import FreeAIProviderRouter from repo-root or bundled _MEIPASS agent_core if available."""
    try:
        from agent_core.providers.free_providers import FreeAIProviderRouter  # type: ignore
        return FreeAIProviderRouter
    except ImportError:
        extra_paths = []
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            extra_paths.append(meipass)
        extra_paths.append(
            os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
        )
        for p in extra_paths:
            if p not in sys.path:
                sys.path.insert(0, p)
        try:
            from agent_core.providers.free_providers import FreeAIProviderRouter  # type: ignore
            return FreeAIProviderRouter
        except ImportError:
            return None


@dataclass
class RecoveryContext:
    """Snapshot of current Titus Recovery Software state passed to the chatbot."""

    source_path: str = ""
    dest_dir: str = ""
    engine_name: str = "Built-in Carver"
    scanning: bool = False
    drives: List[DriveInfo] = field(default_factory=list)
    found_files: List[FoundFile] = field(default_factory=list)
    selected_file: Optional[FoundFile] = None
    stats: Optional[ScanStats] = None

    def to_summary_text(self) -> str:
        total = len(self.found_files)
        selected_count = sum(1 for f in self.found_files if f.selected)
        validated_count = sum(
            1 for f in self.found_files if f.validation != ValidationStatus.UNVERIFIED
        )
        cat_counts: Dict[str, int] = {}
        for f in self.found_files:
            cat_counts[f.category] = cat_counts.get(f.category, 0) + 1

        lines = [
            f"Engine: {self.engine_name}",
            f"Source: {self.source_path or 'None selected'}",
            f"Destination: {self.dest_dir or 'Not set'}",
            f"Scanning: {'Yes' if self.scanning else 'No'}",
            f"Total Found: {total} ({validated_count} validated, {selected_count} checked for recovery)",
        ]
        if cat_counts:
            breakdown = ", ".join(f"{k}: {v}" for k, v in sorted(cat_counts.items()))
            lines.append(f"Category breakdown: {breakdown}")
        if self.selected_file is not None:
            sf = self.selected_file
            lines.append(
                f"Focused file: {sf.display_name} ({sf.kind}, {format_bytes(sf.size)}, "
                f"offset {sf.offset_hex}, validation={sf.validation.label})"
            )
        if self.source_path and self.dest_dir:
            lines.append(
                f"Destination safety: {'WARNING SAME VOLUME' if is_same_volume(self.source_path, self.dest_dir) else 'Safe (separate volume)'}"
            )
        return "\n".join(lines)


@dataclass
class ChatAction:
    """Optional executable UI action chip surfaced inside the chatbot panel."""

    label: str
    action_id: str
    payload: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ChatReply:
    text: str
    provider: str
    actions: List[ChatAction] = field(default_factory=list)


class RecoveryChatbotService:
    """Dual-mode (Cloud/Local Free LLM + Offline Expert Advisor) recovery chatbot."""

    SYSTEM_PROMPT = (
        "You are the Titus Recovery Assistant embedded inside Titus Recovery Software "
        "(powered by the open-source sudo-py-dev/reclaim engine). Help users safely "
        "recover deleted files, understand validation tiers (Image decoded, NTFS record "
        "checked, Structure checked, Unverified candidate), avoid overwriting source "
        "drives, understand SSD TRIM limitations, and interpret offsets/hex headers. "
        "Be concise, accurate, and practical."
    )

    def __init__(self, enable_remote_llm: bool = True):
        self.enable_remote_llm = enable_remote_llm
        self.history: List[Dict[str, str]] = []
        self._router_cls = _import_free_router() if enable_remote_llm else None
        self._router = self._router_cls() if self._router_cls else None

    def active_provider_label(self) -> str:
        if not self._router:
            return "Offline Recovery Advisor"
        configured = []
        for p in getattr(self._router, "providers", []):
            key_name = p.get("env_key")
            if key_name and os.environ.get(key_name):
                configured.append(p["name"])
        if configured:
            return f"AI Ready ({configured[0]})"
        return "Offline Recovery Advisor (Local)"

    def reset(self) -> None:
        self.history.clear()

    def ask(self, user_message: str, context: RecoveryContext) -> ChatReply:
        """Answer a user question using live recovery context and optional FreeAIProviderRouter."""
        prompt = user_message.strip()
        if not prompt:
            return ChatReply(
                text="Ask me about scan results, file validation, safe recovery folders, SSD TRIM, or tell me to filter/select files.",
                provider="Offline Recovery Advisor",
            )

        actions = self._infer_ui_actions(prompt, context)

        # Try configured LLM providers only if at least one remote API key is set or local gateway is explicitly enabled
        if self._router is not None and self._has_any_configured_llm():
            try:
                messages = [
                    {"role": "system", "content": f"{self.SYSTEM_PROMPT}\n\nCurrent App State:\n{context.to_summary_text()}"},
                    *self.history[-6:],
                    {"role": "user", "content": prompt},
                ]
                res = self._router.chat_complete(messages=messages, temperature=0.3, max_tokens=600)
                content = str(res.get("content", "")).strip()
                if content:
                    self.history.append({"role": "user", "content": prompt})
                    self.history.append({"role": "assistant", "content": content})
                    return ChatReply(
                        text=content,
                        provider=str(res.get("provider", "AI Provider")),
                        actions=actions,
                    )
            except Exception:
                pass

        offline_text = self._offline_answer(prompt, context)
        self.history.append({"role": "user", "content": prompt})
        self.history.append({"role": "assistant", "content": offline_text})
        return ChatReply(
            text=offline_text,
            provider="Offline Recovery Advisor",
            actions=actions,
        )

    def _has_any_configured_llm(self) -> bool:
        if os.environ.get("FREELLMAPI_API_KEY") or os.environ.get("FREELLMAPI_URL"):
            return True
        for var in ("GROQ_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY", "GITHUB_TOKEN"):
            if os.environ.get(var):
                return True
        return False

    def _infer_ui_actions(self, prompt: str, context: RecoveryContext) -> List[ChatAction]:
        low = prompt.lower()
        actions: List[ChatAction] = []

        if any(w in low for w in ("photo", "image", "picture", "jpg", "png")):
            actions.append(ChatAction("Filter Pictures", "filter_category", {"category_index": 1}))
        elif any(w in low for w in ("pdf", "doc", "document", "word", "excel")):
            actions.append(ChatAction("Filter Documents", "filter_category", {"category_index": 2}))
        elif any(w in low for w in ("zip", "archive", "rar", "7z")):
            actions.append(ChatAction("Filter Archives", "filter_category", {"category_index": 3}))
        elif any(w in low for w in ("audio", "wav", "mp3", "sound")):
            actions.append(ChatAction("Filter Audio", "filter_category", {"category_index": 4}))
        elif any(w in low for w in ("video", "mp4", "mkv", "avi", "movie")):
            actions.append(ChatAction("Filter Video", "filter_category", {"category_index": 5}))

        if any(w in low for w in ("validated", "verified", "high confidence", "best", "safe files")):
            actions.append(ChatAction("Show Validated Only", "filter_validation", {"validation": "VALIDATED"}))
            actions.append(ChatAction("Select All Validated", "select_validated", {}))

        if any(w in low for w in ("clear filter", "show all", "reset filter")):
            actions.append(ChatAction("Reset Search Filters", "clear_filters", {}))

        if any(w in low for w in ("hex", "sector", "header", "inspect")) and context.selected_file is not None:
            actions.append(ChatAction("Open Hex Inspector", "open_hex", {}))

        if any(w in low for w in ("demo", "test image", "sample")) and not context.source_path:
            actions.append(ChatAction("Create Demo Disk Image", "create_demo", {}))

        return actions

    def _offline_answer(self, prompt: str, context: RecoveryContext) -> str:
        low = prompt.lower()

        # 1. Inspect currently focused file
        if any(w in low for w in ("selected file", "this file", "inspect", "hex", "header", "offset")):
            if context.selected_file is not None:
                sf = context.selected_file
                ext_note = (
                    f" Fragmented across {len(sf.extents)} extents."
                    if sf.extents
                    else " Contiguous byte range."
                )
                ntfs_note = (
                    f" NTFS MFT record #{sf.ntfs.record_number} (seq {sf.ntfs.sequence_number})."
                    if sf.ntfs
                    else ""
                )
                return (
                    f"**Selected File:** `{sf.display_name}`\n"
                    f"- **Type / Category:** `{sf.kind.upper()}` ({sf.category})\n"
                    f"- **Size:** {format_bytes(sf.size)} at offset `{sf.offset_hex}`\n"
                    f"- **Validation:** {sf.validation.label}.{ext_note}{ntfs_note}\n"
                    f"- **Tip:** Check the Hex Sector Inspector tab below to verify the magic header bytes before recovering."
                )

        # 2. Destination safety check
        if any(w in low for w in ("safe", "destination", "same drive", "overwrite", "where should i save")):
            if context.source_path and context.dest_dir:
                same = is_same_volume(context.source_path, context.dest_dir)
                if same:
                    return (
                        f"⚠️ **Warning:** `{context.dest_dir}` appears to be on the **same volume** as "
                        f"`{context.source_path}`. Writing recovered files back to the scanned drive can "
                        f"permanently overwrite deleted data. Choose a folder on a different physical drive or USB stick."
                    )
                return (
                    f"✅ **Safe Destination:** `{context.dest_dir}` is on a separate volume from "
                    f"`{context.source_path}`. Titus Recovery Software also refuses to overwrite existing files."
                )
            return (
                "Always recover files to a **different drive** (such as a separate partition, external SSD, or USB drive) "
                "so writing recovered files does not overwrite clusters you still want to rescue."
            )

        # 3. SSD / TRIM questions
        if any(w in low for w in ("ssd", "trim", "nvme", "solid state", "why is it gone")):
            return (
                "**Why SSDs behave differently:** Internal SSDs use **TRIM** to erase unallocated blocks shortly "
                "after deletion (often immediately on Windows/macOS, or weekly on Linux). Once trimmed, blocks return zeros "
                "and cannot be carved. External USB sticks, SD cards, and mechanical HDDs usually do not TRIM immediately, "
                "giving much higher recovery success."
            )

        # 4. Validation tiers
        if any(w in low for w in ("unverified", "validation", "confidence", "ntfs", "decoded", "corrupt")):
            return (
                "**Validation Tiers (from `sudo-py-dev/reclaim`):**\n"
                "1. **Image decoded / NTFS record checked:** Highest confidence — image decoded cleanly or filesystem MFT record verified.\n"
                "2. **Structure checked:** File container/markers (`PDF %%EOF`, `ZIP EOCD`, `RIFF`, `MP4` boxes) matched.\n"
                "3. **Unverified candidate:** Header matched, but the file may be fragmented or partially overwritten. Inspect it after recovery."
            )

        # 5. Status / summary of current scan
        if any(w in low for w in ("status", "summary", "what did you find", "how many", "scan", "help", "filter", "select")):
            if not context.found_files:
                return (
                    f"No scan results yet (active engine: **{context.engine_name}**). "
                    "Pick a drive or open a `.img`/`.dd` disk image in the left panel (or use **File -> Create Demo Disk Image**) "
                    "and click **Start Scan** in the Toolbar."
                )
            validated = sum(1 for f in context.found_files if f.validation != ValidationStatus.UNVERIFIED)
            selected = sum(1 for f in context.found_files if f.selected)
            total_size = sum(f.size for f in context.found_files)
            return (
                f"**Current Scan Summary ({context.engine_name}):**\n"
                f"- Found **{len(context.found_files)}** recoverable items ({format_bytes(total_size)} total)\n"
                f"- **{validated}** validated files, **{selected}** currently ticked for recovery\n"
                f"- Use the **Search Bar** above the table or click a quick-filter action button below."
            )

        # 6. Default helpful guidance
        return (
            f"I'm **Titus Recovery Assistant** ({context.engine_name}). Here is what I can help with:\n"
            "- Ask **\"Summarize my scan\"** or **\"Is my destination safe?\"**\n"
            "- Ask **\"Show only photos\"**, **\"Select all validated files\"**, or **\"Why are some files unverified?\"**\n"
            "- Click any file in the table and ask **\"Inspect selected file\"**.\n"
            "- Tip: Set `FREELLMAPI_API_KEY`, `GEMINI_API_KEY`, or `GROQ_API_KEY` to enable cloud AI reasoning via `agent_core`."
        )
