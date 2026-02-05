from __future__ import annotations

import discord

from src.i18n import ARTISTS, ART_TYPE_OPTIONS, DEADLINE_OPTIONS, t


class BaseTicketView(discord.ui.View):
    def __init__(self, cog: "TicketsCog", channel_id: int, step: str, timeout: float = 300) -> None:
        super().__init__(timeout=timeout)
        self.cog = cog
        self.channel_id = channel_id
        self.step = step

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        ticket = self.cog.store.get_by_channel_id(self.channel_id)
        if not ticket:
            await interaction.response.send_message("Ticket não encontrado.", ephemeral=True)
            return False

        lang = ticket.language or "pt"
        if interaction.user.id != ticket.user_id:
            await interaction.response.send_message(t(lang, "only_ticket_owner"), ephemeral=True)
            return False

        if ticket.current_step != self.step:
            await interaction.response.send_message(t(lang, "follow_current_step"), ephemeral=True)
            return False
        return True

    async def on_timeout(self) -> None:
        channel = self.cog.bot.get_channel(self.channel_id)
        ticket = self.cog.store.get_by_channel_id(self.channel_id)
        if not isinstance(channel, discord.TextChannel) or not ticket or ticket.status == "closed":
            return
        lang = ticket.language or "pt"
        await channel.send(t(lang, "view_expired"), view=ResumeView(self.cog, self.channel_id))


class ResumeView(discord.ui.View):
    def __init__(self, cog: "TicketsCog", channel_id: int) -> None:
        super().__init__(timeout=300)
        self.cog = cog
        self.channel_id = channel_id

    @discord.ui.button(label="Resume", style=discord.ButtonStyle.primary)
    async def resume(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        ticket = self.cog.store.get_by_channel_id(self.channel_id)
        if not ticket:
            await interaction.response.send_message("Ticket não encontrado.", ephemeral=True)
            return
        lang = ticket.language or "pt"
        self.children[0].label = t(lang, "resume_support")
        await self.cog.send_current_step(interaction.channel, ticket)
        await interaction.response.send_message(t(lang, "resume_support"), ephemeral=True)


class LanguageSelectView(BaseTicketView):
    def __init__(self, cog: "TicketsCog", channel_id: int) -> None:
        super().__init__(cog, channel_id, step="language")
        options = [
            discord.SelectOption(label="Português (pt-BR)", value="pt"),
            discord.SelectOption(label="English (en-US)", value="en"),
        ]
        self.add_item(LanguageSelect(options))


class LanguageSelect(discord.ui.Select):
    def __init__(self, options: list[discord.SelectOption]) -> None:
        super().__init__(placeholder="Choose language / Escolha idioma", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction) -> None:
        view = self.view
        assert isinstance(view, LanguageSelectView)
        ticket = view.cog.store.get_by_channel_id(view.channel_id)
        if not ticket:
            await interaction.response.send_message("Ticket não encontrado.", ephemeral=True)
            return
        ticket.language = self.values[0]
        ticket.current_step = "art_type"
        view.cog.store.upsert(ticket)
        await interaction.response.send_message("✅", ephemeral=True)
        await view.cog.send_current_step(interaction.channel, ticket)


class ArtTypeView(BaseTicketView):
    def __init__(self, cog: "TicketsCog", channel_id: int, lang: str) -> None:
        super().__init__(cog, channel_id, step="art_type")
        options = [
            discord.SelectOption(label=(pt if lang == "pt" else en), value=value)
            for value, pt, en in ART_TYPE_OPTIONS
        ]
        self.add_item(ArtTypeSelect(options, lang))


class ArtTypeSelect(discord.ui.Select):
    def __init__(self, options: list[discord.SelectOption], lang: str) -> None:
        super().__init__(placeholder=t(lang, "step_a_desc"), min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction) -> None:
        view = self.view
        assert isinstance(view, ArtTypeView)
        ticket = view.cog.store.get_by_channel_id(view.channel_id)
        if not ticket:
            await interaction.response.send_message("Ticket not found.", ephemeral=True)
            return
        ticket.art_type = self.values[0]
        ticket.current_step = "has_artist"
        view.cog.store.upsert(ticket)
        await interaction.response.send_message("✅", ephemeral=True)
        await view.cog.send_current_step(interaction.channel, ticket)


class HasArtistView(BaseTicketView):
    def __init__(self, cog: "TicketsCog", channel_id: int, lang: str) -> None:
        super().__init__(cog, channel_id, step="has_artist")
        self.lang = lang

    @discord.ui.button(label="Yes", style=discord.ButtonStyle.success)
    async def yes_button(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        ticket = self.cog.store.get_by_channel_id(self.channel_id)
        assert ticket
        ticket.has_artist = True
        ticket.current_step = "artist_name"
        self.cog.store.upsert(ticket)
        await interaction.response.send_message("✅", ephemeral=True)
        await self.cog.send_current_step(interaction.channel, ticket)

    @discord.ui.button(label="No", style=discord.ButtonStyle.secondary)
    async def no_button(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        ticket = self.cog.store.get_by_channel_id(self.channel_id)
        assert ticket
        ticket.has_artist = False
        ticket.artist_name = None
        ticket.current_step = "deadline"
        self.cog.store.upsert(ticket)
        await interaction.response.send_message("✅", ephemeral=True)
        await self.cog.send_current_step(interaction.channel, ticket)

    async def on_timeout(self) -> None:
        self.children[0].label = t(self.lang, "yes")
        self.children[1].label = t(self.lang, "no")
        await super().on_timeout()


class ArtistNameView(BaseTicketView):
    def __init__(self, cog: "TicketsCog", channel_id: int) -> None:
        super().__init__(cog, channel_id, step="artist_name")
        options = [discord.SelectOption(label=name, value=name) for name in ARTISTS]
        self.add_item(ArtistNameSelect(options))


class ArtistNameSelect(discord.ui.Select):
    def __init__(self, options: list[discord.SelectOption]) -> None:
        super().__init__(placeholder="Selecione / Select", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction) -> None:
        view = self.view
        assert isinstance(view, ArtistNameView)
        ticket = view.cog.store.get_by_channel_id(view.channel_id)
        assert ticket
        ticket.artist_name = self.values[0]
        ticket.current_step = "deadline"
        view.cog.store.upsert(ticket)
        await interaction.response.send_message("✅", ephemeral=True)
        await view.cog.send_current_step(interaction.channel, ticket)


class DeadlineView(BaseTicketView):
    def __init__(self, cog: "TicketsCog", channel_id: int, lang: str) -> None:
        super().__init__(cog, channel_id, step="deadline")
        options = [discord.SelectOption(label=(pt if lang == "pt" else en), value=value) for value, pt, en in DEADLINE_OPTIONS]
        self.add_item(DeadlineSelect(options, lang))


class DeadlineSelect(discord.ui.Select):
    def __init__(self, options: list[discord.SelectOption], lang: str) -> None:
        super().__init__(placeholder=t(lang, "step_d_title"), min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction) -> None:
        view = self.view
        assert isinstance(view, DeadlineView)
        ticket = view.cog.store.get_by_channel_id(view.channel_id)
        assert ticket
        ticket.deadline = self.values[0]
        ticket.current_step = "budget_mode"
        view.cog.store.upsert(ticket)
        await interaction.response.send_message("✅", ephemeral=True)
        await view.cog.send_current_step(interaction.channel, ticket)


class BudgetModeView(BaseTicketView):
    def __init__(self, cog: "TicketsCog", channel_id: int, lang: str) -> None:
        super().__init__(cog, channel_id, step="budget_mode")
        self.lang = lang

    @discord.ui.button(label="Have budget", style=discord.ButtonStyle.success)
    async def have_budget(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        await interaction.response.send_modal(BudgetModal(self.cog, self.channel_id))

    @discord.ui.button(label="Want quote", style=discord.ButtonStyle.primary)
    async def want_quote(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        ticket = self.cog.store.get_by_channel_id(self.channel_id)
        assert ticket
        ticket.budget_mode = "want_quote"
        ticket.budget_value = None
        ticket.current_step = "details"
        self.cog.store.upsert(ticket)
        await interaction.response.send_message("✅", ephemeral=True)
        await self.cog.send_details_modal(interaction)

    @discord.ui.button(label="Not sure", style=discord.ButtonStyle.secondary)
    async def not_sure(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        ticket = self.cog.store.get_by_channel_id(self.channel_id)
        assert ticket
        ticket.budget_mode = "unsure"
        ticket.budget_value = None
        ticket.current_step = "details"
        self.cog.store.upsert(ticket)
        await interaction.response.send_message("✅", ephemeral=True)
        await self.cog.send_details_modal(interaction)

    async def on_timeout(self) -> None:
        self.children[0].label = t(self.lang, "budget_have")
        self.children[1].label = t(self.lang, "budget_want")
        self.children[2].label = t(self.lang, "budget_unsure")
        await super().on_timeout()


class BudgetModal(discord.ui.Modal, title="Budget"):
    budget_value = discord.ui.TextInput(label="Budget", required=True, max_length=100)

    def __init__(self, cog: "TicketsCog", channel_id: int) -> None:
        super().__init__()
        self.cog = cog
        self.channel_id = channel_id

    async def on_submit(self, interaction: discord.Interaction) -> None:
        ticket = self.cog.store.get_by_channel_id(self.channel_id)
        if not ticket or interaction.user.id != ticket.user_id or ticket.current_step != "budget_mode":
            await interaction.response.send_message("Invalid step.", ephemeral=True)
            return
        ticket.budget_mode = "have_budget"
        ticket.budget_value = str(self.budget_value)
        ticket.current_step = "details"
        self.cog.store.upsert(ticket)
        await interaction.response.send_message("✅", ephemeral=True)
        await self.cog.send_details_modal(interaction)


class DetailsModal(discord.ui.Modal, title="Details"):
    description_input = discord.ui.TextInput(label="Description", required=True, style=discord.TextStyle.paragraph, max_length=1000)
    references_input = discord.ui.TextInput(label="References", required=False, style=discord.TextStyle.paragraph, max_length=1000)
    notes_input = discord.ui.TextInput(label="Notes", required=False, style=discord.TextStyle.paragraph, max_length=1000)

    def __init__(self, cog: "TicketsCog", channel_id: int, lang: str) -> None:
        super().__init__()
        self.cog = cog
        self.channel_id = channel_id
        self.title = t(lang, "step_f_modal_title")
        self.description_input.label = t(lang, "desc_field")
        self.references_input.label = t(lang, "refs_field")
        self.notes_input.label = t(lang, "notes_field")

    async def on_submit(self, interaction: discord.Interaction) -> None:
        ticket = self.cog.store.get_by_channel_id(self.channel_id)
        if not ticket or interaction.user.id != ticket.user_id or ticket.current_step != "details":
            await interaction.response.send_message("Invalid step.", ephemeral=True)
            return

        ticket.description = str(self.description_input)
        ticket.references = str(self.references_input) or None
        ticket.notes = str(self.notes_input) or None
        ticket.current_step = "review"
        self.cog.store.upsert(ticket)
        await interaction.response.send_message("✅", ephemeral=True)
        await self.cog.post_summary_and_controls(interaction.channel, ticket, ping_support=False)


class TicketControlView(discord.ui.View):
    def __init__(self, cog: "TicketsCog", channel_id: int, lang: str) -> None:
        super().__init__(timeout=None)
        self.cog = cog
        self.channel_id = channel_id
        self.lang = lang

    @discord.ui.button(label="Edit", style=discord.ButtonStyle.secondary, custom_id="ticket:edit")
    async def edit(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        ticket = self.cog.store.get_by_channel_id(self.channel_id)
        if not ticket:
            await interaction.response.send_message("Ticket not found.", ephemeral=True)
            return
        if interaction.user.id != ticket.user_id:
            await interaction.response.send_message(t(ticket.language or "pt", "only_ticket_owner"), ephemeral=True)
            return
        await interaction.response.send_message(view=EditStepView(self.cog, self.channel_id, ticket.language or "pt"), ephemeral=True)

    @discord.ui.button(label="Finish", style=discord.ButtonStyle.success, custom_id="ticket:finish")
    async def finish(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        ticket = self.cog.store.get_by_channel_id(self.channel_id)
        if not ticket:
            await interaction.response.send_message("Ticket not found.", ephemeral=True)
            return
        if interaction.user.id != ticket.user_id:
            await interaction.response.send_message(t(ticket.language or "pt", "only_ticket_owner"), ephemeral=True)
            return
        await self.cog.post_summary_and_controls(interaction.channel, ticket, ping_support=True)
        await interaction.response.send_message(t(ticket.language or "pt", "summary_done"), ephemeral=True)

    @discord.ui.button(label="Close", style=discord.ButtonStyle.danger, custom_id="ticket:close")
    async def close(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        await self.cog.close_ticket_from_interaction(interaction, self.channel_id)

    async def on_timeout(self) -> None:
        self.children[0].label = t(self.lang, "edit_answers")
        self.children[1].label = t(self.lang, "finish_call")
        self.children[2].label = t(self.lang, "close_ticket")


class EditStepView(discord.ui.View):
    def __init__(self, cog: "TicketsCog", channel_id: int, lang: str) -> None:
        super().__init__(timeout=120)
        self.cog = cog
        self.channel_id = channel_id

        options = [
            discord.SelectOption(label=t(lang, "edit_restart"), value="art_type"),
            discord.SelectOption(label="Etapa A / Step A", value="art_type"),
            discord.SelectOption(label="Etapa B / Step B", value="has_artist"),
            discord.SelectOption(label="Etapa C / Step C", value="artist_name"),
            discord.SelectOption(label="Etapa D / Step D", value="deadline"),
            discord.SelectOption(label="Etapa E / Step E", value="budget_mode"),
            discord.SelectOption(label="Etapa F / Step F", value="details"),
        ]
        self.add_item(EditStepSelect(options, lang))


class EditStepSelect(discord.ui.Select):
    def __init__(self, options: list[discord.SelectOption], lang: str) -> None:
        super().__init__(placeholder=t(lang, "edit_select_placeholder"), min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction) -> None:
        view = self.view
        assert isinstance(view, EditStepView)
        ticket = view.cog.store.get_by_channel_id(view.channel_id)
        assert ticket

        chosen = self.values[0]
        # Limpa campos a partir da etapa escolhida.
        if chosen == "art_type":
            ticket.art_type = None
            ticket.has_artist = None
            ticket.artist_name = None
            ticket.deadline = None
            ticket.budget_mode = None
            ticket.budget_value = None
            ticket.description = None
            ticket.references = None
            ticket.notes = None
        elif chosen == "has_artist":
            ticket.has_artist = None
            ticket.artist_name = None
            ticket.deadline = None
            ticket.budget_mode = None
            ticket.budget_value = None
            ticket.description = None
            ticket.references = None
            ticket.notes = None
        elif chosen == "artist_name":
            ticket.artist_name = None
            ticket.deadline = None
            ticket.budget_mode = None
            ticket.budget_value = None
            ticket.description = None
            ticket.references = None
            ticket.notes = None
        elif chosen == "deadline":
            ticket.deadline = None
            ticket.budget_mode = None
            ticket.budget_value = None
            ticket.description = None
            ticket.references = None
            ticket.notes = None
        elif chosen == "budget_mode":
            ticket.budget_mode = None
            ticket.budget_value = None
            ticket.description = None
            ticket.references = None
            ticket.notes = None
        elif chosen == "details":
            ticket.description = None
            ticket.references = None
            ticket.notes = None

        ticket.current_step = chosen
        view.cog.store.upsert(ticket)
        await interaction.response.send_message(t(ticket.language or "pt", "edit_success"), ephemeral=True)
        await view.cog.send_current_step(interaction.channel, ticket)
