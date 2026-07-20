import json
from dataclasses import dataclass
from pathlib import Path

from .command_runner import CommandBlocked, CommandResult, CommandRunner


@dataclass
class TestPlan:
    checks: list[str]
    commands: list[str]


@dataclass
class TestRunResult:
    passed: bool
    summary: str
    command_results: list[CommandResult]


def build_test_plan(workspace: Path, generated_files: list[str]) -> TestPlan:
    files = set(generated_files)
    checks: list[str] = []
    commands: list[str] = []

    html_files = sorted(path for path in files if path.endswith(".html"))
    js_files = sorted(path for path in files if path.endswith(".js"))
    py_files = sorted(path for path in files if path.endswith(".py"))

    if html_files:
        checks.append("static html content check")
    if not html_files:
        for path in js_files:
            commands.append(f"node --check {_quote_arg(path)}")
    if py_files:
        joined = " ".join(_quote_arg(path) for path in py_files)
        commands.append(f"python -m py_compile {joined}")
    if "package.json" in files:
        package_json = workspace / "package.json"
        build_script = _package_has_script(package_json, "build")
        if build_script:
            commands.append("npm run build")

    if not checks and not commands:
        checks.append("generated file existence check")

    return TestPlan(checks=checks, commands=commands)


async def run_tests(
    *,
    workspace: Path,
    generated_files: list[str],
    command_runner: CommandRunner,
) -> TestRunResult:
    test_plan = build_test_plan(workspace, generated_files)
    output_parts: list[str] = []
    command_results: list[CommandResult] = []

    static_result = _run_static_checks(workspace, generated_files, test_plan.checks)
    output_parts.append(static_result)
    passed = not static_result.startswith("failed")

    for command in test_plan.commands:
        try:
            result = await command_runner.run(command, workspace)
        except CommandBlocked as exc:
            output_parts.append(f"blocked command: {command}\n{exc}")
            passed = False
            continue

        command_results.append(result)
        command_output = result.combined_output or "(no output)"
        output_parts.append(
            f"$ {command}\nexit_code={result.exit_code}\n{command_output}",
        )
        if result.exit_code != 0 or result.timed_out:
            passed = False

    return TestRunResult(
        passed=passed,
        summary="\n\n".join(part for part in output_parts if part),
        command_results=command_results,
    )


def _run_static_checks(workspace: Path, generated_files: list[str], checks: list[str]) -> str:
    missing_files = [path for path in generated_files if not (workspace / path).is_file()]
    if missing_files:
        return f"failed static checks: missing files: {', '.join(missing_files)}"

    if "static html content check" in checks:
        html_files = [path for path in generated_files if path.endswith(".html")]
        empty_html_files = [
            path
            for path in html_files
            if not (workspace / path).read_text(encoding="utf-8").strip()
        ]
        if empty_html_files:
            return f"failed static checks: empty html files: {', '.join(empty_html_files)}"

    return f"passed static checks: {', '.join(checks)}"


def _package_has_script(package_json: Path, script_name: str) -> bool:
    if not package_json.is_file():
        return False
    try:
        package_data = json.loads(package_json.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return False
    scripts = package_data.get("scripts")
    return isinstance(scripts, dict) and script_name in scripts


def _quote_arg(value: str) -> str:
    if not value or any(character.isspace() for character in value):
        return '"' + value.replace('"', '\\"') + '"'
    return value
