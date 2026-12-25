# Configuration

Copy `.env.example` to `.env` and fill in only what you need. Restart the app after changing it.

## Choosing an LLM provider
Set `LLM_PROVIDER` to `groq`, `openai`, `ollama` or `none`.

- `groq`: set `GROQ_API_KEY`. The default model is `llama-3.1-8b-instant`; change it with `GROQ_MODEL`.
- `openai`: set `OPENAI_API_KEY` and optionally `OPENAI_MODEL`.
- `ollama`: run Ollama locally and set `OLLAMA_LLM_MODEL`. No key is needed.
- `none`: drafts quote the best-matching documentation.

If the provider's key is missing or the model call fails, the agent falls back to quoting the documentation.

## Choosing an embedding provider
Set `EMBED_PROVIDER` to `local` (default, no download), `minilm`, `openai`, `ollama` or `none`. The ChromaDB index is rebuilt automatically when the provider or the documentation changes.

## Enabling live posting to Reddit
Set `DRY_RUN=false` and provide `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, `REDDIT_USERNAME` and `REDDIT_PASSWORD`. Create the credentials as a "script" app in Reddit's app preferences. Approved replies are then posted for real; sample questions are always simulated.

## Adding your own documentation
Put `.md` or `.txt` files in `data/corpus/`, or upload them in Settings under RAG Configuration. Set `RAG_CORPUS_DIR` to index a different folder.

## Where data is stored
Requests, approvals, edits and the audit log are stored in SQLite at `DATABASE_PATH` (default `data/agent_data.db`). The vector index is stored in `RAG_DB_DIR` (default `rag_db`).
