import Link from "next/link";
import { LociShell } from "../components/loci-shell";

const logNotes = [
  "Dashboard receives live status, log, agent_message, code_output, and error events.",
  "Backend persists events in backend/sessions/{session_id}/events.jsonl.",
  "Generated artifacts are tracked in artifacts.json per session.",
];

export default function SystemLogsPage() {
  return (
    <LociShell rightLabel="LOGS" title="LOCI - SYSTEM LOGS">
      <section className="grid min-h-0 grid-rows-[auto_minmax(0,1fr)] bg-[#f5f2eb] p-4">
        <div className="border-2 border-black bg-yellow-300 p-4">
          <h1 className="text-2xl font-black uppercase">System Logs</h1>
          <p className="mt-2 text-xs font-black uppercase">
            Live task logs stream on the dashboard during each session.
          </p>
        </div>

        <div className="mt-4 border-2 border-black bg-black p-4 text-xs font-black uppercase leading-6 text-yellow-300">
          {logNotes.map((note) => (
            <p key={note}>{note}</p>
          ))}
          <Link
            className="mt-4 inline-block border-2 border-black bg-yellow-300 px-3 py-2 text-black"
            href="/dashboard"
          >
            Open Dashboard Logs
          </Link>
        </div>
      </section>
    </LociShell>
  );
}

