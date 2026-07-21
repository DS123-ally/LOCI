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

GENERATOR_PROMPT = """Generate complete runnable files for the user's coding task.
Use the execution plan as guidance.

Output only file blocks in this exact format:
<file path="index.html">
...
</file>

Rules:
- no markdown fences
- no commentary outside file blocks
- include every file needed to run the result
- when HTML links a local stylesheet, script, or image, output that file in the
  same response even if a file with that name already exists
- do not use external URLs, CDNs, remote fonts, or remote placeholder images
- prefer simple local code and minimal dependencies
- never write outside the requested app/project files"""

REPAIR_PROMPT = """Repair the generated files using the failing test output.

Output only changed files in this exact format:
<file path="index.html">
...
</file>

Rules:
- no markdown fences
- no commentary outside file blocks
- preserve working files unless a change is required
- make the smallest complete fix
- if checks report missing linked assets, output each missing asset as a
  <file path="..."> block
- if checks report a linked stylesheet needs meaningful design content, output
  a complete responsive stylesheet with layout, spacing, typography, colors,
  buttons, cards, forms, navigation, and mobile states
- do not add external services or cloud dependencies"""

CHAT_PROMPT = """Answer the user's question clearly and concisely.
Do not start a coding workflow or output file tags unless the user explicitly asks
to create, change, test, or repair code. You may use Markdown for readability."""

PLANNER_CHAT_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM_PROMPT),
        ("user", "{planner_prompt}\n\nTask:\n{user_message}"),
    ],
)

GENERATOR_CHAT_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM_PROMPT),
        (
            "user",
            "{generator_prompt}\n\nTask:\n{user_message}\n\nExecution plan:\n{plan}",
        ),
    ],
)

REPAIR_CHAT_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM_PROMPT),
        (
            "user",
            "{repair_prompt}\n\nTask:\n{user_message}\n\nPlan:\n{plan}\n\n"
            "Generated output:\n{generated_output}\n\nFailing test output:\n{test_output}",
        ),
    ],
)

CONVERSATION_CHAT_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM_PROMPT),
        ("user", "{chat_prompt}\n\nQuestion:\n{user_message}"),
    ],
)


def build_planner_messages(user_message: str) -> list[dict[str, str]]:
    rendered_messages = PLANNER_CHAT_PROMPT.format_messages(
        planner_prompt=PLANNER_PROMPT,
        user_message=user_message,
    )
    return [_to_ollama_message(message) for message in rendered_messages]


def build_generator_messages(user_message: str, plan: str) -> list[dict[str, str]]:
    rendered_messages = GENERATOR_CHAT_PROMPT.format_messages(
        generator_prompt=GENERATOR_PROMPT,
        user_message=user_message,
        plan=plan,
    )
    return [_to_ollama_message(message) for message in rendered_messages]


def build_repair_messages(
    user_message: str,
    plan: str,
    generated_output: str,
    test_output: str,
) -> list[dict[str, str]]:
    rendered_messages = REPAIR_CHAT_PROMPT.format_messages(
        repair_prompt=REPAIR_PROMPT,
        user_message=user_message,
        plan=plan,
        generated_output=generated_output,
        test_output=test_output,
    )
    return [_to_ollama_message(message) for message in rendered_messages]


def build_conversation_messages(user_message: str) -> list[dict[str, str]]:
    rendered_messages = CONVERSATION_CHAT_PROMPT.format_messages(
        chat_prompt=CHAT_PROMPT,
        user_message=user_message,
    )
    return [_to_ollama_message(message) for message in rendered_messages]


def _to_ollama_message(message: BaseMessage) -> dict[str, str]:
    role = "assistant"
    if message.type in {"system", "human"}:
        role = "user" if message.type == "human" else "system"
    return {"role": role, "content": str(message.content)}
