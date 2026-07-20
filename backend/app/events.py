import asyncio
import json
from collections.abc import AsyncIterator
from pathlib import Path

from .models import AgentEvent


class EventStore:
    def __init__(self, events_path: Path) -> None:
        self.events_path = events_path

    def append(self, event: AgentEvent) -> None:
        with self.events_path.open("a", encoding="utf-8") as events_file:
            events_file.write(event.model_dump_json(exclude_none=True) + "\n")

    def read_from(self, offset: int = 0) -> tuple[list[AgentEvent], int]:
        if not self.events_path.exists():
            return [], offset

        events: list[AgentEvent] = []
        position = 0
        with self.events_path.open("r", encoding="utf-8") as events_file:
            events_file.seek(offset)
            while line := events_file.readline():
                position = events_file.tell()
                clean_line = line.strip()
                if not clean_line:
                    continue
                events.append(AgentEvent(**json.loads(clean_line)))

        return events, position

    async def stream(self, poll_interval: float = 0.4) -> AsyncIterator[str]:
        offset = 0
        while True:
            events, offset = self.read_from(offset)
            for event in events:
                yield f"data: {event.model_dump_json(exclude_none=True)}\n\n"
            await asyncio.sleep(poll_interval)
