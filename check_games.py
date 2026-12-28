import os
import re
import html
import json
import time
from datetime import datetime, timezone, timedelta
import requests

WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
DATA_FILE = "sent_games.json"

# 1. Epic Games 官方後端 API（繁體中文 / 台灣區）
EPIC_API_URL = (
    "https://store-site-backend-static-ipv4.ak.epicgames.com/freeGamesPromotions"
    "?locale=zh-Hant&country=TW&allowCountries=TW"
)

# 2. Steam 商店隱藏搜尋介面（僅限遊戲本體、特價中、免費、台灣區繁中）
STEAM_SEARCH_URL = (
    "https://store.steampowered.com/search/results/"
    "?query&start=0&count=50&dynamic_data=&sort_by=_ASC"
    "&maxprice=free&specials=1&category1=998&infinite=1&cc=tw&l=tchinese"
)

# 3. Ubisoft（透過 GamerPower API）
UBISOFT_API_URL = "https://www.gamerpower.com/api/giveaways?platform=ubisoft&type=game"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}

TW_TZ = timezone(timedelta(hours=8))


def load_sent_games():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                return set(str(x) for x in json.load(f))
        except Exception:
            return set()
    return set()


def save_sent_games(sent_ids):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(list(sent_ids)), f, indent=2, ensure_ascii=False)


def format_tw_time(iso_str):
    """將 UTC ISO 時間轉成台灣時間"""
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return dt.astimezone(TW_TZ).strftime("%Y/%m/%d %H:%M (台灣時間)")
    except Exception:
        return iso_str or "未標示"


def send_discord_webhook(title, url, description, platform, worth, end_date, image_url, color, footer):
    payload = {
        "embeds": [
            {
                "title": f"🎁 限時免費：{title}",
                "url": url,
                "description": description or "點擊標題前往領取！",
                "color": color,
                "fields": [
                    {"name": "平台", "value": str(platform), "inline": True},
                    {"name": "原價", "value": str(worth), "inline": True},
                    {"name": "截止時間", "value": str(end_date), "inline": True},
                ],
                "footer": {"text": footer},
            }
        ]
    }
    if image_url:
        payload["embeds"][0]["image"] = {"url": image_url}

    resp = requests.post(WEBHOOK_URL, json=payload, timeout=15)
    resp.raise_for_status()


def fetch_epic_free_games():
    """直接抓取 Epic Games 官方 API"""
    results = []
    resp = requests.get(EPIC_API_URL, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    elements = (
        resp.json()
        .get("data", {})
        .get("Catalog", {})
        .get("searchStore", {})
        .get("elements", [])
    )
