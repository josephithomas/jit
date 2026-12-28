# AGENTS.md

Guidance for AI coding agents working in this repository (Claude Code, Codex, Cursor, Aider, etc.). Humans: see `README.md`.

## Binding rules: `RULES.md`
`RULES.md` is the standing rulebook for this workspace and **governs all work here**. `CLAUDE.md` imports it so it loads automatically; other agents must read it first. If this file and `RULES.md` disagree, `RULES.md` wins. In practice it means:
- **Outcome first, autonomous.** Deliver working, verified results. Do not ask for permission on standard tool choices or step-by-step confirmation.
- **Anchor to this repo.** `https://github.com/josephithomas/jit` is the default GitHub hub for skills, work and artifacts. Commit milestones here with clean Git hygiene.
- **Verify.** Run tests and confirm execution before presenting a result (commands below).
- **Loop guard.** Never repeat an identical failing command. Diagnose the root cause and pivot within two attempts.
- **Token economy.** Use the facts in this file instead of re-discovering them. Read surgical line ranges of large files (`App.py`, `studio_*.py`), not whole files. Skip unused tools. Be concise.

## Skill usage
- Load only the 2–4 task-relevant skills from `skills/<name>/SKILL.md`; never bulk-load all 516 skills.
- `.agents/skills.json` registers the curated 29-skill vibe-coding subset directly from `skills/` for Antigravity auto-discovery (manifest only; no parallel skill tree).
- If a skill conflicts with `RULES.md`, this file, or observed repo state, `RULES.md` and reality win.

| Task | Start with |
|------|------------|
| Plan, test, debug, ship | `concise-planning`, `test-driven-development`, `systematic-debugging`, `lint-and-validate`, `git-pushing` |
| Security review (standing) | `vibe-security-skill` (plus `firebase-security-rules-auditor` for Firebase rules) |
| Python / FastAPI / API / DB | `python-pro`, `python-patterns`, `fastapi-pro`, `python-testing-patterns`, `api-design-principles`, `backend-architect`, `database-design` |
| Firebase web/app backend | `firebase-basics`, `firebase-auth-basics`, `firebase-firestore`, `firestore-rules-creation`, `firebase-hosting-basics`, `firebase-app-hosting-basics`, `firebase-ai-logic-basics`, `firebase-ssr` |
| AI agents (`adk.dev` / ADK) | `google-agents-cli-adk-code`, `google-agents-cli-scaffold`, `google-agents-cli-eval`, `google-agents-cli-deploy`, `google-agents-cli-observability`, `google-agents-cli-publish`, `google-agents-cli-workflow` |

## What this repo is
A personal agent workspace and skills hub, plus three Windows-oriented desktop apps. It is **not** a single application. Identify which part you are touching before editing.

## Layout and entry points

| Area | Path | Entry point | Notes |
|------|------|-------------|-------|
| OmniSort Pro | `apps/omnisort/` | `run_sorter.py` → `sorter_app.main:main` | PyQt6 UI in `sorter_app/ui/`, pure-Python logic in `sorter_app/core/` |
| PDF Suite | `apps/pdf_suite/` | `App.py` | `App.py` (~4k lines) + `studio_engines.py` + `studio_frames.py`. `studio_frames.py` imports `App` lazily to avoid a circular import; keep that import inside the function |
| Book Wishlist | `apps/book_wishlist/` | `book_wishlist_app.py` | Writes `wishlist_v2.json` next to the script (gitignored) |
| Agent framework | `agent_core/` | `harness/agent_daemon.py` | stdlib only; providers in `providers/`, exe packaging in `packaging/` |
| Skills | `skills/<name>/SKILL.md` | n/a | Single source of truth for skills. Do not create skill trees elsewhere |
| SkillForge | `TitusSkillForge/` | see its README | Has its own `requirements.txt` |
| Tests | `tests/` | `pytest` | Covers OmniSort core, `agent_core`, and repository integrity |

## Commands (run from the repo root)

```bash
pip install -r requirements.txt     # pytest + flake8 (all CI needs)
pytest                              # must pass; pytest.ini sets pythonpath to . and apps/omnisort
flake8 . --count --select=E9,F63,F7,F82 --show-source --statistics   # CI hard-fail gate
```

App runtime deps are per app: `pip install -r apps/<app>/requirements.txt`. The GUI apps need a desktop session, so you cannot launch them headless. Verify GUI-adjacent changes with `python -m py_compile <file>` and by testing the non-UI logic.

## Conventions
- Python 3.10 (matches CI). Keep new core logic importable without GUI libraries so it stays testable.
- Put new tests in `tests/test_*.py`. If you add code under a new `apps/<app>/` package, add that folder to `pythonpath` in `pytest.ini`.
- Build files (`*.spec`, `*.iss`, `*.bat`) live beside their app and resolve paths relative to their own folder. Keep them there. Do not move them into a root `build/` (it is gitignored).
- Keep changes small and surgical. Match the style of the file you are editing; do not reformat the large monoliths (`App.py`, `studio_*.py`) wholesale.
- Windows-only code (`win32com`, `keyboard`, `.bat`, Inno Setup) must stay optional or guarded so imports do not fail on Linux/macOS CI.

## Do not
- Commit build output or binaries: `build/`, `dist/`, `Output/`, `*.exe`, `*.msi`, zips of upstream projects.
- Vendor full upstream repositories. Document the official install path instead (see `docs/affaan-powers.md`).
- Create backup copies like `App_backup_vN.py`. Git history is the backup.
- Hardcode API keys. Provider keys are read from environment variables (see `agent_core/README.md`).

## Known issues (pre-existing)
- PDF Suite (`apps/pdf_suite/`) and Book Wishlist (`apps/book_wishlist/`) GUI flows lack automated tests.

## Related docs
- `RULES.md`: binding standing rules (see top of this file)
- `CONTRIBUTING.md`: what belongs in this repo and PR expectations
- `skills/CENTRE.md`, `skills/SOURCES.md`: skills conventions
