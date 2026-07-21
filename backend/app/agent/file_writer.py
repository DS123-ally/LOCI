import re
from dataclasses import dataclass
from html import unescape
from typing import TYPE_CHECKING

from ..models import FileSummary

if TYPE_CHECKING:
    from ..sessions import SessionManager

FILE_BLOCK_PATTERN = re.compile(
    r'<file\s+path=["\'](?P<path>[^"\']+)["\']\s*>(?P<content>.*?)</file>',
    re.DOTALL | re.IGNORECASE,
)
MISSING_LINKED_ASSETS_PATTERN = re.compile(
    r"failed static checks: missing linked assets: (?P<paths>[^\n]+)",
    re.IGNORECASE,
)


@dataclass
class GeneratedFile:
    path: str
    content: str


class FileExtractionError(ValueError):
    pass


def extract_file_blocks(model_output: str) -> list[GeneratedFile]:
    files: list[GeneratedFile] = []
    for match in FILE_BLOCK_PATTERN.finditer(model_output):
        path = unescape(match.group("path").strip())
        content = _clean_content(match.group("content"))
        if not path:
            raise FileExtractionError("Generated file block is missing a path.")
        files.append(GeneratedFile(path=path, content=content))

    if not files:
        raise FileExtractionError("Model response did not include any <file path=\"...\"> blocks.")

    return files


def write_generated_files(
    *,
    session_manager: "SessionManager",
    session_id: str,
    generated_files: list[GeneratedFile],
) -> list[FileSummary]:
    summaries: list[FileSummary] = []
    for generated_file in generated_files:
        try:
            summaries.append(
                session_manager.write_workspace_file(
                    session_id,
                    generated_file.path,
                    generated_file.content,
                ),
            )
        except Exception as exc:
            detail = getattr(exc, "detail", str(exc))
            raise FileExtractionError(str(detail)) from exc
    return summaries


def synthesize_missing_linked_assets(test_output: str) -> list[GeneratedFile]:
    match = None
    for candidate in MISSING_LINKED_ASSETS_PATTERN.finditer(test_output):
        match = candidate
    if match is None:
        return []

    generated_files: list[GeneratedFile] = []
    for raw_path in match.group("paths").split(","):
        path = raw_path.strip()
        if not path:
            continue
        generated_files.append(
            GeneratedFile(path=path, content=_placeholder_content_for(path)),
        )
    return generated_files


def _clean_content(content: str) -> str:
    clean_content = content
    if clean_content.startswith("\n"):
        clean_content = clean_content[1:]
    if clean_content.endswith("\n"):
        clean_content = clean_content[:-1]
    return clean_content


def _placeholder_content_for(path: str) -> str:
    lower_path = path.lower()
    if lower_path.endswith(".css"):
        return "html, body { margin: 0; }\n"
    if lower_path.endswith(".js"):
        return '"use strict";\n'
    if lower_path.endswith(".svg"):
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1" '
            'viewBox="0 0 1 1"></svg>\n'
        )
    return ""
