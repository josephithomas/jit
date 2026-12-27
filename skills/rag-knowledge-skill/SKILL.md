---
name: rag-knowledge-skill
description: "Production RAG: retrieval, hybrid search, reranking, context assembly, and evaluation with RAGAS / DeepEval. Use for: RAG, retrieval, rerank, hybrid search, RAGAS."
version: 1.0.0
author: josephithomas / jit
license: MIT
compatibility: Grok agent; Python RAG stacks
metadata:
  grok:
    tags: [rag, retrieval, reranking, ragas, deepeval]
    related_skills: [embeddings-vector-skill, llms-api-skill, ai-eval-monitoring-skill]
---

# RAG Knowledge Skill

## When to Use
- Building or improving retrieval-augmented generation systems

## Production Pipeline
1. Ingest → chunk → embed → store (with metadata)
2. Query → embed → retrieve (vector + optional BM25)
3. Rerank (cross-encoder or LLM)
4. Assemble context with citations
5. Generate with grounded prompt
6. Evaluate (faithfulness, relevance, answer correctness)

## Hybrid Search
- Combine dense (vector) + sparse (BM25 / full-text)
- Reciprocal rank fusion or learned fusion

## Evaluation
- RAGAS or DeepEval for automated scores
- Human spot-checks on hard cases
- Track retrieval hit rate and hallucination rate over time

## Gotchas
- Bad chunking ruins everything downstream
- Always cite sources in the final answer
- Never let the model invent facts outside the retrieved context without flagging
