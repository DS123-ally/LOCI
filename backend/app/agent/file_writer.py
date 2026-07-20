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


def _clean_content(content: str) -> str:
    clean_content = content
    if clean_content.startswith("\n"):
        clean_content = clean_content[1:]
    if clean_content.endswith("\n"):
        clean_content = clean_content[:-1]
    return clean_content
