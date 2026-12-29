# Titus Recovery Software

Desktop file recovery software powered by [`sudo-py-dev/reclaim`](https://github.com/sudo-py-dev/reclaim), featuring a full desktop chrome (**Title Bar**, **Menu Bar**, **Toolbar**, **Search & Filter Bar**, **Scrollbars** across every pane, **Status Bar**), a **Preview & Hex Sector Inspector**, and a built-in **Titus Recovery Assistant Chatbot**.

---

## Key Features

- **Reclaim Engine Integration (`engine/`)**: Wraps `sudo-py-dev/reclaim` via a Rust JSON-lines CLI bridge (`titus-reclaim-engine`) for native NTFS MFT, FAT/exFAT, ext3/ext4 journal, and 40+ signature carving formats — with a pure-Python fallback carver built in so the app runs out-of-the-box even without compiling Rust first.
- **Full Desktop Bars & Scrollbars**:
  - **Title Bar**: Custom branded `TitusTitleBar` with emblem, active engine badge, source pill, Dark/Light theme switcher, AI Chatbot toggle, and window controls.
  - **Menu Bar**: `File`, `Scan`, `Recover`, `View`, `Tools`, `Help` with standard keyboard shortcuts (`Ctrl+O`, `Ctrl+D`, `Ctrl+F`, `Ctrl+R`, `Ctrl+B`, `F5`, `F9`).
  - **Toolbar**: Quick Drive Refresh, Open Disk Image, Demo Image generator, Media category selector, Scan mode (`Deep Signature Scan` / `Unused Space`), Start/Stop Scan, Recover Selected, Hex View, and Chatbot toggle.
  - **Search Bar**: Live text search across filename, extension, category, validation tier, and hex offset, plus Category, Validation Confidence, Minimum Size, and Sort selectors.
  - **Scrollbars**: Vertical and horizontal scrollbars across the Drives & Disk Images sidebar, Drive details pane, Recovered Files table, File Preview / Hex Sector Inspector, and Chatbot message feed.
  - **Status Bar**: Live status message, progress bar, bytes scanned + throughput (MiB/s), destination volume safety indicator, and active AI provider status.
- **Titus Recovery Assistant Chatbot**:
  - Powered by `agent_core.providers.free_providers.FreeAIProviderRouter` (FreeLLMAPI, Gemini, Groq, OpenRouter, GitHub Models, Ollama) when API keys are configured.
  - Includes a built-in context-aware **Offline Recovery Advisor** that inspects your active drive, destination safety, scan summary, validation levels, SSD TRIM behavior, and selected file offsets — and surfaces clickable quick-action buttons directly in chat.

---

## Quick Start

```bash
cd apps/titus_recovery
pip install -r requirements.txt
python run_recovery.py
```

### Optional: Compile the Native Rust `reclaim` Engine

```bash
cd apps/titus_recovery/engine
./build_engine.sh   # or build_engine.bat on Windows
```

Once built, `Titus Recovery Software` automatically detects `titus-reclaim-engine` and switches the active backend to **Reclaim Rust Engine (sudo-py-dev/reclaim)**.

---

## Building the Windows `.exe` & Installable Setup

1. **Automated on GitHub Actions (`windows-latest`)**:
   - Workflow: `.github/workflows/build-titus-recovery-windows.yml`
   - Produces downloadable artifacts:
     - `Titus_Recovery_Software_Portable_EXE` (`Titus_Recovery_Software.exe`)
     - `Titus_Recovery_Software_Setup_Installer` (`Titus_Recovery_Software_Setup.exe`)

2. **Local Build on Windows**:
   ```bat
   cd apps\titus_recovery
   build_recovery_release.bat
   ```
   This compiles `engine\target\release\titus-reclaim-engine.exe`, bundles `dist\Titus_Recovery_Software.exe` via PyInstaller (`Titus_Recovery_Software.spec`), and compiles `Output\Titus_Recovery_Software_Setup.exe` via Inno Setup 6 (`Titus_Recovery_Software.iss`).

