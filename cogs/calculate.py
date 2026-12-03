import asyncio
from dataclasses import dataclass, field
from typing import Any
import discord
from discord import app_commands
from discord.ext import commands

from services.gemini_parser import GeminiMatchParser
from services.supabase_db import SupabaseService
from services.excel_exporter import generate_excel_bytes
from services.gfx_generator import generate_points_table_gfx


@dataclass
class CalcSession:
    user_id: int
    channel_id: int
    step: str = "slot_list"
    slot_text: str = ""
    slot_images: list[tuple[bytes, str]] = field(default_factory=list)
    lobby_info: str = ""
    result_text: str = ""
    result_images: list[tuple[bytes, str]] = field(default_factory=list)
    standings: list[dict[str, Any]] = field(default_factory=list)
    notes: str = ""
    tournament_name: str = ""
    group_round_name: str = ""
    round_name: str = ""
    qualifying_teams: int = 8
    cancelled: bool = False


class StepControlView(discord.ui.View):
    def __init__(self, cog: "CalculateCog", session: CalcSession, allow_reverse: bool = False):
        super().__init__(timeout=600)
        self.cog = cog
        self.session = session
        if not allow_reverse:
            self.remove_item(self.reverse_btn)

    @discord.ui.button(label="Reverse Step", style=discord.ButtonStyle.secondary)
    async def reverse_btn(self, interaction: discord.Interaction, _: discord.ui.Button):
        if interaction.user.id != self.session.user_id:
            return await interaction.response.send_message("Not your session.", ephemeral=True)
        await interaction.response.defer()
        await self.cog.go_back_step(interaction, self.session)

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.danger)
    async def cancel_btn(self, interaction: discord.Interaction, _: discord.ui.Button):
        if interaction.user.id != self.session.user_id:
            return await interaction.response.send_message("Not your session.", ephemeral=True)
        self.session.cancelled = True
        self.cog.sessions.pop(self.session.user_id, None)
        await interaction.response.edit_message(content="Calculation workflow cancelled.", embed=None, view=None)


class ReviewResultsView(discord.ui.View):
    def __init__(self, cog: "CalculateCog", session: CalcSession):
        super().__init__(timeout=600)
        self.cog = cog
        self.session = session

    @discord.ui.button(label="Finalize", style=discord.ButtonStyle.success)
    async def finalize_btn(self, interaction: discord.Interaction, _: discord.ui.Button):
        if interaction.user.id != self.session.user_id:
            return await interaction.response.send_message("Not your session.", ephemeral=True)
        await interaction.response.send_modal(FinalizeMetadataModal(self.cog, self.session))

    @discord.ui.button(label="Reverse Step", style=discord.ButtonStyle.secondary)
    async def reverse_btn(self, interaction: discord.Interaction, _: discord.ui.Button):
        if interaction.user.id != self.session.user_id:
            return await interaction.response.send_message("Not your session.", ephemeral=True)
        await interaction.response.defer()
        await self.cog.go_back_step(interaction, self.session)

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.danger)
    async def cancel_btn(self, interaction: discord.Interaction, _: discord.ui.Button):
        if interaction.user.id != self.session.user_id:
            return await interaction.response.send_message("Not your session.", ephemeral=True)
        self.session.cancelled = True
        self.cog.sessions.pop(self.session.user_id, None)
        await interaction.response.edit_message(content="Calculation workflow cancelled.", embed=None, view=None)


class FinalizeMetadataModal(discord.ui.Modal, title="Finalize Points Table"):
    tournament_name = discord.ui.TextInput(label="Tournament Name", placeholder="Unity Championship S4", max_length=100)
    group_round_name = discord.ui.TextInput(label="Group Round Name", placeholder="Group A", max_length=60)
    round_name = discord.ui.TextInput(label="Round Name", placeholder="Quarter Finals - Day 1", max_length=60)

    def __init__(self, cog: "CalculateCog", session: CalcSession):
        super().__init__()
        self.cog = cog
        self.session = session

    async def on_submit(self, interaction: discord.Interaction):
        self.session.tournament_name = self.tournament_name.value.strip()
        self.session.group_round_name = self.group_round_name.value.strip()
        self.session.round_name = self.round_name.value.strip()

        view = QualifyingSelectView(self.cog, self.session)
        await interaction.response.send_message(
            "Select the **number of qualifying teams** to push to Supabase and generate exports:",
            view=view,
        )


class QualifyingSelectView(discord.ui.View):
    def __init__(self, cog: "CalculateCog", session: CalcSession):
        super().__init__(timeout=300)
        self.cog = cog
        self.session = session

        max_teams = max(1, min(len(session.standings), 25))
        options = [
            discord.SelectOption(label=f"Top {n} Teams Qualify", value=str(n))
            for n in range(1, max_teams + 1)
        ]
        self.select = discord.ui.Select(placeholder="Choose qualifying cutoff...", options=options)
        self.select.callback = self.on_select
        self.add_item(self.select)

    async def on_select(self, interaction: discord.Interaction):
        if interaction.user.id != self.session.user_id:
            return await interaction.response.send_message("Not your session.", ephemeral=True)

        await interaction.response.defer(thinking=True)
        self.session.qualifying_teams = int(self.select.values[0])

        saved = await self.cog.db.save_results(
            tournament_name=self.session.tournament_name,
            group_round_name=self.session.group_round_name,
            round_name=self.session.round_name,
            qualifying_teams=self.session.qualifying_teams,
            standings=self.session.standings,
            created_by=interaction.user.id,
        )

        excel_buf = await asyncio.to_thread(
            generate_excel_bytes,
            self.session.tournament_name,
            self.session.group_round_name,
            self.session.round_name,
            self.session.qualifying_teams,
            self.session.standings,
        )
        safe_name = f"{self.session.tournament_name}_{self.session.round_name}".replace(" ", "_")
        excel_file = discord.File(excel_buf, filename=f"{safe_name}.xlsx")

        gfx_view = GenerateGfxButtonView(self.session)
        self.cog.sessions.pop(self.session.user_id, None)

        await interaction.followup.send(
            content=(
                f"**Finalized & Saved to Supabase!**\n"
                f"Record ID: `{saved['id']}` (use this ID anytime with `/gfx`)\n"
                f"Qualifying Cutoff: **Top {self.session.qualifying_teams}**"
            ),
            file=excel_file,
            view=gfx_view,
        )

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.danger, row=1)
    async def cancel_btn(self, interaction: discord.Interaction, _: discord.ui.Button):
        if interaction.user.id != self.session.user_id:
            return await interaction.response.send_message("Not your session.", ephemeral=True)
        self.session.cancelled = True
        self.cog.sessions.pop(self.session.user_id, None)
        await interaction.response.edit_message(content="Finalization cancelled.", view=None)


class GenerateGfxButtonView(discord.ui.View):
    def __init__(self, session: CalcSession):
        super().__init__(timeout=600)
        self.session = session

    @discord.ui.button(label="Generate Unity Esports GFX", style=discord.ButtonStyle.primary)
    async def gfx_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(thinking=True)
        png_buf = await asyncio.to_thread(
            generate_points_table_gfx,
            self.session.tournament_name,
            self.session.group_round_name,
            self.session.round_name,
            self.session.qualifying_teams,
            self.session.standings,
        )
        button.disabled = True
        await interaction.followup.send(
            content="**Unity Esports Points Table GFX**",
            file=discord.File(png_buf, filename="unity_points_table.png"),
        )


class CalculateCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.parser = GeminiMatchParser()
        self.db = SupabaseService()
        self.sessions: dict[int, CalcSession] = {}

    @app_commands.command(name="calculate", description="Compile match results into a points table.")
    async def calculate(self, interaction: discord.Interaction):
        session = CalcSession(user_id=interaction.user.id, channel_id=interaction.channel_id)
        self.sessions[interaction.user.id] = session
        await interaction.response.send_message(
            embed=self._step_embed("Step 1/3: Slot List", "Reply in this channel with the **Slot List** (text or screenshot)."),
            view=StepControlView(self, session, allow_reverse=False),
        )
        self.bot.loop.create_task(self._await_step_input(interaction.channel, session))

    def _step_embed(self, title: str, desc: str) -> discord.Embed:
        return discord.Embed(title=title, description=desc, color=0x00F5D4)

    async def go_back_step(self, interaction: discord.Interaction, session: CalcSession):
        prev_map = {
            "lobby_access": ("slot_list", "Step 1/3: Slot List", "Reply with the **Slot List** (text or screenshot).", False),
            "result_access": ("lobby_access", "Step 2/3: Lobby Access", "Reply with **Lobby Access** details or lobby screenshot.", True),
            "review": ("result_access", "Step 3/3: Result Access", "Reply with **Result Access** (match result screenshots or text).", True),
        }
        if session.step not in prev_map:
            return
        new_step, title, desc, allow_rev = prev_map[session.step]
        session.step = new_step
        await interaction.followup.send(
            embed=self._step_embed(title, desc),
            view=StepControlView(self, session, allow_reverse=allow_rev),
        )
        self.bot.loop.create_task(self._await_step_input(interaction.channel, session))

    async def _extract_images(self, message: discord.Message) -> list[tuple[bytes, str]]:
        images = []
        for att in message.attachments:
            if att.content_type and att.content_type.startswith("image/"):
                images.append((await att.read(), att.content_type))
        return images

    async def _await_step_input(self, channel: discord.abc.Messageable, session: CalcSession):
        expected_step = session.step

        def check(m: discord.Message) -> bool:
            return m.author.id == session.user_id and m.channel.id == session.channel_id

        try:
            msg = await self.bot.wait_for("message", check=check, timeout=300)
        except asyncio.TimeoutError:
            if not session.cancelled and session.step == expected_step:
                self.sessions.pop(session.user_id, None)
                await channel.send(f"<@{session.user_id}> Calculation timed out and was cancelled.")
            return

        if session.cancelled or session.step != expected_step:
            return

        if session.step == "slot_list":
            session.slot_text = msg.content
            session.slot_images = await self._extract_images(msg)
            session.step = "lobby_access"
            await channel.send(
                embed=self._step_embed("Step 2/3: Lobby Access", "Reply with **Lobby Access** details (lobby ID/roster/screenshot)."),
                view=StepControlView(self, session, allow_reverse=True),
            )
            self.bot.loop.create_task(self._await_step_input(channel, session))

        elif session.step == "lobby_access":
            session.lobby_info = msg.content
            session.step = "result_access"
            await channel.send(
                embed=self._step_embed("Step 3/3: Result Access", "Reply with **Result Access** (upload match result screenshots or paste results)."),
                view=StepControlView(self, session, allow_reverse=True),
            )
            self.bot.loop.create_task(self._await_step_input(channel, session))

        elif session.step == "result_access":
            session.result_text = msg.content
            session.result_images = await self._extract_images(msg)
            session.step = "review"
            status_msg = await channel.send("Compiling standings with Gemini...")

            try:
                compiled = await self.parser.compile_results(
                    slot_list_text=session.slot_text,
                    slot_images=session.slot_images,
                    lobby_info=session.lobby_info,
                    result_text=session.result_text,
                    result_images=session.result_images,
                )
                session.standings = [t.model_dump() for t in compiled.standings]
                session.notes = compiled.notes
            except Exception as e:
                session.step = "result_access"
                await status_msg.edit(content=f"Failed to parse results: `{e}`. Please re-submit Result Access or Cancel.")
                self.bot.loop.create_task(self._await_step_input(channel, session))
                return

            lines = [
                f"`#{t['rank']:02d}` **{t['team_name']}** — WWCD: `{t['wwcd']}` | Place: `{t['placement_points']}` | Kills: `{t['kill_points']}` | **Total: `{t['total_points']}`**"
                for t in session.standings
            ]
            embed = discord.Embed(
                title="Compiled Points Table Preview",
                description="\n".join(lines[:20]) or "No teams parsed.",
                color=0x0A1128,
            )
            if session.notes:
                embed.set_footer(text=f"Note: {session.notes}")

            await status_msg.edit(content=None, embed=embed, view=ReviewResultsView(self, session))


async def setup(bot: commands.Bot):
    await bot.add_cog(CalculateCog(bot))
