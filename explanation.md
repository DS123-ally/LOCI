# Loci Project Explanation

## Overview

Loci is a local-first AI coding agent. It lets a user describe a software task in a Next.js dashboard, sends the request to a FastAPI backend, and uses local Ollama models to plan, generate, test, and repair code inside isolated session workspaces.

The project is designed to run on a developer machine without cloud model calls. Generated artifacts are saved locally, streamed back to the dashboard, and can be previewed directly from the browser.

## High-Level Architecture

```text
User Browser
  |
  | Next.js dashboard on http://localhost:3000
  v
Frontend app
  |
  | Authenticated HTTP requests and Server-Sent Events
  v
FastAPI backend on http://localhost:8000
  |
  | Local HTTP API calls
  v
Ollama on http://localhost:11434
  |
  v
Local model, usually gemma4:e4b

FastAPI backend
  |
  v
backend/sessions/<session_id>/
  |-- messages.json
  |-- events.jsonl
  |-- artifacts.json
  `-- workspace/
      `-- generated files
```

The frontend is responsible for the user interface, session selection, chat input, artifact preview, and timeline display. The backend is responsible for authentication, session persistence, event streaming, safe workspace file access, Ollama integration, and the agent execution graph.

## Technology Stack

| Layer | Technology | Purpose |
| --- | --- | --- |
| Frontend | Next.js, React, TypeScript | Browser dashboard and artifact UI |
| Styling | Tailwind CSS | Utility-based styling |
| Markdown rendering | react-markdown, remark-gfm | Agent messages and generated code blocks |
| Backend | FastAPI, Python 3.11 | Auth, sessions, API, SSE, agent runtime |
| Agent workflow | LangGraph | Planning, generation, testing, repair state graph |
| LLM runtime | Ollama | Local model hosting |
| HTTP client | httpx | Backend-to-Ollama requests |
| Validation/data models | Pydantic | API and event schemas |
| Tests | pytest, frontend lint/build | Backend and frontend verification |

## Repository Layout

```text
LOCI/
|-- README.md
|-- LICENSE
|-- explanation.md
|-- backend/
|   |-- README.md
|   |-- pyproject.toml
|   |-- requirements.txt
|   |-- app/
|   |   |-- main.py
|   |   |-- auth.py
|   |   |-- config.py
|   |   |-- events.py
|   |   |-- models.py
|   |   |-- ollama_client.py
|   |   |-- sessions.py
|   |   `-- agent/
|   |       |-- loop.py
|   |       |-- graph.py
|   |       |-- prompts.py
|   |       |-- intent.py
|   |       |-- file_writer.py
|   |       |-- tester.py
|   |       |-- command_runner.py
|   |       |-- deterministic_repair.py
|   |       `-- workspace.py
|   |-- sessions/
|   `-- tests/
`-- frontend/
    |-- package.json
    |-- next.config.ts
    |-- tsconfig.json
    |-- app/
    |   |-- layout.tsx
    |   |-- page.tsx
    |   |-- dashboard/page.tsx
    |   |-- components/loci-shell.tsx
    |   |-- api/agent/route.ts
    |   |-- docs/page.tsx
    |   |-- settings/page.tsx
    |   |-- modules/page.tsx
    |   |-- prompt-core/page.tsx
    |   `-- system-logs/page.tsx
    `-- public/
```

## Runtime Flow

1. The user opens the dashboard at `http://localhost:3000/dashboard`.
2. The dashboard checks the auth session with `GET /api/auth/session`.
3. After login, the dashboard lists existing sessions with `GET /api/sessions`.
4. If needed, the dashboard creates a new session with `POST /api/sessions`.
5. The user submits a message to `POST /api/sessions/{session_id}/messages`.
6. FastAPI records the user message and starts the agent in a background task.
7. The frontend listens to `GET /api/sessions/{session_id}/events` using Server-Sent Events.
8. The backend streams status, logs, generated code, errors, and completion messages.
9. Generated files are written under `backend/sessions/<session_id>/workspace/`.
10. The artifact panel loads generated files and previews HTML through the backend preview endpoint.

## Backend Architecture

### FastAPI Entry Point

`backend/app/main.py` creates the FastAPI application and wires the main services:

- `SessionManager` for local session and artifact persistence.
- `OllamaClient` for local model calls.
- `AgentLoop` for routing a user message into direct response, chat, or code-generation flow.
- CORS for the local frontend origins.
- Auth-protected session and file APIs.

### Backend API Surface

| Endpoint | Method | Purpose |
| --- | --- | --- |
| `/health` | GET | Backend health check |
| `/api/auth/login` | POST | Sign in and issue auth cookie |
| `/api/auth/signup` | POST | Create local user and issue auth cookie |
| `/api/auth/logout` | POST | Clear auth cookie |
| `/api/auth/session` | GET | Return current auth state |
| `/api/sessions` | POST | Create a new session |
| `/api/sessions` | GET | List sessions |
| `/api/sessions/{session_id}` | GET | Load session detail |
| `/api/sessions/{session_id}/messages` | POST | Accept a user message and start agent run |
| `/api/sessions/{session_id}/events` | GET | Stream session events with SSE |
| `/api/sessions/{session_id}/files` | GET | List generated workspace files |
| `/api/sessions/{session_id}/files/{path}` | GET | Read a generated file as text |
| `/api/sessions/{session_id}/preview/{path}` | GET | Serve generated HTML, CSS, JS, JSON, SVG, or text for preview |

### Authentication

Authentication is local and cookie-based.

- Default username: `admin`
- Default password: `loci-local`
- Cookie name: `loci_auth`
- Local signup users are stored in `backend/auth_users.json`.
- Passwords for signed-up users are hashed.
- Session and artifact endpoints require an authenticated cookie.

Important environment variables:

```powershell
$env:LOCI_AUTH_USERNAME="admin"
$env:LOCI_AUTH_PASSWORD="your-local-password"
$env:LOCI_AUTH_SECRET="long-random-local-secret"
```

### Session Storage

Each session is stored under:

```text
backend/sessions/<session_id>/
```

Each session contains:

| File or folder | Purpose |
| --- | --- |
| `messages.json` | Ordered user and agent messages |
| `events.jsonl` | Append-only stream of agent events |
| `artifacts.json` | Metadata for generated files |
| `workspace/` | Actual generated source files |

Session IDs use the `loc_` prefix. File reads and writes are constrained to the workspace with path validation to block absolute paths and `..` traversal.

### Event Streaming

`backend/app/events.py` implements an append-only JSONL event store. Events are streamed as Server-Sent Events.

The dashboard uses event offsets as SSE IDs, which allows reconnecting from the last observed offset through the `Last-Event-ID` header.

Common event types:

- `status`
- `log`
- `agent_message`
- `code_output`
- `error`

### Ollama Integration

`backend/app/ollama_client.py` calls Ollama at:

```text
http://localhost:11434/api/chat
```

By default, Loci uses:

```text
gemma4:e4b
```

The client supports model selection per phase:

| Setting | Purpose |
| --- | --- |
| `LOCI_MODEL` | Default model |
| `LOCI_FAST_MODEL` | Shared fast model for planning and repair |
| `LOCI_PLANNER_MODEL` | Planning model override |
| `LOCI_GENERATOR_MODEL` | Generation model override |
| `LOCI_REPAIR_MODEL` | Repair model override |

Other useful settings:

| Setting | Default | Purpose |
| --- | --- | --- |
| `LOCI_OLLAMA_TIMEOUT_SECONDS` | `600` | Max model request time |
| `LOCI_OLLAMA_KEEP_ALIVE` | `30m` | Keep model loaded |
| `LOCI_OLLAMA_NUM_CTX` | `4096` | Context size |
| `LOCI_OLLAMA_THINK` | `false` | Ollama think mode |
| `LOCI_PLANNER_NUM_PREDICT` | `512` | Planning output budget |
| `LOCI_GENERATOR_NUM_PREDICT` | `4096` | Generation output budget |
| `LOCI_REPAIR_NUM_PREDICT` | `2048` | Repair output budget |

## Agent Architecture

The agent entry point is `backend/app/agent/loop.py`.

It classifies the incoming message first:

- Direct requests can be answered without a model run.
- Chat requests are sent to Ollama as conversational answers.
- Coding tasks enter the LangGraph generation workflow.

### LangGraph Workflow

The main graph is implemented in `backend/app/agent/graph.py`.

```text
planning
  |
  v
generating
  |
  v
testing
  | passed
  v
done

testing
  | failed, attempts < 3
  v
fixing
  |
  v
testing

testing/fixing
  | failed after 3 attempts
  v
blocked

any phase
  | unrecoverable error
  v
error
```

### Agent Phases

| Phase | Responsibility |
| --- | --- |
| Planning | Ask Ollama for an implementation plan |
| Generating | Ask Ollama for complete file outputs, extract fenced file blocks, and write files |
| Testing | Run static checks and allowlisted commands |
| Fixing | Apply deterministic repairs or ask Ollama for corrected files |
| Done | Emit final success message |
| Blocked | Stop after repeated repair failure |
| Error | Emit unrecoverable failure |

### File Generation

`backend/app/agent/file_writer.py` extracts generated file blocks from model output and writes them into the active session workspace through `SessionManager.write_workspace_file`.

Generated files are also emitted as `code_output` events so the frontend can add them to the artifact list immediately.

### Testing and Repair

`backend/app/agent/tester.py` builds a lightweight test plan based on generated file types:

- HTML files get static offline checks.
- JavaScript files can be checked with `node --check` when no HTML wrapper is present.
- Python files are parsed with `ast` and checked for common entrypoint mistakes.
- Projects with `package.json` and a `build` script can run `npm run build`.

`backend/app/agent/command_runner.py` restricts commands with an allowlist and blocks dangerous fragments.

Allowed command names are configured in `Settings.allowed_commands`:

```text
python, py, node, npm, npx, pip, pytest, uvicorn
```

Known simple Python issues can be repaired deterministically through `deterministic_repair.py`. If deterministic repair does not apply, the agent asks Ollama for corrected file blocks and loops back to testing.

## Frontend Architecture

The frontend is a Next.js app under `frontend/app`.

### Main Dashboard

`frontend/app/dashboard/page.tsx` is the primary application screen. It handles:

- Authentication UI for sign-in and sign-up.
- Session creation and session history.
- Chat composer and quick actions.
- SSE connection to backend events.
- Run timeline.
- Logs panel.
- Generated artifact list.
- Artifact preview and code view.
- Artifact copy, download, and open actions.

The dashboard defaults to this backend URL:

```text
http://localhost:8000
```

It can be overridden with:

```powershell
$env:NEXT_PUBLIC_LOCI_BACKEND_URL="http://localhost:8001"
```

### Shared Shell

`frontend/app/components/loci-shell.tsx` provides the common navigation shell used by secondary pages such as:

- Modules
- Prompt Core
- System Logs
- Settings
- Docs

### Frontend API Route

`frontend/app/api/agent/route.ts` contains a simple Next.js API route that talks directly to Ollama. The main dashboard flow uses the FastAPI backend instead, but this route can be useful for simpler direct local agent calls or future frontend-only experiments.

## Data and State Model

The most important backend models live in `backend/app/models.py`. They describe:

- Auth request and response shapes.
- Session summaries and details.
- Message summaries.
- Artifact summaries and details.
- Agent event payloads.
- File listing responses.

The frontend mirrors these shapes with TypeScript types in the dashboard page.

## Security and Safety Boundaries

Loci is intended for local development, but it still applies several safety controls:

- Auth cookie required for session and artifact access.
- Configurable auth secret for cookie signing.
- Generated files are confined to a per-session workspace.
- Absolute paths and parent-directory traversal are rejected.
- Individual file size is capped at 1 MB.
- Total workspace size is capped at 25 MB.
- Commands are parsed and checked against an allowlist.
- Known dangerous command fragments are blocked.
- HTML preview is served from generated workspace content and iframed by the dashboard.
- Static HTML checks reject external assets so generated apps stay offline-friendly.

## Setup

Install local Ollama models:

```powershell
ollama pull gemma4:e4b
ollama pull qwen2.5-coder:1.5b
```

Backend setup:

```powershell
cd C:\LOCI-AI\LOCI\backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Frontend setup:

```powershell
cd C:\LOCI-AI\LOCI\frontend
npm install
```

Run the system with three terminals:

```powershell
ollama serve
```

```powershell
cd C:\LOCI-AI\LOCI\backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000
```

```powershell
cd C:\LOCI-AI\LOCI\frontend
npm.cmd run dev
```

Open:

```text
http://localhost:3000/dashboard
```

## Verification

Backend tests:

```powershell
cd C:\LOCI-AI\LOCI\backend
.\.venv\Scripts\Activate.ps1
pytest
```

Frontend checks:

```powershell
cd C:\LOCI-AI\LOCI\frontend
npm.cmd run lint
npm.cmd run build
```

## Extension Points

Useful places to extend the project:

| Goal | File or module |
| --- | --- |
| Add a new backend endpoint | `backend/app/main.py` |
| Add API schemas | `backend/app/models.py` |
| Change model settings | `backend/app/config.py` |
| Adjust prompts | `backend/app/agent/prompts.py` |
| Add intent routing | `backend/app/agent/intent.py` |
| Change graph phases | `backend/app/agent/graph.py` |
| Add static checks | `backend/app/agent/tester.py` |
| Allow more safe commands | `backend/app/config.py` and `backend/app/agent/command_runner.py` |
| Improve deterministic repair | `backend/app/agent/deterministic_repair.py` |
| Change dashboard UI | `frontend/app/dashboard/page.tsx` |
| Change shared layout | `frontend/app/components/loci-shell.tsx` |
| Add frontend pages | `frontend/app/<route>/page.tsx` |

## Operational Notes

- Keep Ollama running while the backend is serving requests.
- The first model response can be slow if the model is still loading.
- Use `LOCI_FAST_MODEL` for faster planning and repair loops.
- `backend/sessions/` contains local generated outputs and is excluded from Git.
- If port `3000` or `8000` is already occupied, choose another port and set `NEXT_PUBLIC_LOCI_BACKEND_URL` for the frontend.
- For production-like local use, change the default username, password, and auth secret before starting the backend.

## Summary

Loci is organized as a local AI development workbench. The frontend provides the interactive dashboard, while the backend owns trusted local state, model calls, file generation, checks, repair, and streaming updates. Its core architectural idea is simple: every user request becomes a local session, every coding task runs through a structured graph, and every generated artifact is kept inside a safe workspace that the dashboard can inspect and preview.
