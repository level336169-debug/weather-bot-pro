import os
import logging
from datetime import datetime, timedelta
from functools import lru_cache
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters
import requests

# ============== CONFIG ==============
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    handlers=[
        logging.FileHandler("bot.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
OPENWEATHERMAP_API_KEY = os.getenv("OPENWEATHERMAP_API_KEY")  # For geocoding

# ============== CONSTANTS ==============
# Default cities with coordinates
DEFAULT_CITIES = {
    "москва": {"name": "Москва", "lat": 55.7558, "lon": 37.6173},
    "moscow": {"name": "Москва", "lat": 55.7558, "lon": 37.6173},
    "спб": {"name": "Санкт-Петербург", "lat": 59.9311, "lon": 30.3609},
    "петербург": {"name": "Санкт-Петербург", "lat": 59.9311, "lon": 30.3609},
    "екатеринбург": {"name": "Екатеринбург", "lat": 56.8389, "lon": 60.6057},
    "екб": {"name": "Екатеринбург", "lat": 56.8389, "lon": 60.6057},
    "london": {"name": "London", "lat": 51.5074, "lon": -0.1278},
    "paris": {"name": "Paris", "lat": 48.8566, "lon": 2.3522},
    "berlin": {"name": "Berlin", "lat": 52.5200, "lon": 13.4050},
    "tokyo": {"name": "Tokyo", "lat": 35.6762, "lon": 139.6503},
    "new york": {"name": "New York", "lat": 40.7128, "lon": -74.0060},
    "нью-йорк": {"name": "New York", "lat": 40.7128, "lon": -74.0060},
}

WEATHER_CODES = {
    0: "Ясно", 1: "Малооблачно", 2: "Переменная облачность", 3: "Пасмурно",
    45: "Туман", 48: "Туман",
    51: "Морось", 53: "Морось", 55: "Морось",
    61: "Дождь", 63: "Дождь", 65: "Сильный дождь",
    71: "Снег", 73: "Снег", 75: "Сильный снег",
    80: "Ливень", 81: "Ливень", 82: "Сильный ливень",
    95: "Гроза", 96: "Гроза с градом", 99: "Гроза с градом",
}

WEATHER_EMOJI = {
    0: "☀️", 1: "⛅", 2: "⛅", 3: "☁️",
    45: "🌫️", 48: "🌫️",
    51: "🌧️", 53: "🌧️", 55: "🌧️",
    61: "🌧️", 63: "🌧️", 65: "🌧️",
    71: "🌨️", 73: "🌨️", 75: "🌨️",
    80: "⛈️", 81: "⛈️", 82: "⛈️",
    95: "⛈️", 96: "⛈️", 99: "⛈️",
}

# ============== CACHE ==============
class WeatherCache:
    def __init__(self, ttl_minutes=30):
        self.cache = {}
        self.ttl = ttl_minutes * 60

    def get(self, key):
        if key in self.cache:
            data, timestamp = self.cache[key]
            if datetime.now().timestamp() - timestamp < self.ttl:
                return data
            del self.cache[key]
        retunn None

    def set(self, key, data):
        self.cache[key] = (data, datetime.now().timestamp())

weather_cache = WeatherCache(ttl_minutes=30)

# ============== WEATHER API ==============
def get_weather_coords(lat: float, lon: float) -> dict:
    """Get current weather and forecast from Open-Meteo API"""
    cache_key = f"{lat}_{lon}"
    cached = weather_cache.get(cache_key)
    if cached:
        return cached

    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,wind_speed_10m,weather_code,relative_humidity_2m",
        "hourly": "temperature_2m,weather_code",
        "daily": "temperature_2m_max,temperature_2m_min,weather_code",
        "timezone": "auto",
        "forecast_days": 7
    }

    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        weather_cache.set(cache_key, data)
        return data
    except Exception as e:
        logger.error(f"Weather API error: {e}")
        raise

def geocode_city(city_name: str) -> dict | None:
    """Geocoding using Open-Meteo Geocoding API"""
    cache_key = f"geo_{city_name.lower()}"
    cached = weather_cache.get(cache_key)
    if cached:
        return cached

    url = "https://geocoding-api.open-meteo.com/v1/search"
    params = {"name": city_name, "count": 1, "language": "ru", "format": "json"}

    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()

        if "results" in data and len(data["results"]) > 0:
            result = data["results"][0]
            geo_data = {
                "name": result.get("name"),
                "lat": result.get("latitude"),
                "lon": result.get("longitude"),
                "country": result.get("country", ""),
                "admin1": result.get("admin1", "")
            }
            weather_cache.set(cache_key, geo_data)
            return geo_data
    except Exception as e:
        logger.error(f"Geocoding error: {e}")

    return None

# ============== KEYBOARDS ==============
def get_city_keyboard():
    """Inline keyboard with popular cities"""
    cities = [
        ["Москва", "СПБ", "Екатеринбург"],
        ["London", "Paris", "Berlin"],
        ["Tokyo", "New York"]
    ]

    keyboard = []
    for row in cities:
        keyboard.append([InlineKeyboardButton(city, callback_data=f"city_{city}") for city in row])

    keyboard.append([InlineKeyboardButton("🔍 Другой город", callback_data="city_other")])
    return InlineKeyboardMarkup(keyboard)

def get_forecast_keyboard(city_name: str):
    """Keyboard for forecast options"""
    keyboard = [
        [InlineKeyboardButton("📅 Прогноз на 3 дня", callback_data=f"forecast_3_{city_name}")],
        [InlineKeyboardButton("📅 Прогноз на 7 дней", callback_data=f"forecast_7_{city_name}")],
        [InlineKeyboardButton("🏠 Главная", callback_data="main_menu")]
    ]
    return InlineKeyboardMarkup(keyboard)

# ============== HANDLERS ==============
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start command handler"""
    await update.message.reply_text(
        "🌤 *Погодный бот*\n\n"
        "Напиши название города, и я покажу погоду!\n"
        "Также можно выбрать из списка:",
        reply_markup=get_city_keyboard(),
        parse_mode="Markdown"
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Help command handler"""
    await update.message.reply_text(
        "📖 *Команды:*\n\n"
        "/start - Начать работу\n"
        "/weather \<город\> - Погода в городе\n"
        "/forecast \<город\> - Прогноз\n"
        "/subscribe - Подписаться на ежедневную погоду\n"
        "/unsubscribe - Отписаться\n\n"
        "📍 Также можно отправить геолокацию!",
        parse_mode="Markdown"
    )

async def weather_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Weather command handler"""
    city = " ".join(context.args).lower().strip()
    if not city:
        await update.message.reply_text("Укажи город: /weather Москва")
        return

    await send_weather(update, city)

async def forecast_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Forecast command handler"""
    city = " ".join(context.args).lower().strip()
    if not city:
        await update.message.reply_text("Укажи город: /forecast Москва")
        return

    await send_forecast(update, city, days=7)

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle text messages"""
    text = update.message.text.strip()

    if text.startswith("/"):
        return

    await send_weather(update, text)

async def handle_location(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle location messages"""
    location = update.message.location
    try:
        data = get_weather_coords(location.latitude, location.longitude)
        current = data["current"]

        temp = current["temperature_2m"]
        wind = current["wind_speed_10m"]
        code = current["weather_code"]
        humidity = current["relative_humidity_2m"]
        weather = WEATHER_CODES.get(code, "Неизвестно")
        emoj= WEATHER_EMOJI.get(code, "️")

        await update.message.reply_text(
            f"{emoji} *Погода по геолокации:*\n\n"
            f"🌡 Температура: {temp}°C\n"
            f"💨 Ветер: {wind} км/ч\n"
            f"💧 Влажность: {humidity}%\n"
            f"🌤 Состояние: {weather}",
            parse_mode="Markdown"
        )
    except Exception as e:
        logger.error(f"Location weather error: {e}")
        await update.message.reply_text("Ошибка получения погоды. Попробуй позже.")

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle callback queries"""
    query = update.callback_query
    await query.answer()

    data = query.data

    if data == "main_menu":
        await query.edit_message_text(
            "🌤 *Погодный бот*\n\nВыбери город:",
            reply_markup=get_city_keyboard(),
            parse_mode="Markdown"
        )
    elif data == "city_other":
        await query.edit_message_text(
            "Введи название города:"
        )
    elif data.startswith("city_"):
        city = data.replace("city_", "")
        await query.message.delete()
        await send_weather(update, city, chat_id=query.message.chat.id)
    elif data.startswith("forecast_"):
        parts = data.split("_")
        days = int(parts[1])
        city = "_".join(parts[2:])
        await send_forecast(update, city, days, chat_id=query.message.chat.id)

async def send_weather(update: Update, city: str, chat_id=None):
    """Send weather info"""
    city_normalized = city.lower().strip()

    # Try default cities first
    city_data = None
    city_name = None
    for key, data in DEFAULT_CITIES.items():
        if key in city_normalized or city_normalized in key:
            city_data = data
            city_name = data["name"]
            break

    # Try geocoding if not found
    if not city_data:
        geo_data = geocode_city(city)
        if geo_data:
            city_data = geo_data
            city_name = geo_data["name"]

    if not city_data:
        text = f'Город "{city}" не найден. Попробуй выбрать из списка:'
        if chat_id:
            await context.bot.send_message(chat_id, text, reply_markup=get_city_keyboard())
        else:
            await update.message.reply_text(text, reply_markup=get_city_keyboard())
        return

    try:
        data = get_weather_coords(city_data["lat"], city_data["lon"])
        current = data["current"]

        temp = current["temperature_2m"]
        wind = current["wind_speed_10m"]
        code = current["weather_code"]
        humidity = current["relative_humidity_2m"]
        weather = WEATHER_CODES.get(code, "Неизвестно")
        emoji = WEATHER_EMOJI.get(code, "🌡")

        message = (
            f"{emoji} *Погода в {city_name}:*\n\n"
            f"🌡 Температура: {temp}°C\n"
            f"💨 Ветер: {wind} км/ч\n"
            f"💧 Влажность: {humidity}%\n"
            f"🌤 Состояние: {weather}"
        )

        if chat_id:
            await context.bot.send_message(chat_id, message, reply_markup=get_forecast_keyboard(city_name), parse_mode="Markdown")
        else:
            await update.message.reply_text(message, reply_markup=get_forecast_keyboard(city_name), parse_mode="Markdown")

    except Exception as e:
        logger.error(f"Weather error: {e}")
        error_msg = "Ошибка получения погоды. Попробуй позже."
        if chat_id:
            await context.bot.send_message(chat_id, error_msg)
        else:
            await update.message.reply_text(error_msg)

async def send_forecast(update: Update, city: str, days: int = 7, chat_id=None):
    """Send forecast"""
    city_normalized = city.lower().strip()

    city_data = None
    city_name = None
    for key, data in DEFAULT_CITIES.items():
        if key in city_normalized or city_normalized in key:
            city_data = data
            city_name = data["name"]
            break

    if not city_data:
        geo_data = geocode_city(city)
        if geo_data:
            city_data = geo_data
            city_name = geo_data["name"]

    if not city_data:
        text = f'Город "{city}" не найден.'
        if chat_id:
            await context.bot.send_message(chat_id, text)
        else:
            await update.message.reply_text(text)
        return

    try:
        data = get_weather_coords(city_data["lat"], city_data["lon"])
        daily = data["daily"]

        message = f"📅 *Прогноз в {city_name} на {days} дней:*\n\n"

        for i in range(min(days, len(daily["time"]))):
            date = daily["time"][i]
            temp_max = daily["temperature_2m_max"][i]
            temp_min = daily["temperature_2m_min"][i]
            code = daily["weather_code"][i]
            emoji = WEATHER_EMOJI.get(code, "🌡")
            weather = WEATHER_CODES.get(code, "?")

            day_name = datetime.fromisoformat(date).strftime("%a")
            message += f"{day_name} {date}: {emoji} {temp_min}° - {temp_max}°C ({weather})\n"

        if chat_id:
            await context.bot.send_message(chat_id, message, parse_mode="Markdown")
        else:
            await update.message.reply_text(message, parse_mode="Markdown")

    except Exception as e:
        logger.error(f"Forecast error: {e}")
        error_msg = "Ошибка получения прогноза. Попробуй позже."
        if chat_id:
            await context.bot.send_message(chat_id, error_msg)
        else:
            await update.message.reply_text(error_msg)

# ============== MAIN ==============
def main():
    if not TELEGRAM_BOT_TOKEN:
        print("ERROR: TELEGRAM_BOT_TOKEN not set!")
        print("Set token: export TELEGRAM_BOT_TOKEN="YOUR_TOKEN"")
        return

    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    # Handlers
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("weather", weather_command))
    app.add_handler(CommandHandler("forecast", forecast_command))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.LOCATION, handle_location))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("🤖 Weather Bot Pro started!")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
