from ..events import EventStore
from ..models import AgentEvent
from ..ollama_client import OllamaClient, OllamaError, OllamaModelMissing
from ..sessions import SessionManager
from .graph import LociAgentGraph
from .intent import classify_intent, get_direct_response
from .prompts import build_conversation_messages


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
        intent = classify_intent(user_message)
        direct_response = get_direct_response(user_message)
        if intent == "direct" and direct_response:
            self.session_manager.add_message(session_id, "agent", direct_response)
            self.event_store.append(AgentEvent(type="status", value="done"))
            self.event_store.append(
                AgentEvent(type="agent_message", message=direct_response),
            )
            return

        if intent == "chat":
            self.event_store.append(AgentEvent(type="status", value="planning"))
            self.event_store.append(
                AgentEvent(
                    type="log",
                    message=(
                        "routing request to chat model: "
                        f"{self.ollama_client.settings.conversation_model}"
                    ),
                ),
            )
            try:
                result = await self.ollama_client.chat(
                    build_conversation_messages(user_message),
                    model=self.ollama_client.settings.conversation_model,
                    temperature=0.4,
                    top_p=0.9,
                    num_predict=1024,
                )
            except OllamaModelMissing as exc:
                message = f"{exc}. {self.ollama_client.settings.model_missing_hint}"
                self._emit_error(message)
                return
            except OllamaError as exc:
                self._emit_error(str(exc))
                return

            self.session_manager.add_message(session_id, "agent", result.content)
            self.event_store.append(
                AgentEvent(type="agent_message", message=result.content),
            )
            self.event_store.append(AgentEvent(type="status", value="done"))
            return

        graph = LociAgentGraph(
            session_manager=self.session_manager,
            event_store=self.event_store,
            ollama_client=self.ollama_client,
        )
        try:
            await graph.run({"session_id": session_id, "user_message": user_message})
        except Exception as exc:
            self._emit_error(f"Agent graph failed: {exc}")

    def _emit_error(self, message: str) -> None:
        self.event_store.append(AgentEvent(type="status", value="error"))
        self.event_store.append(AgentEvent(type="error", message=message))
