from pathlib import Path

from app.events import EventStore
from app.models import AgentEvent


def test_event_offsets_allow_resume_without_replay(tmp_path: Path) -> None:
    events_path = tmp_path / "events.jsonl"
    events_path.write_text("")
    store = EventStore(events_path)
    store.append(AgentEvent(type="status", value="idle"))

    first_events, first_offset = store.read_from()
    store.append(AgentEvent(type="agent_message", message="Hello"))
    resumed_events, final_offset = store.read_from(first_offset)

    assert [item.event.value for item in first_events] == ["idle"]
    assert [item.event.message for item in resumed_events] == ["Hello"]
    assert final_offset > first_offset
