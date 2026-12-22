"""
FastAPI application for the Titus Library Chatbot.

Run:
  uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from api.models import ChatRequest, ChatResponse
from api.rag import RAGEngine, load_config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("api")

ROOT = Path(__file__).resolve().parent.parent
rag_engine: RAGEngine | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global rag_engine
    cfg = load_config()
    rag_engine = RAGEngine(cfg)
    logger.info("RAG engine ready. Vectors in store: %d", rag_engine.store.count())
    yield


app = FastAPI(
    title="Titus Library Chatbot",
    description="RAG assistant for Dr. Juhanon Mar Thoma Memorial Library",
    version="0.1.0",
    lifespan=lifespan,
)

cfg = load_config()
app.add_middleware(
    CORSMiddleware,
    allow_origins=cfg.get("api", {}).get("cors_origins", ["*"]),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve the widget static file
widget_dir = ROOT / "widget"
if widget_dir.exists():
    app.mount("/static", StaticFiles(directory=str(widget_dir)), name="static")


@app.get("/health")
def health():
    count = rag_engine.store.count() if rag_engine else 0
    return {"status": "ok", "vectors": count}


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    if not rag_engine:
        raise HTTPException(503, "Engine not ready")
    try:
        answer, sources, model = rag_engine.chat(req.message.strip())
        return ChatResponse(answer=answer, sources=sources, model_used=model)
    except Exception as exc:
        logger.exception("chat error")
        raise HTTPException(500, f"Generation failed: {exc}") from exc


@app.get("/")
def root():
    """Simple landing page that also serves the widget demo."""
    html = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <title>Titus Library Chatbot</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 720px; margin: 2rem auto; padding: 0 1rem; }
    h1 { color: #1a365d; }
    code { background: #f0f4f8; padding: 2px 6px; border-radius: 4px; }
  </style>
</head>
<body>
  <h1>Titus Library Chatbot</h1>
  <p>API is running. Use <code>POST /chat</code> or embed the widget.</p>
  <p><a href="/health">/health</a> · <a href="/docs">OpenAPI docs</a></p>
  <div id="titus-chat-root"></div>
  <script src="/static/titus-chat.js"></script>
</body>
</html>"""
    from fastapi.responses import HTMLResponse
    return HTMLResponse(html)
