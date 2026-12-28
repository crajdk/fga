# GitHub Actions + Discord Webhook 設定教學

以下為 **GitHub Actions + Discord Webhook** 的完整設定流程，照順序操作約 5 分鐘即可完成。

---

## 1. 重新建立 Discord Webhook

> ⚠️ **安全提醒**：請先刪除先前貼出的舊網址，避免遭人濫用。

1. 在要接收通知的 Discord 頻道旁，點選 **編輯頻道（齒輪圖示）**。
2. 進入左側 **整合（Integrations）→ Webhook**。
3. 刪除舊的 Webhook，點選 **新 Webhook** 並複製新的網址備用。

---

## 2. 建立 GitHub 專案

1. 登入 GitHub，點選右上角 `+` → **New repository**。
2. 輸入專案名稱（例如 `free-games-notifier`），權限選 **Private** 或 **Public** 皆可。
3. 勾選 **Add a README file**，點選 **Create repository** 完成建立。

---

## 3. 新增主程式 `check_games.py`

1. 在專案首頁點選 **Add file → Create new file**。
2. 檔名輸入 `check_games.py`。
3. 貼上先前提供的 Python 程式碼，點選右上角 **Commit changes** 儲存。

---

## 4. 新增排程檔 `.github/workflows/free_games.yml`

1. 回到專案首頁，再次點選 **Add file → Create new file**。
2. 檔名輸入 `.github/workflows/free_games.yml`（輸入 `/` 時 GitHub 會自動建立資料夾）。
3. 貼上先前提供的 YAML 設定檔，點選 **Commit changes** 儲存。

---

## 5. 設定 GitHub Secret 加密網址

1. 點選專案上方的 **Settings** → 左側 **Secrets and variables → Actions**。
2. 點選 **New repository secret**。
3. 填寫以下資訊並點選 **Add secret**：
   * **Name**：`DISCORD_WEBHOOK_URL`（大小寫須完全一致）
   * **Secret**：貼上步驟 1 複製的新 Webhook 網址

---

## 6. 手動觸發首次測試

1. 點選專案上方的 **Actions** 分頁。
2. 左側選擇 **Check Free Games**，再點選右側的 **Run workflow → Run workflow**。
3. 等待約 30 秒，出現綠色勾勾且 Discord 收到通知即大功告成，之後系統就會依照排程自動執行。
