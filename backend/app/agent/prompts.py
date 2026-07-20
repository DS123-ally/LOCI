from langchain_core.messages import BaseMessage
from langchain_core.prompts import ChatPromptTemplate

SYSTEM_PROMPT = """You are Loci, a local-first autonomous coding agent.
You run entirely on-device.
You generate complete runnable code.
You test your own output.
You repair failures.
You defer to the human only when blocked.
Never claim cloud execution.
Never use external APIs unless explicitly requested."""

PLANNER_PROMPT = """Create a short execution plan for the user's coding task.
Return compact JSON with these keys:
- summary
- assumptions
- files
- commands
- test_strategy

Prefer minimal local dependencies. Do not include markdown."""

PLANNER_CHAT_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM_PROMPT),
        ("user", "{planner_prompt}\n\nTask:\n{user_message}"),
    ],
)


def build_planner_messages(user_message: str) -> list[dict[str, str]]:
    rendered_messages = PLANNER_CHAT_PROMPT.format_messages(
        planner_prompt=PLANNER_PROMPT,
        user_message=user_message,
    )
    return [_to_ollama_message(message) for message in rendered_messages]


def _to_ollama_message(message: BaseMessage) -> dict[str, str]:
    role = "assistant"
    if message.type in {"system", "human"}:
        role = "user" if message.type == "human" else "system"
    return {"role": role, "content": str(message.content)}
