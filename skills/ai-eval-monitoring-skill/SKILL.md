---
name: ai-eval-monitoring-skill
description: "LLM evaluation and monitoring: LLM-as-Judge, RAGAS, DeepEval, LangSmith / Phoenix / Arize, continuous eval pipelines, regression tests for prompts. Use for: eval, LLM-as-judge, langsmith, monitoring, deepeval."
version: 1.0.0
author: josephithomas / jit
license: MIT
compatibility: Grok agent; any production LLM system
metadata:
  grok:
    tags: [eval, monitoring, langsmith, ragas, deepeval]
    related_skills: [rag-knowledge-skill, ai-agents-tools-mcp-skill]
---

# AI Eval & Monitoring Skill

## When to Use
- Measuring quality of LLM / RAG / agent systems
- Setting up continuous evaluation and regression gates

## Core Practices
1. Define gold / silver datasets early
2. LLM-as-Judge with clear rubrics and few-shot examples
3. Offline evals on every prompt / retrieval change
4. Online monitoring: latency, cost, error rate, user feedback
5. Trace every production call (LangSmith, Phoenix, or equivalent)

## Metrics
- Faithfulness / groundedness
- Answer relevance
- Context precision / recall
- Task success rate (for agents)
- Cost per successful task

## CI Integration
- Fail the build if key metrics regress beyond threshold
- Keep eval datasets versioned

## Gotchas
- LLM judges can be noisy — calibrate with human labels
- Do not optimize only for the judge; keep real user outcomes in the loop
