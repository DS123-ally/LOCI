import { LociShell } from "../components/loci-shell";

const promptBlocks = [
  ["System", "Local-first autonomous coding agent. No cloud claims. No external APIs unless requested."],
  ["Planner", "Produces compact JSON with summary, assumptions, files, commands, and test strategy."],
  ["Generator", "Outputs complete runnable files with strict file tags."],
  ["Repair", "Outputs only changed files after failing checks, with minimal fixes."],
];

export default function PromptCorePage() {
  return (
    <LociShell rightLabel="PROMPTS" title="LOCI - PROMPT CORE">
      <section className="bg-[#f5f2eb] p-4">
        <h1 className="border-2 border-black bg-yellow-300 p-4 text-2xl font-black uppercase">
          Prompt Core
        </h1>
        <div className="mt-4 grid gap-3">
          {promptBlocks.map(([name, detail]) => (
            <article className="border-2 border-black bg-white p-4" key={name}>
              <h2 className="border-b-2 border-black pb-2 text-sm font-black uppercase">
                {name}
              </h2>
              <p className="mt-3 text-xs font-black uppercase leading-5">{detail}</p>
            </article>
          ))}
        </div>
      </section>
    </LociShell>
  );
}

