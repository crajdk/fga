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
    elements = resp.json().get("data", {}).get("Catalog", {}).get("searchStore", {}).get("elements", [])

    now_utc = datetime.now(timezone.utc)

    for game in elements:
        promotions = game.get("promotions")
        if not promotions:
            continue

        promo_groups = promotions.get("promotionalOffers") or []
        active_offer = None
        for group in promo_groups:
            for offer in group.get("promotionalOffers", []):
                discount = offer.get("discountSetting", {}).get("discountPercentage")
                start_str = offer.get("startDate")
                end_str = offer.get("endDate")
                if discount == 0 and start_str and end_str:
                    start_dt = datetime.fromisoformat(start_str.replace("Z", "+00:00"))
                    end_dt = datetime.fromisoformat(end_str.replace("Z", "+00:00"))
                    if start_dt <= now_utc <= end_dt:
                        active_offer = offer
                        break
            if active_offer:
                break

        if not active_offer:
            continue

        slug = None
        mappings = game.get("catalogNs", {}).get("mappings") or []
        if mappings:
            slug = mappings[0].get("pageSlug")
        if not slug:
            slug = game.get("productSlug") or game.get("urlSlug") or ""
        slug = slug.split("/")[0]
        store_url = f"https://store.epicgames.com/zh-Hant/p/{slug}" if slug else "https://store.epicgames.com/zh-Hant/free-games"

        image_url = ""
        for img in game.get("keyImages", []):
            if img.get("type") in ("OfferImageWide", "DieselStoreFrontWide", "Thumbnail"):
                image_url = img.get("url", "")
                break

        price_info = game.get("price", {}).get("totalPrice", {})
        orig_price = price_info.get("fmtPrice", {}).get("originalPrice", "免費領取")
        unique_id = f"epic_{game.get('id')}_{active_offer.get('endDate', '')[:10]}"

        results.append({
            "id": unique_id,
            "title": game.get("title", "未命名遊戲"),
            "url": store_url,
            "description": game.get("description", ""),
            "platform": "Epic Games Store",
            "worth": orig_price,
            "end_date": format_tw_time(active_offer.get("endDate", "")),
            "image_url": image_url,
            "color": 3447003,  # 藍色
            "footer": "資料來源：Epic Games 官方 API",
        })

    return results


def fetch_steam_free_games():
    """直接抓取 Steam 商店搜尋介面（篩選 -100% 限時免費遊戲）"""
    results = []
    resp = requests.get(STEAM_SEARCH_URL, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    results_html = resp.json().get("results_html", "")

    # 逐筆切出每個搜尋結果的 <a> 區塊
    rows = re.findall(r'<a\s+[^>]*class="search_result_row[^>]*>.*?</a>', results_html, re.S)
    current_year = datetime.now(TW_TZ).year

    for row in rows:
        # 嚴格檢查是否為 -100% 折扣，排除一般免費遊戲
        if not re.search(r'<div class="discount_pct">\s*-100%\s*</div>', row):
            continue

        appid_match = re.search(r'data-ds-appid="(\d+)"', row)
        title_match = re.search(r'<span class="title">(.*?)</span>', row, re.S)
        if not appid_match or not title_match:
            continue

        appid = appid_match.group(1)
        title = html.unescape(title_match.group(1).strip())

        orig_price_match = re.search(r'<div class="discount_original_price">(.*?)</div>', row, re.S)
        orig_price = html.unescape(orig_price_match.group(1).strip()) if orig_price_match else "限時免費"

        results.append({
            "id": f"steam_{appid}_{current_year}",
            "title": title,
            "url": f"https://store.steampowered.com/app/{appid}/",
            "description": "Steam 商店限時 -100% 免費領取，領取後永久保留！",
            "platform": "Steam",
            "worth": orig_price,
            "end_date": "請見 Steam 商店頁面",
            "image_url": f"https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/header.jpg",
            "color": 5763719,  # 綠色
            "footer": "資料來源：Steam 商店搜尋",
        })

    return results


def fetch_ubisoft_free_games():
    """透過 GamerPower API 抓取 Ubisoft 限免遊戲"""
    results = []
    resp = requests.get(UBISOFT_API_URL, headers=HEADERS, timeout=20)
    if resp.status_code != 200:
        return results

    games = resp.json()
    if not isinstance(games, list):
        return results

    for game in games:
        game_id = game.get("id")
        if not game_id:
            continue

        results.append({
            "id": f"gp_{game_id}",
            "title": game.get("title", "未命名遊戲"),
            "url": game.get("open_giveaway_url", ""),
            "description": game.get("description", ""),
            "platform": game.get("platforms") or "Ubisoft",
            "worth": game.get("worth") or "N/A",
            "end_date": game.get("end_date") or "未標示",
            "image_url": game.get("thumbnail", ""),
            "color": 10181046,  # 紫色
            "footer": "資料來源：GamerPower API",
        })

    return results


def main():
    if not WEBHOOK_URL:
        raise ValueError("找不到 DISCORD_WEBHOOK_URL，請確認 GitHub Settings -> Secrets 已設定。")

    sent_ids = load_sent_games()
    all_games = []

    for name, fetcher in [
        ("Epic Games", fetch_epic_free_games),
        ("Steam", fetch_steam_free_games),
        ("Ubisoft", fetch_ubisoft_free_games),
    ]:
        try:
            all_games.extend(fetcher())
        except Exception as e:
            print(f"抓取 {name} 失敗（不影響其他平台）：{e}")

    new_games_found = False
    for game in all_games:
        if game["id"] in sent_ids:
            continue

        send_discord_webhook(
            title=game["title"],
            url=game["url"],
            description=game["description"],
            platform=game["platform"],
            worth=game["worth"],
            end_date=game["end_date"],
            image_url=game["image_url"],
            color=game["color"],
            footer=game["footer"],
        )
        sent_ids.add(game["id"])
        new_games_found = True
        time.sleep(1.5)

    if new_games_found:
        save_sent_games(sent_ids)
        print("已推播新遊戲並更新 sent_games.json。")
    else:
        print("目前沒有新的限免遊戲。")


if __name__ == "__main__":
    main()
