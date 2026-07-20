import { LociShell } from "../components/loci-shell";

const commands = [
  "cd C:\\LOCI-AI\\LOCI\\backend",
  ".\\.venv\\Scripts\\Activate.ps1",
  "uvicorn app.main:app --reload --port 8000",
  "cd C:\\LOCI-AI\\LOCI\\frontend",
  "npm run dev",
];

export default function DocsPage() {
  return (
    <LociShell rightLabel="DOCS" title="LOCI - DOCS">
      <section className="bg-[#f5f2eb] p-4">
        <h1 className="border-2 border-black bg-yellow-300 p-4 text-2xl font-black uppercase">
          Local Test Docs
        </h1>
        <pre className="mt-4 overflow-auto border-2 border-black bg-black p-4 text-xs font-black leading-6 text-yellow-300">
          {commands.join("\n")}
        </pre>
      </section>
    </LociShell>
  );
}

