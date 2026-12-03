import os
import discord
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()


class UnityPointsBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True  # Required to read slot/lobby/result replies
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        await self.load_extension("cogs.calculate")
        await self.load_extension("cogs.gfx")
        await self.tree.sync()


if __name__ == "__main__":
    bot = UnityPointsBot()
    bot.run(os.environ["DISCORD_TOKEN"])
