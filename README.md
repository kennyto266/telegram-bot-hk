# Telegram Bot Hong Kong (香港 Telegram 機器人)

功能強大的香港 Telegram 機器人，提供港鐵、天氣、電影等實時資訊查詢。

## 功能特性

- **港鐵查詢** (`/mtr`) - 支持重鐵（屯馬線等）和輕鐵系統
- **天氣預報** (`/weather`, `/hko`) - 香港天文台天氣資訊
- **電影資訊** (`/movie`) - 正在上映電影
- **小巴到站** (`/gmb`) - 綠色專線小巴 ETA

## 快速開始

### 1. 安裝依賴

```bash
pip install -r requirements.txt
```

### 2. 配置 Bot Token

```bash
# Windows
copy .env.example .env

# Linux/Mac
cp .env.example .env
```

編輯 `.env` 文件，填入你的 Bot Token：
```
TELEGRAM_BOT_TOKEN=你的_BOT_TOKEN
OWNER_USERNAME=你的_Telegram_用戶名
```

### 3. 獲取 Bot Token

1. 在 Telegram 中找到 [@BotFather](https://t.me/BotFather)
2. 發送 `/newbot` 創建新機器人
3. 複製獲得的 Token 到 `.env` 文件

### 4. 運行 Bot

```bash
python telegram_bot.py
```

## Windows 24/7 自動運行

雙擊 `setup.bat` 以管理員身份運行，會自動：
- 創建 Windows 任務計劃
- 設置開機自動啟動
- 後台無窗口運行
- 崩潰自動重啟

**管理命令：**
```bash
schtasks /query /tn "TelegramBot"    # 查看狀態
schtasks /run /tn "TelegramBot"      # 立即啟動
schtasks /end /tn "TelegramBot"      # 停止 Bot
schtasks /delete /tn "TelegramBot" /f  # 刪除任務
```

## 項目結構

```
telegram-bot-hk/
├── telegram_bot.py         # 主程式
├── src/telegram/
│   ├── lr_eta_adapter.py   # 輕鐵 API 適配器
│   └── gmb_eta_adapter.py  # 小巴 API 適配器
├── start_bot.bat           # 啟動腳本
├── start_bot_hidden.vbs    # 後台運行
├── setup.bat               # 安裝腳本
├── requirements.txt        # 依賴
├── .env.example            # 環境模板
└── README.md
```

## 系統要求

- Python 3.9+
- 穩定的網絡連接

---

MIT License
