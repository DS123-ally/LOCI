# Loci

Loci is a local-first coding agent powered by Gemma through Ollama. A Next.js
dashboard sends tasks to a FastAPI backend, while a LangGraph workflow plans,
generates files, tests them, and attempts repairs inside isolated session
workspaces.

## Prerequisites

- Python 3.11
- Node.js 20 or newer
- npm
- Ollama

Install the local models once:

```powershell
ollama pull gemma4:e4b
ollama pull qwen2.5-coder:1.5b
```

By default, Loci uses `gemma4:e4b` for every phase. For faster bug-fixing loops,
set a smaller coding model for planning and repair while keeping E4B for full
file generation:

```powershell
$env:LOCI_FAST_MODEL="qwen2.5-coder:1.5b"
```

You can also tune each phase separately:

```powershell
$env:LOCI_PLANNER_MODEL="qwen2.5-coder:1.5b"
$env:LOCI_GENERATOR_MODEL="gemma4:e4b"
$env:LOCI_REPAIR_MODEL="qwen2.5-coder:1.5b"
```

To use Mistral AI instead of Ollama, set the provider, model, and API key before
starting the backend:

```powershell
$env:LOCI_LLM_PROVIDER="mistral"
$env:LOCI_MODEL="mistral-large-latest"
$env:MISTRAL_API_KEY="your-mistral-api-key"
```

For automatic two-model routing, set a general chat model and a coding model:

```powershell
$env:LOCI_CHAT_MODEL="mistral-large-latest"
$env:LOCI_CODE_MODEL="codestral-latest"
```

Loci routes explanatory questions and normal conversation to `LOCI_CHAT_MODEL`.
Build, generate, debug, fix, and refactor tasks route to `LOCI_CODE_MODEL`.
You can still tune each task phase separately with `LOCI_PLANNER_MODEL`,
`LOCI_GENERATOR_MODEL`, and `LOCI_REPAIR_MODEL`; those phase-specific settings
override `LOCI_CODE_MODEL`.

Loci is tuned to keep Ollama models loaded for 30 minutes, use a 4096-token
context, and allow up to 10 minutes for longer code generation. On GPUs with
less VRAM than the selected model size, the first response can take several
minutes because Ollama must offload part of the model to system memory.

## First-time setup

Backend:

```powershell
cd C:\LOCI-AI\LOCI\backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Frontend:

```powershell
cd C:\LOCI-AI\LOCI\frontend
npm install
```

## Run Loci

Open three VS Code terminals.

Terminal 1:

```powershell
ollama serve
```

Terminal 2:

```powershell
cd C:\LOCI-AI\LOCI\backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000
```

Terminal 3:

```powershell
cd C:\LOCI-AI\LOCI\frontend
npm.cmd run dev
```

Open http://localhost:3000/dashboard. The backend health endpoint is available
at http://localhost:8000/health.

## Authentication

The dashboard is protected by a local signed-cookie login.

Default development credentials:

```text
username: admin
password: loci-local
```

Set your own credentials before starting the backend:

```powershell
$env:LOCI_AUTH_USERNAME="dinesh"
$env:LOCI_AUTH_PASSWORD="choose-a-local-password"
$env:LOCI_AUTH_SECRET="use-a-long-random-local-secret"
```

You can also create local users from the dashboard sign-up tab. Signed-up users
are stored in `backend/auth_users.json` with hashed passwords.

## Demo prompts

Start with:

```text
Build a polished Tic Tac Toe game using HTML, CSS, and JavaScript. Include a reset button, win detection, a turn indicator, and responsive mobile layout.
```

Then try a follow-up:

```text
Change the game to use player names and add a score counter.
```

Generated HTML can be previewed inside the artifact panel or opened in a new
browser tab. Generated code is also shown as fenced code blocks in the chat.

## Verification

```powershell
cd C:\LOCI-AI\LOCI\backend
.\.venv\Scripts\Activate.ps1
pytest
```

```powershell
cd C:\LOCI-AI\LOCI\frontend
npm.cmd run lint
npm.cmd run build
```

## Troubleshooting

- `Ollama is not running`: run `ollama serve` and keep that terminal open.
- `Model is not available`: run `ollama pull gemma4:e4b`. If you enabled a fast
  phase model, also run `ollama pull qwen2.5-coder:1.5b`.
- E4B exceeds the generation timeout: keep Ollama running and retry once after
  the model is warm. To allow more time, set
  `$env:LOCI_OLLAMA_TIMEOUT_SECONDS="900"` before starting the backend.
- `Python 3.14 is not compatible`: install Python 3.11, remove
  `backend\.venv`, recreate it with `py -3.11 -m venv .venv`, then reinstall
  `requirements.txt`.
- E4B runs out of memory: close GPU-heavy applications, restart Ollama, and
  retry. You can also set `$env:LOCI_OLLAMA_NUM_CTX="3072"` before starting the
  backend while continuing to use E4B.
- PowerShell blocks `npm.ps1`: use `npm.cmd` instead of `npm`.
- Port 3000 or 8000 is occupied: stop the existing process or choose another
  port and set `NEXT_PUBLIC_LOCI_BACKEND_URL` for the frontend.

Session data is stored under `backend/sessions/` and is excluded from Git.
