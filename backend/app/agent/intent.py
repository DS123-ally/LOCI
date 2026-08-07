import re
from typing import Literal


IntentKind = Literal["direct", "chat", "task"]

GREETING_MESSAGES = {
    "hi",
    "hello",
    "hey",
    "yo",
    "namaste",
    "good morning",
    "good afternoon",
    "good evening",
}

ACKNOWLEDGEMENT_MESSAGES = {
    "awesome",
    "great",
    "ok",
    "okay",
    "thank you",
    "thanks",
}

FAREWELL_MESSAGES = {
    "bye",
    "goodbye",
    "see you",
}

TASK_VERBS = {
    "add",
    "build",
    "change",
    "create",
    "debug",
    "design",
    "develop",
    "fix",
    "generate",
    "implement",
    "make",
    "refactor",
    "repair",
    "scaffold",
    "test",
    "update",
    "write",
}

ARTIFACT_TERMS = {
    "api",
    "app",
    "application",
    "component",
    "dashboard",
    "game",
    "page",
    "project",
    "script",
    "site",
    "website",
}

QUESTION_PREFIXES = (
    "are ",
    "can you explain",
    "do you ",
    "how ",
    "what ",
    "when ",
    "where ",
    "who ",
    "why ",
)

HELP_MESSAGES = {
    "help",
    "what can you do",
    "what can you build",
    "how does this work",
}


def get_direct_response(message: str) -> str | None:
    normalized = normalize_message(message)

    if normalized in GREETING_MESSAGES:
        return (
            "Hello. I am Loci, your local coding agent. "
            "Tell me what you want to build, change, test, or repair."
        )

    if normalized in HELP_MESSAGES:
        return (
            "I can generate local project files, run guarded checks, repair failures, "
            "and stream artifacts back to the dashboard preview."
        )

    if normalized in ACKNOWLEDGEMENT_MESSAGES:
        return "You are welcome. Send the next coding task whenever you are ready."

    if normalized in FAREWELL_MESSAGES:
        return "Goodbye. Your generated files remain in the local session workspace."

    return None


def classify_intent(message: str) -> IntentKind:
    normalized = normalize_message(message)
    if get_direct_response(normalized):
        return "direct"

    words = set(re.findall(r"[a-z0-9+#.-]+", normalized))
    first_word = normalized.split(maxsplit=1)[0] if normalized else ""
    if normalized.startswith(QUESTION_PREFIXES):
        return "chat"
    if first_word in TASK_VERBS:
        return "task"
    if words & TASK_VERBS:
        return "task"
    if words & ARTIFACT_TERMS:
        return "task"
    return "chat"


def normalize_message(message: str) -> str:
    return " ".join(message.lower().strip().strip(".!?").split())
