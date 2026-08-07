import traceback
from typing import NotRequired, TypedDict

from langgraph.graph import END, StateGraph

from ..events import EventStore
from ..models import AgentEvent
from ..ollama_client import (
    ChatMessage,
    OllamaClient,
    OllamaError,
    OllamaChatResult,
    OllamaModelMissing,
    OllamaUnavailable,
)
from ..sessions import SessionManager
from .command_runner import CommandRunner
from .prompts import build_planner_messages


class AgentState(TypedDict):
    session_id: str
    user_message: str
    plan: NotRequired[str]
    generated_output: NotRequired[str]
    generated_files: NotRequired[list[str]]
    repair_attempts: NotRequired[int]
    test_passed: NotRequired[bool]
    test_output: NotRequired[str]
    error: NotRequired[str]


class LociAgentGraph:
    def __init__(
        self,
        *,
        session_manager: SessionManager,
        event_store: EventStore,
        ollama_client: OllamaClient,
    ) -> None:
        self.session_manager = session_manager
        self.event_store = event_store
        self.ollama_client = ollama_client
        self.command_runner = CommandRunner(ollama_client.settings)
        self.graph = self._build_graph()

    async def run(self, state: AgentState) -> AgentState:
        return await self.graph.ainvoke(state)

    def _build_graph(self):
        graph = StateGraph(AgentState)
        graph.add_node("planning", self._planning_node)
        graph.add_node("generating", self._generating_node)
        graph.add_node("testing", self._testing_node)
        graph.add_node("fixing", self._fixing_node)
        graph.add_node("done", self._done_node)
        graph.add_node("blocked", self._blocked_node)
        graph.add_node("error", self._error_node)
        graph.set_entry_point("planning")
        graph.add_conditional_edges(
            "planning",
            self._route_after_planning,
            {"generating": "generating", "error": "error"},
        )
        graph.add_conditional_edges(
            "generating",
            self._route_after_generating,
            {"testing": "testing", "error": "error"},
        )
        graph.add_conditional_edges(
            "testing",
            self._route_after_testing,
            {"done": "done", "fixing": "fixing", "blocked": "blocked", "error": "error"},
        )
        graph.add_conditional_edges(
            "fixing",
            self._route_after_fixing,
            {"testing": "testing", "blocked": "blocked", "error": "error"},
        )
        graph.add_edge("blocked", END)
        graph.add_edge("done", END)
        graph.add_edge("error", END)
        return graph.compile()

    async def _planning_node(self, state: AgentState) -> AgentState:
        self._emit_status("planning")
        self._emit_log(
            f"requesting execution plan from {self.ollama_client.settings.llm_provider_name}",
            phase="planning",
        )

        try:
            result = await self._chat_with_fallback(
                build_planner_messages(state["user_message"]),
                phase="planning",
                model=self.ollama_client.settings.planning_model,
                temperature=0.3,
                top_p=0.9,
                num_predict=self.ollama_client.settings.planner_num_predict,
            )
        except OllamaUnavailable as exc:
            return {**state, "error": str(exc)}
        except OllamaModelMissing as exc:
            return {
                **state,
                "error": f"{exc}. {self.ollama_client.settings.model_missing_hint}",
            }
        except OllamaError as exc:
            return {**state, "error": str(exc)}

        self.session_manager.add_message(state["session_id"], "agent", result.content)
        self._emit_log(f"model: {result.model}", phase="planning")
        return {**state, "plan": result.content, "repair_attempts": 0}

    async def _generating_node(self, state: AgentState) -> AgentState:
        from .file_writer import (
            FileExtractionError,
            extract_file_blocks,
            write_generated_files,
        )
        from .prompts import build_generator_messages

        self._emit_status("generating")
        self._emit_log(
            f"requesting complete file output from {self.ollama_client.settings.llm_provider_name}",
            phase="generating",
        )

        try:
            result = await self._chat_with_fallback(
                build_generator_messages(state["user_message"], state["plan"]),
                phase="generating",
                model=self.ollama_client.settings.generation_model,
                temperature=0.3,
                top_p=0.9,
                num_predict=self.ollama_client.settings.generator_num_predict,
            )
            generated_files = extract_file_blocks(result.content)
            summaries = write_generated_files(
                session_manager=self.session_manager,
                session_id=state["session_id"],
                generated_files=generated_files,
            )
        except OllamaModelMissing as exc:
            return {
                **state,
                "error": f"{exc}. {self.ollama_client.settings.model_missing_hint}",
            }
        except (OllamaUnavailable, OllamaError) as exc:
            return {**state, "error": str(exc)}
        except FileExtractionError as exc:
            return {**state, "error": str(exc)}

        self.session_manager.add_message(state["session_id"], "agent", result.content)
        self._emit_log(f"wrote {len(summaries)} file(s)", phase="generating")
        for generated_file, summary in zip(generated_files, summaries, strict=True):
            self._emit_log(
                f"wrote {summary.path} ({summary.size} bytes)",
                phase="generating",
            )
            self.event_store.append(
                AgentEvent(
                    type="code_output",
                    path=summary.path,
                    content=generated_file.content,
                ),
            )

        return {
            **state,
            "generated_output": result.content,
            "generated_files": [summary.path for summary in summaries],
        }

    async def _testing_node(self, state: AgentState) -> AgentState:
        from .tester import run_tests

        self._emit_status("testing")
        self._emit_log("running generated file checks", phase="testing")
        workspace = self.session_manager.workspace_dir(state["session_id"])
        try:
            result = await run_tests(
                workspace=workspace,
                generated_files=state.get("generated_files", []),
                command_runner=self.command_runner,
            )
        except Exception as exc:
            summary = "Test phase failed:\n" + self._format_exception(exc)
            self._emit_log(summary, phase="testing", passed=False)
            return {**state, "test_passed": False, "test_output": summary}

        self._emit_log(result.summary, phase="testing", passed=result.passed)
        return {**state, "test_passed": result.passed, "test_output": result.summary}

    async def _fixing_node(self, state: AgentState) -> AgentState:
        from .file_writer import (
            FileExtractionError,
            GeneratedFile,
            extract_file_blocks,
            synthesize_missing_linked_assets,
            write_generated_files,
        )
        from .deterministic_repair import repair_known_python_bugs
        from .prompts import build_repair_messages

        attempts = state.get("repair_attempts", 0) + 1
        self._emit_status("fixing")
        self._emit_log(f"repair attempt {attempts} of 3", phase="fixing", attempt=attempts)
        deterministic_files: list[GeneratedFile] = []
        deterministic_changes: list[str] = []
        for path in state.get("generated_files", []):
            try:
                content = self.session_manager.read_file(state["session_id"], path)
            except Exception:
                continue
            repair = repair_known_python_bugs(path, content, state.get("test_output", ""))
            if repair is None:
                continue
            deterministic_files.append(
                GeneratedFile(path=repair.path, content=repair.content),
            )
            deterministic_changes.extend(repair.changes)

        if deterministic_files:
            try:
                summaries = write_generated_files(
                    session_manager=self.session_manager,
                    session_id=state["session_id"],
                    generated_files=deterministic_files,
                )
            except FileExtractionError as exc:
                return {
                    **state,
                    "repair_attempts": attempts,
                    "test_output": f"{state.get('test_output', '')}\n\nRepair failed: {exc}",
                }

            self._emit_log(
                "applied deterministic repair: " + "; ".join(deterministic_changes),
                phase="fixing",
                attempt=attempts,
            )
            for repaired_file, summary in zip(deterministic_files, summaries, strict=True):
                self._emit_log(
                    f"updated {summary.path} ({summary.size} bytes)",
                    phase="fixing",
                    attempt=attempts,
                )
                self.event_store.append(
                    AgentEvent(
                        type="code_output",
                        path=summary.path,
                        content=repaired_file.content,
                    ),
                )

            generated_files = sorted(
                set(state.get("generated_files", [])) | {summary.path for summary in summaries},
            )
            return {
                **state,
                "repair_attempts": attempts,
                "generated_files": generated_files,
            }

        current_files = self._format_workspace_files(state["session_id"], state)

        try:
            result = await self._chat_with_fallback(
                build_repair_messages(
                    state["user_message"],
                    state.get("plan", ""),
                    self._join_repair_context(
                        state.get("generated_output", ""),
                        current_files,
                    ),
                    state.get("test_output", ""),
                ),
                phase="fixing",
                model=self.ollama_client.settings.fixing_model,
                temperature=0.1,
                top_p=0.9,
                num_predict=self.ollama_client.settings.repair_num_predict,
            )
            repaired_files = extract_file_blocks(result.content)
            summaries = write_generated_files(
                session_manager=self.session_manager,
                session_id=state["session_id"],
                generated_files=repaired_files,
            )
        except OllamaModelMissing as exc:
            return {
                **state,
                "repair_attempts": attempts,
                "error": f"{exc}. {self.ollama_client.settings.model_missing_hint}",
            }
        except (OllamaUnavailable, OllamaError) as exc:
            return {**state, "repair_attempts": attempts, "error": str(exc)}
        except FileExtractionError as exc:
            fallback_files = synthesize_missing_linked_assets(state.get("test_output", ""))
            if fallback_files:
                try:
                    summaries = write_generated_files(
                        session_manager=self.session_manager,
                        session_id=state["session_id"],
                        generated_files=fallback_files,
                    )
                except FileExtractionError as write_exc:
                    return {
                        **state,
                        "repair_attempts": attempts,
                        "test_output": (
                            f"{state.get('test_output', '')}\n\nRepair failed: {write_exc}"
                        ),
                    }

                self._emit_log(
                    "repair response had no file blocks; synthesized missing local assets",
                    phase="fixing",
                    attempt=attempts,
                )
                self._emit_log(
                    f"repaired {len(summaries)} file(s)",
                    phase="fixing",
                    attempt=attempts,
                )
                for fallback_file, summary in zip(fallback_files, summaries, strict=True):
                    self._emit_log(
                        f"updated {summary.path} ({summary.size} bytes)",
                        phase="fixing",
                        attempt=attempts,
                    )
                    self.event_store.append(
                        AgentEvent(
                            type="code_output",
                            path=summary.path,
                            content=fallback_file.content,
                        ),
                    )

                generated_files = sorted(
                    set(state.get("generated_files", []))
                    | {summary.path for summary in summaries},
                )
                return {
                    **state,
                    "repair_attempts": attempts,
                    "generated_files": generated_files,
                }

            return {
                **state,
                "repair_attempts": attempts,
                "test_output": f"{state.get('test_output', '')}\n\nRepair failed: {exc}",
            }

        self.session_manager.add_message(state["session_id"], "agent", result.content)
        self._emit_log(f"repaired {len(summaries)} file(s)", phase="fixing", attempt=attempts)
        for repaired_file, summary in zip(repaired_files, summaries, strict=True):
            self._emit_log(
                f"updated {summary.path} ({summary.size} bytes)",
                phase="fixing",
                attempt=attempts,
            )
            self.event_store.append(
                AgentEvent(
                    type="code_output",
                    path=summary.path,
                    content=repaired_file.content,
                ),
            )

        generated_files = sorted(
            set(state.get("generated_files", [])) | {summary.path for summary in summaries},
        )
        generated_output = "\n\n".join(
            part for part in (state.get("generated_output", ""), result.content) if part
        )
        return {
            **state,
            "repair_attempts": attempts,
            "generated_output": generated_output,
            "generated_files": generated_files,
        }

    async def _done_node(self, state: AgentState) -> AgentState:
        generated_files = ", ".join(state.get("generated_files", []))
        message = "Generated files, wrote them to the session workspace, and checks passed."
        if generated_files:
            message = f"{message} Files: {generated_files}."
        self._emit_agent_message(message)
        self._emit_status("done")
        return state

    async def _blocked_node(self, state: AgentState) -> AgentState:
        self._emit_status("blocked")
        self.event_store.append(
            AgentEvent(
                type="error",
                message=(
                    "Loci could not repair the generated output after 3 attempts.\n"
                    f"{state.get('test_output', '')}"
                ),
            ),
        )
        return state

    async def _error_node(self, state: AgentState) -> AgentState:
        self._emit_status("error")
        self.event_store.append(
            AgentEvent(type="error", message=state.get("error", "Agent loop failed.")),
        )
        return state

    def _route_after_planning(self, state: AgentState) -> str:
        if state.get("error"):
            return "error"
        return "generating"

    def _route_after_generating(self, state: AgentState) -> str:
        if state.get("error"):
            return "error"
        return "testing"

    def _route_after_testing(self, state: AgentState) -> str:
        if state.get("error"):
            return "error"
        if state.get("test_passed"):
            return "done"
        if state.get("repair_attempts", 0) >= 3:
            return "blocked"
        return "fixing"

    def _route_after_fixing(self, state: AgentState) -> str:
        if state.get("error"):
            return "error"
        if state.get("repair_attempts", 0) >= 3 and "Repair failed:" in state.get(
            "test_output",
            "",
        ):
            return "blocked"
        return "testing"

    def _emit_status(self, value: str) -> None:
        self.event_store.append(AgentEvent(type="status", value=value, phase=value))

    def _emit_log(
        self,
        message: str,
        *,
        phase: str | None = None,
        attempt: int | None = None,
        passed: bool | None = None,
    ) -> None:
        self.event_store.append(
            AgentEvent(
                type="log",
                message=message,
                phase=phase,
                attempt=attempt,
                passed=passed,
            ),
        )

    def _emit_agent_message(self, message: str) -> None:
        self.event_store.append(AgentEvent(type="agent_message", message=message))

    def _format_exception(self, exc: Exception) -> str:
        exception_lines = traceback.format_exception_only(type(exc), exc)
        details = "".join(exception_lines).strip()
        if not details:
            details = type(exc).__name__
        return details

    def _format_workspace_files(self, session_id: str, state: AgentState) -> str:
        file_blocks: list[str] = []
        for path in state.get("generated_files", []):
            try:
                content = self.session_manager.read_file(session_id, path)
            except Exception as exc:
                content = f"<could not read file: {self._format_exception(exc)}>"
            file_blocks.append(f'<file path="{path}">\n{content}\n</file>')

        if not file_blocks:
            return ""
        return "Current workspace files:\n" + "\n\n".join(file_blocks)

    def _join_repair_context(self, generated_output: str, current_files: str) -> str:
        parts = [part for part in (generated_output, current_files) if part.strip()]
        return "\n\n".join(parts)

    async def _chat_with_fallback(
        self,
        messages: list[ChatMessage],
        *,
        phase: str,
        model: str,
        temperature: float,
        top_p: float,
        num_predict: int,
    ) -> OllamaChatResult:
        try:
            return await self.ollama_client.chat(
                messages,
                model=model,
                temperature=temperature,
                top_p=top_p,
                num_predict=num_predict,
            )
        except OllamaModelMissing:
            fallback_model = self.ollama_client.settings.model
            if model == fallback_model:
                raise
            self._emit_log(
                f"model {model} is not available; falling back to {fallback_model}",
                phase=phase,
            )
            return await self.ollama_client.chat(
                messages,
                model=fallback_model,
                temperature=temperature,
                top_p=top_p,
                num_predict=num_predict,
            )
