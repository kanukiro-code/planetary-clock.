import discord
from discord import app_commands
from discord.ext import tasks
from datetime import datetime, timezone, timedelta
from threading import Thread
from http.server import HTTPServer, BaseHTTPRequestHandler
import json
import os

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Planetary Clock Multi-Server Bot is Running!")

def run_web():
    port = int(os.environ.get("PORT", 8000))
    HTTPServer(("0.0.0.0", port), Handler).serve_forever()

Thread(target=run_web, daemon=True).start()

CONFIG_FILE = "servers.json"
DEFAULT_CHANNEL_ID = 1580484609160781874

MONTHS = [
    ("Aurelia", "🌸 Verdant Bloom"),
    ("Floris", "🌸 Verdant Bloom"),
    ("Sylphira", "🌸 Verdant Bloom"),
    ("Solaris", "☀️ Solar Zenith"),
    ("Ignis", "☀️ Solar Zenith"),
    ("Helion", "☀️ Solar Zenith"),
    ("Velora", "🍂 Amber Drift"),
    ("Umbra", "🍂 Amber Drift"),
    ("Noctis", "🍂 Amber Drift"),
    ("Glacis", "❄️ Frost Veil"),
    ("Borealis", "❄️ Frost Veil"),
    ("Astralis", "❄️ Frost Veil"),
]

WEEKDAYS = [
    "Solday",
    "Lunday",
    "Pyreday",
    "Aquaday",
    "Verdaday",
    "Aetherday",
    "Starday",
]

IST = timezone(timedelta(hours=5, minutes=30))

DEFAULT_CFG = {
    "channel_id": DEFAULT_CHANNEL_ID,
    "hours_per_day": 26,
    "days_per_year": 420,
    "epoch": datetime(2026, 9, 30, tzinfo=IST).isoformat(),
}

def load_data():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            data = json.load(f)
    else:
        data = {}

    if "default_planetary" not in data:
        data["default_planetary"] = DEFAULT_CFG.copy()
    return data

def save_data(data):
    with open(CONFIG_FILE, "w") as f:
        json.dump(data, f, indent=2)

class PlanetaryBot(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default())
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        await self.tree.sync()

client = PlanetaryBot()

def get_world_info(cfg):
    epoch = datetime.fromisoformat(cfg["epoch"])
    now = datetime.now(IST)
    elapsed_hours = max(0, (now - epoch).total_seconds() / 3600)

    hours_per_day = cfg["hours_per_day"]
    days_per_year = cfg["days_per_year"]

    total_days = int(elapsed_hours // hours_per_day)
    year = (total_days // days_per_year) + 1
    day_of_year = (total_days % days_per_year) + 1  # 1 to 420

    month_idx = min(11, (day_of_year - 1) // 35)
    date_of_month = ((day_of_year - 1) % 35) + 1
    month_name, season_name = MONTHS[month_idx]
    weekday_name = WEEKDAYS[total_days % 7]

    hour = int(elapsed_hours % hours_per_day)
    minute = int((elapsed_hours * 60) % 60)

    ratio = hour / hours_per_day
    if ratio < 0.23:
        phase = "🌙 Deep Night"
    elif ratio < 0.50:
        phase = "🌅 Dawn"
    elif ratio < 0.77:
        phase = "☀️ High Day"
    else:
        phase = "🌆 Dusk"

    channel_label = f"🪐・Y{year} {month_name} {date_of_month} | {hour:02d}:{minute:02d} {phase}"
    return {
        "year": year,
        "day_of_year": day_of_year,
        "days_left": days_per_year - day_of_year,
        "month_num": month_idx + 1,
        "month_name": month_name,
        "date": date_of_month,
        "weekday": weekday_name,
        "season": season_name,
        "hour": hour,
        "minute": minute,
        "phase": phase,
        "channel_label": channel_label,
    }

@client.tree.command(name="setup_clock", description="Set up a live custom world clock on a voice channel")
@app_commands.describe(
    channel="Locked Voice Channel where time will display",
    hours_per_day="Hours in 1 day (Default: 26 for Planetary)",
    days_per_year="Days in 1 year (Default: 420 for Planetary)",
    start_date="World start date in YYYY-MM-DD format (Default: 2026-09-30)"
)
@app_commands.checks.has_permissions(manage_channels=True)
async def setup_clock(
    interaction: discord.Interaction,
    channel: discord.VoiceChannel,
    hours_per_day: int = 26,
    days_per_year: int = 420,
    start_date: str = "2026-09-30"
):
    await interaction.response.defer(ephemeral=True)
    try:
        epoch_dt = datetime.strptime(start_date, "%Y-%m-%d").replace(tzinfo=IST)
    except ValueError:
        await interaction.followup.send("❌ Invalid date! Use `YYYY-MM-DD` (e.g. `2026-09-30`).")
        return

    data = load_data()
    cfg = {
        "channel_id": channel.id,
        "hours_per_day": max(1, hours_per_day),
        "days_per_year": max(1, days_per_year),
        "epoch": epoch_dt.isoformat()
    }
    data[str(interaction.guild_id)] = cfg
    if channel.id == DEFAULT_CHANNEL_ID and "default_planetary" in data:
        del data["default_planetary"]
    save_data(data)

    info = get_world_info(cfg)
    try:
        await channel.edit(name=info["channel_label"])
        await interaction.followup.send(
            f"✅ **Live World Clock Activated!**\n"
            f"• **Channel:** {channel.mention}\n"
            f"• **Date:** `{info['date']} {info['month_name']}, Year {info['year']}` ({info['weekday']})\n"
            f"• **Season:** {info['season']}\n"
            f"• **Channel Display:** `{info['channel_label']}`"
        )
    except discord.Forbidden:
        await interaction.followup.send(
            f"⚠️ Clock saved, lekin mujhe {channel.mention} ka naam badalne ki **Manage Channels** permission nahi hai!"
        )

@client.tree.command(name="world_date", description="Check the full current Planetary date, month, season, and time")
async def world_date(interaction: discord.Interaction):
    data = load_data()
    cfg = data.get(str(interaction.guild_id), DEFAULT_CFG)

    info = get_world_info(cfg)
    embed = discord.Embed(
        title="🪐 Planetary Cosmic Almanac",
        color=discord.Color.purple()
    )
    embed.add_field(
        name="📅 Current Date",
        value=f"**{info['date']} {info['month_name']}, Year {info['year']}** (`{info['weekday']}`)",
        inline=False
    )
    embed.add_field(
        name="⏰ Planetary Time",
        value=f"**{info['hour']:02d}:{info['minute']:02d}** ({info['phase']})",
        inline=True
    )
    embed.add_field(
        name="🌿 Season",
        value=info["season"],
        inline=True
    )
    embed.add_field(
        name="📆 Year Progress",
        value=f"Day **{info['day_of_year']} / 420** ({info['days_left']} days left)",
        inline=False
    )
    await interaction.response.send_message(embed=embed)

@client.tree.command(name="stop_clock", description="Stop the live world clock in this server")
@app_commands.checks.has_permissions(manage_channels=True)
async def stop_clock(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    data = load_data()
    if str(interaction.guild_id) in data:
        del data[str(interaction.guild_id)]
        save_data(data)
        await interaction.followup.send("🛑 World clock stopped for this server.")
    else:
        await interaction.followup.send("ℹ️ No active clock found in this server.")

@tasks.loop(minutes=15)
async def update_all_clocks():
    data = load_data()
    seen_channels = set()
    for guild_id, cfg in list(data.items()):
        ch_id = cfg["channel_id"]
        if ch_id in seen_channels:
            continue
        seen_channels.add(ch_id)
        channel = client.get_channel(ch_id) or await client.fetch_channel(ch_id)
        if channel:
            try:
                info = get_world_info(cfg)
                if channel.name != info["channel_label"]:
                    await channel.edit(name=info["channel_label"])
            except Exception as e:
                print(f"Error updating {guild_id}: {e}")

@update_all_clocks.before_loop
async def before_update_clocks():
    await client.wait_until_ready()

@client.event
async def on_ready():
    print(f"Logged in as {client.user} | Serving {len(client.guilds)} servers")
    if not update_all_clocks.is_running():
        update_all_clocks.start()

TOKEN = os.environ.get("TOKEN")
client.run(TOKEN)
