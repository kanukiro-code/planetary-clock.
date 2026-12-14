import discord
from discord import app_commands
from discord.ext import tasks
from datetime import datetime, timezone, timedelta
from threading import Thread
from http.server import HTTPServer, BaseHTTPRequestHandler
from bs4 import BeautifulSoup
from urllib.parse import urljoin
import urllib.request
import feedparser
import asyncio
import json
import os
import re

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/plain")
        self.end_headers()
        self.wfile.write(b"Planetary Clock & Global Release Tracker Bot is Running!")

    def do_HEAD(self):
        self.send_response(200)
        self.send_header("Content-type", "text/plain")
        self.end_headers()

    def log_message(self, format, *args):
        return

def run_web():
    port = int(os.environ.get("PORT", 8000))
    HTTPServer(("0.0.0.0", port), Handler).serve_forever()

Thread(target=run_web, daemon=True).start()

CONFIG_FILE = "servers.json"
FEEDS_FILE = "feeds.json"
DEFAULT_CHANNEL_ID = 1580484609160781874

TORAM_RSS_URL = "https://en.toram.jp/information/rss/"

RSS_SOURCES = {
    "toram_news": {
        "name": "Toram Online • News & Events",
        "icon": "https://en.toram.jp/favicon.ico",
        "type": "rss",
        "url": TORAM_RSS_URL,
        "color": 0x3498DB,
        "keywords": None,
    },
    "toram_equip": {
        "name": "Toram Online • Weapons & Armors",
        "icon": "https://en.toram.jp/favicon.ico",
        "type": "rss",
        "url": TORAM_RSS_URL,
        "color": 0xE67E22,
        "keywords": ["recipe", "weapon", "armor", "equipment", "blacksmith", "gear", "shield", "additional"],
    },
    "toram_crysta": {
        "name": "Toram Online • Crystas & Bosses",
        "icon": "https://en.toram.jp/favicon.ico",
        "type": "rss",
        "url": TORAM_RSS_URL,
        "color": 0x1ABC9C,
        "keywords": ["crysta", "boss", "high difficulty", "raid", "xtal", "battle"],
    },
    "toram_avatar": {
        "name": "Toram Online • Avatars & Orb Shop",
        "icon": "https://en.toram.jp/favicon.ico",
        "type": "rss",
        "url": TORAM_RSS_URL,
        "color": 0xFF69B4,
        "keywords": ["avatar", "costume", "orb shop", "chest", "fashion", "wing", "accessory"],
    },
    "movies": {
        "name": "Global Movies • New Releases",
        "icon": "https://www.imdb.com/favicon.ico",
        "type": "global_movies",
        "color": 0xE74C3C,
        "keywords": None,
    },
    "series": {
        "name": "TVmaze.com • Series & TV",
        "icon": "https://static.tvmaze.com/images/favico/favicon-32x32.png",
        "type": "tvmaze",
        "color": 0xD35400,
        "keywords": None,
    },
    "anime": {
        "name": "AniList.co • Anime Releases",
        "icon": "https://anilist.co/img/icons/favicon-32x32.png",
        "type": "anilist",
        "color": 0xFF85A2,
        "keywords": None,
    },
    "books": {
        "name": "OpenLibrary.org • Book Releases",
        "icon": "https://openlibrary.org/static/images/openlibrary-logo-tighter.svg",
        "type": "global_books",
        "color": 0x2ECC71,
        "keywords": None,
    },
    "music": {
        "name": "Deezer.com • Global Music Drops",
        "icon": "https://e-cdns-files.dzcdn.net/cache/images/common/favicon/favicon-32x32.42917d14e8cb0cc4045c827251b57c0e.png",
        "type": "global_music",
        "color": 0xF1C40F,
        "keywords": None,
    },
}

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

def load_feeds():
    if os.path.exists(FEEDS_FILE):
        with open(FEEDS_FILE, "r") as f:
            data = json.load(f)
    else:
        data = {}
    data.setdefault("channels", {})
    data.setdefault("roles", {})
    data.setdefault("posted", {})
    data.setdefault("interval_minutes", 30)
    return data

def save_feeds(data):
    with open(FEEDS_FILE, "w") as f:
        json.dump(data, f, indent=2)

def clean_html(raw_html):
    text = re.sub(r"<[^>]+>", "", raw_html or "")
    text = re.sub(r"\s+", " ", text).strip()
    return text[:160] + ("..." if len(text) > 160 else "")

def fetch_anilist_episodes():
    now_ts = int(datetime.now(timezone.utc).timestamp())
    start_ts = now_ts - 86400
    query = """
    query ($start: Int, $end: Int) {
      Page(page: 1, perPage: 12) {
        airingSchedules(airingAt_greater: $start, airingAt_lesser: $end, sort: TIME_DESC) {
          id
          episode
          media {
            title { english romaji }
            siteUrl
            isAdult
            coverImage { extraLarge large }
            externalLinks { site }
          }
        }
      }
    }
    """
    payload = json.dumps({
        "query": query,
        "variables": {"start": start_ts, "end": now_ts}
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://graphql.anilist.co",
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": "PlanetaryBot/1.0"}
    )
    raw = urllib.request.urlopen(req, timeout=10).read().decode("utf-8", errors="ignore")
    schedules = json.loads(raw).get("data", {}).get("Page", {}).get("airingSchedules", [])
    entries = []
    for item in schedules:
        media = item.get("media", {})
        if media.get("isAdult"):
            continue
        title_obj = media.get("title", {})
        anime_name = title_obj.get("english") or title_obj.get("romaji") or "New Anime"
        ep_num = item.get("episode", 1)
        platforms = [l.get("site") for l in media.get("externalLinks", []) if l.get("site") in ["Crunchyroll", "Netflix", "Hulu", "Disney Plus", "Amazon Prime Video", "Bilibili TV"]]
        plat_note = f" on {platforms[0]}" if platforms else ""
        cover = (media.get("coverImage") or {}).get("extraLarge") or (media.get("coverImage") or {}).get("large")
        entries.append({
            "id": f"anilist-{item.get('id')}",
            "title": anime_name,
            "link": media.get("siteUrl", ""),
            "summary": f"Ep {ep_num} is out now{plat_note}!",
            "image": cover,
        })
    return entries

def fetch_tvmaze_episodes():
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    url = f"https://api.tvmaze.com/schedule/web?date={today_str}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    raw = urllib.request.urlopen(req, timeout=10).read().decode("utf-8", errors="ignore")
    items = json.loads(raw)
    entries = []
    for ep in items:
        embedded = ep.get("_embedded", {})
        show = embedded.get("show", {})
        if show.get("language") != "English":
            continue
        show_name = show.get("name", "Unknown Show")
        season = ep.get("season", 1)
        number = ep.get("number", 1)
        ep_name = ep.get("name", f"Episode {number}")
        web_channel = (show.get("webChannel") or show.get("network") or {}).get("name", "Streaming")
        img = (ep.get("image") or show.get("image") or {}).get("original")
        entries.append({
            "id": f"tvmaze-{ep.get('id')}",
            "title": show_name,
            "link": ep.get("url") or show.get("url") or "",
            "summary": f"S{season:02d}E{number:02d} (\"{ep_name}\") is out on {web_channel}!",
            "image": img,
        })
    return entries[:12]

def fetch_global_movies():
    url = "https://yts.mx/api/v2/list_movies.json?limit=12&sort_by=date_added"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    raw = urllib.request.urlopen(req, timeout=10).read().decode("utf-8", errors="ignore")
    movies = json.loads(raw).get("data", {}).get("movies", [])
    entries = []
    for m in movies:
        title = m.get("title_english") or m.get("title") or "New Movie"
        year = m.get("year", "")
        genres = " • ".join((m.get("genres") or ["Movie"])[:2])
        rating = m.get("rating")
        imdb_code = m.get("imdb_code")
        link = f"https://www.imdb.com/title/{imdb_code}/" if imdb_code else m.get("url", "")
        poster = m.get("large_cover_image") or m.get("medium_cover_image")
        rate_str = f" • ⭐ {rating}/10" if rating else ""
        entries.append({
            "id": f"movie-{m.get('id')}",
            "title": f"{title} ({year})" if year else title,
            "link": link,
            "summary": f"{genres} movie is out now!{rate_str}",
            "image": poster,
        })
    return entries

def fetch_global_books():
    year = datetime.now(timezone.utc).year
    url = f"https://openlibrary.org/search.json?q=first_publish_year:{year}&sort=new&limit=12"
    req = urllib.request.Request(url, headers={"User-Agent": "PlanetaryBot/1.0"})
    raw = urllib.request.urlopen(req, timeout=10).read().decode("utf-8", errors="ignore")
    docs = json.loads(raw).get("docs", [])
    entries = []
    for b in docs:
        title = b.get("title", "New Book")
        authors = ", ".join((b.get("author_name") or ["Unknown Author"])[:2])
        key = b.get("key", "")
        cover_id = b.get("cover_i")
        if not cover_id:
            continue
        poster = f"https://covers.openlibrary.org/b/id/{cover_id}-L.jpg"
        entries.append({
            "id": f"book-{key}",
            "title": f"{title} — {authors}",
            "link": f"https://openlibrary.org{key}" if key else "https://openlibrary.org",
            "summary": "New book release is out now!",
            "image": poster,
        })
    return entries[:10]

def fetch_global_music():
    url = "https://api.deezer.com/chart/0/albums?limit=12"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    raw = urllib.request.urlopen(req, timeout=10).read().decode("utf-8", errors="ignore")
    albums = json.loads(raw).get("data", [])
    entries = []
    for a in albums:
        title = a.get("title", "New Release")
        artist = (a.get("artist") or {}).get("name", "Artist")
        rec_type = (a.get("record_type") or "album").capitalize()
        cover = a.get("cover_xl") or a.get("cover_big") or a.get("cover_medium")
        entries.append({
            "id": f"deezer-{a.get('id')}",
            "title": f"{title} — {artist}",
            "link": a.get("link", "https://www.deezer.com"),
            "summary": f"New {rec_type} is out now!",
            "image": cover,
        })
    return entries

def extract_image_from_entry(entry):
    if entry.get("image"):
        return entry["image"]
    if "media_content" in entry and entry.media_content:
        return entry.media_content[0].get("url")
    if "media_thumbnail" in entry and entry.media_thumbnail:
        return entry.media_thumbnail[0].get("url")

    summary_html = entry.get("summary", "")
    if summary_html and "<" in summary_html:
        soup = BeautifulSoup(summary_html, "html.parser")
        img = soup.find("img")
        if img and img.get("src"):
            src = img["src"]
            if src.startswith("//"):
                return "https:" + src
            return src

    link = entry.get("link", "")
    if link:
        try:
            req = urllib.request.Request(link, headers={"User-Agent": "Mozilla/5.0"})
            html = urllib.request.urlopen(req, timeout=8).read().decode("utf-8", errors="ignore")
            soup = BeautifulSoup(html, "html.parser")
            og = soup.find("meta", property="og:image")
            if og and og.get("content"):
                return og["content"]
            for img in soup.find_all("img"):
                src = img.get("src", "")
                if any(ext in src.lower() for ext in [".png", ".jpg", ".jpeg", ".webp"]) and "icon" not in src.lower() and "logo" not in src.lower():
                    if src.startswith("/"):
                        return urljoin(link, src)
                    if src.startswith("http"):
                        return src
        except Exception:
            pass
    return None

def matches_keywords(entry, keywords):
    if not keywords:
        return True
    blob = (entry.get("title", "") + " " + entry.get("summary", "")).lower()
    return any(kw in blob for kw in keywords)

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
    day_of_year = (total_days % days_per_year) + 1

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
            f"⚠️ Clock saved, but I lack **Manage Channels** permission to rename {channel.mention}!"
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

FEED_CHOICES = [
    app_commands.Choice(name="🎟️ Toram General News & Events", value="toram_news"),
    app_commands.Choice(name="⚔️ Toram Weapons & Armors", value="toram_equip"),
    app_commands.Choice(name="💎 Toram Crystas & Bosses", value="toram_crysta"),
    app_commands.Choice(name="👘 Toram Avatars & Orb Shop", value="toram_avatar"),
    app_commands.Choice(name="🎬 Global Movies • New Releases", value="movies"),
    app_commands.Choice(name="📺 Web Series & TV • New Episodes", value="series"),
    app_commands.Choice(name="✨ Anime • New Episodes", value="anime"),
    app_commands.Choice(name="📚 Global Books • New Releases", value="books"),
    app_commands.Choice(name="🎵 Global Music • New Drops", value="music"),
]

def build_news_embed(src, entry, img_url, info):
    desc = entry.get("summary", "")
    if "<" in desc:
        desc = clean_html(desc)
    embed = discord.Embed(
        title=entry.get("title", "New Release")[:256],
        url=entry.get("link", ""),
        description=desc[:200],
        color=src["color"],
    )
    if src.get("icon"):
        embed.set_author(name=src["name"], icon_url=src["icon"])
    else:
        embed.set_author(name=src["name"])
    if img_url:
        embed.set_image(url=img_url)
    embed.set_footer(
        text=f"Y{info['year']} {info['month_name']} {info['date']} • {info['hour']:02d}:{info['minute']:02d} {info['phase']}"
    )
    return embed

async def get_entries_for_source(src):
    stype = src.get("type")
    if stype == "tvmaze":
        return await asyncio.to_thread(fetch_tvmaze_episodes)
    if stype == "anilist":
        return await asyncio.to_thread(fetch_anilist_episodes)
    if stype == "global_movies":
        return await asyncio.to_thread(fetch_global_movies)
    if stype == "global_books":
        return await asyncio.to_thread(fetch_global_books)
    if stype == "global_music":
        return await asyncio.to_thread(fetch_global_music)
    req_feed = await asyncio.to_thread(feedparser.parse, src["url"], request_headers={"User-Agent": "PlanetaryBot/1.0"})
    return req_feed.entries

@client.tree.command(name="set_feed", description="Set up automatic clean releases & episodes with posters in a channel")
@app_commands.describe(
    category="Choose which release feed to post automatically",
    channel="Channel where release cards will be posted",
    ping_role="Optional role to ping above each release card"
)
@app_commands.choices(category=FEED_CHOICES)
@app_commands.checks.has_permissions(manage_channels=True)
async def set_feed(
    interaction: discord.Interaction,
    category: app_commands.Choice[str],
    channel: discord.TextChannel,
    ping_role: discord.Role = None
):
    await interaction.response.defer(ephemeral=True)
    feeds = load_feeds()
    cat_key = category.value
    feeds["channels"].setdefault(cat_key, [])
    if channel.id not in feeds["channels"][cat_key]:
        feeds["channels"][cat_key].append(channel.id)

    role_key = f"{cat_key}:{channel.id}"
    if ping_role:
        feeds["roles"][role_key] = ping_role.id
    elif role_key in feeds["roles"]:
        del feeds["roles"][role_key]
    save_feeds(feeds)

    src = RSS_SOURCES[cat_key]
    entries = await get_entries_for_source(src)
    sample_entry = None
    for e in entries[:15]:
        if matches_keywords(e, src["keywords"]):
            sample_entry = e
            break
    if not sample_entry and entries:
        sample_entry = entries[0]

    if sample_entry:
        entry_id = sample_entry.get("id") or sample_entry.get("link") or sample_entry.get("title")
        feeds["posted"].setdefault(cat_key, [])
        if entry_id not in feeds["posted"][cat_key]:
            feeds["posted"][cat_key].append(entry_id)
            save_feeds(feeds)

        img_url = await asyncio.to_thread(extract_image_from_entry, sample_entry)
        info = get_world_info(DEFAULT_CFG)
        embed = build_news_embed(src, sample_entry, img_url, info)
        mention_text = ping_role.mention if ping_role else None
        try:
            await channel.send(content=mention_text, embed=embed)
        except discord.Forbidden:
            await interaction.followup.send(f"⚠️ Feed saved, but I lack permission to send messages in {channel.mention}!")
            return

    interval_mins = feeds.get("interval_minutes", 30)
    role_info = f" (Pinging {ping_role.mention})" if ping_role else ""
    await interaction.followup.send(
        f"✅ **{src['name']}** release tracker is now active in {channel.mention}{role_info}!\n"
        f"Clean cards with clickable titles & posters will post automatically every **{interval_mins} minutes**."
    )

@client.tree.command(name="feed_interval", description="Change how often the bot checks for new releases (in minutes)")
@app_commands.describe(minutes="Check interval in minutes (5 to 1440, default is 30)")
@app_commands.checks.has_permissions(manage_channels=True)
async def feed_interval(
    interaction: discord.Interaction,
    minutes: app_commands.Range[int, 5, 1440]
):
    await interaction.response.defer(ephemeral=True)
    feeds = load_feeds()
    feeds["interval_minutes"] = minutes
    save_feeds(feeds)
    check_news_feeds.change_interval(minutes=minutes)
    await interaction.followup.send(
        f"⏱️ **Release Check Interval Updated!**\n"
        f"The bot will now check for new releases & episodes every **{minutes} minutes**."
    )

@client.tree.command(name="remove_feed", description="Stop an automatic release feed in a channel")
@app_commands.describe(
    category="Choose which feed to remove",
    channel="Channel to remove the feed from"
)
@app_commands.choices(category=FEED_CHOICES)
@app_commands.checks.has_permissions(manage_channels=True)
async def remove_feed(
    interaction: discord.Interaction,
    category: app_commands.Choice[str],
    channel: discord.TextChannel
):
    await interaction.response.defer(ephemeral=True)
    feeds = load_feeds()
    cat_key = category.value
    if channel.id in feeds["channels"].get(cat_key, []):
        feeds["channels"][cat_key].remove(channel.id)
        feeds["roles"].pop(f"{cat_key}:{channel.id}", None)
        save_feeds(feeds)
        await interaction.followup.send(f"🛑 Stopped **{RSS_SOURCES[cat_key]['name']}** feed in {channel.mention}.")
    else:
        await interaction.followup.send("ℹ️ That feed wasn't active in this channel.")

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

@tasks.loop(minutes=30)
async def check_news_feeds():
    feeds = load_feeds()
    info = get_world_info(DEFAULT_CFG)
    for cat_key, ch_ids in list(feeds.get("channels", {}).items()):
        if not ch_ids or cat_key not in RSS_SOURCES:
            continue
        src = RSS_SOURCES[cat_key]
        try:
            entries = await get_entries_for_source(src)
            if not entries:
                continue
            posted_list = feeds["posted"].setdefault(cat_key, [])
            new_entries = []
            for entry in entries[:10]:
                if not matches_keywords(entry, src["keywords"]):
                    continue
                entry_id = entry.get("id") or entry.get("link") or entry.get("title")
                if entry_id and entry_id not in posted_list:
                    new_entries.append((entry_id, entry))

            for entry_id, entry in reversed(new_entries):
                img_url = await asyncio.to_thread(extract_image_from_entry, entry)
                embed = build_news_embed(src, entry, img_url, info)
                for ch_id in ch_ids:
                    ch = client.get_channel(ch_id)
                    if ch is None:
                        try:
                            ch = await client.fetch_channel(ch_id)
                        except Exception:
                            continue
                    if ch:
                        role_id = feeds.get("roles", {}).get(f"{cat_key}:{ch_id}")
                        mention_text = f"<@&{role_id}>" if role_id else None
                        try:
                            await ch.send(content=mention_text, embed=embed)
                        except Exception as e:
                            print(f"Feed send error ({cat_key} -> {ch_id}): {e}")
                posted_list.append(entry_id)

            feeds["posted"][cat_key] = posted_list[-100:]
            save_feeds(feeds)
        except Exception as e:
            print(f"Release fetch error ({cat_key}): {e}")

@update_all_clocks.before_loop
async def before_update_clocks():
    await client.wait_until_ready()

@check_news_feeds.before_loop
async def before_check_feeds():
    await client.wait_until_ready()

@client.event
async def on_ready():
    print(f"Logged in as {client.user} | Serving {len(client.guilds)} servers")
    feeds = load_feeds()
    saved_interval = feeds.get("interval_minutes", 30)
    check_news_feeds.change_interval(minutes=saved_interval)
    if not update_all_clocks.is_running():
        update_all_clocks.start()
    if not check_news_feeds.is_running():
        check_news_feeds.start()

TOKEN = os.environ.get("TOKEN")
client.run(TOKEN)
