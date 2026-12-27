---
name: ai-agents-tools-mcp-skill
description: "AI agents with tools and MCP: LangGraph, CrewAI, AutoGen patterns, tool calling, Model Context Protocol servers, multi-agent orchestration. Use for: agent, langgraph, crewai, mcp, tool calling, multi-agent."
version: 1.0.0
author: josephithomas / jit
license: MIT
compatibility: Grok agent; Claude Code; any agent harness
metadata:
  grok:
    tags: [agents, langgraph, crewai, mcp, tools]
    related_skills: [llms-api-skill, prompt-context-engineering-skill, ai-eval-monitoring-skill]
---

# AI Agents, Tools & MCP Skill

## When to Use
- Building autonomous or semi-autonomous agents that call tools or other agents
- Integrating Model Context Protocol (MCP) servers

## Patterns
1. **Single agent + tools**: define clear tool schemas, force tool use when needed
2. **LangGraph**: state machines with cycles for ReAct-style loops
3. **CrewAI / multi-agent**: role-based crews with explicit handoffs
4. **MCP**: expose tools/resources as MCP servers so any compatible client can use them

## Tool Design Rules
- Tools must be idempotent where possible
- Return structured results (Pydantic / JSON)
- Fail loudly with actionable messages
- Rate-limit and timeout every external call

## MCP Notes
- Prefer official or well-audited MCP servers
- Never expose secrets through MCP resources
- Audit new MCP servers with vibe-security-skill

## Gotchas
- Unbounded agent loops → always set max steps / tokens
- Tool result size can explode context — summarize when large
