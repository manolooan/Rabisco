from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime


@dataclass
class TicketState:
    user_id: int
    channel_id: int
    language: str | None = None
    art_type: str | None = None
    has_artist: bool | None = None
    artist_name: str | None = None
    deadline: str | None = None
    budget_mode: str | None = None
    budget_value: str | None = None
    description: str | None = None
    references: str | None = None
    notes: str | None = None
    created_at: str = datetime.utcnow().isoformat()
    status: str = "open"
    current_step: str = "language"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "TicketState":
        return cls(**data)
