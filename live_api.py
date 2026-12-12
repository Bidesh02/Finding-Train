# ─────────────────────────────────────────────────────────────────────────────
# live_api.py — Indian Railways Live Data Fetcher
# Uses RapidAPI when key is set; falls back to simulation otherwise.
# ─────────────────────────────────────────────────────────────────────────────
import requests
import datetime
import math
import random

try:
    from config import RAPIDAPI_KEY, RAPIDAPI_HOST, USE_LIVE_RAILWAY_API
except ImportError:
    RAPIDAPI_KEY = ""
    RAPIDAPI_HOST = ""
    USE_LIVE_RAILWAY_API = False


# ── Live API call ─────────────────────────────────────────────────────────────
def fetch_live_train_status(train_number: str) -> dict | None:
    """
    Fetch real-time train running status from RapidAPI.
    Returns a normalized dict or None on failure.
    """
    if not USE_LIVE_RAILWAY_API or not RAPIDAPI_KEY:
        return None

    # ── Try Indian Railway IRCTC endpoint ─────────────────────────────────────
    try:
        url = f"https://{RAPIDAPI_HOST}/api/trains/v1/train/status"
        headers = {
            "x-rapidapi-key":  RAPIDAPI_KEY,
            "x-rapidapi-host": RAPIDAPI_HOST,
            "Content-Type":    "application/json",
        }
        payload = {"trainNo": train_number, "isH5": True, "locale": "en"}
        resp = requests.post(url, json=payload, headers=headers, timeout=8)
        resp.raise_for_status()
        data = resp.json()

        body = data.get("body", {})
        train_info = body.get("trainInfo", {})
        stations   = body.get("stationList", [])

        current_idx = 0
        for i, stn in enumerate(stations):
            if stn.get("isCurrent", False):
                current_idx = i
                break

        return {
            "source":          "live",
            "train_name":      train_info.get("trainName", ""),
            "train_number":    train_number,
            "delay_minutes":   int(train_info.get("lateMinutes", 0) or 0),
            "current_station": stations[current_idx].get("stationName", "")  if stations else "",
            "current_code":    stations[current_idx].get("stationCode", "")  if stations else "",
            "next_station":    stations[current_idx+1].get("stationName", "") if current_idx + 1 < len(stations) else "Destination",
            "next_code":       stations[current_idx+1].get("stationCode", "") if current_idx + 1 < len(stations) else "",
            "speed_kmph":      int(train_info.get("speed", 0) or 0),
            "last_updated":    train_info.get("updateTime", datetime.datetime.now().strftime("%H:%M:%S")),
            "stations":        [
                {
                    "name":    s.get("stationName", ""),
                    "code":    s.get("stationCode", ""),
                    "arr":     s.get("schArrTime", ""),
                    "dep":     s.get("schDepTime", ""),
                    "delay":   int(s.get("lateMinutes", 0) or 0),
                    "status":  "passed" if s.get("isDeparted") else
                               ("current" if s.get("isCurrent") else "upcoming"),
                    "platform": s.get("platform", ""),
                }
                for s in stations
            ],
            "raw": data,
        }

    except Exception as e:
        return {"source": "error", "error": str(e)}


# ── Simulation fallback ───────────────────────────────────────────────────────
def simulate_live_status(train_data: dict, current_delay: int, avg_speed: int) -> dict:
    """
    Generates realistic simulated live metrics when no API key is set.
    """
    route  = train_data.get("route", [])
    names  = train_data.get("route_names", [])
    dists  = train_data.get("base_distances", [0])
    scheds = train_data.get("scheduled_times", [])
    cur    = train_data.get("current_station_index", 0)

    now     = datetime.datetime.now()
    seconds = now.second + now.minute * 60

    # Slightly vary speed around slider value (±8 km/h oscillation)
    speed = max(20, avg_speed + int(8 * math.sin(seconds / 15.0)))

    # Interpolate GPS between current and next station
    from train_data import STATION_COORDS
    lat, lon = 20.5937, 78.9629   # default India centre
    next_lat, next_lon = lat, lon

    c_code = route[cur] if cur < len(route) else None
    n_code = route[cur + 1] if cur + 1 < len(route) else None

    if c_code and STATION_COORDS.get(c_code):
        lat, lon = STATION_COORDS[c_code]
    if n_code and STATION_COORDS.get(n_code):
        next_lat, next_lon = STATION_COORDS[n_code]

    # progress 0→1 oscillates over ~2 minutes
    prog = (seconds % 120) / 120.0
    live_lat = lat + (next_lat - lat) * prog * 0.4
    live_lon = lon + (next_lon - lon) * prog * 0.4

    # Distance to next station
    dist_to_next = 0
    if cur < len(dists) - 1:
        dist_to_next = max(0, dists[cur + 1] - dists[cur] - int(prog * (dists[cur + 1] - dists[cur])))

    # ETA to next station
    eta_min = int((dist_to_next / speed) * 60) + current_delay if speed > 0 else 99
    eta_time = now + datetime.timedelta(minutes=eta_min)

    # Platform number (simulated 1-8)
    platform = (hash(str(c_code) + str(cur)) % 8) + 1

    return {
        "source":          "simulation",
        "current_station": names[cur]      if cur < len(names)     else "En Route",
        "current_code":    route[cur]      if cur < len(route)     else "",
        "next_station":    names[cur + 1]  if cur + 1 < len(names) else "Destination",
        "next_code":       route[cur + 1]  if cur + 1 < len(route) else "",
        "speed_kmph":      speed,
        "delay_minutes":   current_delay,
        "live_lat":        round(live_lat, 5),
        "live_lon":        round(live_lon, 5),
        "dist_to_next_km": dist_to_next,
        "eta_minutes":     eta_min,
        "eta_time":        eta_time.strftime("%I:%M %p"),
        "platform":        platform,
        "last_updated":    now.strftime("%H:%M:%S"),
        "signal":          random.choice(["Strong", "Strong", "Moderate", "Moderate", "Weak"]),
        "fuel_pct":        max(10, 100 - int(prog * 100)),  # illustrative
    }
