from __future__ import annotations

import json
from pathlib import Path

from src.models.ticket_state import TicketState


class TicketStore:
    def __init__(self, path: str = "data/tickets.json") -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._tickets: dict[int, TicketState] = {}
        self.load()

    def load(self) -> None:
        if not self.path.exists():
            self.path.write_text("[]", encoding="utf-8")
            self._tickets = {}
            return

        raw = json.loads(self.path.read_text(encoding="utf-8"))
        self._tickets = {}
        for item in raw:
            ticket = TicketState.from_dict(item)
            self._tickets[ticket.channel_id] = ticket

    def save(self) -> None:
        payload = [ticket.to_dict() for ticket in self._tickets.values()]
        self.path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def upsert(self, ticket: TicketState) -> None:
        self._tickets[ticket.channel_id] = ticket
        self.save()

    def get_by_channel_id(self, channel_id: int) -> TicketState | None:
        return self._tickets.get(channel_id)

    def get_active_by_user_id(self, user_id: int) -> TicketState | None:
        for ticket in self._tickets.values():
            if ticket.user_id == user_id and ticket.status != "closed":
                return ticket
        return None

    def close_ticket(self, channel_id: int) -> TicketState | None:
        ticket = self._tickets.get(channel_id)
        if ticket is None:
            return None
        ticket.status = "closed"
        ticket.current_step = "closed"
        self.save()
        return ticket
