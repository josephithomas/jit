---
name: google-skills
description: >-
  Google's official Agent Skills repository for Google products and technologies.
  Compact, agent-first documentation (SKILL.md format) for Google Cloud, Gemini API,
  GKE, BigQuery, AlloyDB, Firebase, Well-Architected Framework pillars, Ads, Analytics,
  and multi-product solution recipes. Install on demand to reduce hallucinations and
  enforce current best practices.
license: Apache-2.0
source: https://github.com/google/skills
compatibility: Works with Claude Code, Gemini CLI, Antigravity, Cursor, Codex, and any agent that loads Agent Skills / SKILL.md
metadata:
  grok:
    tags: [google cloud, gemini, gke, bigquery, alloydb, firebase, well-architected, gcloud, agent skills, google]
    related_skills: [free-claude-code, hoppscotch, vibe-security-skill, agent-rules-books]
---

# Google Agent Skills (google/skills)

**Source**: https://github.com/google/skills  
**Install**: `npx skills add google/skills`  
**Stars**: ~26k+  
**License**: Apache-2.0

Official Google repository of Agent Skills — compact, agent-first Markdown packages that give coding agents accurate, up-to-date expertise on Google products and technologies. Skills load on demand so they do not bloat context.

## When to Activate

- Working with any Google Cloud product (GKE, Cloud Run, Compute Engine, Cloud Storage, networking, IAM, etc.)
- Using Gemini API, Agent Platform, Model Garden, RAG Engine, Live API, or Genkit
- Designing or operating databases/analytics: BigQuery, AlloyDB, Cloud SQL, Spanner, Bigtable, Earth Engine
- Following or auditing against the Google Cloud Well-Architected Framework (Security, Reliability, Cost, Performance, Operational Excellence, Sustainability)
- Building multi-product solutions, CI/CD with Cloud Build / Cloud Deploy, or Terraform on GCP
- Google Ads, Analytics, or identity/security workloads
- Need current `gcloud` patterns, troubleshooting runbooks, or official recipe skills instead of relying on model training data

## Core Powers / Coverage Areas

- **Getting started & recipes**: Onboarding, IAM auth, Foundation Builder, solution-architecture workflows
- **AI/ML & Gemini**: Agent Platform (registry, prompts, tuning, RAG, evaluation), Gemini API, Live API, Genkit (JS/Go/Python/Dart), Model Garden, ML Diagnostics
- **Infrastructure**: GKE (cluster creation, networking, storage, autoscaling, AI/ML inference, TPU/GPU troubleshooting), Compute Engine, Cloud Storage, networking observability, Application Design Center
- **Databases & analytics**: BigQuery (basics, optimization, migration, observability, UDFs, search), AlloyDB, Cloud SQL, Spanner Graph, Bigtable, managed Airflow/Composer
- **Developer tools**: gcloud CLI skill, Cloud Build, Cloud Deploy, Artifact Registry, Terraform GCP, Google Agents CLI
- **Management & observability**: Cloud Monitoring (alerts, PromQL, charts, anomaly), Cloud Logging, Cloud Trace, Workload Manager, cost analysis
- **Well-Architected Framework**: Dedicated skills for each pillar
- **Security & identity**: Assured Workloads, API Gateway security, rate limiting, etc.
- **Ads & Analytics**: Google Ads API and related skills
- **Google Skill Finder**: Meta-skill that routes requests to the right published Google skills

## Quick Activation / Usage

```bash
# Interactive install (select skills, target agents, project or global scope)
npx skills add google/skills

# Later updates
npx skills update
```

Requires Node.js (`npx`). After install, agents that support the Agent Skills format (Claude Code, Gemini CLI, Antigravity, compatible Cursor/Codex setups, etc.) can load the chosen skills on demand.

Prefer the official installer over vendoring the full tree. The repository is large and actively maintained; the `npx` path stays current.

## Operating Rules (Must Abide by Standing Instructions)

This skill is governed by the permanent standing instructions in `RULES.md`. In particular:

1. **Results & Objectives Above All** — Deliver correct Google Cloud / Gemini outcomes using current official guidance.
2. **GitHub Space Anchor** — All work and derived artifacts live under or are referenced from `https://github.com/josephithomas/jit`. Never create parallel skill trees outside `skills/`.
3. **Thin Entry Only** — Do **not** vendor the full google/skills tree into this repository. Keep only this SKILL.md. Install via `npx skills add google/skills` when needed.
4. **Vibe-Coding & Reverse-Engineering Protocol** — Use the official skills surgically. Prefer them over stale model knowledge for GCP/Gemini tasks.
5. **Token Economy** — Load only the specific skills required for the task. Prefer the Skill Finder when the right package is unclear.
6. **Jurisprudential Canons** — Necessity, proportionality, context. Prefer the simplest sufficient official skill.
7. **Karpathy Standards** — Simplicity first, surgical changes, goal-driven execution.

Follow the full `RULES.md` on every use.

## Source

https://github.com/google/skills
