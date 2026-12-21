import time
import unittest
from unittest.mock import patch

import httpx

from server.weather import Weather, weather_intent, URL, CACHE_SECONDS

class WeatherTests(unittest.TestCase):
    def setUp(self):
        self.client = patch("server.weather.httpx.Client").start()
        self.addCleanup(patch.stopall)
        self.get = self.client.return_value.__enter__.return_value.get
        self.payload = {
            "utc_offset_seconds": -25200,
            "current": {"time": int(time.time()), "temperature_2m": 73,
                        "apparent_temperature": 71, "relative_humidity_2m": 24,
                        "weather_code": 2, "wind_speed_10m": 6},
        }
        self.get.return_value.json.return_value = self.payload
        self.weather = Weather()
        patch("server.weather.location", return_value=("Gilbert, Arizona", 33.35, -111.79)).start()

    def test_intents(self):
        for phrase in ["what is the weather?", "what is the current weather",
                       "What's the weather like today?", "weather", "how hot is it outside?",
                       "what is the temperature outside?", "current weather right now"]:
            self.assertEqual(weather_intent(phrase), "", phrase)
        self.assertEqual(weather_intent("what is the weather in Gilbert?"), "gilbert")
        for phrase in ["what causes weather?", "what is weather forecasting?", "what is the weather tomorrow?",
                       "what is the temperature?", "what is the temperature of the thermostat?",
                       "what was the weather in 1999?"]:
            self.assertIsNone(weather_intent(phrase), phrase)

    def test_current_weather_and_cache(self):
        answer, verification, sources = self.weather.answer("", lambda: True)
        self.assertIn("73°F", answer)
        self.assertIn("partly cloudy", answer)
        self.assertIn("71°F", answer)
        self.assertIn("24%", answer)
        self.assertIn("6 mph", answer)
        self.assertIn("as of", answer)
        self.assertEqual(verification, "source_based")
        self.assertEqual(sources[0]["provider"], "Open-Meteo")
        self.assertEqual(self.get.call_args.args, (URL,))
        self.assertEqual(self.get.call_args.kwargs["params"]["temperature_unit"], "fahrenheit")
        self.assertEqual(self.client.call_args.kwargs["timeout"], 4.0)
        self.assertEqual(self.weather.answer("gilbert", lambda: True)[0], answer)
        self.get.assert_called_once()
        key, _, payload = self.weather.cache
        self.weather.cache = key, time.monotonic() - CACHE_SECONDS - 1, payload
        self.weather.answer("", lambda: True)
        self.assertEqual(self.get.call_count, 2)

    def test_permission_and_location(self):
        self.assertEqual(self.weather.answer("", lambda: False)[1], "lookup_disabled")
        self.assertEqual(self.weather.answer("phoenix", lambda: True)[1], "configuration_error")
        self.get.assert_not_called()
        self.weather.answer("", lambda: True)
        self.assertEqual(self.weather.answer("", lambda: False)[1], "lookup_disabled")
        self.get.assert_called_once()

    def test_permission_revoked_during_request(self):
        allowed = iter([True, True, False])
        self.assertEqual(self.weather.answer("", lambda: next(allowed))[1], "lookup_disabled")
        self.assertIsNone(self.weather.cache)

    def test_missing_or_stale_data(self):
        self.payload["current"]["time"] -= 7200
        self.assertEqual(self.weather.answer("", lambda: True)[1], "lookup_failed")
        self.payload["current"] = {}
        self.assertEqual(self.weather.answer("", lambda: True)[1], "lookup_failed")
        self.get.side_effect = httpx.ReadTimeout("timeout")
        self.assertEqual(self.weather.answer("", lambda: True)[1], "lookup_failed")
        self.assertIsNone(self.weather.cache)

class ChatRoutingTests(unittest.TestCase):
    def test_fast_paths_bypass_research_and_model(self):
        from server import app
        with patch.object(app, "llm") as model, patch.object(app, "research_qa") as research, \
             patch.object(app.weather, "answer", return_value=("Sample current weather", "source_based",
                                                               [{"title":"Open-Meteo","url":"https://open-meteo.com/","provider":"Open-Meteo"}])) as service:
            for engine in ("qa", "legacy", "stable"):
                clock = app.chat(app.Query(text="what time is it", engine=engine))
                self.assertEqual(clock["skill"], "clock")
                self.assertEqual(clock["verification"], "local_tool")
                self.assertEqual(clock["inspection"], [])
                for phrase in ("what is the weather?", "what is the current weather"):
                    weather = app.chat(app.Query(text=phrase, engine=engine, auto_lookup=False))
                    self.assertEqual(weather["skill"], "weather")
                    self.assertEqual(weather["verification"], "source_based")
                    self.assertEqual(weather["source"]["title"], "Open-Meteo")
                    self.assertEqual(weather["inspection"], [])
            self.assertEqual(service.call_count, 6)
            model.assert_not_called()
            research.assert_not_called()

if __name__ == "__main__":
    unittest.main()
