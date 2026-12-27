---
name: prompt-context-engineering-skill
description: "Prompt and context engineering: few-shot, chain-of-thought, ReAct, JSON mode, Pydantic validation, system prompts, and context compression. Use for: prompt engineering, few-shot, CoT, ReAct, structured output."
version: 1.0.0
author: josephithomas / jit
license: MIT
compatibility: Grok agent; any LLM harness
metadata:
  grok:
    tags: [prompt, context, few-shot, cot, react, pydantic]
    related_skills: [llms-api-skill, ai-agents-tools-mcp-skill]
---

# Prompt & Context Engineering Skill

## When to Use
- Designing system prompts, few-shot examples, reasoning traces, or structured outputs

## Core Techniques
1. **System prompt**: role + constraints + output format
2. **Few-shot**: 2–5 high-quality examples that cover edge cases
3. **Chain-of-Thought**: "think step by step" or explicit reasoning sections
4. **ReAct**: Thought → Action → Observation loops
5. **Structured**: JSON mode + Pydantic model validation on the client

## Pydantic Pattern
```python
from pydantic import BaseModel
class Answer(BaseModel):
    reasoning: str
    final: str
# then parse LLM JSON into Answer
```

## Context Management
- Prioritize: system > recent user > retrieved docs > history
- Summarize long history when approaching context limit
- Use tool results as observations, not as free-form text when possible

## Gotchas
- Overly long system prompts can hurt more than help
- Always validate structured output; never trust the model blindly
