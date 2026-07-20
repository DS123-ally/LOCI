from typing import NotRequired, TypedDict

from langgraph.graph import END, StateGraph

from ..events import EventStore
from ..models import AgentEvent
from ..ollama_client import (
    OllamaClient,
    OllamaError,
    OllamaModelMissing,
    OllamaUnavailable,
)
from ..sessions import SessionManager
from .prompts import build_planner_messages


class AgentState(TypedDict):
    session_id: str
    user_message: str
    plan: NotRequired[str]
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
        self.graph = self._build_graph()

    async def run(self, state: AgentState) -> AgentState:
        return await self.graph.ainvoke(state)

    def _build_graph(self):
        graph = StateGraph(AgentState)
        graph.add_node("planning", self._planning_node)
        graph.add_node("done", self._done_node)
        graph.add_node("error", self._error_node)
        graph.set_entry_point("planning")
        graph.add_conditional_edges(
            "planning",
            self._route_after_planning,
            {"done": "done", "error": "error"},
        )
        graph.add_edge("done", END)
        graph.add_edge("error", END)
        return graph.compile()

    async def _planning_node(self, state: AgentState) -> AgentState:
        self._emit_status("planning")
        self._emit_log("requesting local execution plan from Ollama")

        try:
            result = await self.ollama_client.chat(
                build_planner_messages(state["user_message"]),
                temperature=0.3,
                top_p=0.9,
            )
        except OllamaUnavailable as exc:
            return {**state, "error": str(exc)}
        except OllamaModelMissing as exc:
            return {
                **state,
                "error": f"{exc}. Run: ollama pull {self.ollama_client.settings.model}",
            }
        except OllamaError as exc:
            return {**state, "error": str(exc)}

        self.session_manager.add_message(state["session_id"], "agent", result.content)
        self._emit_log(f"model: {result.model}")
        return {**state, "plan": result.content}

    async def _done_node(self, state: AgentState) -> AgentState:
        self._emit_agent_message("Generated initial execution plan.")
        self.event_store.append(
            AgentEvent(type="code_output", path="plan.json", content=state["plan"]),
        )
        self._emit_status("done")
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
        return "done"

    def _emit_status(self, value: str) -> None:
        self.event_store.append(AgentEvent(type="status", value=value))

    def _emit_log(self, message: str) -> None:
        self.event_store.append(AgentEvent(type="log", message=message))

    def _emit_agent_message(self, message: str) -> None:
        self.event_store.append(AgentEvent(type="agent_message", message=message))
