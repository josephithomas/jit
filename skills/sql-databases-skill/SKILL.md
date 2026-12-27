---
name: sql-databases-skill
description: "Postgres + pgvector for production data and RAG. Indexing, migrations, connection pooling, vector search, hybrid queries. Use for: Postgres, pgvector, SQL, database schema, vector index."
version: 1.0.0
author: josephithomas / jit
license: MIT
compatibility: Grok agent; Python / Node / any SQL client
metadata:
  grok:
    tags: [postgres, pgvector, sql, rag, indexing]
    related_skills: [embeddings-vector-skill, rag-knowledge-skill]
---

# SQL & Databases Skill (Postgres + pgvector)

## When to Use
- Designing schemas, writing migrations, vector search, hybrid BM25 + vector queries
- Any production data layer for AI apps

## Core Practices
1. Use migrations (Alembic / Flyway / raw SQL with versioned files)
2. Connection pooling (asyncpg / psycopg3 pool or PgBouncer)
3. Proper indexes: B-tree for filters, HNSW or IVFFlat for vectors
4. Always parameterize queries — never string-format SQL
5. RLS where multi-tenant

## pgvector Patterns
```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE documents (
  id bigserial PRIMARY KEY,
  content text,
  embedding vector(1536)
);
CREATE INDEX ON documents USING hnsw (embedding vector_cosine_ops);
```

## Hybrid Search
- Combine full-text (tsvector) + vector distance
- Rerank with a cross-encoder or LLM when quality matters

## Security
- Least-privilege DB roles
- No secrets in connection strings committed to git
- Audit with vibe-security-skill

## Gotchas
- Dimension mismatch kills vector ops — lock embedding model + dimension early
- Vacuum and analyze after bulk loads
