---
name: git-github-skill
description: "Git + GitHub workflows for agents: atomic commits, PR hygiene, CI/CD, GitFlow, conventional commits, and agent-friendly branching. Use for: branch, PR, commit, CI, GitHub Actions, push."
version: 1.0.0
author: josephithomas / jit
license: MIT
compatibility: Grok agent; Claude Code; any git harness
metadata:
  grok:
    tags: [git, github, pr, ci-cd, conventional-commits]
    related_skills: [python-automation-skill, docker-aws-deployment-skill]
---

# Git & GitHub Skill

## Standing Rules (jit)
- Atomic, conventional commits: `feat:`, `fix:`, `chore:`, `docs:`
- One logical change per commit
- PR title = first commit summary; body explains why
- Always run tests / lint before push when CI exists
- Prefer main + short-lived feature branches

## Workflow
1. `git status` + `git diff` before any write
2. Stage only related files
3. Commit with clear message
4. Push and open PR if needed
5. Never force-push main; never rewrite public history without explicit request

## Agent Patterns
- Use `git commit -m "$(cat <<'EOF' ... EOF)"` for multi-line messages
- After push, provide the PR URL
- For large changes: create branch first, then series of small commits

## CI/CD
- Prefer GitHub Actions
- Cache dependencies
- Fail fast on lint/type/test
- Secrets via GitHub Secrets only

## Gotchas
- Do not commit .env, credentials, or large binaries
- Always check `git status` after agent edits
