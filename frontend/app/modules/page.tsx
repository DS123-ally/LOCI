import { LociShell } from "../components/loci-shell";

const modules = [
  ["FastAPI Backend", "Sessions, SSE, artifact preview, workspace file reads"],
  ["LangGraph Orchestrator", "Planning, generation, testing, fixing, blocked states"],
  ["Ollama Runtime", "Local Gemma 4 E4B with E2B fallback"],
  ["Command Runner", "Workspace-scoped allowlisted checks and repair signals"],
];

export default function ModulesPage() {
  return (
    <LociShell rightLabel="MODULES" title="LOCI - MODULES">
      <section className="bg-[#f5f2eb] p-4">
        <div className="border-2 border-black bg-yellow-300 p-4">
          <h1 className="text-2xl font-black uppercase">Runtime Modules</h1>
          <p className="mt-2 text-xs font-black uppercase">
            Local components active in the Loci coding agent.
          </p>
        </div>

        <div className="mt-4 grid gap-3 md:grid-cols-2">
          {modules.map(([name, detail]) => (
            <article className="border-2 border-black bg-white p-4" key={name}>
              <h2 className="text-sm font-black uppercase">{name}</h2>
              <p className="mt-3 text-xs font-black uppercase leading-5">{detail}</p>
            </article>
          ))}
        </div>
      </section>
    </LociShell>
  );
}

