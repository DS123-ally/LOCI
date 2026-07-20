from ..events import EventStore
from ..models import AgentEvent
from ..ollama_client import OllamaClient
from ..sessions import SessionManager
from .graph import LociAgentGraph
from .intent import get_direct_response


class AgentLoop:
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

    async def run(self, session_id: str, user_message: str) -> None:
        direct_response = get_direct_response(user_message)
        if direct_response:
            self.session_manager.add_message(session_id, "agent", direct_response)
            self.event_store.append(AgentEvent(type="status", value="done"))
            self.event_store.append(
                AgentEvent(type="agent_message", message=direct_response),
            )
            return

        graph = LociAgentGraph(
            session_manager=self.session_manager,
            event_store=self.event_store,
            ollama_client=self.ollama_client,
        )
        try:
            await graph.run({"session_id": session_id, "user_message": user_message})
        except Exception as exc:
            self.event_store.append(AgentEvent(type="status", value="error"))
            self.event_store.append(
                AgentEvent(type="error", message=f"Agent graph failed: {exc}"),
            )
