---
name: 2027-ai-engineer-roadmap
description: "Master skill for the 2027 AI Engineer 12-pillar roadmap. Pulls and coordinates the dedicated skills for production AI engineering in 2027: software core, ML, LLMs, RAG, agents, evals, and deployment. Use for: 2027 roadmap, AI engineer path, activate pillars, full stack AI skills."
version: 1.0.0
author: josephithomas / jit
license: MIT
compatibility: Grok agent; Claude Code; Cursor; any SKILL.md harness
metadata:
  grok:
    tags: [2027, ai-engineer, roadmap, pillars, production-ai]
    related_skills:
      - python-automation-skill
      - git-github-skill
      - sql-databases-skill
      - scikit-learn-ml-skill
      - pytorch-nn-skill
      - llms-api-skill
      - prompt-context-engineering-skill
      - embeddings-vector-skill
      - rag-knowledge-skill
      - ai-agents-tools-mcp-skill
      - ai-eval-monitoring-skill
      - docker-aws-deployment-skill
---

# 2027 AI Engineer Roadmap — Master Skill

## Purpose
Single entry point for the complete 2027 AI Engineer skill set. When activated, the 12 pillar skills become available for day-to-day vibe coding and production work.

## The 12 Pillars (Activated)

| # | Skill | Core Capability |
|---|-------|-----------------|
| 1 | python-automation-skill | CLI tools, file watchers, bots, cron pipelines |
| 2 | git-github-skill | Branching, PRs, CI/CD, GitFlow, agent-friendly commits |
| 3 | sql-databases-skill | Postgres + pgvector, indexing, RAG-ready queries |
| 4 | scikit-learn-ml-skill | Full ML pipelines, feature engineering, evaluation |
| 5 | pytorch-nn-skill | Backprop, optimizers, .pt export, transfer learning |
| 6 | llms-api-skill | OpenAI / Anthropic / Grok / Gemini / Mistral clients |
| 7 | prompt-context-engineering-skill | Few-shot, CoT, ReAct, JSON mode, Pydantic |
| 8 | embeddings-vector-skill | sentence-transformers, Chroma / FAISS / pgvector |
| 9 | rag-knowledge-skill | Full RAG + reranking + RAGAS / DeepEval |
| 10 | ai-agents-tools-mcp-skill | LangGraph / CrewAI / AutoGen, tool calling, MCP |
| 11 | ai-eval-monitoring-skill | LLM-as-Judge, LangSmith, continuous eval |
| 12 | docker-aws-deployment-skill | Docker + ECS / EKS / SageMaker / Bedrock |

## When to Use
- User asks for 2027 AI Engineer skills / roadmap / pillars
- "Activate the 2027 set" or "pull the full roadmap"
- Any task that spans multiple pillars (e.g. "build production RAG agent with evals and deploy")

## Workflow
1. Confirm the requested pillars (or activate all).
2. Load the corresponding SKILL.md files.
3. Apply vibe-security-skill audit before any production code or secrets handling.
4. Prefer surgical changes and Karpathy simplicity.
5. Update ACTIVATED_POWERS.md and SOURCES.md when new pillars are added.

## Standing Rules
- Always run vibe-security audit on new skill code.
- Keep one skills centre: `skills/<name>/SKILL.md`
- Do not vendor large upstream trees; create thin, focused SKILL.md wrappers or original content.
- Prefer free-token / FreeLLMAPI paths where possible.

## Status
**Activated 2026-12-27** — all 12 pillars ready.
