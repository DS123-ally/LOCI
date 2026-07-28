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
  timestamp?: string;
  phase?: string;
  attempt?: number;
  passed?: boolean;
};

type StoredEvent = {
  offset: number;
  event: AgentEvent;
};

type SessionSummary = {
  session_id: string;
  created_at: string;
  updated_at: string;
  message_count: number;
  artifact_count: number;
  latest_message?: string | null;
  status: AgentStatus;
};

type SessionDetail = SessionSummary & {
  messages: Array<{ role: "user" | "agent"; content: string }>;
  artifacts: Artifact[];
  events: StoredEvent[];
  latest_event_offset: number;
};

type Artifact = {
  path: string;
  size?: number;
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

function formatTime(value?: string) {
  if (!value) {
    return "--:--";
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "--:--";
  }
  return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function formatSessionTime(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "unknown";
  }
  return date.toLocaleString([], {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function compactMessage(value?: string | null) {
  if (!value) {
    return "Empty session";
  }
  return value.replace(/\s+/g, " ").slice(0, 96);
}

function shortEventMessage(event: AgentEvent) {
  if (event.type === "status") {
    return `Status changed to ${event.value}`;
  }
  if (event.type === "code_output") {
    return `Artifact updated: ${event.path}`;
  }
  return event.message ?? event.value ?? "Event received";
}

function fileDepth(path: string) {
  return Math.max(0, path.split("/").length - 1);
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
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [sessionId, setSessionId] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [logs, setLogs] = useState<string[]>([]);
  const [timelineEvents, setTimelineEvents] = useState<StoredEvent[]>([]);
  const [artifacts, setArtifacts] = useState<Artifact[]>([]);
  const [selectedPath, setSelectedPath] = useState("");
  const [artifactMode, setArtifactMode] = useState<ArtifactMode>("preview");
  const [status, setStatus] = useState<AgentStatus>("idle");
  const [model] = useState("gemma4:e4b");
  const [authChecked, setAuthChecked] = useState(false);
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [authUser, setAuthUser] = useState("");
  const [authMode, setAuthMode] = useState<"login" | "signup">("login");
  const [loginUsername, setLoginUsername] = useState("admin");
  const [loginPassword, setLoginPassword] = useState("");
  const [signupPasswordConfirm, setSignupPasswordConfirm] = useState("");
  const [loginError, setLoginError] = useState("");
  const [isLoadingSession, setIsLoadingSession] = useState(true);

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

  const visibleTimeline = useMemo(
    () =>
      timelineEvents.filter(({ event }) =>
        ["status", "log", "error", "code_output"].includes(event.type),
      ),
    [timelineEvents],
  );

  function selectArtifact(path: string) {
    setSelectedPath(path);
    setArtifactMode(path.toLowerCase().endsWith(".html") ? "preview" : "code");
  }

  const refreshSessions = useCallback(async () => {
    const response = await fetch(`${backendUrl}/api/sessions`, {
      credentials: "include",
    });
    const data = (await response.json()) as { sessions?: SessionSummary[]; detail?: string };
    if (!response.ok) {
      throw new Error(data.detail ?? "Could not list sessions.");
    }
    setSessions(data.sessions ?? []);
    return data.sessions ?? [];
  }, []);

  const handleAgentEvent = useCallback(
    (event: AgentEvent) => {
      if (event.type === "status" && event.value) {
        setStatus(event.value);
        void refreshSessions().catch(() => undefined);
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
        void refreshSessions().catch(() => undefined);
      }
    },
    [refreshSessions],
  );

  const connectEvents = useCallback(
    (nextSessionId: string) => {
      eventSourceRef.current?.close();
      const source = new EventSource(`${backendUrl}/api/sessions/${nextSessionId}/events`, {
        withCredentials: true,
      });
      eventSourceRef.current = source;

      source.onmessage = (event) => {
        if (event.lastEventId) {
          if (seenEventIdsRef.current.has(event.lastEventId)) {
            return;
          }
          seenEventIdsRef.current.add(event.lastEventId);
        }
        const data = JSON.parse(event.data) as AgentEvent;
        const offset = event.lastEventId ? Number(event.lastEventId) : Date.now();
        setTimelineEvents((current) => [...current, { offset, event: data }]);
        handleAgentEvent(data);
      };
      source.onerror = () => {
        setLogs((current) => [...current, "event stream disconnected"]);
      };
    },
    [handleAgentEvent],
  );

  const loadSession = useCallback(
    async (nextSessionId: string) => {
      setIsLoadingSession(true);
      try {
        const response = await fetch(`${backendUrl}/api/sessions/${nextSessionId}`, {
          credentials: "include",
        });
        const data = (await response.json()) as SessionDetail & { detail?: string };
        if (!response.ok) {
          throw new Error(data.detail ?? "Could not load session.");
        }

        eventSourceRef.current?.close();
        seenAgentEventsRef.current.clear();
        seenEventIdsRef.current = new Set(data.events.map((item) => String(item.offset)));
        setSessionId(data.session_id);
        setStatus(data.status);
        setMessages(
          data.messages.map((message) => ({
            id: messageId.current++,
            role: message.role,
            content: message.content,
          })),
        );
        setLogs(
          data.events
            .filter((item) => item.event.type === "log" || item.event.type === "error")
            .map((item) => item.event.message ?? shortEventMessage(item.event)),
        );
        setTimelineEvents(data.events);
        setArtifacts(data.artifacts);
        const firstArtifact = data.artifacts[0]?.path ?? "";
        setSelectedPath(firstArtifact);
        setArtifactMode(firstArtifact.toLowerCase().endsWith(".html") ? "preview" : "code");
        connectEvents(data.session_id);
        await refreshSessions();
      } catch (error) {
        const message = error instanceof Error ? error.message : String(error);
        setStatus("error");
        setLogs([`backend connection failed: ${message}`]);
      } finally {
        setIsLoadingSession(false);
      }
    },
    [connectEvents, refreshSessions],
  );

  const createSession = useCallback(async () => {
    setIsLoadingSession(true);
    try {
      const response = await fetch(`${backendUrl}/api/sessions`, {
        credentials: "include",
        method: "POST",
      });
      const data = (await response.json()) as { session_id?: string; detail?: string };

      if (!response.ok || !data.session_id) {
        throw new Error(data.detail ?? "Could not create backend session.");
      }

      await loadSession(data.session_id);
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      setStatus("error");
      setLogs([`backend connection failed: ${message}`]);
      setIsLoadingSession(false);
    }
  }, [loadSession]);

  useEffect(() => {
    let cancelled = false;

    async function boot() {
      try {
        if (new URLSearchParams(window.location.search).get("auth") === "signup") {
          setAuthMode("signup");
          setLoginUsername("");
        }

        const authResponse = await fetch(`${backendUrl}/api/auth/session`, {
          credentials: "include",
        });
        const authData = (await authResponse.json().catch(() => null)) as {
          authenticated?: boolean;
          username?: string | null;
        } | null;
        if (cancelled) {
          return;
        }
        setAuthChecked(true);
        setIsAuthenticated(Boolean(authData?.authenticated));
        setAuthUser(authData?.username ?? "");
        if (!authData?.authenticated) {
          setIsLoadingSession(false);
          return;
        }

        const existingSessions = await refreshSessions();
        if (cancelled) {
          return;
        }
        if (existingSessions[0]) {
          await loadSession(existingSessions[0].session_id);
        } else {
          await createSession();
        }
      } catch (error) {
        const message = error instanceof Error ? error.message : String(error);
        setAuthChecked(true);
        setStatus("error");
        setLogs([`backend connection failed: ${message}`]);
        setIsLoadingSession(false);
      }
    }

    void boot();

    return () => {
      cancelled = true;
      eventSourceRef.current?.close();
    };
  }, [createSession, loadSession, refreshSessions]);

  async function handleLogin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoginError("");
    if (authMode === "signup" && loginPassword !== signupPasswordConfirm) {
      setLoginError("Passwords do not match.");
      return;
    }
    try {
      const response = await fetch(`${backendUrl}/api/auth/${authMode}`, {
        body: JSON.stringify({
          password: loginPassword,
          username: loginUsername,
        }),
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
        },
        method: "POST",
      });
      const data = (await response.json().catch(() => null)) as {
        authenticated?: boolean;
        detail?: string;
        username?: string | null;
      } | null;
      if (!response.ok || !data?.authenticated) {
        throw new Error(data?.detail ?? "Login failed.");
      }

      setIsAuthenticated(true);
      setAuthUser(data.username ?? loginUsername);
      setLoginPassword("");
      setSignupPasswordConfirm("");
      setIsLoadingSession(true);
      const existingSessions = await refreshSessions();
      if (existingSessions[0]) {
        await loadSession(existingSessions[0].session_id);
      } else {
        await createSession();
      }
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      setLoginError(message);
    }
  }

  async function handleLogout() {
    await fetch(`${backendUrl}/api/auth/logout`, {
      credentials: "include",
      method: "POST",
    }).catch(() => undefined);
    eventSourceRef.current?.close();
    setIsAuthenticated(false);
    setAuthUser("");
    setMessages([]);
    setLogs([]);
    setTimelineEvents([]);
    setArtifacts([]);
    setSessionId("");
    setStatus("idle");
  }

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
    seenAgentEventsRef.current.clear();
    setStatus("planning");
    setLogs((current) => [...current, `query accepted: ${cleanQuery}`]);

    try {
      const response = await fetch(`${backendUrl}/api/sessions/${sessionId}/messages`, {
        credentials: "include",
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ message: cleanQuery }),
      });
      const data = (await response.json().catch(() => null)) as {
        detail?: string;
      } | null;

      if (!response.ok) {
        throw new Error(data?.detail ?? "Backend rejected the message.");
      }
      await refreshSessions();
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

  async function copyArtifact() {
    if (!activeArtifact) {
      return;
    }
    await navigator.clipboard.writeText(activeArtifact.content);
    setLogs((current) => [...current, `copied ${activeArtifact.path}`]);
  }

  function downloadArtifact() {
    if (!activeArtifact) {
      return;
    }
    const blob = new Blob([activeArtifact.content], { type: "text/plain" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = activeArtifact.path.split("/").pop() ?? "artifact.txt";
    link.click();
    URL.revokeObjectURL(url);
  }

  if (!authChecked || !isAuthenticated) {
    return (
      <main className="grid h-dvh place-items-center overflow-hidden bg-[#f5f2eb] p-4 font-mono text-black">
        <form
          className="w-full max-w-sm border-2 border-black bg-white p-4"
          onSubmit={handleLogin}
        >
          <div className="mb-4 border-b-2 border-black pb-3">
            <div className="mb-2 flex items-center gap-2 text-xs font-black uppercase">
              <span className="grid h-6 w-6 place-items-center border-2 border-black bg-yellow-300 text-[10px]">
                L
              </span>
              LOCI Authentication
            </div>
            <p className="text-[10px] font-black uppercase leading-4">
              {authMode === "login"
                ? "Sign in to access local sessions, artifacts, and agent runs."
                : "Create a local account for this LOCI backend."}
            </p>
          </div>

          <div className="mb-4 grid grid-cols-2 border-2 border-black text-xs font-black uppercase">
            <button
              className={authMode === "login" ? "bg-yellow-300 px-2 py-2" : "bg-white px-2 py-2"}
              onClick={() => {
                setAuthMode("login");
                setLoginError("");
                setLoginUsername("admin");
              }}
              type="button"
            >
              Sign In
            </button>
            <button
              className={
                authMode === "signup"
                  ? "border-l-2 border-black bg-yellow-300 px-2 py-2"
                  : "border-l-2 border-black bg-white px-2 py-2"
              }
              onClick={() => {
                setAuthMode("signup");
                setLoginError("");
                setLoginUsername("");
              }}
              type="button"
            >
              Sign Up
            </button>
          </div>

          <label className="mb-3 block text-[10px] font-black uppercase">
            Username
            <input
              className="mt-1 w-full border-2 border-black bg-[#f5f2eb] px-3 py-2 text-xs font-black uppercase outline-none"
              onChange={(event) => setLoginUsername(event.target.value)}
              placeholder={authMode === "signup" ? "choose username" : "username"}
              value={loginUsername}
            />
          </label>

          <label className="mb-4 block text-[10px] font-black uppercase">
            Password
            <input
              className="mt-1 w-full border-2 border-black bg-[#f5f2eb] px-3 py-2 text-xs font-black outline-none"
              onChange={(event) => setLoginPassword(event.target.value)}
              type="password"
              value={loginPassword}
            />
          </label>

          {authMode === "signup" ? (
            <label className="mb-4 block text-[10px] font-black uppercase">
              Confirm Password
              <input
                className="mt-1 w-full border-2 border-black bg-[#f5f2eb] px-3 py-2 text-xs font-black outline-none"
                onChange={(event) => setSignupPasswordConfirm(event.target.value)}
                type="password"
                value={signupPasswordConfirm}
              />
            </label>
          ) : null}

          {loginError ? (
            <p className="mb-3 border-2 border-black bg-black p-2 text-[10px] font-black uppercase leading-4 text-yellow-300">
              {loginError}
            </p>
          ) : null}

          <button
            className="w-full border-2 border-black bg-yellow-300 px-3 py-3 text-xs font-black uppercase"
            type="submit"
          >
            {authMode === "login" ? "Sign In" : "Create Account"}
          </button>
        </form>
      </main>
    );
  }

  return (
    <main className="h-dvh overflow-hidden bg-[#f5f2eb] font-mono text-black">
      <div className="grid h-full min-h-0 grid-cols-[190px_minmax(0,1fr)_380px] grid-rows-[40px_minmax(0,1fr)]">
        <aside className="row-span-2 grid min-h-0 grid-rows-[auto_auto_auto_minmax(0,1fr)_auto] border-r-2 border-black bg-[#f5f2eb]">
          <Link
            className="flex h-10 items-center gap-2 border-b-2 border-black px-3 text-xs font-black uppercase"
            href="/"
          >
            <span className="grid h-5 w-5 place-items-center border-2 border-black bg-yellow-300 text-[10px]">
              L
            </span>
            LOCI
          </Link>

          <div className="border-b-2 border-black p-2">
            <button
              className="w-full border-2 border-black bg-yellow-300 px-2 py-2 text-center text-xs font-black uppercase disabled:bg-white"
              disabled={isLoadingSession}
              onClick={() => void createSession()}
              type="button"
            >
              + New Session
            </button>
          </div>

          <nav className="grid gap-3 border-b-2 border-black p-3 text-xs font-black uppercase">
            {menuItems.map((item) => (
              <Link className="flex items-center gap-2" href={item.href} key={item.label}>
                <span className="h-2 w-2 border-2 border-black bg-white" />
                {item.label}
              </Link>
            ))}
          </nav>

          <section className="min-h-0 overflow-auto p-2">
            <h2 className="mb-2 text-[10px] font-black uppercase">Session History</h2>
            <div className="grid gap-2">
              {sessions.length === 0 ? (
                <p className="border-2 border-black bg-white p-2 text-[10px] font-black uppercase">
                  No saved sessions
                </p>
              ) : (
                sessions.map((session) => (
                  <button
                    className={
                      session.session_id === sessionId
                        ? "border-2 border-black bg-yellow-300 p-2 text-left text-[10px] font-black uppercase"
                        : "border-2 border-black bg-white p-2 text-left text-[10px] font-black uppercase hover:bg-yellow-300"
                    }
                    disabled={isLoadingSession}
                    key={session.session_id}
                    onClick={() => void loadSession(session.session_id)}
                    type="button"
                  >
                    <span className="block truncate">{session.session_id}</span>
                    <span className="mt-1 block truncate">{compactMessage(session.latest_message)}</span>
                    <span className="mt-1 flex justify-between">
                      <span>{session.status}</span>
                      <span>{formatSessionTime(session.updated_at)}</span>
                    </span>
                  </button>
                ))
              )}
            </div>
          </section>

          <div className="grid gap-3 border-t-2 border-black p-3 text-xs font-black uppercase">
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
            <span className="border-2 border-black bg-white px-2 py-1">{model}</span>
            <span className="border-2 border-black bg-white px-2 py-1">{authUser}</span>
            <button
              className="border-2 border-black bg-yellow-300 px-2 py-1"
              onClick={() => void handleLogout()}
              type="button"
            >
              Logout
            </button>
          </div>
        </header>

        <section
          className="grid min-h-0 overflow-hidden grid-rows-[auto_minmax(0,1fr)_auto_auto] bg-[#f5f2eb] p-4"
          data-testid="chat-panel"
        >
          <div className="mb-4 text-center">
            <h1 className="text-2xl font-black uppercase">What Can I Build For You?</h1>
            <p className="mt-2 text-xs font-black uppercase">
              Ask a task. Loci streams artifacts from the FastAPI agent.
            </p>
          </div>

          <div
            className="min-h-0 space-y-4 overflow-auto border-2 border-black bg-[#f5f2eb] p-4"
            data-testid="message-list"
          >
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
            data-testid="chat-composer"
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

        <aside className="grid min-h-0 overflow-hidden grid-rows-[minmax(180px,260px)_minmax(0,1fr)_minmax(150px,220px)] gap-3 border-l-2 border-black bg-[#f5f2eb] p-3">
          <section className="grid min-h-0 overflow-hidden grid-rows-[auto_minmax(0,1fr)] border-2 border-black bg-white p-3">
            <div className="flex items-center justify-between border-b-2 border-black pb-2">
              <h2 className="text-xs font-black uppercase">Run Timeline</h2>
              <span className="border-2 border-black bg-yellow-300 px-2 py-1 text-[10px] font-black uppercase">
                {status}
              </span>
            </div>
            <div className="mt-3 min-h-0 space-y-2 overflow-auto">
              {visibleTimeline.length === 0 ? (
                <p className="text-xs font-black uppercase">No timeline events yet</p>
              ) : (
                visibleTimeline.map(({ offset, event }) => (
                  <div
                    className={
                      event.type === "error"
                        ? "border-2 border-black bg-black p-2 text-[10px] font-black uppercase leading-4 text-yellow-300"
                        : "border-2 border-black bg-[#f5f2eb] p-2 text-[10px] font-black uppercase leading-4"
                    }
                    key={`${offset}-${event.type}-${event.message ?? event.value ?? event.path}`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span>{event.phase ?? event.value ?? event.type}</span>
                      <span>{formatTime(event.timestamp)}</span>
                    </div>
                    <p className="mt-1 whitespace-pre-wrap normal-case">
                      {shortEventMessage(event)}
                    </p>
                    <div className="mt-1 flex gap-2">
                      {typeof event.attempt === "number" ? <span>Attempt {event.attempt}</span> : null}
                      {typeof event.passed === "boolean" ? (
                        <span>{event.passed ? "Passed" : "Failed"}</span>
                      ) : null}
                    </div>
                  </div>
                ))
              )}
            </div>
          </section>

          <section className="grid min-h-0 overflow-hidden grid-rows-[auto_auto_auto_minmax(0,1fr)] border-2 border-black bg-white p-3">
            <div className="flex items-center justify-between border-b-2 border-black pb-2">
              <h2 className="text-xs font-black uppercase">Artifacts</h2>
              <div className="flex gap-2">
                <button
                  className="border-2 border-black bg-white px-2 py-1 text-[10px] font-black uppercase hover:bg-yellow-300 disabled:bg-[#f5f2eb]"
                  disabled={!activeArtifact}
                  onClick={() => void copyArtifact()}
                  type="button"
                >
                  Copy
                </button>
                <button
                  className="border-2 border-black bg-white px-2 py-1 text-[10px] font-black uppercase hover:bg-yellow-300 disabled:bg-[#f5f2eb]"
                  disabled={!activeArtifact}
                  onClick={downloadArtifact}
                  type="button"
                >
                  Download
                </button>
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
            </div>

            <div className="mt-3 max-h-24 overflow-auto border-2 border-black bg-[#f5f2eb] p-2">
              {artifacts.length === 0 ? (
                <span className="text-xs font-black uppercase">No artifacts yet</span>
              ) : (
                artifacts.map((artifact) => (
                  <button
                    className={
                      selectedPath === artifact.path
                        ? "block w-full truncate bg-yellow-300 py-1 text-left text-[10px] font-black uppercase"
                        : "block w-full truncate bg-[#f5f2eb] py-1 text-left text-[10px] font-black uppercase hover:bg-yellow-300"
                    }
                    key={artifact.path}
                    onClick={() => selectArtifact(artifact.path)}
                    style={{ paddingLeft: `${fileDepth(artifact.path) * 12}px` }}
                    type="button"
                  >
                    {artifact.path}
                  </button>
                ))
              )}
            </div>

            <div className="mt-3 flex min-h-[34px] gap-2 overflow-x-auto">
              {artifacts.map((artifact) => (
                <button
                  className={
                    selectedPath === artifact.path
                      ? "shrink-0 border-2 border-black bg-yellow-300 px-2 py-1 text-[10px] font-black uppercase"
                      : "shrink-0 border-2 border-black bg-white px-2 py-1 text-[10px] font-black uppercase hover:bg-yellow-300"
                  }
                  key={`tab-${artifact.path}`}
                  onClick={() => selectArtifact(artifact.path)}
                  type="button"
                >
                  {artifact.path.split("/").pop()}
                </button>
              ))}
            </div>

            <div className="mt-3 min-h-0 overflow-hidden border-2 border-black bg-[#f5f2eb]">
              <div
                aria-label="Artifact view"
                className="grid grid-cols-2 border-b-2 border-black text-xs font-black uppercase"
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
              {artifactMode === "preview" && previewUrl ? (
                <iframe
                  className="h-full min-h-0 w-full bg-white"
                  key={previewUrl}
                  sandbox="allow-scripts allow-forms"
                  src={previewUrl}
                  title={`Preview ${activeArtifact?.path}`}
                />
              ) : (
                <pre className="h-full min-h-0 overflow-auto whitespace-pre-wrap p-3 text-xs font-black leading-5">
                  {activeArtifact?.content ||
                    "Select an artifact. HTML files can be previewed and opened in the browser."}
                </pre>
              )}
            </div>
          </section>

          <section className="min-h-0 overflow-hidden border-2 border-black bg-black p-3">
            <h2 className="border-b-2 border-black pb-2 text-xs font-black uppercase text-white">
              Logs
            </h2>
            <div className="mt-3 h-[calc(100%-2.25rem)] overflow-auto text-xs font-black uppercase leading-6 text-yellow-300">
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
