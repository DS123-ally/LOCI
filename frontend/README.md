# Loci Frontend

The Next.js dashboard for the local-first Loci coding agent.

## Run

```powershell
npm install
npm.cmd run dev
```

Open [http://localhost:3000/dashboard](http://localhost:3000/dashboard). The
FastAPI backend must be running on `http://localhost:8000`.

Override the backend URL when required:

```powershell
$env:NEXT_PUBLIC_LOCI_BACKEND_URL="http://localhost:8001"
npm.cmd run dev
```

## Verify

```powershell
npm.cmd run lint
npm.cmd run build
```
