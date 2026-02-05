from __future__ import annotations

import asyncio
from datetime import datetime
from io import BytesIO

import discord
from discord import app_commands
from discord.ext import commands

from src.config import settings
from src.i18n import ART_TYPE_OPTIONS, DEADLINE_OPTIONS, t
from src.models.ticket_state import TicketState
from src.services.ticket_store import TicketStore
from src.services.transcript import generate_transcript
from src.views.ticket_views import (
    ArtTypeView,
    BudgetModeView,
    DetailsModal,
    HasArtistView,
    LanguageSelectView,
    ArtistNameView,
    DeadlineView,
    TicketControlView,
)


class OpenTicketPanelView(discord.ui.View):
    def __init__(self, cog: "TicketsCog") -> None:
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(label="🎫 Abrir Ticket", style=discord.ButtonStyle.primary, custom_id="panel:open_ticket")
    async def open_ticket(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        await self.cog.handle_open_ticket(interaction)


class TicketsCog(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.store = TicketStore()

    async def cog_load(self) -> None:
        self.bot.add_view(OpenTicketPanelView(self))

    @app_commands.command(name="painel-ticket", description="Enviar painel de abertura de ticket")
    @app_commands.describe(canal="Canal onde o painel será enviado")
    async def painel_ticket(self, interaction: discord.Interaction, canal: discord.TextChannel) -> None:
        embed = discord.Embed(
            title=t("pt", "ticket_panel_title"),
            description=t("pt", "ticket_panel_desc"),
            color=discord.Color.blurple(),
        )
        await canal.send(embed=embed, view=OpenTicketPanelView(self))
        await interaction.response.send_message(f"Painel enviado em {canal.mention}", ephemeral=True)

    @app_commands.command(name="setup", description="Sincroniza os slash commands no servidor")
    async def setup_cmd(self, interaction: discord.Interaction) -> None:
        if interaction.guild_id != settings.guild_id:
            await interaction.response.send_message("Use este comando no servidor principal.", ephemeral=True)
            return
        synced = await self.bot.tree.sync(guild=discord.Object(id=settings.guild_id))
        await interaction.response.send_message(f"Comandos sincronizados: {len(synced)}", ephemeral=True)

    async def handle_open_ticket(self, interaction: discord.Interaction) -> None:
        guild = interaction.guild
        if guild is None:
            await interaction.response.send_message("Use dentro de um servidor.", ephemeral=True)
            return

        existing = self.store.get_active_by_user_id(interaction.user.id)
        if existing:
            channel = guild.get_channel(existing.channel_id)
            await interaction.response.send_message(
                t("pt", "ticket_exists", channel=channel.mention if channel else f"#{existing.channel_id}"),
                ephemeral=True,
            )
            return

        category = guild.get_channel(settings.tickets_category_id)
        support_role = guild.get_role(settings.support_role_id)
        if not isinstance(category, discord.CategoryChannel) or support_role is None:
            await interaction.response.send_message("Configuração inválida de categoria/cargo.", ephemeral=True)
            return

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
            support_role: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True, manage_messages=True),
        }

        channel = await guild.create_text_channel(
            name=f"ticket-{interaction.user.id}",
            category=category,
            overwrites=overwrites,
            topic=f"Ticket de {interaction.user} ({interaction.user.id})",
        )

        ticket = TicketState(user_id=interaction.user.id, channel_id=channel.id)
        self.store.upsert(ticket)

        await interaction.response.send_message(t("pt", "ticket_created", channel=channel.mention), ephemeral=True)
        await channel.send(t("pt", "ticket_welcome", mention=interaction.user.mention))
        await self.send_current_step(channel, ticket)

    async def send_current_step(self, channel: discord.abc.Messageable | None, ticket: TicketState) -> None:
        if not isinstance(channel, discord.TextChannel):
            return
        lang = ticket.language or "pt"

        if ticket.current_step == "language":
            embed = discord.Embed(
                title=t("pt", "choose_language_title"),
                description=t("pt", "choose_language_desc"),
                color=discord.Color.gold(),
            )
            await channel.send(embed=embed, view=LanguageSelectView(self, ticket.channel_id))
            return

        if ticket.current_step == "art_type":
            embed = discord.Embed(title=t(lang, "step_a_title"), description=t(lang, "step_a_desc"), color=discord.Color.blurple())
            await channel.send(embed=embed, view=ArtTypeView(self, ticket.channel_id, lang))
            return

        if ticket.current_step == "has_artist":
            embed = discord.Embed(title=t(lang, "step_b_title"), color=discord.Color.blurple())
            view = HasArtistView(self, ticket.channel_id, lang)
            view.children[0].label = t(lang, "yes")
            view.children[1].label = t(lang, "no")
            await channel.send(embed=embed, view=view)
            return

        if ticket.current_step == "artist_name":
            embed = discord.Embed(title=t(lang, "step_c_title"), color=discord.Color.blurple())
            await channel.send(embed=embed, view=ArtistNameView(self, ticket.channel_id))
            return

        if ticket.current_step == "deadline":
            embed = discord.Embed(title=t(lang, "step_d_title"), color=discord.Color.blurple())
            await channel.send(embed=embed, view=DeadlineView(self, ticket.channel_id, lang))
            return

        if ticket.current_step == "budget_mode":
            embed = discord.Embed(title=t(lang, "step_e_title"), color=discord.Color.blurple())
            view = BudgetModeView(self, ticket.channel_id, lang)
            view.children[0].label = t(lang, "budget_have")
            view.children[1].label = t(lang, "budget_want")
            view.children[2].label = t(lang, "budget_unsure")
            await channel.send(embed=embed, view=view)
            return

        if ticket.current_step == "details":
            await channel.send("Clique para abrir o formulário / Click to open form:")
            await channel.send(view=OpenDetailsModalView(self, ticket.channel_id, lang))
            return

    async def send_details_modal(self, interaction: discord.Interaction) -> None:
        ticket = self.store.get_by_channel_id(interaction.channel_id or 0)
        if not ticket:
            await interaction.followup.send("Ticket não encontrado.", ephemeral=True)
            return
        lang = ticket.language or "pt"
        await interaction.followup.send(
            "Abra o modal pelo botão abaixo." if lang == "pt" else "Open the modal using the button below.",
            view=OpenDetailsModalView(self, ticket.channel_id, lang),
            ephemeral=True,
        )

    def format_summary(self, ticket: TicketState) -> discord.Embed:
        lang = ticket.language or "pt"
        art_type = next((pt if lang == "pt" else en for value, pt, en in ART_TYPE_OPTIONS if value == ticket.art_type), t(lang, "not_defined"))
        deadline = next((pt if lang == "pt" else en for value, pt, en in DEADLINE_OPTIONS if value == ticket.deadline), t(lang, "not_defined"))

        budget_mode_map = {
            "have_budget": t(lang, "budget_have"),
            "want_quote": t(lang, "budget_want"),
            "unsure": t(lang, "budget_unsure"),
            None: t(lang, "not_defined"),
        }
        embed = discord.Embed(title=t(lang, "summary_title"), color=discord.Color.green(), timestamp=datetime.utcnow())
        embed.add_field(name="Idioma / Language", value=ticket.language or t(lang, "not_defined"), inline=True)
        embed.add_field(name="Tipo de Arte / Art Type", value=art_type, inline=True)
        embed.add_field(name="Artista", value=ticket.artist_name or t(lang, "not_defined"), inline=True)
        embed.add_field(name="Prazo / Deadline", value=deadline, inline=True)
        embed.add_field(name="Orçamento / Budget", value=budget_mode_map.get(ticket.budget_mode, t(lang, "not_defined")), inline=True)
        embed.add_field(name="Valor", value=ticket.budget_value or t(lang, "not_defined"), inline=True)
        embed.add_field(name="Descrição", value=ticket.description or t(lang, "not_defined"), inline=False)
        embed.add_field(name="Referências", value=ticket.references or t(lang, "not_defined"), inline=False)
        embed.add_field(name="Observações", value=ticket.notes or t(lang, "not_defined"), inline=False)
        return embed

    async def post_summary_and_controls(self, channel: discord.abc.Messageable | None, ticket: TicketState, ping_support: bool) -> None:
        if not isinstance(channel, discord.TextChannel):
            return
        lang = ticket.language or "pt"
        embed = self.format_summary(ticket)
        summary_message = await channel.send(embed=embed)
        try:
            await summary_message.pin()
        except discord.Forbidden:
            pass

        controls = TicketControlView(self, ticket.channel_id, lang)
        controls.children[0].label = t(lang, "edit_answers")
        controls.children[1].label = t(lang, "finish_call")
        controls.children[2].label = t(lang, "close_ticket")
        await channel.send(embed=discord.Embed(title=t(lang, "control_title"), color=discord.Color.orange()), view=controls)

        ticket.status = "finished" if ping_support else "open"
        ticket.current_step = "review"
        self.store.upsert(ticket)

        if ping_support:
            support_mention = f"<@&{settings.support_role_id}>"
            await channel.send(t(lang, "support_ping", role=support_mention))

    async def close_ticket_from_interaction(self, interaction: discord.Interaction, channel_id: int) -> None:
        channel = interaction.guild.get_channel(channel_id) if interaction.guild else None
        ticket = self.store.get_by_channel_id(channel_id)
        if not isinstance(channel, discord.TextChannel) or not ticket:
            await interaction.response.send_message("Ticket não encontrado.", ephemeral=True)
            return

        member = interaction.user if isinstance(interaction.user, discord.Member) else None
        is_support = member is not None and any(role.id == settings.support_role_id for role in member.roles)
        if interaction.user.id != ticket.user_id and not is_support:
            await interaction.response.send_message(t(ticket.language or "pt", "close_denied"), ephemeral=True)
            return

        self.store.close_ticket(channel_id)
        await interaction.response.send_message(t(ticket.language or "pt", "closing_in"))
        await self.send_close_log(channel, ticket)
        await asyncio.sleep(10)
        await channel.delete(reason="Ticket encerrado")

    async def send_close_log(self, channel: discord.TextChannel, ticket: TicketState) -> None:
        guild = channel.guild
        log_channel = guild.get_channel(settings.log_channel_id)
        if not isinstance(log_channel, discord.TextChannel):
            return

        embed = self.format_summary(ticket)
        embed.title = t(ticket.language or "pt", "log_title")
        embed.add_field(name="User", value=f"<@{ticket.user_id}> ({ticket.user_id})", inline=False)
        embed.add_field(name="Closed at", value=datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"), inline=False)

        transcript_text = await generate_transcript(channel, limit=50)
        transcript_bytes = transcript_text.encode("utf-8")
        file = discord.File(BytesIO(transcript_bytes), filename=f"transcript-{channel.id}.txt")

        await log_channel.send(embed=embed, file=file)


class OpenDetailsModalView(discord.ui.View):
    def __init__(self, cog: TicketsCog, channel_id: int, lang: str) -> None:
        super().__init__(timeout=600)
        self.cog = cog
        self.channel_id = channel_id
        self.lang = lang

    @discord.ui.button(label="Abrir formulário", style=discord.ButtonStyle.primary)
    async def open_modal(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        ticket = self.cog.store.get_by_channel_id(self.channel_id)
        if not ticket:
            await interaction.response.send_message("Ticket não encontrado.", ephemeral=True)
            return
        if interaction.user.id != ticket.user_id or ticket.current_step != "details":
            await interaction.response.send_message(t(ticket.language or "pt", "follow_current_step"), ephemeral=True)
            return
        await interaction.response.send_modal(DetailsModal(self.cog, self.channel_id, self.lang))


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(TicketsCog(bot), guild=discord.Object(id=settings.guild_id))
