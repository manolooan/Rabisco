from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


load_dotenv()


@dataclass(frozen=True)
class Settings:
    token: str
    guild_id: int
    support_role_id: int
    tickets_category_id: int
    log_channel_id: int



def _required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Variável de ambiente obrigatória ausente: {name}")
    return value


settings = Settings(
    token=_required_env("TOKEN"),
    guild_id=int(_required_env("GUILD_ID")),
    support_role_id=int(_required_env("SUPPORT_ROLE_ID")),
    tickets_category_id=int(_required_env("TICKETS_CATEGORY_ID")),
    log_channel_id=int(_required_env("LOG_CHANNEL_ID")),
)
