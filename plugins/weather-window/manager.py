"""
Weather Window plugin for LEDMatrix.

The current weather is the background: a full-panel animated scene of what it
is doing outside right now, with the temperature written over it.

Data comes from Open-Meteo (free, no API key). With no location set here, it
uses the one already set in the stock Weather plugin, then the LEDMatrix one.
"""

import time
from datetime import datetime, timedelta, timezone

import requests

from src.plugin_system.base_plugin import BasePlugin
from weather_scene import WeatherScene, classify

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
STOCK_IDS = ("ledmatrix-weather", "weather")
STALE_AFTER = 3 * 3600          # older than this, stop showing it as current
NEW_MOON = datetime(2000, 1, 6, 18, 14, tzinfo=timezone.utc)
LUNAR_MONTH = 29.530588

STATES = dict(zip(
    "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY "
    "NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split(),
    "Alabama,Alaska,Arizona,Arkansas,California,Colorado,Connecticut,Delaware,Florida,Georgia,Hawaii,"
    "Idaho,Illinois,Indiana,Iowa,Kansas,Kentucky,Louisiana,Maine,Maryland,Massachusetts,Michigan,"
    "Minnesota,Mississippi,Missouri,Montana,Nebraska,Nevada,New Hampshire,New Jersey,New Mexico,New York,"
    "North Carolina,North Dakota,Ohio,Oklahoma,Oregon,Pennsylvania,Rhode Island,South Carolina,"
    "South Dakota,Tennessee,Texas,Utah,Vermont,Virginia,Washington,West Virginia,Wisconsin,Wyoming,"
    "District of Columbia".split(",")))

# "Try a scene" setting: weather code, cloud cover %, snow on the ground
SCENES = {
    "clear": (0, 0, False), "partly cloudy": (2, 50, False), "cloudy": (3, 100, False),
    "fog": (45, 100, False), "rain": (63, 100, False), "thunderstorm": (95, 100, False),
    "icy rain": (66, 100, False), "snow": (73, 100, True), "blizzard": (75, 100, True),
}


def _number(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


class WeatherWindowPlugin(BasePlugin):

    def __init__(self, plugin_id, config, display_manager, cache_manager, plugin_manager):
        super().__init__(plugin_id, config, display_manager, cache_manager, plugin_manager)
        self._start = time.monotonic()
        self._last_frame = 0.0
        self.data = None
        self._place = None
        self._load_config(config)

    # ------------------------------------------------------------- config
    def _load_config(self, config):
        self.display_duration = float(config.get("display_duration", 30))
        self.fps = max(5, min(60, int(config.get("fps", 30))))
        self.speed = float(config.get("speed", 1.0))
        self.interval = max(300, int(config.get("weather_refresh", 900)))
        self.metric = config.get("units", "imperial") == "metric"
        self.lightning = bool(config.get("lightning", True))
        self.show = {k: bool(config.get("show_" + k, d)) for k, d in
                     (("condition", True), ("high_low", True), ("feels_like", True),
                      ("wind", True), ("rain_ahead", True), ("clock", False))}
        self.rain_chance = max(10, min(100, int(config.get("rain_ahead_chance", 40))))
        self.try_scene = config.get("try_scene", "off")
        self.try_time = config.get("try_time", "auto")
        self._scene = None
        self._next_try = 0.0
        self._fails = 0
        self._slow = None
        self._slow_at = 0.0

    def on_config_change(self, new_config):
        super().on_config_change(new_config)
        self._load_config(self.config)

    @property
    def needs_high_fps(self):
        return True

    def get_display_duration(self):
        return self.display_duration

    # ----------------------------------------------------------- location
    def _location(self):
        """First location that is filled in: ours, the stock Weather plugin's, LEDMatrix's."""
        places = [self.config]
        try:
            cm = getattr(self.plugin_manager, "config_manager", None)
            main = cm.get_config() if cm else {}
            places += [main.get(i) for i in STOCK_IDS]
            loc = main.get("location")
            if isinstance(loc, dict):
                places.append({"location_" + k: loc.get(k) for k in ("city", "state", "country")})
        except Exception as e:
            self.logger.debug("Could not read the LEDMatrix location: %s", e)
        for p in places:
            if not isinstance(p, dict):
                continue
            lat, lon = _number(p.get("location_latitude")), _number(p.get("location_longitude"))
            city = str(p.get("location_city") or "").strip()
            if lat is not None and lon is not None and (lat or lon) and abs(lat) <= 90 and abs(lon) <= 180:
                return {"lat": lat, "lon": lon}
            if city:
                return {"city": city, "state": str(p.get("location_state") or "").strip(),
                        "country": str(p.get("location_country") or "").strip()}
        return None

    def _coords(self, place):
        if "lat" in place:
            return place["lat"], place["lon"]
        key = "%s:geo:%s:%s:%s" % (self.plugin_id, place["city"], place["state"], place["country"])
        hit = self.cache_manager.get(key, max_age=365 * 86400)
        if hit and "lat" in hit:
            return hit["lat"], hit["lon"]
        r = requests.get(GEOCODE_URL, timeout=10, params={
            "name": place["city"], "count": 20, "language": "en", "format": "json"})
        r.raise_for_status()
        found = r.json().get("results") or []
        country, state = place["country"].upper(), place["state"]
        state = STATES.get(state.upper(), state).lower()
        if country:
            found = [f for f in found if f.get("country_code", "").upper() == country]
        # Several towns can share a name (Port Washington: NY and WI), so match the state.
        if state:
            found = [f for f in found if (f.get("admin1") or "").lower() == state] or found
        if not found:
            raise ValueError("no place called %s" % ", ".join(v for v in place.values() if v))
        lat, lon = found[0]["latitude"], found[0]["longitude"]
        self.logger.info("Weather location: %s, %s", found[0].get("name"), found[0].get("admin1"))
        self.cache_manager.set(key, {"lat": lat, "lon": lon})
        return lat, lon

    # --------------------------------------------------------------- data
    def update(self):
        place = self._location()
        if place != self._place:                 # new town: don't show the old one's weather
            self._place, self.data, self._next_try, self._slow = place, None, 0.0, None
        mono = time.monotonic()
        if place is None:
            if mono >= self._next_try:
                self._next_try = mono + 3600
                self.logger.warning("No location set; fill in City in the Weather Window settings")
            return
        if mono < self._next_try:
            return
        key = "%s:now:%s" % (self.plugin_id, ":".join(str(v) for v in place.values()))
        if self.data is None:
            kept = self.cache_manager.get(key, max_age=STALE_AFTER)
            if isinstance(kept, dict) and "at" in kept:
                self.data, self._slow = kept, None
                age = time.time() - kept["at"]
                if 0 <= age < self.interval:
                    self._next_try = mono + self.interval - age
                    return
        try:
            lat, lon = self._coords(place)
            params = {
                "latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": 2,
                "temperature_unit": "fahrenheit", "wind_speed_unit": "mph",
                "current": "temperature_2m,apparent_temperature,weather_code,cloud_cover,"
                           "wind_speed_10m,wind_direction_10m,snow_depth",
                "hourly": "precipitation_probability,weather_code,temperature_2m",
                "daily": "temperature_2m_max,temperature_2m_min,sunrise,sunset"}
            r = requests.get(FORECAST_URL, timeout=10, params=params)
            if r.status_code == 400:              # snow depth isn't offered everywhere
                params["current"] = params["current"].replace(",snow_depth", "")
                r = requests.get(FORECAST_URL, timeout=10, params=params)
            r.raise_for_status()
            self.data = self._parse(r.json())
            self.cache_manager.set(key, self.data)
            self._slow = None
            self._fails = 0
            self._next_try = mono + self.interval
        except Exception as e:
            self._fails += 1
            self._next_try = mono + min(1800, 60 * 2 ** (self._fails - 1))
            self.logger.warning("Weather update failed, will try again: %s", e)

    @staticmethod
    def _parse(j):
        c, d = j["current"], j["daily"]

        def minutes(s):
            t = datetime.fromisoformat(s)
            return t.hour * 60 + t.minute
        return {
            "at": time.time(), "offset": int(j.get("utc_offset_seconds", 0)),
            "temp": float(c["temperature_2m"]), "feels": _number(c.get("apparent_temperature")),
            "code": int(c.get("weather_code") or 0), "clouds": int(c.get("cloud_cover") or 0),
            "wind": float(c.get("wind_speed_10m") or 0), "dir": float(c.get("wind_direction_10m") or 0),
            "snow": float(c.get("snow_depth") or 0),        # metres on the ground
            "high": _number(d["temperature_2m_max"][0]), "low": _number(d["temperature_2m_min"][0]),
            "ahead": WeatherWindowPlugin._ahead(j.get("hourly") or {}),
            "rise": minutes(d["sunrise"][0]), "set": minutes(d["sunset"][0]),
        }

    @staticmethod
    def _ahead(h):
        """[[local hour, chance %, word]] for each forecast hour."""
        times, probs = h.get("time") or [], h.get("precipitation_probability") or []
        codes, temps = h.get("weather_code") or [], h.get("temperature_2m") or []
        out = []
        # Open-Meteo's chance covers the hour BEFORE its time, so 3-4pm is in the 4pm entry
        for i in range(min(len(times), len(codes), len(temps), len(probs) - 1)):
            kind = classify(codes[i])[0]
            word = {"storm": "STORM", "snow": "SNOW", "sleet": "ICE", "rain": "RAIN"}.get(kind)
            if word is None:                      # a chance, though the hour itself looks dry
                word = "SNOW" if temps[i] is not None and temps[i] <= 32 else "RAIN"
            out.append([times[i], int(probs[i + 1] or 0), word])
        return out

    def _rain_ahead(self, now):
        """'RAIN 3PM 60%' for the first likely hour in the next 12, else None."""
        now = now.replace(tzinfo=None)
        for when, chance, word in self.data.get("ahead") or []:
            t = datetime.fromisoformat(when)
            if chance < self.rain_chance or t + timedelta(hours=1) <= now or t > now + timedelta(hours=12):
                continue
            at = "SOON" if t <= now else "%d%s" % (t.hour % 12 or 12, "AM" if t.hour < 12 else "PM")
            return "%s %s" % (word, at), "%d%%" % chance
        return None

    # -------------------------------------------------------- what to draw
    def _deg(self, f):
        v = (f - 32) * 5 / 9 if self.metric else f
        return str(int(v + .5) if v >= 0 else -int(-v + .5))

    @staticmethod
    def _sun(m, rise, sset):
        """(minutes the sun is above the horizon side, 0..1 across the day or night)."""
        if rise >= sset:                          # polar day/night or bad data
            rise, sset = 420, 1080
        if rise <= m < sset:
            return min(m - rise, sset - m), (m - rise) / (sset - rise)
        night = 1440 - (sset - rise)
        since = (m - sset) % 1440
        return -min(since, night - since), since / night

    def _compose(self):
        """Scene inputs and text. Refreshed a few times a minute, not every frame."""
        d = self.data
        fresh = d is not None and time.time() - d["at"] < STALE_AFTER
        utc = datetime.now(timezone.utc)
        now = utc + timedelta(seconds=d["offset"]) if d else datetime.now()
        src = d if fresh else {"code": 1, "clouds": 15, "wind": 5, "dir": 270, "snow": 0}
        m = now.hour * 60 + now.minute + now.second / 60
        rise, sset = (d["rise"], d["set"]) if d else (420, 1080)
        sun, arc = self._sun(m, rise, sset)
        code, clouds, snow = src["code"], src["clouds"], src["snow"] > .01
        kind, amt, label = classify(code)
        snow = snow or (kind == "snow" and amt >= .5)
        trying = self.try_scene in SCENES
        if trying:
            code, clouds, snow = SCENES[self.try_scene]
            label = classify(code)[2]
        if self.try_time in ("day", "sunset", "night"):
            sun, arc = {"day": (200, .5), "sunset": (6, .97), "night": (-200, .4)}[self.try_time]
        wx = {"code": code, "clouds": clouds, "wind": src["wind"], "wind_dir": src["dir"],
              "sun": sun, "arc": arc, "snow_ground": snow,
              "moon": ((utc - NEW_MOON).total_seconds() / 86400 / LUNAR_MONTH) % 1}
        details = []
        if self.show["clock"]:
            details.append("%d:%02d" % (now.hour % 12 or 12, now.minute))
        if not fresh:
            missing = "SET CITY" if self._location() is None else "NO WEATHER"
            return wx, {"temp": None, "label": label if trying else missing, "details": details}
        wide = self._get_scene().wide
        if self.show["high_low"] and d["high"] is not None and d["low"] is not None:
            # the forecast can lag the thermometer; never show a high below the current temp
            hi, lo = "H" + self._deg(max(d["high"], d["temp"])), "L" + self._deg(min(d["low"], d["temp"]))
            details += [hi + " " + lo] if wide else [hi, lo]
        real_kind = classify(d["code"])[0]
        ahead = self._rain_ahead(now) if self.show["rain_ahead"] and real_kind in ("clear", "fog") else None
        label = label if self.show["condition"] else ""
        if ahead and wide:
            details.append(" ".join(ahead))
        elif ahead and (not label or int(time.monotonic() / 5) % 2):
            label = ahead[0]                      # small panel: takes turns with the conditions
        if self.show["feels_like"] and d["feels"] is not None:
            details.append(("FEELS " if wide else "F") + self._deg(d["feels"]))
        if self.show["wind"] and wide and d["wind"] >= 10:
            details.append("WIND %d" % round(d["wind"] * (1.609 if self.metric else 1)))
        return wx, {"temp": self._deg(d["temp"]), "details": details,
                    "label": label}

    def _get_scene(self):
        dm = self.display_manager
        try:
            size = int(dm.width), int(dm.height)
        except Exception:
            size = int(dm.matrix.width), int(dm.matrix.height)
        if self._scene is None or (self._scene.w, self._scene.h) != size:
            self._scene = WeatherScene(size[0], size[1], speed=self.speed, lightning=self.lightning)
        return self._scene

    def display(self, force_clear=False):
        mono = time.monotonic()
        if not force_clear and mono - self._last_frame < 1.0 / self.fps:
            return
        self._last_frame = mono
        try:
            scene = self._get_scene()
            slow = self._slow
            if slow is None or mono - self._slow_at > 5:
                slow = self._slow = self._compose()
                self._slow_at = mono
            self.display_manager.image = scene.render(mono - self._start, *slow)
            self.display_manager.update_display()
        except Exception as e:  # never take down the rotation
            self.logger.error("Weather Window render failed: %s", e, exc_info=True)
