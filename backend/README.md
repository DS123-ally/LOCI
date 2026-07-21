# Loci Backend

FastAPI backend for the local-first Loci coding agent.

## Run

```bash
cd backend
py -3.11 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

The service exposes:

- `POST /api/sessions`
- `POST /api/sessions/{session_id}/messages`
- `GET /api/sessions/{session_id}/events`
- `GET /api/sessions/{session_id}/files`
- `GET /api/sessions/{session_id}/files/{path}`

## Agent Runtime

The first agent phase uses:

- `langchain-core` for prompt assembly
- `langgraph` for the agent state graph
- direct local HTTP calls to Ollama at `http://localhost:11434`

The graph now runs:

```text
planning -> generating -> testing -> fixing -> testing -> done
                                      \-> blocked after 3 failed repairs
```

Generated files are written inside the session workspace, checked with lightweight
static checks and safe allowlisted commands, then repaired through Ollama when a
check fails.

Install/pull the local model before running real tasks:

```bash
ollama pull gemma4:e4b
ollama pull gemma4:e2b
```

Session workspaces are stored in `backend/sessions/` and are ignored by git.
