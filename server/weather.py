"""Current outdoor conditions, without research, model inference or private history."""
import math
import os
import re
import threading
import time
from datetime import datetime, timezone, timedelta

import httpx

from .http_config import PUBLIC_HEADERS

URL = "https://api.open-meteo.com/v1/forecast"
SOURCE = {"title": "Open-Meteo current weather", "provider": "Open-Meteo", "url": "https://open-meteo.com/"}
CACHE_SECONDS = 300
FIELDS = ("temperature_2m", "apparent_temperature", "relative_humidity_2m", "weather_code", "wind_speed_10m")
CONDITIONS = {
    0: "clear skies", 1: "mostly clear", 2: "partly cloudy", 3: "overcast",
    45: "fog", 48: "freezing fog", 51: "light drizzle", 53: "drizzle",
    55: "heavy drizzle", 56: "light freezing drizzle", 57: "freezing drizzle",
    61: "light rain", 63: "rain", 65: "heavy rain", 66: "light freezing rain",
    67: "freezing rain", 71: "light snow", 73: "snow", 75: "heavy snow",
    77: "snow grains", 80: "light rain showers", 81: "rain showers",
    82: "heavy rain showers", 85: "light snow showers", 86: "heavy snow showers",
    95: "thunderstorms", 96: "thunderstorms with hail", 99: "heavy thunderstorms with hail",
}
# Match requests for current conditions only; don't swallow climate/history or
# questions about the science of weather. A named location never silently
# defaults to home.
WEATHER = re.compile(
    r"(?:(?:what(?:'s| is)|tell me|show me|check|how(?:'s| is)) (?:me )?(?:the )?)?"
    r"(?:current weather(?: conditions)?|weather(?: conditions)?|(?:current |outdoor )?temperature(?: outside)?)"
    r"(?: like)?(?: (?:outside|right now|now|today|currently|at home))*"
    r"(?: (?:in|for) (?P<place>[\w ,.'-]{1,100}))?"
)
OUTSIDE = re.compile(r"(?:how (?:hot|cold) is it|what(?:'s| is) it like) outside(?: right now)?")

def weather_intent(text):
    text = " ".join(text.casefold().replace("’", "'").strip().rstrip("?.!").split())
    match = WEATHER.fullmatch(text)
    if match:
        # An unqualified indoor temperature question may refer to a thermostat.
        if "weather" not in text and not re.search(r"outside|outdoor|current temperature|\b(?:in|for)\b", text):
            return None
        return match.group("place") or ""
    if OUTSIDE.fullmatch(text):
        return ""
    return None

def location():
    values = [os.getenv(key) for key in (
        "SIMON_WEATHER_CITY", "SIMON_WEATHER_LATITUDE", "SIMON_WEATHER_LONGITUDE")]
    if any(value is not None for value in values) and not all(values):
        raise ValueError("set all three weather location variables")
    city, raw_lat, raw_lon = values if all(values) else ("Gilbert, Arizona", "33.35", "-111.79")
    city = city.strip()
    lat, lon = float(raw_lat), float(raw_lon)
    if not city or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("invalid weather location")
    return city, lat, lon

def number(value, low, high):
    if type(value) not in (float, int) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError("invalid weather value")
    return value

def format_current(payload, city):
    current = payload["current"]
    temp = number(current["temperature_2m"], -150, 160)
    feels = number(current["apparent_temperature"], -180, 180)
    humidity = number(current["relative_humidity_2m"], 0, 100)
    wind = number(current["wind_speed_10m"], 0, 300)
    code = number(current["weather_code"], 0, 99)
    if code not in CONDITIONS:
        raise ValueError("unknown weather code")
    stamp = number(current["time"], 0, 4102444800)
    if not -900 <= time.time() - stamp <= 2700:
        raise ValueError("weather timestamp is not current")
    offset = number(payload["utc_offset_seconds"], -50400, 50400)
    local = datetime.fromtimestamp(stamp, timezone(timedelta(seconds=offset)))
    as_of = local.strftime("%I:%M %p").lstrip("0")
    return (f"In {city}, it's {temp:.0f}°F with {CONDITIONS[code]}. "
            f"Feels like {feels:.0f}°F, humidity {humidity:.0f}%, "
            f"wind {wind:.0f} mph. Open-Meteo estimate as of {as_of} local time.")

class Weather:
    def __init__(self):
        self.lock = threading.Lock()
        self.cache = None

    def answer(self, place, permitted):
        """Return (answer, verification, sources); never fall through to QA."""
        try:
            city, lat, lon = location()
        except (ValueError, OverflowError):
            return "My weather location is not configured correctly. Check the server weather settings.", "configuration_error", []
        if place:
            named = place.strip().casefold()
            names = {city.casefold(), city.split(",")[0].strip().casefold()}
            if city.casefold() == "gilbert, arizona":
                names.update({"gilbert az", "gilbert, az", "gilbert arizona"})
            if named not in names:
                return f"My weather location is set to {city}. I don't have live weather configured for {place}.", "configuration_error", []
        if not permitted():
            return "Live weather needs internet access. Enable Allow public internet lookups in Settings.", "lookup_disabled", []
        key = (city, lat, lon)
        with self.lock:
            cached = self.cache
        if cached and cached[0] == key and time.monotonic() - cached[1] < CACHE_SECONDS:
            try:
                answer = format_current(cached[2], city)
                if permitted():
                    return answer, "source_based", [dict(SOURCE)]
            except (ValueError, KeyError, TypeError, OverflowError):
                pass
        if not permitted():
            return "Live weather needs internet access. Enable Allow public internet lookups in Settings.", "lookup_disabled", []
        try:
            with httpx.Client(timeout=4.0, trust_env=False, headers=PUBLIC_HEADERS) as client:
                response = client.get(URL, params={
                    "latitude": lat, "longitude": lon, "current": ",".join(FIELDS),
                    "temperature_unit": "fahrenheit", "wind_speed_unit": "mph",
                    "timezone": "auto", "timeformat": "unixtime", "forecast_days": 1,
                })
                response.raise_for_status()
                payload = response.json()
            answer = format_current(payload, city)
        except (httpx.HTTPError, ValueError, KeyError, TypeError, OverflowError):
            return "I couldn't retrieve current weather from Open-Meteo. Please try again shortly.", "lookup_failed", []
        if not permitted():
            return "Live weather needs internet access. Enable Allow public internet lookups in Settings.", "lookup_disabled", []
        with self.lock:
            self.cache = (key, time.monotonic(), payload)
        return answer, "source_based", [dict(SOURCE)]
