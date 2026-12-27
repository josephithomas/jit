---
name: python-automation-skill
description: "Production Python automation: CLI tools with Click/Typer, file watchers, Telegram/Discord bots, scheduled cron/APScheduler pipelines, and background workers. Use for: CLI tool, file watcher, Telegram bot, cron job, automation script."
version: 1.0.0
author: josephithomas / jit
license: MIT
compatibility: Grok agent; any Python 3.10+ environment
metadata:
  grok:
    tags: [python, automation, cli, bots, cron, watchdog]
    related_skills: [git-github-skill, docker-aws-deployment-skill]
---

# Python Automation Skill

## When to Use
- Building CLI tools, file system watchers, chat bots, or scheduled pipelines
- User says "make a CLI", "watch this folder", "Telegram bot", "run every night"

## Core Patterns
1. **CLI**: Prefer Typer or Click. Use rich for output. Add `--dry-run`.
2. **File watchers**: `watchdog` library; debounce events; process only changed files.
3. **Bots**: python-telegram-bot or discord.py; keep secrets in env; rate-limit replies.
4. **Schedulers**: APScheduler or system cron + systemd; log to structured files or stdout.
5. **Idempotency**: Every automation must be safe to re-run.

## Checklist
- [ ] Secrets only via environment / .env (never hard-coded)
- [ ] Logging with levels and rotation
- [ ] Graceful shutdown on SIGTERM
- [ ] Type hints + pydantic where data crosses boundaries
- [ ] Vibe-security audit before shipping

## Example Skeleton
```python
import typer
from pathlib import Path
app = typer.Typer()

@app.command()
def process(path: Path, dry_run: bool = False):
    ...
```

## Gotchas
- Avoid long-running while True without sleep/backoff.
- Prefer event-driven over polling when possible.
