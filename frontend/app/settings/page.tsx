import { LociShell } from "../components/loci-shell";

const settings = [
  ["Backend URL", "NEXT_PUBLIC_LOCI_BACKEND_URL or http://localhost:8000"],
  ["Model", "gemma4:e4b"],
  ["Fallback", "gemma4:e2b"],
  ["Workspace", "backend/sessions/{session_id}/workspace"],
];

export default function SettingsPage() {
  return (
    <LociShell rightLabel="SETTINGS" title="LOCI - SETTINGS">
      <section className="bg-[#f5f2eb] p-4">
        <h1 className="border-2 border-black bg-yellow-300 p-4 text-2xl font-black uppercase">
          Settings
        </h1>
        <div className="mt-4 grid gap-3">
          {settings.map(([name, value]) => (
            <div
              className="grid gap-2 border-2 border-black bg-white p-4 text-xs font-black uppercase md:grid-cols-[180px_1fr]"
              key={name}
            >
              <span>{name}</span>
              <span>{value}</span>
            </div>
          ))}
        </div>
      </section>
    </LociShell>
  );
}

