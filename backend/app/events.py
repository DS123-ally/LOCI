import asyncio
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path

from .models import AgentEvent


@dataclass
class StoredEvent:
    event: AgentEvent
    offset: int


class EventStore:
    def __init__(self, events_path: Path) -> None:
        self.events_path = events_path

    def append(self, event: AgentEvent) -> None:
        with self.events_path.open("a", encoding="utf-8") as events_file:
            events_file.write(event.model_dump_json(exclude_none=True) + "\n")

    def read_from(self, offset: int = 0) -> tuple[list[StoredEvent], int]:
        if not self.events_path.exists():
            return [], offset

        events: list[StoredEvent] = []
        position = offset
        with self.events_path.open("r", encoding="utf-8") as events_file:
            events_file.seek(offset)
            while line := events_file.readline():
                position = events_file.tell()
                clean_line = line.strip()
                if not clean_line:
                    continue
                events.append(
                    StoredEvent(
                        event=AgentEvent(**json.loads(clean_line)),
                        offset=position,
                    ),
                )

        return events, position

    async def stream(
        self,
        offset: int = 0,
        poll_interval: float = 0.4,
    ) -> AsyncIterator[str]:
        while True:
            events, offset = self.read_from(offset)
            for stored_event in events:
                payload = stored_event.event.model_dump_json(exclude_none=True)
                yield f"id: {stored_event.offset}\ndata: {payload}\n\n"
            await asyncio.sleep(poll_interval)
