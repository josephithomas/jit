# Titus Library chatbot

The widget searches `knowledge.json` with no server. The API adds AI answers.

## Weebly embed (Embed Code element or footer)

    <script src="https://cdn.jsdelivr.net/gh/josephithomas/jit@main/library_bot/widget.js"></script>

With a hosted API, add `data-api="https://YOUR-HOST"` to the tag. Remove any older chat snippet.
jsDelivr may take some hours to serve a new widget version.

## Index

The GitHub Action re-crawls every 6 hours. Manual: `python -m library_bot.indexer [--dry-run|--force]`,
or run the workflow from the Actions tab.

## API (from the repo root)

    pip install -r library_bot/requirements.txt
    uvicorn library_bot.server:app --host 0.0.0.0 --port 8000

Render free web service: build and start with those two commands (use `--port $PORT`).
Set one of `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `GEMINI_API_KEY`. Optional: `ADMIN_TOKEN`
(enables `POST /recrawl` with header `X-Admin-Token`), `ALLOWED_ORIGINS=https://tituslibrary.weebly.com`.
`/recrawl` updates only the running server until the Action publishes a newer index.
