---
name: llms-api-skill
description: "Unified clients for OpenAI, Anthropic, Grok, Gemini, Mistral and FreeLLMAPI. Streaming, tool calling, structured output, retries and failover. Use for: openai client, anthropic, grok api, llm call, free llm."
version: 1.0.0
author: josephithomas / jit
license: MIT
compatibility: Grok agent; any Python / TypeScript environment
metadata:
  grok:
    tags: [llm, api, openai, anthropic, grok, free-llm]
    related_skills: [prompt-context-engineering-skill, ai-agents-tools-mcp-skill]
---

# LLMs API Skill

## Preferred Order (jit standing)
1. FreeLLMAPI (primary free-token gateway)
2. Grok / xAI
3. Anthropic / OpenAI / Gemini / Mistral as needed

## Patterns
- Always set temperature, max_tokens explicitly
- Prefer structured output (JSON mode or tool/function calling)
- Streaming for long responses
- Exponential backoff + circuit breaker on rate limits
- Log token usage

## Client Skeleton (Python)
```python
from openai import OpenAI  # works with FreeLLMAPI base_url
client = OpenAI(base_url=..., api_key=...)
resp = client.chat.completions.create(
    model="...",
    messages=[...],
    temperature=0.2,
    response_format={"type": "json_object"}
)
```

## Security
- Never hard-code keys
- Prefer short-lived tokens where available
- Audit prompts for injection before production

## Gotchas
- Model names change; keep a config map
- Context length limits still exist — truncate or summarize
