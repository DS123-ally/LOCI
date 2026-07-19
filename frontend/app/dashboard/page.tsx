"use client";

import Link from "next/link";
import { FormEvent, useMemo, useRef, useState } from "react";

type Message = {
  id: number;
  role: "user" | "agent";
  content: string;
};

type AgentResponse = {
  reply?: string;
  codeOutput?: string;
  logs?: string[];
  model?: string;
  error?: string;
  details?: string;
  setup?: string;
};

const menuItems = ["Dashboard", "Modules", "Prompt Core", "System Logs"];
const bottomItems = ["Settings", "Docs"];

const quickActions = [
  "Build a Simple Game",
  "Python Evaluation",
  "Analyze Data",
  "Rest API",
];

const statusItems = ["Generating", "Testing", "Fixing"];

export default function DashboardPage() {
  const messageId = useRef(1);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [logs, setLogs] = useState<string[]>([]);
  const [codeOutput, setCodeOutput] = useState("");
  const [status, setStatus] = useState<"Idle" | "Generating" | "Done" | "Error">(
    "Idle",
  );
  const [model, setModel] = useState("gemma4:e4b");

  const activeStatus = useMemo(() => status.toLowerCase(), [status]);

  async function sendQuery(query: string) {
    const cleanQuery = query.trim();

    if (!cleanQuery || status === "Generating") {
      return;
    }

    const userMessage: Message = {
      id: messageId.current++,
      role: "user",
      content: cleanQuery,
    };

    setMessages((current) => [...current, userMessage]);
    setInput("");
    setCodeOutput("");
    setStatus("Generating");
    setLogs([
      `query accepted: ${cleanQuery}`,
      "sending request to local ollama runtime",
    ]);

    try {
      const response = await fetch("/api/agent", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ message: cleanQuery }),
      });
      const data = (await response.json()) as AgentResponse;

      if (!response.ok || data.error) {
        const details = [data.error, data.details, data.setup]
          .filter(Boolean)
          .join("\n");

        setMessages((current) => [
          ...current,
          {
            id: messageId.current++,
            role: "agent",
            content: details,
          },
        ]);
        setLogs((current) => [
          ...current,
          "request failed",
          ...(data.details ? [data.details] : []),
          ...(data.setup ? [`setup: ${data.setup}`] : []),
        ]);
        setStatus("Error");
        return;
      }

      setMessages((current) => [
        ...current,
        {
          id: messageId.current++,
          role: "agent",
          content: data.reply ?? "",
        },
      ]);
      setCodeOutput(data.codeOutput ?? "");
      setLogs((current) => [...current, ...(data.logs ?? [])]);
      setModel(data.model ?? model);
      setStatus("Done");
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);

      setMessages((current) => [
        ...current,
        {
          id: messageId.current++,
          role: "agent",
          content: `Cannot reach local agent endpoint.\n${message}`,
        },
      ]);
      setLogs((current) => [...current, "network error", message]);
      setStatus("Error");
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void sendQuery(input);
  }

  return (
    <main className="min-h-screen bg-[#f5f2eb] font-mono text-black">
      <div className="grid min-h-screen grid-cols-[150px_minmax(0,1fr)_260px] grid-rows-[40px_minmax(0,1fr)]">
        <aside className="row-span-2 flex flex-col border-r-2 border-black bg-[#f5f2eb]">
          <div className="border-b-2 border-black p-2">
            <Link
              className="block border-2 border-black bg-yellow-300 px-2 py-2 text-center text-xs font-black uppercase"
              href="/initialising"
            >
              + New Session
            </Link>
          </div>

          <nav className="grid gap-3 p-3 text-xs font-black uppercase">
            {menuItems.map((item) => (
              <Link className="flex items-center gap-2" href="/dashboard" key={item}>
                <span className="h-2 w-2 border-2 border-black bg-white" />
                {item}
              </Link>
            ))}
          </nav>

          <div className="mt-auto grid gap-3 border-t-2 border-black p-3 text-xs font-black uppercase">
            {bottomItems.map((item) => (
              <Link className="flex items-center gap-2" href="/" key={item}>
                <span className="h-2 w-2 border-2 border-black bg-white" />
                {item}
              </Link>
            ))}
          </div>
        </aside>

        <header className="col-span-2 flex items-center justify-between border-b-2 border-black bg-[#f5f2eb] px-4 text-xs font-black uppercase">
          <Link className="flex items-center gap-2" href="/">
            <span className="grid h-5 w-5 place-items-center border-2 border-black bg-yellow-300 text-[10px]">
              L
            </span>
            LOCI - LOCAL AI CODING ASSISTANT
          </Link>

          <div className="flex items-center gap-3">
            <span>SYNC</span>
            <span className="border-2 border-black bg-white px-2 py-1">
              {model}
            </span>
          </div>
        </header>

        <section className="grid min-h-0 grid-rows-[auto_minmax(0,1fr)_auto_auto] bg-[#f5f2eb] p-4">
          <div className="mb-4 text-center">
            <h1 className="text-2xl font-black uppercase">
              What Can I Build For You?
            </h1>
            <p className="mt-2 text-xs font-black uppercase">
              Ask any query. Loci sends it to local Gemma through Ollama.
            </p>
          </div>

          <div className="min-h-0 space-y-4 overflow-auto border-2 border-black bg-[#f5f2eb] p-4">
            {messages.length === 0 ? (
              <div className="border-2 border-black bg-white p-3 text-xs font-black uppercase leading-5">
                No mock data loaded. Send a query to start the local agent.
              </div>
            ) : (
              messages.map((message) => (
                <div
                  className={
                    message.role === "user"
                      ? "ml-auto max-w-[48%] whitespace-pre-wrap border-2 border-black bg-black p-3 text-xs font-black leading-5 text-white"
                      : "max-w-[78%] whitespace-pre-wrap border-2 border-black bg-white p-3 text-xs font-black leading-5"
                  }
                  key={message.id}
                >
                  {message.content}
                </div>
              ))
            )}
          </div>

          <div className="mt-3 flex flex-wrap gap-2">
            {quickActions.map((action) => (
              <button
                className="border-2 border-black bg-white px-3 py-2 text-xs font-black uppercase hover:bg-yellow-300"
                disabled={status === "Generating"}
                key={action}
                onClick={() => void sendQuery(action)}
                type="button"
              >
                {action}
              </button>
            ))}
          </div>

          <form
            className="mt-3 grid grid-cols-[minmax(0,1fr)_64px] border-2 border-black bg-white"
            onSubmit={handleSubmit}
          >
            <input
              className="bg-white px-3 py-3 text-xs font-black uppercase outline-none"
              disabled={status === "Generating"}
              onChange={(event) => setInput(event.target.value)}
              placeholder="Describe the app you want to generate..."
              type="text"
              value={input}
            />
            <button
              className="border-l-2 border-black bg-black text-xs font-black uppercase text-white disabled:bg-white disabled:text-black"
              disabled={status === "Generating"}
              type="submit"
            >
              {status === "Generating" ? "Wait" : "Send"}
            </button>
          </form>
        </section>

        <aside className="grid min-h-0 grid-rows-[auto_minmax(0,1fr)_auto] gap-3 border-l-2 border-black bg-[#f5f2eb] p-3">
          <section className="border-2 border-black bg-[#f5f2eb] p-3">
            <h2 className="border-b-2 border-black pb-2 text-xs font-black uppercase">
              Agent Status
            </h2>
            <div className="mt-3 grid gap-2">
              {statusItems.map((item) => (
                <div
                  className="grid grid-cols-[12px_1fr] items-center gap-2 border-2 border-black bg-white p-2 text-xs font-black uppercase"
                  key={item}
                >
                  <span
                    className={
                      activeStatus === item.toLowerCase()
                        ? "h-2 w-2 border-2 border-black bg-yellow-300"
                        : "h-2 w-2 border-2 border-black bg-white"
                    }
                  />
                  {item}
                </div>
              ))}
              <div className="border-2 border-black bg-yellow-300 p-2 text-xs font-black uppercase">
                Current: {status}
              </div>
            </div>
          </section>

          <section className="min-h-0 border-2 border-black bg-black p-3">
            <h2 className="border-b-2 border-black pb-2 text-xs font-black uppercase text-white">
              Logs
            </h2>
            <div className="mt-3 max-h-48 overflow-auto text-xs font-black uppercase leading-6 text-yellow-300">
              {logs.length === 0 ? (
                <p>Awaiting first query</p>
              ) : (
                logs.map((log, index) => <p key={`${log}-${index}`}>{log}</p>)
              )}
            </div>
          </section>

          <section className="border-2 border-black bg-white p-3">
            <h2 className="border-b-2 border-black pb-2 text-xs font-black uppercase">
              Code Output
            </h2>
            <pre className="mt-3 max-h-56 overflow-auto whitespace-pre-wrap text-xs font-black leading-5">
              {codeOutput || "No output yet."}
            </pre>
          </section>
        </aside>
      </div>
    </main>
  );
}
