"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

type AgentStatus =
  | "idle"
  | "clarifying"
  | "planning"
  | "generating"
  | "testing"
  | "fixing"
  | "done"
  | "blocked"
  | "error";

type Message = {
  id: number;
  role: "user" | "agent";
  content: string;
};

type AgentEvent = {
  type: "status" | "log" | "agent_message" | "code_output" | "error";
  message?: string;
  value?: AgentStatus;
  path?: string;
  content?: string;
};

type Artifact = {
  path: string;
  content: string;
};

type ArtifactMode = "preview" | "code";

const backendUrl =
  process.env.NEXT_PUBLIC_LOCI_BACKEND_URL ?? "http://localhost:8000";

const menuItems = [
  { label: "Dashboard", href: "/dashboard" },
  { label: "Modules", href: "/modules" },
  { label: "Prompt Core", href: "/prompt-core" },
  { label: "System Logs", href: "/system-logs" },
];
const bottomItems = [
  { label: "Settings", href: "/settings" },
  { label: "Docs", href: "/docs" },
];

const quickActions = [
  {
    label: "Build a Simple Game",
    prompt: "Build a simple browser game using HTML, CSS, and JavaScript.",
  },
  {
    label: "Python Evaluation",
    prompt: "Create a Python script that evaluates a dataset and prints insights.",
  },
  {
    label: "Analyze Data",
    prompt: "Analyze a CSV dataset and summarize key trends.",
  },
  {
    label: "Rest API",
    prompt: "Build a FastAPI REST API with basic CRUD endpoints.",
  },
];

const statusItems: AgentStatus[] = ["generating", "testing", "fixing"];

function encodeFilePath(path: string) {
  return path.split("/").map(encodeURIComponent).join("/");
}

function extensionToLanguage(path: string) {
  const extension = path.split(".").pop()?.toLowerCase();
  if (extension === "html") {
    return "html";
  }
  if (extension === "css") {
    return "css";
  }
  if (extension === "js" || extension === "mjs" || extension === "cjs") {
    return "javascript";
  }
  if (extension === "ts" || extension === "tsx") {
    return "typescript";
  }
  if (extension === "py") {
    return "python";
  }
  if (extension === "json") {
    return "json";
  }
  return "text";
}

function buildCodeMessage(path: string, content: string) {
  return `Generated \`${path}\`\n\n\`\`\`${extensionToLanguage(path)}\n${content}\n\`\`\``;
}

function MarkdownMessage({ content }: { content: string }) {
  return (
    <ReactMarkdown
      components={{
        a: ({ children, ...props }) => (
          <a
            {...props}
            className="underline decoration-2 underline-offset-2"
            rel="noreferrer"
            target="_blank"
          >
            {children}
          </a>
        ),
        blockquote: ({ children }) => (
          <blockquote className="my-3 border-l-4 border-yellow-300 pl-3">
            {children}
          </blockquote>
        ),
        code: ({ className, children, ...props }) => {
          const language = /language-([\w-]+)/.exec(className ?? "")?.[1];
          if (!className) {
            return (
              <code {...props} className="border border-current px-1 py-0.5">
                {children}
              </code>
            );
          }

          return (
            <div className="my-3 border-2 border-black bg-black text-yellow-300">
              <div className="border-b-2 border-black bg-yellow-300 px-2 py-1 text-[10px] font-black uppercase text-black">
                {language ?? "text"}
              </div>
              <code
                {...props}
                className="block max-h-72 overflow-auto whitespace-pre p-3 text-xs font-normal leading-5"
              >
                {children}
              </code>
            </div>
          );
        },
        h1: ({ children }) => <h1 className="mb-2 text-lg font-black">{children}</h1>,
        h2: ({ children }) => <h2 className="mb-2 text-base font-black">{children}</h2>,
        h3: ({ children }) => <h3 className="mb-2 text-sm font-black">{children}</h3>,
        ol: ({ children }) => <ol className="my-2 list-decimal space-y-1 pl-5">{children}</ol>,
        p: ({ children }) => <p className="mb-2 last:mb-0">{children}</p>,
        pre: ({ children }) => <>{children}</>,
        table: ({ children }) => (
          <div className="my-3 overflow-auto border-2 border-black">
            <table className="w-full border-collapse text-left">{children}</table>
          </div>
        ),
        td: ({ children }) => <td className="border border-black p-2">{children}</td>,
        th: ({ children }) => (
          <th className="border border-black bg-yellow-300 p-2 text-black">{children}</th>
        ),
        ul: ({ children }) => <ul className="my-2 list-disc space-y-1 pl-5">{children}</ul>,
      }}
      remarkPlugins={[remarkGfm]}
    >
      {content}
    </ReactMarkdown>
  );
}

export default function DashboardPage() {
  const messageId = useRef(1);
  const eventSourceRef = useRef<EventSource | null>(null);
  const seenAgentEventsRef = useRef(new Set<string>());
  const seenEventIdsRef = useRef(new Set<string>());
  const [sessionId, setSessionId] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [logs, setLogs] = useState<string[]>([]);
  const [artifacts, setArtifacts] = useState<Artifact[]>([]);
  const [selectedPath, setSelectedPath] = useState("");
  const [artifactMode, setArtifactMode] = useState<ArtifactMode>("preview");
  const [status, setStatus] = useState<AgentStatus>("idle");
  const [model] = useState("gemma4:e4b");

  const activeArtifact = useMemo(
    () => artifacts.find((artifact) => artifact.path === selectedPath),
    [artifacts, selectedPath],
  );
  const isRunning = ["planning", "generating", "testing", "fixing"].includes(status);
  const canPreview = activeArtifact?.path.toLowerCase().endsWith(".html") ?? false;
  const previewUrl =
    sessionId && canPreview && activeArtifact
      ? `${backendUrl}/api/sessions/${sessionId}/preview/${encodeFilePath(
          activeArtifact.path,
        )}`
      : "";
  const openArtifactUrl =
    sessionId && activeArtifact
      ? `${backendUrl}/api/sessions/${sessionId}/preview/${encodeFilePath(
          activeArtifact.path,
        )}`
      : "";

  function selectArtifact(path: string) {
    setSelectedPath(path);
    setArtifactMode(path.toLowerCase().endsWith(".html") ? "preview" : "code");
  }

  const handleAgentEvent = useCallback((event: AgentEvent) => {
    if (event.type === "status" && event.value) {
      setStatus(event.value);
      return;
    }

    if (event.type === "log" && event.message) {
      const message = event.message;
      setLogs((current) => [...current, message]);
      return;
    }

    if (event.type === "agent_message" && event.message) {
      const message = event.message;
      const eventKey = `${event.type}:${message}`;
      if (seenAgentEventsRef.current.has(eventKey)) {
        return;
      }
      seenAgentEventsRef.current.add(eventKey);
      setMessages((current) => [
        ...current,
        {
          id: messageId.current++,
          role: "agent",
          content: message,
        },
      ]);
      return;
    }

    if (event.type === "error" && event.message) {
      const message = event.message;
      const eventKey = `${event.type}:${message}`;
      if (seenAgentEventsRef.current.has(eventKey)) {
        return;
      }
      seenAgentEventsRef.current.add(eventKey);
      setMessages((current) => [
        ...current,
        {
          id: messageId.current++,
          role: "agent",
          content: message,
        },
      ]);
      setLogs((current) => [...current, message]);
      return;
    }

    if (event.type === "code_output" && event.path) {
      const artifact = {
        path: event.path,
        content: event.content ?? "",
      };
      const eventKey = `${event.type}:${artifact.path}:${artifact.content}`;
      if (!seenAgentEventsRef.current.has(eventKey)) {
        seenAgentEventsRef.current.add(eventKey);
        setMessages((current) => [
          ...current,
          {
            id: messageId.current++,
            role: "agent",
            content: buildCodeMessage(artifact.path, artifact.content),
          },
        ]);
      }
      setArtifacts((current) => {
        const nextArtifacts = current.filter((item) => item.path !== artifact.path);
        return [...nextArtifacts, artifact].sort((left, right) =>
          left.path.localeCompare(right.path),
        );
      });
      setSelectedPath((current) => current || artifact.path);
      if (artifact.path.toLowerCase().endsWith(".html")) {
        setArtifactMode("preview");
      }
    }
  }, []);

  useEffect(() => {
    let cancelled = false;

    async function createSession() {
      try {
        const response = await fetch(`${backendUrl}/api/sessions`, {
          method: "POST",
        });
        const data = (await response.json()) as {
          session_id?: string;
          detail?: string;
        };

        if (!response.ok || !data.session_id) {
          throw new Error(data.detail ?? "Could not create backend session.");
        }

        if (cancelled) {
          return;
        }

        setSessionId(data.session_id);
        setLogs([`session created: ${data.session_id}`]);
        connectEvents(data.session_id);
      } catch (error) {
        const message = error instanceof Error ? error.message : String(error);
        setStatus("error");
        setLogs([`backend connection failed: ${message}`]);
      }
    }

    function connectEvents(nextSessionId: string) {
      eventSourceRef.current?.close();
      const source = new EventSource(
        `${backendUrl}/api/sessions/${nextSessionId}/events`,
      );
      eventSourceRef.current = source;

      source.onmessage = (event) => {
        if (event.lastEventId) {
          if (seenEventIdsRef.current.has(event.lastEventId)) {
            return;
          }
          seenEventIdsRef.current.add(event.lastEventId);
        }
        const data = JSON.parse(event.data) as AgentEvent;
        handleAgentEvent(data);
      };
      source.onerror = () => {
        setLogs((current) => [...current, "event stream disconnected"]);
      };
    }

    createSession();

    return () => {
      cancelled = true;
      eventSourceRef.current?.close();
    };
  }, [handleAgentEvent]);

  async function sendQuery(query: string) {
    const cleanQuery = query.trim();

    if (!cleanQuery || isRunning || !sessionId) {
      return;
    }

    setMessages((current) => [
      ...current,
      {
        id: messageId.current++,
        role: "user",
        content: cleanQuery,
      },
    ]);
    setInput("");
    setArtifacts([]);
    setSelectedPath("");
    setArtifactMode("preview");
    seenAgentEventsRef.current.clear();
    setStatus("planning");
    setLogs((current) => [...current, `query accepted: ${cleanQuery}`]);

    try {
      const response = await fetch(
        `${backendUrl}/api/sessions/${sessionId}/messages`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ message: cleanQuery }),
        },
      );
      const data = (await response.json().catch(() => null)) as {
        detail?: string;
      } | null;

      if (!response.ok) {
        throw new Error(data?.detail ?? "Backend rejected the message.");
      }
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      setStatus("error");
      setLogs((current) => [...current, `send failed: ${message}`]);
      setMessages((current) => [
        ...current,
        {
          id: messageId.current++,
          role: "agent",
          content: `Cannot reach Loci backend.\n${message}`,
        },
      ]);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void sendQuery(input);
  }

  return (
    <main className="min-h-screen bg-[#f5f2eb] font-mono text-black">
      <div className="grid min-h-screen grid-cols-[150px_minmax(0,1fr)_340px] grid-rows-[40px_minmax(0,1fr)]">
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
              <Link className="flex items-center gap-2" href={item.href} key={item.label}>
                <span className="h-2 w-2 border-2 border-black bg-white" />
                {item.label}
              </Link>
            ))}
          </nav>

          <div className="mt-auto grid gap-3 border-t-2 border-black p-3 text-xs font-black uppercase">
            {bottomItems.map((item) => (
              <Link className="flex items-center gap-2" href={item.href} key={item.label}>
                <span className="h-2 w-2 border-2 border-black bg-white" />
                {item.label}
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
            <span>{sessionId || "NO SESSION"}</span>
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
              Ask a task. Loci streams artifacts from the FastAPI agent.
            </p>
          </div>

          <div className="min-h-0 space-y-4 overflow-auto border-2 border-black bg-[#f5f2eb] p-4">
            {messages.length === 0 ? (
              <div className="border-2 border-black bg-white p-3 text-xs font-black uppercase leading-5">
                Start a session by sending a query.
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
                  <MarkdownMessage content={message.content} />
                </div>
              ))
            )}
          </div>

          <div className="mt-3 flex flex-wrap gap-2">
            {quickActions.map((action) => (
              <button
                className="border-2 border-black bg-white px-3 py-2 text-xs font-black uppercase hover:bg-yellow-300 disabled:bg-[#f5f2eb]"
                disabled={isRunning || !sessionId}
                key={action.label}
                onClick={() => void sendQuery(action.prompt)}
                type="button"
              >
                {action.label}
              </button>
            ))}
          </div>

          <form
            className="mt-3 grid grid-cols-[minmax(0,1fr)_64px] border-2 border-black bg-white"
            onSubmit={handleSubmit}
          >
            <input
              className="bg-white px-3 py-3 text-xs font-black uppercase outline-none"
              disabled={isRunning || !sessionId}
              onChange={(event) => setInput(event.target.value)}
              placeholder="Describe the app you want to generate..."
              type="text"
              value={input}
            />
            <button
              className="border-l-2 border-black bg-black text-xs font-black uppercase text-white disabled:bg-white disabled:text-black"
              disabled={isRunning || !sessionId}
              type="submit"
            >
              {isRunning ? "Wait" : "Send"}
            </button>
          </form>
        </section>

        <aside className="grid min-h-0 grid-rows-[auto_minmax(0,1fr)_minmax(180px,260px)] gap-3 border-l-2 border-black bg-[#f5f2eb] p-3">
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
                      status === item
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

          <section className="grid min-h-0 grid-rows-[auto_auto_auto_minmax(0,1fr)] border-2 border-black bg-white p-3">
            <div className="flex items-center justify-between border-b-2 border-black pb-2">
              <h2 className="text-xs font-black uppercase">Artifacts</h2>
              {openArtifactUrl ? (
                <a
                  className="border-2 border-black bg-yellow-300 px-2 py-1 text-[10px] font-black uppercase text-black"
                  href={openArtifactUrl}
                  rel="noreferrer"
                  target="_blank"
                >
                  Open
                </a>
              ) : null}
            </div>
            <div className="mt-3 flex flex-wrap gap-2">
              {artifacts.length === 0 ? (
                <span className="text-xs font-black uppercase">No artifacts yet</span>
              ) : (
                artifacts.map((artifact) => (
                  <button
                    className={
                      selectedPath === artifact.path
                        ? "border-2 border-black bg-yellow-300 px-2 py-1 text-xs font-black uppercase"
                        : "border-2 border-black bg-white px-2 py-1 text-xs font-black uppercase hover:bg-yellow-300"
                    }
                    key={artifact.path}
                    onClick={() => selectArtifact(artifact.path)}
                    type="button"
                  >
                    {artifact.path}
                  </button>
                ))
              )}
            </div>
            <div
              aria-label="Artifact view"
              className="mt-3 grid grid-cols-2 border-2 border-black text-xs font-black uppercase"
              role="tablist"
            >
              <button
                aria-selected={canPreview && artifactMode === "preview"}
                className={
                  canPreview && artifactMode === "preview"
                    ? "bg-yellow-300 px-2 py-2"
                    : "bg-white px-2 py-2 hover:bg-yellow-300"
                }
                disabled={!canPreview}
                onClick={() => setArtifactMode("preview")}
                role="tab"
                type="button"
              >
                Preview
              </button>
              <button
                aria-selected={Boolean(activeArtifact) && artifactMode === "code"}
                className={
                  activeArtifact && artifactMode === "code"
                    ? "border-l-2 border-black bg-yellow-300 px-2 py-2"
                    : "border-l-2 border-black bg-white px-2 py-2 hover:bg-yellow-300"
                }
                disabled={!activeArtifact}
                onClick={() => setArtifactMode("code")}
                role="tab"
                type="button"
              >
                Code
              </button>
            </div>
            <div className="mt-3 min-h-0 border-2 border-black bg-[#f5f2eb]">
              {artifactMode === "preview" && previewUrl ? (
                <iframe
                  className="h-full min-h-[320px] w-full bg-white"
                  key={previewUrl}
                  sandbox="allow-scripts allow-forms"
                  src={previewUrl}
                  title={`Preview ${activeArtifact?.path}`}
                />
              ) : (
                <pre className="h-full min-h-[320px] overflow-auto whitespace-pre-wrap p-3 text-xs font-black leading-5">
                  {activeArtifact?.content ||
                    "Select an artifact. HTML files can be previewed and opened in the browser."}
                </pre>
              )}
            </div>
          </section>

          <section className="min-h-0 border-2 border-black bg-black p-3">
            <h2 className="border-b-2 border-black pb-2 text-xs font-black uppercase text-white">
              Logs
            </h2>
            <div className="mt-3 max-h-48 overflow-auto text-xs font-black uppercase leading-6 text-yellow-300">
              {logs.length === 0 ? (
                <p>Awaiting backend session</p>
              ) : (
                logs.map((log, index) => <p key={`${log}-${index}`}>{log}</p>)
              )}
            </div>
          </section>
        </aside>
      </div>
    </main>
  );
}
