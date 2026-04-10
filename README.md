# 🌤 Weather Bot Pro

Enhanced Telegram weather bot with forecast, AI city search, geolocation, and more.

## Features

- ✅ Current weather (temperature, wind, humidity)
- ✅ 7-day forecast
- ✅ Inline keyboard with popular cities
- ✅ Geolocation support
- ✅ AI-powered city search (any city in the world)
- ✅ Caching (30 min)
- ✅ Logging to file

## Quick Start

### 1. Get Telegram Bot Token

1. Open @BotFather in Telegram
2. Create new bot: `/newbot`
3. Copy the token

### 2. Run with Docker

```bash
cp .env.example .env
# Edit .env with your token

docker-compose up -d
```

### 3. Or run locally

```bash
pip install -r requirements.txt
export TELEGRAM_BOT_TOKEN="your_token"
python bot.py
```

## Commands

- `/start` - Start the bot
- `/weather <city>` - Get current weather
- `/forecast <city>` - Get 7-day forecast
- `/help` - Help

Or just send a city name!

## Environment Variables

| Variable | Description |
|----------|-------------|
| TELEGRAM_BOT_TOKEN | Telegram bot token |
| OPENWEATHERMAP_API_KEY | Optional API key |

## Tech Stack

- Python 3.11
- python-telegram-bot
- Open-Meteo API (free, no key required)
