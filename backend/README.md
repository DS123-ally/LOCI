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

- `POST /api/auth/login`
- `POST /api/auth/signup`
- `POST /api/auth/logout`
- `GET /api/auth/session`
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

Session and artifact endpoints require a signed auth cookie. Configure
`LOCI_AUTH_USERNAME`, `LOCI_AUTH_PASSWORD`, and `LOCI_AUTH_SECRET` before
starting the backend for anything beyond local development. Dashboard signups
are saved in `backend/auth_users.json` with hashed passwords.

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
```

For faster planning and bug repair, pull a smaller coding model and set
`LOCI_FAST_MODEL` before starting the backend:

```bash
ollama pull qwen2.5-coder:1.5b
set LOCI_FAST_MODEL=qwen2.5-coder:1.5b
```

To route model calls to Mistral AI instead of Ollama, set these variables before
starting the backend:

```powershell
$env:LOCI_LLM_PROVIDER="mistral"
$env:LOCI_MODEL="mistral-large-latest"
$env:MISTRAL_API_KEY="your-mistral-api-key"
```

For automatic two-model routing, add:

```powershell
$env:LOCI_CHAT_MODEL="mistral-large-latest"
$env:LOCI_CODE_MODEL="codestral-latest"
```

Chat and explanation requests use `LOCI_CHAT_MODEL`. Coding tasks use
`LOCI_CODE_MODEL` unless `LOCI_PLANNER_MODEL`, `LOCI_GENERATOR_MODEL`, or
`LOCI_REPAIR_MODEL` is set for that specific phase.

Session workspaces are stored in `backend/sessions/` and are ignored by git.
