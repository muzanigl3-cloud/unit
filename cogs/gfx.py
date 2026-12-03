import asyncio
import discord
from discord import app_commands
from discord.ext import commands

from services.supabase_db import SupabaseService
from services.gfx_generator import generate_points_table_gfx


class RecentRoundsSelectView(discord.ui.View):
    def __init__(self, db: SupabaseService, records: list[dict]):
        super().__init__(timeout=180)
        self.db = db
        options = [
            discord.SelectOption(
                label=f"{r['tournament_name']} - {r['round_name']}"[:100],
                description=f"{r['group_round_name']} | ID: {r['id'][:8]}",
                value=r["id"],
            )
            for r in records
        ]
        self.select = discord.ui.Select(placeholder="Select a saved round to render GFX...", options=options)
        self.select.callback = self.on_select
        self.add_item(self.select)

    async def on_select(self, interaction: discord.Interaction):
        await interaction.response.defer(thinking=True)
        record = await self.db.get_result_by_id(self.select.values[0])
        if not record:
            return await interaction.followup.send("Record not found.")

        png_buf = await asyncio.to_thread(
            generate_points_table_gfx,
            record["tournament_name"],
            record["group_round_name"],
            record["round_name"],
            record["qualifying_teams"],
            record["standings"],
        )
        await interaction.followup.send(
            content=f"**{record['tournament_name']} — {record['round_name']}**",
            file=discord.File(png_buf, filename="unity_points_table.png"),
        )


class GfxCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.db = SupabaseService()

    @app_commands.command(name="gfx", description="Generate standalone Unity Esports points table graphics.")
    @app_commands.describe(record_id="Optional Supabase Record ID. Leave blank to choose from recent rounds.")
    async def gfx(self, interaction: discord.Interaction, record_id: str | None = None):
        await interaction.response.defer(thinking=True)

        if record_id:
            record = await self.db.get_result_by_id(record_id.strip())
            if not record:
                return await interaction.followup.send(f"No saved results found for ID `{record_id}`.")
            png_buf = await asyncio.to_thread(
                generate_points_table_gfx,
                record["tournament_name"],
                record["group_round_name"],
                record["round_name"],
                record["qualifying_teams"],
                record["standings"],
            )
            return await interaction.followup.send(
                content=f"**{record['tournament_name']} — {record['round_name']}**",
                file=discord.File(png_buf, filename="unity_points_table.png"),
            )

        recent = await self.db.get_recent_results(limit=10)
        if not recent:
            return await interaction.followup.send("No finalized results exist in Supabase yet. Run `/calculate` first.")

        await interaction.followup.send(
            "Select a saved round to generate Unity Esports GFX:",
            view=RecentRoundsSelectView(self.db, recent),
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(GfxCog(bot))
