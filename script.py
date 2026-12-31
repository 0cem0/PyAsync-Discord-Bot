import asyncio
import os

import aiohttp
import discord
from discord.ext import commands
from dotenv import load_dotenv

intents = discord.Intents.default()
intents.message_content = True


class Bot(commands.Bot):
    async def setup_hook(self):
        await self.load_extension("audit")
        await self.tree.sync()


bot = Bot(
    command_prefix="!",
    intents=intents,
    allowed_mentions=discord.AllowedMentions(everyone=False, roles=False),
)

@bot.event
async def on_ready():
    print(f"[+] Bot connecté en tant que {bot.user.name} (ID: {bot.user.id})")
    print("--------------------------------------------------")


@bot.event
async def on_message(message):

    if message.author == bot.user:
        return

    if "bonjour" in message.content.lower():
        await message.channel.send(f"Salut {message.author.mention} ! 👋")

    await bot.process_commands(message)


@bot.command()
async def ping(ctx):
    latence = round(bot.latency * 1000)
    await ctx.send(f"Latence : **{latence}ms**")

@bot.command()
async def timer(ctx, secondes : int):
     await ctx.send(f"Minuteur lancé pour {secondes} secondes...")
     
     await asyncio.sleep(secondes)

     await ctx.send(f"🔔 {ctx.author.mention}, ton minuteur de {secondes}s est terminé !")

@bot.command()
async def crypto(ctx, nom_crypto: str):
    url = f"https://api.coingecko.com/api/v3/simple/price?ids={nom_crypto.lower()}&vs_currencies=eur"
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as reponse:

            data = await reponse.json()

            prix = data.get(nom_crypto.lower(), {}).get("eur")

            if prix:
                await ctx.send(
                    f"Le prix de {nom_crypto} est de **{prix} €**"
                )
            else:
                await ctx.send(f"Crypto {nom_crypto} introuvable.")

if __name__ == "__main__":
    load_dotenv()
    TOKEN = os.getenv("DISCORD_TOKEN")
    if not TOKEN:
        raise SystemExit("DISCORD_TOKEN manquant dans le fichier .env")
    bot.run(TOKEN, root_logger=True)
