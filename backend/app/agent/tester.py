import ast
import json
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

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
        checks.append("python syntax and entrypoint guard check")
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

        generated_set = {Path(path).as_posix() for path in generated_files}
        for html_file in html_files:
            html_path = workspace / html_file
            parser = LocalAssetParser()
            parser.feed(html_path.read_text(encoding="utf-8"))
            if parser.external_assets:
                return (
                    "failed static checks: external assets are not available offline: "
                    + ", ".join(sorted(parser.external_assets))
                )

            missing_from_generation: list[str] = []
            missing_from_workspace: list[str] = []
            for asset in parser.local_assets:
                resolved_asset = (Path(html_file).parent / asset).as_posix()
                if resolved_asset not in generated_set:
                    missing_from_generation.append(resolved_asset)
                if not (workspace / resolved_asset).is_file():
                    missing_from_workspace.append(resolved_asset)

            if missing_from_workspace:
                return (
                    "failed static checks: missing linked assets: "
                    + ", ".join(sorted(set(missing_from_workspace)))
                )
            if missing_from_generation:
                return (
                    "failed static checks: linked assets were not regenerated: "
                    + ", ".join(sorted(set(missing_from_generation)))
                )

            thin_stylesheets = [
                (Path(html_file).parent / stylesheet).as_posix()
                for stylesheet in parser.local_stylesheets
                if _stylesheet_needs_design_content(
                    workspace / (Path(html_file).parent / stylesheet).as_posix(),
                )
            ]
            if thin_stylesheets:
                return (
                    "failed static checks: linked stylesheets need meaningful "
                    "design content: "
                    + ", ".join(sorted(set(thin_stylesheets)))
                )

    if "python syntax and entrypoint guard check" in checks:
        syntax_errors: list[str] = []
        broken_entrypoint_files: list[str] = []
        for path in generated_files:
            if not path.endswith(".py"):
                continue
            try:
                content = (workspace / path).read_text(encoding="utf-8")
            except OSError:
                continue
            try:
                ast.parse(content, filename=path)
            except SyntaxError as exc:
                syntax_errors.append(
                    f"{path}: line {exc.lineno or '?'}: {exc.msg}",
                )
                continue
            normalized = content.replace('"', "'").replace(" ", "")
            if "__name__=='_main_'" in normalized or "__name__==_main_" in normalized:
                broken_entrypoint_files.append(path)

        if syntax_errors:
            return "failed static checks: Python syntax errors: " + "; ".join(
                syntax_errors,
            )
        if broken_entrypoint_files:
            return (
                "failed static checks: Python entrypoint guard should use "
                "__name__ == '__main__' in: "
                + ", ".join(broken_entrypoint_files)
            )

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


def _stylesheet_needs_design_content(stylesheet: Path) -> bool:
    try:
        content = stylesheet.read_text(encoding="utf-8").strip()
    except OSError:
        return True

    return len(content) < 400 or content.count("{") < 8


class LocalAssetParser(HTMLParser):
    ASSET_ATTRIBUTES = {
        "img": "src",
        "link": "href",
        "script": "src",
        "source": "src",
        "video": "poster",
    }

    def __init__(self) -> None:
        super().__init__()
        self.local_assets: set[str] = set()
        self.local_stylesheets: set[str] = set()
        self.external_assets: set[str] = set()

    def handle_starttag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        asset_attribute = self.ASSET_ATTRIBUTES.get(tag.lower())
        if not asset_attribute:
            return

        attribute_map = dict(attrs)
        value = (attribute_map.get(asset_attribute) or "").strip()
        if not value or value.startswith(("#", "data:")):
            return

        parsed = urlsplit(value)
        if parsed.scheme or parsed.netloc or value.startswith("//"):
            self.external_assets.add(value)
            return

        clean_path = unquote(parsed.path).lstrip("/")
        if clean_path:
            self.local_assets.add(clean_path)
            rel = (attribute_map.get("rel") or "").lower().split()
            if tag.lower() == "link" and "stylesheet" in rel:
                self.local_stylesheets.add(clean_path)
