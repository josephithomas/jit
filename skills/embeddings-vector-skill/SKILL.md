---
name: embeddings-vector-skill
description: "Embeddings and vector stores: sentence-transformers, OpenAI/Gemini embeddings, Chroma, FAISS, pgvector. Chunking strategies and similarity search. Use for: embeddings, vector store, chroma, faiss, sentence-transformers."
version: 1.0.0
author: josephithomas / jit
license: MIT
compatibility: Grok agent; Python environments
metadata:
  grok:
    tags: [embeddings, vector, chroma, faiss, pgvector]
    related_skills: [sql-databases-skill, rag-knowledge-skill]
---

# Embeddings & Vector Skill

## When to Use
- Creating embeddings, choosing chunk sizes, building or querying vector indexes

## Recommended Stack (2027)
- Local / free: sentence-transformers (all-MiniLM, bge, e5 family)
- Hosted: OpenAI text-embedding-3, Gemini, Voyage
- Stores: pgvector (production), Chroma (local/dev), FAISS (high-throughput)

## Chunking Rules of Thumb
- 300–800 tokens for most RAG
- Overlap 10–20%
- Keep metadata (source, page, section) with every chunk

## Similarity
- Cosine for most embedding models
- Always normalize if the model expects it

## Gotchas
- Embedding model and dimension must be fixed for the life of the index
- Re-embed when the model changes
