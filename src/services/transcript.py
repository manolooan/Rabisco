from __future__ import annotations

from datetime import datetime

import discord


async def generate_transcript(channel: discord.TextChannel, limit: int = 50) -> str:
    lines: list[str] = []
    async for message in channel.history(limit=limit, oldest_first=True):
        timestamp = message.created_at.strftime("%Y-%m-%d %H:%M:%S")
        content = message.content or "[sem conteúdo textual]"
        lines.append(f"[{timestamp}] {message.author} ({message.author.id}): {content}")

    header = f"Transcript | Channel #{channel.name} | Generated at {datetime.utcnow().isoformat()}\n"
    return header + "\n".join(lines)
