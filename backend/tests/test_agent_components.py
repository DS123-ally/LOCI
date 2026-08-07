import asyncio
from pathlib import Path

import pytest

from app.agent.command_runner import CommandBlocked, CommandRunner
from app.agent.file_writer import (
    FileExtractionError,
    extract_file_blocks,
    synthesize_missing_linked_assets,
)
from app.agent.graph import LociAgentGraph
from app.agent.intent import classify_intent, get_direct_response
from app.agent.deterministic_repair import repair_known_python_bugs
from app.agent.tester import build_test_plan, run_tests
from app.config import Settings
from app.events import EventStore
from app.ollama_client import OllamaChatResult


class EmptyRepairClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def chat(self, *args, **kwargs) -> OllamaChatResult:
        return OllamaChatResult(model="test", content="No file blocks this time.")


class CapturingRepairClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.messages = []

    async def chat(self, messages, *args, **kwargs) -> OllamaChatResult:
        self.messages = messages
        return OllamaChatResult(
            model="test",
            content='<file path="score_calculator.py">\nprint("fixed")\n</file>',
        )


class FailingRepairClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.calls = 0

    async def chat(self, *args, **kwargs) -> OllamaChatResult:
        self.calls += 1
        raise AssertionError("Deterministic repair should run before model repair.")


class FailingTestGraph(LociAgentGraph):
    async def _testing_node(self, state):
        return {
            **state,
            "test_passed": False,
            "test_output": "failed static checks: Python entrypoint guard should use "
            "__name__ == '__main__' in: score_calculator.py",
        }

    async def _fixing_node(self, state):
        return {**state, "repair_attempts": state.get("repair_attempts", 0) + 1}


def test_greeting_is_answered_without_running_agent_graph() -> None:
    response = get_direct_response("  Hello! ")

    assert response is not None
    assert "local coding agent" in response


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("Thanks!", "direct"),
        ("What is FastAPI?", "chat"),
        ("How does dependency injection work?", "chat"),
        ("Can you explain how to refactor this?", "chat"),
        ("Build a Tic Tac Toe game", "task"),
        ("Can you fix this bug?", "task"),
        ("Fix the failing Python test", "task"),
        ("todo app", "task"),
    ],
)
def test_intent_classification(message: str, expected: str) -> None:
    assert classify_intent(message) == expected


def test_file_blocks_are_extracted() -> None:
    files = extract_file_blocks(
        '<file path="index.html">\n<h1>Loci</h1>\n</file>\n'
        '<file path="app.js">\nconsole.log("ready")\n</file>',
    )

    assert [(file.path, file.content) for file in files] == [
        ("index.html", "<h1>Loci</h1>"),
        ("app.js", 'console.log("ready")'),
    ]


def test_malformed_model_output_is_rejected() -> None:
    with pytest.raises(FileExtractionError):
        extract_file_blocks("Here is your code without file tags")


def test_missing_linked_assets_can_be_synthesized() -> None:
    files = synthesize_missing_linked_assets(
        "failed static checks: missing linked assets: script.js, style.css",
    )

    assert [file.path for file in files] == ["script.js", "style.css"]
    assert "DOMContentLoaded" in files[0].content
    assert ".hero" in files[1].content
    assert len(files[1].content) > 400


def test_thin_linked_stylesheets_can_be_synthesized() -> None:
    files = synthesize_missing_linked_assets(
        "failed static checks: linked stylesheets need meaningful design content: "
        "style.css",
    )

    assert len(files) == 1
    assert files[0].path == "style.css"
    assert ".feature-grid" in files[0].content


def test_repair_node_synthesizes_missing_assets_when_model_omits_file_blocks(
    session_manager,
    settings: Settings,
) -> None:
    session_id = session_manager.create()
    session_manager.write_workspace_file(
        session_id,
        "index.html",
        '<link rel="stylesheet" href="style.css"><script src="script.js"></script>',
    )
    graph = LociAgentGraph(
        session_manager=session_manager,
        event_store=EventStore(session_manager.events_path(session_id)),
        ollama_client=EmptyRepairClient(settings),
    )

    state = asyncio.run(
        graph._fixing_node(
            {
                "session_id": session_id,
                "user_message": "Build a small web app",
                "plan": "{}",
                "generated_output": "",
                "generated_files": ["index.html"],
                "repair_attempts": 0,
                "test_output": (
                    "failed static checks: missing linked assets: script.js, style.css"
                ),
            },
        ),
    )

    assert state["generated_files"] == ["index.html", "script.js", "style.css"]
    assert "DOMContentLoaded" in session_manager.read_file(session_id, "script.js")
    assert ".hero" in session_manager.read_file(session_id, "style.css")


def test_failed_test_routes_to_fixing(session_manager, settings: Settings) -> None:
    session_id = session_manager.create()
    graph = FailingTestGraph(
        session_manager=session_manager,
        event_store=EventStore(session_manager.events_path(session_id)),
        ollama_client=EmptyRepairClient(settings),
    )

    state = asyncio.run(
        graph._testing_node(
            {
                "session_id": session_id,
                "user_message": "Fix the code",
                "generated_files": ["score_calculator.py"],
                "repair_attempts": 0,
            },
        ),
    )

    assert graph._route_after_testing(state) == "fixing"


def test_empty_test_exception_still_has_failure_reason(
    session_manager,
    settings: Settings,
) -> None:
    session_id = session_manager.create()
    graph = LociAgentGraph(
        session_manager=session_manager,
        event_store=EventStore(session_manager.events_path(session_id)),
        ollama_client=EmptyRepairClient(settings),
    )

    summary = "Test phase failed:\n" + graph._format_exception(TimeoutError())

    assert "TimeoutError" in summary
    assert summary.strip() != "Test phase failed:"


def test_repair_prompt_includes_current_workspace_files(
    session_manager,
    settings: Settings,
) -> None:
    session_id = session_manager.create()
    session_manager.write_workspace_file(
        session_id,
        "score_calculator.py",
        "if __name__ == '_main_':\n    print(1)\n",
    )
    client = CapturingRepairClient(settings)
    graph = LociAgentGraph(
        session_manager=session_manager,
        event_store=EventStore(session_manager.events_path(session_id)),
        ollama_client=client,
    )

    asyncio.run(
        graph._fixing_node(
            {
                "session_id": session_id,
                "user_message": "Fix the code",
                "plan": "{}",
                "generated_output": "",
                "generated_files": ["score_calculator.py"],
                "repair_attempts": 0,
                "test_output": "failed static checks",
            },
        ),
    )

    prompt = client.messages[-1]["content"]
    assert "Current workspace files:" in prompt
    assert "score_calculator.py" in prompt
    assert "__name__ == '_main_'" in prompt


def test_deterministic_repair_fixes_known_python_score_bug() -> None:
    repair = repair_known_python_bugs(
        "score_calculator.py",
        "def average_score(scores):\n"
        "    return sum(scores) // len(scores)\n\n"
        "if __name__ == '_main_':\n"
        "    print(average_score([]))\n",
        "average_score should return a float and handle empty input",
    )

    assert repair is not None
    assert "if not scores:" in repair.content
    assert "return 0.0" in repair.content
    assert "sum(scores) / len(scores)" in repair.content
    assert "__name__ == '__main__'" in repair.content


def test_deterministic_repair_fixes_assignment_in_if_condition() -> None:
    repair = repair_known_python_bugs(
        "app.py",
        "def is_even(number):\n"
        "    if number % 2 = 0:\n"
        "        return True\n"
        "    return False\n",
        "Python syntax errors: app.py: line 2: cannot assign to expression here. "
        "Maybe you meant '==' instead of '='?",
    )

    assert repair is not None
    assert "if number % 2 == 0:" in repair.content


def test_fixing_node_applies_deterministic_repair_before_model(
    session_manager,
    settings: Settings,
) -> None:
    session_id = session_manager.create()
    session_manager.write_workspace_file(
        session_id,
        "score_calculator.py",
        "def average_score(scores):\n"
        "    return sum(scores) // len(scores)\n\n"
        "if __name__ == '_main_':\n"
        "    print(average_score([]))\n",
    )
    client = FailingRepairClient(settings)
    graph = LociAgentGraph(
        session_manager=session_manager,
        event_store=EventStore(session_manager.events_path(session_id)),
        ollama_client=client,
    )

    state = asyncio.run(
        graph._fixing_node(
            {
                "session_id": session_id,
                "user_message": "Fix the code",
                "plan": "{}",
                "generated_output": "",
                "generated_files": ["score_calculator.py"],
                "repair_attempts": 0,
                "test_output": (
                    "failed static checks: Python entrypoint guard should use "
                    "__name__ == '__main__' in: score_calculator.py"
                ),
            },
        ),
    )

    content = session_manager.read_file(session_id, "score_calculator.py")
    assert client.calls == 0
    assert state["repair_attempts"] == 1
    assert "__name__ == '__main__'" in content
    assert "return sum(scores) / len(scores)" in content
    assert "return 0.0" in content


def test_dangerous_command_is_blocked(settings: Settings) -> None:
    runner = CommandRunner(settings)

    with pytest.raises(CommandBlocked):
        runner._validate_command("git push origin main")


def test_windows_python_executable_path_is_allowed(settings: Settings) -> None:
    runner = CommandRunner(settings)

    args = runner._validate_command(
        '"C:\\LOCI-AI\\LOCI\\backend\\.venv\\Scripts\\python.exe" '
        "-m py_compile app.py",
    )

    assert args[0].endswith("python.exe")
    assert args[-1] == "app.py"


def test_html_app_uses_static_check_without_node(tmp_path: Path) -> None:
    plan = build_test_plan(tmp_path, ["index.html", "script.js"])

    assert plan.checks == ["static html content check"]
    assert plan.commands == []


def test_python_app_uses_in_process_static_check(tmp_path: Path) -> None:
    plan = build_test_plan(tmp_path, ["app.py"])

    assert plan.checks == ["python syntax and entrypoint guard check"]
    assert plan.commands == []


def test_html_static_check_passes(tmp_path: Path, settings: Settings) -> None:
    (tmp_path / "index.html").write_text("<!doctype html><h1>Loci</h1>")
    result = asyncio.run(
        run_tests(
            workspace=tmp_path,
            generated_files=["index.html"],
            command_runner=CommandRunner(settings),
        ),
    )

    assert result.passed is True
    assert "passed static checks" in result.summary


def test_python_syntax_error_triggers_repair(
    tmp_path: Path,
    settings: Settings,
) -> None:
    (tmp_path / "app.py").write_text(
        "def is_even(number):\n"
        "    if number % 2 = 0:\n"
        "        return True\n",
        encoding="utf-8",
    )
    result = asyncio.run(
        run_tests(
            workspace=tmp_path,
            generated_files=["app.py"],
            command_runner=CommandRunner(settings),
        ),
    )

    assert result.passed is False
    assert "Python syntax errors" in result.summary
    assert "cannot assign" in result.summary or "invalid syntax" in result.summary


def test_python_entrypoint_typo_triggers_repair(
    tmp_path: Path,
    settings: Settings,
) -> None:
    (tmp_path / "score_calculator.py").write_text(
        "def average_score(scores):\n"
        "    return sum(scores) / len(scores)\n\n"
        "if __name__ == '_main_':\n"
        "    print(average_score([80, 90, 75]))\n",
        encoding="utf-8",
    )
    result = asyncio.run(
        run_tests(
            workspace=tmp_path,
            generated_files=["score_calculator.py"],
            command_runner=CommandRunner(settings),
        ),
    )

    assert result.passed is False
    assert "Python entrypoint guard should use __name__ == '__main__'" in result.summary


def test_html_requires_linked_assets_in_same_generation(
    tmp_path: Path,
    settings: Settings,
) -> None:
    (tmp_path / "index.html").write_text('<link rel="stylesheet" href="style.css">')
    (tmp_path / "style.css").write_text("body { color: black; }")
    result = asyncio.run(
        run_tests(
            workspace=tmp_path,
            generated_files=["index.html"],
            command_runner=CommandRunner(settings),
        ),
    )

    assert result.passed is False
    assert "linked assets were not regenerated: style.css" in result.summary


def test_html_rejects_tiny_linked_stylesheet(
    tmp_path: Path,
    settings: Settings,
) -> None:
    (tmp_path / "index.html").write_text('<link rel="stylesheet" href="style.css">')
    (tmp_path / "style.css").write_text("html, body { margin: 0; }")
    result = asyncio.run(
        run_tests(
            workspace=tmp_path,
            generated_files=["index.html", "style.css"],
            command_runner=CommandRunner(settings),
        ),
    )

    assert result.passed is False
    assert (
        "linked stylesheets need meaningful design content: style.css"
        in result.summary
    )


def test_html_rejects_external_preview_assets(
    tmp_path: Path,
    settings: Settings,
) -> None:
    (tmp_path / "index.html").write_text(
        '<img src="https://example.com/preview.png" alt="Preview">',
    )
    result = asyncio.run(
        run_tests(
            workspace=tmp_path,
            generated_files=["index.html"],
            command_runner=CommandRunner(settings),
        ),
    )

    assert result.passed is False
    assert "external assets are not available offline" in result.summary
