export const runtime = "nodejs";

const OLLAMA_URL = process.env.OLLAMA_URL ?? "http://127.0.0.1:11434";
const MODEL = process.env.LOCI_MODEL ?? "gemma4:e4b";

function extractCodeOutput(reply: string) {
  const fenced = reply.match(/```(?:\w+)?\n([\s\S]*?)```/);

  if (fenced?.[1]) {
    return fenced[1].trim();
  }

  return reply.trim();
}

export async function POST(request: Request) {
  const body = (await request.json().catch(() => null)) as {
    message?: string;
  } | null;

  const message = body?.message?.trim();

  if (!message) {
    return Response.json(
      { error: "Message is required." },
      { status: 400 },
    );
  }

  const startedAt = Date.now();

  try {
    const ollamaResponse = await fetch(`${OLLAMA_URL}/api/chat`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        model: MODEL,
        stream: false,
        messages: [
          {
            role: "system",
            content:
              "You are Loci, a local-first AI coding agent. Answer the user's query directly. For coding tasks, provide complete runnable code and a short test/check command when useful. Do not claim cloud execution.",
          },
          {
            role: "user",
            content: message,
          },
        ],
        options: {
          temperature: 0.3,
          top_p: 0.9,
        },
      }),
    });

    if (!ollamaResponse.ok) {
      const details = await ollamaResponse.text();

      return Response.json(
        {
          error:
            "Ollama rejected the request. Confirm Ollama is running and the model is pulled.",
          details,
          model: MODEL,
          setup: `ollama pull ${MODEL}`,
        },
        { status: 502 },
      );
    }

    const data = (await ollamaResponse.json()) as {
      message?: { content?: string };
    };
    const reply = data.message?.content?.trim() ?? "";

    if (!reply) {
      return Response.json(
        {
          error: "Ollama returned an empty response.",
          model: MODEL,
        },
        { status: 502 },
      );
    }

    return Response.json({
      reply,
      codeOutput: extractCodeOutput(reply),
      model: MODEL,
      logs: [
        `model: ${MODEL}`,
        `runtime: ${OLLAMA_URL}`,
        `query: ${message}`,
        `latency: ${Date.now() - startedAt}ms`,
      ],
    });
  } catch (error) {
    return Response.json(
      {
        error:
          "Cannot reach local Ollama. Start Ollama and pull the selected Gemma model.",
        details: error instanceof Error ? error.message : String(error),
        model: MODEL,
        setup: `ollama pull ${MODEL}`,
      },
      { status: 503 },
    );
  }
}
