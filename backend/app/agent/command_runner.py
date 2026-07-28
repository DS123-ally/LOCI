import asyncio
import os
import shlex
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath

from .workspace import ensure_inside_workspace
from ..config import Settings


BLOCKED_FRAGMENTS = (
    "rm -rf",
    "del /s",
    "format",
    "shutdown",
    "reboot",
    "git push",
    "git reset --hard",
)


@dataclass
class CommandResult:
    command: str
    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool = False

    @property
    def combined_output(self) -> str:
        return "\n".join(part for part in (self.stdout, self.stderr) if part).strip()


class CommandBlocked(ValueError):
    pass


class CommandRunner:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def run(self, command: str, workspace: Path) -> CommandResult:
        workspace = workspace.resolve()
        ensure_inside_workspace(workspace, workspace)
        args = self._validate_command(command)

        try:
            process = await asyncio.create_subprocess_exec(
                *[arg.strip("\"'") for arg in args],
                cwd=workspace,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except FileNotFoundError:
            return CommandResult(
                command=command,
                exit_code=127,
                stdout="",
                stderr=f"Command not found on PATH: {args[0]}",
            )
        except OSError as exc:
            return CommandResult(
                command=command,
                exit_code=1,
                stdout="",
                stderr=f"Could not start command '{args[0]}': {exc}",
            )

        try:
            stdout_bytes, stderr_bytes = await asyncio.wait_for(
                process.communicate(),
                timeout=self.settings.command_timeout_seconds,
            )
            timed_out = False
        except TimeoutError:
            process.kill()
            stdout_bytes, stderr_bytes = await process.communicate()
            timed_out = True

        stdout = self._decode(stdout_bytes)
        stderr = self._decode(stderr_bytes)
        return CommandResult(
            command=command,
            exit_code=process.returncode if process.returncode is not None else 1,
            stdout=stdout,
            stderr=stderr,
            timed_out=timed_out,
        )

    def _validate_command(self, command: str) -> list[str]:
        clean_command = command.strip()
        lowered = clean_command.lower()
        if not clean_command:
            raise CommandBlocked("Empty command is not allowed.")
        if any(fragment in lowered for fragment in BLOCKED_FRAGMENTS):
            raise CommandBlocked("Command is blocked by safety policy.")

        try:
            args = shlex.split(clean_command, posix=os.name != "nt")
        except ValueError as exc:
            raise CommandBlocked(f"Could not parse command: {exc}") from exc

        args = [arg.strip("\"'") for arg in args]
        if not args:
            raise CommandBlocked("Empty command is not allowed.")

        executable = _executable_name(args[0])
        if executable.endswith(".exe"):
            executable = executable[:-4]
        if executable not in self.settings.allowed_commands:
            allowed = ", ".join(self.settings.allowed_commands)
            raise CommandBlocked(f"Command '{args[0]}' is not allowed. Allowed: {allowed}.")

        return args

    def _decode(self, output: bytes) -> str:
        text = output.decode("utf-8", errors="replace")
        return text[: self.settings.max_command_output_chars]


def _executable_name(value: str) -> str:
    cleaned = value.strip("\"'").lower()
    windows_name = PureWindowsPath(cleaned).name
    return Path(windows_name).name
