import os
import json
import time
import requests

WEBHOOK_URL = os.environ.get("https://discord.com/api/webhooks/1586809301727453195/aoQoBit_WpfZi6sEyi9NFmAjfMC0v7kBK19zTTX0N7u9YSt8av-f_tVQnhMIeFVY_-gN")
DATA_FILE = "sent_games.json"

API_URLS = [
    "https://www.gamerpower.com/api/giveaways?platform=steam&type=game",
    "https://www.gamerpower.com/api/giveaways?platform=epic-games-store&type=game",
]


def load_sent_games():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return set(json.load(f))
    return set()


def save_sent_games(sent_ids):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(list(sent_ids)), f, indent=2)


def send_discord_webhook(game):
    payload = {
        "embeds": [
            {
                "title": f"🎁 限時免費：{game.get('title')}",
                "url": game.get("open_giveaway_url"),
                "description": game.get("description", "點擊標題前往領取！"),
                "color": 5763719,  # 綠色
                "fields": [
                    {"name": "平台", "value": game.get("platforms", "未知"), "inline": True},
                    {"name": "原價", "value": game.get("worth", "N/A"), "inline": True},
                    {"name": "截止時間", "value": game.get("end_date", "未標示"), "inline": True},
                ],
                "image": {"url": game.get("thumbnail", "")},
                "footer": {"text": "資料來源：GamerPower API"},
            }
        ]
    }
    resp = requests.post(WEBHOOK_URL, json=payload, timeout=10)
    resp.raise_for_status()


def main():
    if not WEBHOOK_URL:
        raise ValueError("找不到 DISCORD_WEBHOOK_URL 環境變數，請確認 GitHub Secret 設定。")

    sent_ids = load_sent_games()
    new_games_found = False

    for url in API_URLS:
        try:
            resp = requests.get(url, timeout=15)
            if resp.status_code != 200:
                continue

            games = resp.json()
            if not isinstance(games, list):
                continue

            for game in games:
                game_id = game.get("id")
                if game_id in sent_ids:
                    continue

                send_discord_webhook(game)
                sent_ids.add(game_id)
                new_games_found = True
                time.sleep(1)  # 避免觸發 Discord Webhook 速率限制

        except Exception as e:
            print(f"處理 {url} 時發生錯誤：{e}")

    if new_games_found:
        save_sent_games(sent_ids)
        print("已推播新遊戲並更新紀錄。")
    else:
        print("目前沒有新的限免遊戲。")


if __name__ == "__main__":
    main()
