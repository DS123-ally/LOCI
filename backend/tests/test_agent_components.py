import asyncio
from pathlib import Path

import pytest

from app.agent.command_runner import CommandBlocked, CommandRunner
from app.agent.file_writer import FileExtractionError, extract_file_blocks
from app.agent.intent import classify_intent, get_direct_response
from app.agent.tester import build_test_plan, run_tests
from app.config import Settings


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
        ("Build a Tic Tac Toe game", "task"),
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


def test_dangerous_command_is_blocked(settings: Settings) -> None:
    runner = CommandRunner(settings)

    with pytest.raises(CommandBlocked):
        runner._validate_command("git push origin main")


def test_html_app_uses_static_check_without_node(tmp_path: Path) -> None:
    plan = build_test_plan(tmp_path, ["index.html", "script.js"])

    assert plan.checks == ["static html content check"]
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
