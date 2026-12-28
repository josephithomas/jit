---
name: agents-cli
description: "Google Cloud CLI and skills for creating, evaluating, and deploying AI agents with coding assistants."
license: Apache-2.0
metadata:
  category: "Cloud Development Skills"
  stars: "2.8k"
  upstream: "https://github.com/google/agents-cli"
  docs: "https://adk.dev/"
  compliance: "SSW Clean Architecture, Karpathy Simplicity, St. Thomas Enterprise Data Security"
---

# agents-cli & Google ADK (`adk.dev`)

Google's Agent Development Kit ([adk.dev](https://adk.dev/)) and `agents-cli` skills for building, evaluating, observing, deploying, and publishing AI agents across Python, TypeScript, Go, Java, and Kotlin.

## Overview & Scope
- **Category**: Cloud Development Skills
- **ADK Docs**: https://adk.dev/
- **Upstream Source**: https://github.com/google/agents-cli (Apache-2.0, commit `e03bee121cbfe5761964b3ddbdc1ac252f45b756`)
- **Ecosystem Rating**: ⭐ 2.8k
- **CLI install (Antigravity)**: `npx skills add google/agents-cli --agent antigravity` (or `uvx google-agents-cli setup`)

## Installed Official ADK / `agents-cli` Skills in `jit/skills/`
- `google-agents-cli-adk-code` — ADK code reference (Python, TypeScript, Go, Java, Kotlin, workflows, live audio, recipes)
- `google-agents-cli-scaffold` — project scaffolding
- `google-agents-cli-eval` — evaluation datasets, metrics, user simulation, hillclimbing
- `google-agents-cli-deploy` — Agent Runtime, Cloud Run, GKE, Terraform, CI/CD, gateway
- `google-agents-cli-observability` — tracing, monitoring, quality loop, content capture
- `google-agents-cli-publish` — publishing agents
- `google-agents-cli-workflow` — lifecycle design & extension workflow

## Operational Directives & Core Workflow
1. **Domain Execution**:
   - Load only the 2–4 task-relevant skills above (per `AGENTS.md` / `RULES.md`).
   - Implement tasks according to the patterns and domain specifications of `adk.dev` / `agents-cli`.
   - Enforce Clean Architecture: isolate core domain logic from presentation and external infrastructure.
   - Pass the "Bus Test": generate clear, self-documenting, and maintainable artifacts that any developer can understand and extend.

2. **Security & Data Confidentiality (St. Thomas Standards)**:
   - Never output, log, or commit private keys, secrets, credentials, or protected institutional/enterprise datasets.
   - Execute strictly within sanctioned local boundaries and authorized development sandboxes.

3. **Engineering Rigor & Verification (Karpathy & Superpowers)**:
   - Plan and verify before committing modifications (`planning-with-files`).
   - Make tight, surgical changes; avoid unrequested refactoring or cosmetic churn.
   - Validate outcomes against observable evidence (compiler output, test suites, or execution telemetry).

## Upstream Documentation & Reference
- https://adk.dev/
- https://github.com/google/agents-cli
