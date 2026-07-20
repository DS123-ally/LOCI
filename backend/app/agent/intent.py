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

HELP_MESSAGES = {
    "help",
    "what can you do",
    "what can you build",
    "how does this work",
}


def get_direct_response(message: str) -> str | None:
    normalized = " ".join(message.lower().strip().strip(".!?").split())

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

    return None
