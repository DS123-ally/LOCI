import re
from dataclasses import dataclass


@dataclass
class DeterministicRepair:
    path: str
    content: str
    changes: list[str]


def repair_known_python_bugs(path: str, content: str, test_output: str) -> DeterministicRepair | None:
    if not path.endswith(".py"):
        return None

    repaired = content
    changes: list[str] = []

    if "maybe you meant '=='" in test_output.lower():
        comparison_repaired = _replace_assignment_in_if_condition(repaired)
        if comparison_repaired != repaired:
            repaired = comparison_repaired
            changes.append("changed assignment to comparison in if condition")

    entrypoint_repaired = re.sub(
        r"__name__\s*==\s*['\"]?_main_['\"]?",
        "__name__ == '__main__'",
        repaired,
    )
    if entrypoint_repaired != repaired:
        repaired = entrypoint_repaired
        changes.append("fixed Python __main__ entrypoint guard")

    if _mentions_average_empty_list(test_output) or _looks_like_average_score(repaired):
        empty_list_repaired = _ensure_average_score_empty_list_guard(repaired)
        if empty_list_repaired != repaired:
            repaired = empty_list_repaired
            changes.append("made average_score return 0.0 for empty input")

    if _mentions_float_average(test_output) or _looks_like_average_score(repaired):
        float_average_repaired = _replace_average_score_floor_division(repaired)
        if float_average_repaired != repaired:
            repaired = float_average_repaired
            changes.append("changed average_score to use float division")

    if not changes:
        return None
    return DeterministicRepair(path=path, content=repaired, changes=changes)


def _looks_like_average_score(content: str) -> bool:
    return bool(re.search(r"def\s+average_score\s*\(\s*scores\s*\)", content))


def _mentions_average_empty_list(test_output: str) -> bool:
    lowered = test_output.lower()
    return "average_score" in lowered and (
        "empty" in lowered or "zerodivisionerror" in lowered or "division by zero" in lowered
    )


def _mentions_float_average(test_output: str) -> bool:
    lowered = test_output.lower()
    return "average_score" in lowered and ("float" in lowered or "integer division" in lowered)


def _replace_average_score_floor_division(content: str) -> str:
    return re.sub(
        r"return\s+sum\(\s*scores\s*\)\s*//\s*len\(\s*scores\s*\)",
        "return sum(scores) / len(scores)",
        content,
    )


def _ensure_average_score_empty_list_guard(content: str) -> str:
    pattern = re.compile(
        r"(?P<header>def\s+average_score\s*\(\s*scores\s*\)\s*:\s*\n)"
        r"(?P<body>(?:[ \t]+.*(?:\n|$))*)",
    )
    match = pattern.search(content)
    if not match:
        return content

    body = match.group("body")
    if re.search(r"if\s+not\s+scores\s*:", body) and "0.0" in body:
        return content

    indent_match = re.search(r"^([ \t]+)\S", body, re.MULTILINE)
    indent = indent_match.group(1) if indent_match else "    "
    guard = f"{indent}if not scores:\n{indent}    return 0.0\n\n"
    return content[: match.end("header")] + guard + content[match.end("header") :]


def _replace_assignment_in_if_condition(content: str) -> str:
    return re.sub(
        r"(^[ \t]*if\s+[^:\n=]+?)\s=\s([^=:\n]+:\s*$)",
        r"\1 == \2",
        content,
        flags=re.MULTILINE,
    )
