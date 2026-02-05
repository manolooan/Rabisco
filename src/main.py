from __future__ import annotations

import discord
from discord.ext import commands

from src.config import settings
from src.i18n import t


class ChamaRabiscoBot(commands.Bot):
    def __init__(self) -> None:
        intents = discord.Intents.none()
        intents.guilds = True
        intents.guild_messages = True  # necessário para transcript/histórico

        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self) -> None:
        await self.load_extension("src.cogs.tickets")
        await self.tree.sync(guild=discord.Object(id=settings.guild_id))

    async def on_ready(self) -> None:
        print(t("pt", "bot_ready"), f"Logado como {self.user} ({self.user.id})")


if __name__ == "__main__":
    bot = ChamaRabiscoBot()
    bot.run(settings.token)
