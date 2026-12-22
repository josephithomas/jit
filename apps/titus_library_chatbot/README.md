# Titus Library Chatbot

Self-hosted RAG chatbot for **Dr. Juhanon Mar Thoma Memorial Library**  
(Titus II Teachers College, Thiruvalla) — https://tituslibrary.weebly.com/

The bot answers from the live website content, keeps its knowledge base  
updated automatically as pages change, and embeds on Weebly with a single  
script tag.

This app lives inside the central hub:  
https://github.com/josephithomas/jit

---

## Purpose

- Meaningful, grounded answers about library rules, services, staff, OPAC,  
  syllabi, question papers, open-access resources, and related tools.
- Automatic knowledge-base refresh (sitemap + content-hash driven).
- Lightweight embeddable widget suitable for Weebly.
- Free-token first (FreeLLMAPI / fallback chain) with optional local Ollama.

---

## Quick Start (local)

```bash
cd apps/titus_library_chatbot

python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate

pip install -r requirements.txt

cp config.example.yaml config.yaml
# Edit config.yaml → set llm.base_url / api_key_env and any model you prefer

# Build the knowledge base (first time = full crawl + embed)
python -m indexer.run --full

# Start the API
uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
```

Open http://localhost:8000 — you will see a simple page with the chat widget.  
API docs: http://localhost:8000/docs

### Chat via curl

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What are the borrowing limits for B.Ed students?"}'
```

---

## Configuration

| Key | Meaning |
|-----|---------|
| `site.base_url` / `sitemap_url` | Source website |
| `llm.base_url` + `api_key_env` | Primary OpenAI-compatible endpoint (FreeLLMAPI recommended) |
| `llm.fallbacks` | Ordered fallback providers (Groq, Ollama, …) |
| `indexer.embedding_model` | Local sentence-transformers model |
| `scheduler.cron` | When to run incremental re-index |

Copy `config.example.yaml` → `config.yaml` and adjust.  
Never commit `config.yaml` or the `data/` folder.

---

## Weebly embed

Add this to any page (HTML embed / footer):

```html
<script>
  window.TITUS_CHAT_API = "https://YOUR-PUBLIC-API-HOST";  // change this
</script>
<script src="https://YOUR-PUBLIC-API-HOST/static/titus-chat.js"></script>
```

A floating chat button will appear in the bottom-right corner.

---

## Project layout

```
titus_library_chatbot/
├── api/           # FastAPI app + RAG engine
├── crawler/       # Sitemap, fetch, trafilatura extraction
├── indexer/       # Chunk → embed → Chroma
├── prompts/       # RAG system prompt
├── scheduler/     # APScheduler incremental jobs
├── widget/        # Embeddable JS widget
├── data/          # (gitignored) Chroma DB + hash cache
├── config.example.yaml
└── requirements.txt
```

---

## Incremental updates

```bash
python -m indexer.run --incremental
```

Only pages whose content hash changed are re-embedded.  
The scheduler can run this automatically every N hours (see `config.yaml`).

---

## Notes

- First full index downloads the embedding model (~80 MB) and crawls the sitemap.
- FreeLLMAPI / Groq / any OpenAI-compatible endpoint works; set the key via environment variable.
- For fully offline use, point the LLM to a local Ollama instance.
