"""Retrieval + generation logic."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import List, Optional, Tuple

import httpx
import yaml

from indexer.store import VectorStore
from api.models import Source

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent


def load_config(path: str = "config.yaml") -> dict:
    cfg_path = ROOT / path
    if not cfg_path.exists():
        cfg_path = ROOT / "config.example.yaml"
    with open(cfg_path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_prompt() -> str:
    prompt_path = ROOT / "prompts" / "library_rag.txt"
    return prompt_path.read_text(encoding="utf-8")


class RAGEngine:
    def __init__(self, config: Optional[dict] = None):
        self.cfg = config or load_config()
        idx = self.cfg["indexer"]
        self.store = VectorStore(
            persist_directory=str(ROOT / idx["persist_directory"]),
            collection_name=idx["collection_name"],
            embedding_model=idx["embedding_model"],
        )
        self.prompt_template = load_prompt()
        self.top_k = self.cfg["rag"].get("top_k", 5)
        self.min_score = self.cfg["rag"].get("min_score", 0.25)

    def retrieve(self, query: str) -> Tuple[str, List[Source]]:
        if self.store.count() == 0:
            return "", []

        result = self.store.query(query, top_k=self.top_k)
        docs = result.get("documents", [[]])[0]
        metas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0]

        context_parts = []
        sources: List[Source] = []
        seen_urls = set()

        for doc, meta, dist in zip(docs, metas, distances):
            # Chroma cosine distance → similarity ≈ 1 - distance
            score = max(0.0, 1.0 - float(dist))
            if score < self.min_score:
                continue
            url = meta.get("url", "")
            title = meta.get("title") or url
            context_parts.append(f"[{title}]\n{doc}\n(Source: {url})")
            if url not in seen_urls:
                sources.append(Source(title=title, url=url, score=round(score, 3)))
                seen_urls.add(url)

        context = "\n\n---\n\n".join(context_parts)
        return context, sources

    def _call_llm(self, prompt: str) -> Tuple[str, str]:
        """Try primary then fallbacks. Returns (answer, model_name)."""
        llm_cfg = self.cfg["llm"]
        candidates = [
            {
                "base_url": llm_cfg["base_url"],
                "api_key_env": llm_cfg.get("api_key_env", ""),
                "model": llm_cfg["model"],
            }
        ]
        for fb in llm_cfg.get("fallbacks", []):
            candidates.append(fb)

        last_error = None
        for cand in candidates:
            api_key = ""
            env_name = cand.get("api_key_env") or ""
            if env_name:
                api_key = os.getenv(env_name, "")
            headers = {"Content-Type": "application/json"}
            if api_key:
                headers["Authorization"] = f"Bearer {api_key}"

            payload = {
                "model": cand["model"],
                "messages": [
                    {"role": "system", "content": "You are a helpful library assistant."},
                    {"role": "user", "content": prompt},
                ],
                "temperature": llm_cfg.get("temperature", 0.3),
                "max_tokens": llm_cfg.get("max_tokens", 1024),
            }
            try:
                with httpx.Client(timeout=60.0) as client:
                    resp = client.post(
                        f"{cand['base_url'].rstrip('/')}/chat/completions",
                        headers=headers,
                        json=payload,
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    answer = data["choices"][0]["message"]["content"].strip()
                    return answer, cand["model"]
            except Exception as exc:
                logger.warning("LLM candidate %s failed: %s", cand["model"], exc)
                last_error = exc
                continue

        raise RuntimeError(f"All LLM providers failed. Last error: {last_error}")

    def chat(self, message: str) -> Tuple[str, List[Source], str]:
        context, sources = self.retrieve(message)
        if not context:
            answer = (
                "I don't have enough indexed information yet to answer that. "
                "Please try again after the knowledge base has been built, "
                "or visit https://tituslibrary.weebly.com/ directly."
            )
            return answer, [], "none"

        prompt = self.prompt_template.format(context=context, question=message)
        answer, model = self._call_llm(prompt)
        return answer, sources, model
