# Skill Sources Catalog

Single source of truth for all skill / agent repositories and registries to be used across accounts.

When a need is stated, pull relevant skills from these sources and keep them installable from this repo.

**Guiding principles (always apply):**  
Ex aequo et bono · Bona fides · Epikeia · Kataeuphemos  
Audi alteram partem · Nemo judex in causa sua · Ubi jus, ibi remedium · Ejusdem generis  
Caveat emptor (Grok is responsible)

## Primary Skill Collections

- **addyosmani/agent-skills** — Production-grade engineering skills for coding agents (TDD, security, code review, frontend, performance, planning).
- **obra/superpowers** — Complete agentic skills framework & software development methodology (brainstorming, subagent-driven development, plan execution).
- **mattpocock/skills** — Practical real-engineering skills for agents (grill-me, to-spec, code-review, TDD, domain modeling).
- **shanraisshan/claude-code-best-practice** — Comprehensive Claude Code playbook: skills, commands, agents, hooks, settings, and best practices.
- **msitarzewski/agency-agents** — Large roster of specialized agent personas (frontend, marketing, engineering, product, healthcare, etc.).
- **K-Dense-AI/scientific-agent-skills** — Science-focused agent skills library for research, analysis, and scientific computing.
- **pbakaus/impeccable** — Design vocabulary and critique skills for coding agents (polish, audit, anti-slop).
- **DietrichGebert/ponytail** — Opinionated “laziest senior dev” philosophy: minimize code, maximize leverage.
- **romenrg/evergreen-skills-developers** — Checklist of timeless, framework-agnostic software engineering skills for interviews and evaluation.
- **ComposioHQ/awesome-claude-skills** — Curated list of Claude skills, resources, and workflow tools.
- **hesreallyhim/awesome-claude-code** — Hand-picked resources and best practices for Claude Code agents.
- **VoltAgent/awesome-openclaw-skills** — Large filtered collection of OpenClaw skills.
- **VoltAgent/awesome-agent-skills** — Broad curated collection of agent skills from official teams and community.
- **sickn33/agentic-awesome-skills** — Large reusable skill catalog for Claude Code, Codex, Cursor, Gemini CLI.
- **alirezarezvani/claude-skills** — Extensive set of Claude Code skills, agents, and plugins.
- **phuryn/pm-skills** — Product-management focused agentic skills (discovery → strategy → execution → launch).
- **github/awesome-copilot** — Community instructions, agents, skills, and configs for GitHub Copilot.
- **wshobson/agents** — Multi-harness agentic plugin marketplace across Claude, Codex, Cursor, Copilot, etc.
- **agentskills/agentskills** — Specification and documentation for the Agent Skills format.
- **titanwings/distilly** — Distills how people think into reusable skills for any agent.
- **virgiliojr94/book-to-skill** — Converts technical book PDFs into usable Claude Code skills.
- **topoteretes/cognee** — Open-source AI memory platform for agents (persistent long-term memory).
- **affaan-m/ECC** - Agent harness: 314+ skills, 71 agents, hooks, memory patterns, AgentShield guardrails. Upstream: https://github.com/affaan-m/ECC. Fork: https://github.com/josephithomas/ecc (for study and pattern extraction; do not vendor). Install path: `docs/affaan-powers.md`. Skill stub: `skills/everything-claude-code/`.
- **Shubhamsaboo/awesome-llm-apps** — Curated list of LLM applications and agent patterns.
- **paperclipai/paperclip** — Open-source app for managing agents at work.
- **alibaba/open-code-review** — Battle-tested hybrid code-review tooling and pipelines.
- **ashishpatel26/500-AI-Agents-Projects** — Curated collection of 500+ AI agent projects and use cases across industries with working implementations (LangGraph, CrewAI, LangChain, AutoGen, etc.). Local catalog of the 21 runnable agents is at `agents/` in this repo. Site: https://ashishpatel26.github.io/500-AI-Agents-Projects/
- **NISTALTALSON/essential-claude-skills** — Curated battle-tested skills focused on TDD, Playwright, Git guardrails, clean architecture, vibe coding, security, and agent engineering. Installed at `skills/essential-claude-skills/`.
- **Leonxlnx/taste-skill** — Design-taste skill for coding agents: art direction, real references, browser verification, and anti-generic landing-page rules. Installed at `skills/taste-skill/`.
- **ciembor/agent-rules-books** — AGENTS.md rules/skills distilled from classic software engineering books (Clean Code, Refactoring, DDD, Pragmatic Programmer, Legacy Code, Release It!, etc.). mini/nano/full variants. Installed at `skills/agent-rules-books/`.
- **acvnace/awesome-vibe-coding-resources** — Curated list of vibe coding tools, resources, and news (browser builders, IDEs, CLIs, mobile, security). Installed at `skills/awesome-vibe-coding-resources/`.
- **raroque/vibe-security-skill** — Security audit skill for vibe-coded apps (secrets, RLS, auth, payments, rate limits, mobile, LLM, deployment). Standing: use while vibe coding. Installed at `skills/vibe-security-skill/`.
- **codecrafters-io/build-your-own-x** — Master programming by recreating favorite technologies from scratch. Huge curated list of high-quality step-by-step guides (databases, shells, Git, Redis, Docker, OS, neural nets, web servers, 3D renderers, blockchains, etc.). Installed at `skills/build-your-own-x/`.
- **vinta/hal-9000** — Opinionated AI coding agent skills + macOS dev environment automation (commit, pr, difference, fuck-over-engineering, best-practices, blindspot, simple-english, write-like-me, audit-agent-settings, refactor-*). Installed at `skills/hal-9000/`. Closely related: **vinta/blackwall** (lightweight sandbox for coding agents based on Anthropic srt).
- **google/skills** — Official Google Agent Skills for Google products and technologies (Google Cloud, Gemini API / Agent Platform, GKE, BigQuery, AlloyDB, Firebase, Well-Architected Framework, Ads, Analytics, multi-product recipes). Install via `npx skills add google/skills`. Do not vendor the full tree. Skill stub: `skills/google-skills/`.

## Coding Agent Infrastructure

- **Alishahryar1/free-claude-code** — Free Claude Code (FCC): local multi-provider proxy that routes Claude Code, Codex, Pi, OpenCode, Cline, Hermes, DeepSeek Harness, Grok Build, Muse Code, Aider, Antigravity CLI, and VS Code Chat to 61 providers (large free tiers + paid + local). Automatic fallback, multi-key rotation, Admin UI, token optimization. Skill installed at `skills/free-claude-code/`.
- **jiweiyeah/Skills-Manager** — Free open-source desktop manager (Tauri) + CLI to write a skill once and symlink-sync it to ~32 AI coding tools. Installed at `skills/skills-manager/`.

## Registries & Platforms

- **aitmpl.com** — Claude Code Templates registry: installable skills, agents, commands, hooks, MCP configs.
- **pullboard-dev/pullboard** — Spec-driven autonomous development board: agents claim, build, and verify work under human-approved rules.

## Framework / Library References (not installable skills)

- **fastapi/fastapi** — High-performance Python API framework.
- **django/django** — Full-featured Python web framework.
- **pallets/flask** — Lightweight Python web microframework.
- **Textualize/textual** — Modern TUI framework for Python.
- **encode/django-rest-framework** — Powerful toolkit for building Web APIs with Django.
- **reflex-dev/reflex** — Pure-Python full-stack web apps.
- **Avaiga/taipy** — Python framework for data-driven web applications and pipelines.
- **streamlit/streamlit** — Rapid data apps and dashboards in Python.
- **gradio-app/gradio** — Easy ML model demos and web UIs.
- **plotly/dash** — Analytical web apps in pure Python.
- **davidondrej/superbot** (fork: **josephithomas/superbot**) — Open-source, self-hosted Grok Bot alternative. Team of named durable bots, per-bot memory (plain files), shared computer with per-bot screens/browser, harness-agnostic adapters (Claude Code, Codex, Pi), routines, bot-to-bot. Rust server + web. Reference / pattern source only — do not vendor the full tree. Any future adaptation of its patterns into skills or agent_core must follow the vibe-coding + reverse-engineering protocol and be audited with `skills/vibe-security-skill` before shipping. Catalogued in `agents/`.

## API Clients & Developer Tools

- **hoppscotch/hoppscotch** — Open-source API development ecosystem (REST, GraphQL, WebSocket, SSE, Socket.IO, MQTT). Lightweight, self-hostable alternative to Postman/Insomnia. Web + Desktop + CLI. Installed at `skills/hoppscotch/`. Use for API design and testing during vibe coding (collections, environments, pre/post scripts, `hopp` CLI in CI).

## Related GitHub Users / Orgs

- **Anil-matcha** — Generative AI tooling, open-source agent/workspace projects, media generation apps.

## Notes

- All skills installed for day-to-day use must also be reflected under `skills/` in this repo so they survive account switches.
- Prefer converting / adapting external skills into Grok-compatible `SKILL.md` format when installing.
- Always act according to the guiding principles listed above.
- Last updated: 2026-12-21

## 2027 AI Engineer Roadmap (Added 2026-12-27)
- **2027-ai-engineer-roadmap** — Master skill coordinating the 12 production AI Engineer pillars for 2027. Installed at `skills/2027-ai-engineer-roadmap/`.
- Individual pillars: python-automation-skill · git-github-skill · sql-databases-skill · scikit-learn-ml-skill · pytorch-nn-skill · llms-api-skill · prompt-context-engineering-skill · embeddings-vector-skill · rag-knowledge-skill · ai-agents-tools-mcp-skill · ai-eval-monitoring-skill · docker-aws-deployment-skill

## Firebase Agent Skills (Added 2026-12-28)
- **firebase/agent-skills** (Apache-2.0, commit `0cda37b501bfe644b95e821bbf872de4f6efe820`) — Official Firebase agent skills (15 skills) installed under `skills/`: `extension-to-functions-codebase`, `firebase-ai-logic-basics`, `firebase-analytics`, `firebase-app-hosting-basics`, `firebase-auth-basics`, `firebase-basics`, `firebase-crashlytics`, `firebase-data-connect-basics`, `firebase-firestore`, `firebase-hosting-basics`, `firebase-remote-config-basics`, `firebase-security-rules-auditor`, `firebase-ssr`, `firestore-rules-creation`, `xcode-project-setup`.
- CLI install command (Antigravity): `npx skills add firebase/agent-skills --agent antigravity`

## Google ADK / `agents-cli` (Added 2026-12-28)
- **adk.dev** & **google/agents-cli** (Apache-2.0, commit `e03bee121cbfe5761964b3ddbdc1ac252f45b756`) — Official Agent Development Kit docs ([adk.dev](https://adk.dev/)) and 7 lifecycle skills installed under `skills/`: `google-agents-cli-adk-code`, `google-agents-cli-scaffold`, `google-agents-cli-eval`, `google-agents-cli-deploy`, `google-agents-cli-observability`, `google-agents-cli-publish`, `google-agents-cli-workflow`.
- Hub entry: `skills/agents-cli/`. CLI install command (Antigravity): `npx skills add google/agents-cli --agent antigravity`
