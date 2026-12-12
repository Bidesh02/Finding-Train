# ─────────────────────────────────────────────────────────────────────────────
# config.py — API Key Configuration
# Fill in your API keys below, then restart the Streamlit app.
# ─────────────────────────────────────────────────────────────────────────────

# ── 1. MAP API ────────────────────────────────────────────────────────────────
# Option A: Google Maps JavaScript API
#   Get it at: https://console.cloud.google.com/ → APIs & Services → Credentials
#   Enable: "Maps JavaScript API"
GOOGLE_MAPS_API_KEY = ""   # e.g. "AIzaSyB..."

# Option B: Mapbox Access Token
#   Get it at: https://account.mapbox.com/access-tokens/
MAPBOX_TOKEN = ""          # e.g. "pk.eyJ1..."


# ── 2. INDIAN RAILWAYS LIVE DATA API (RapidAPI) ───────────────────────────────
# Sign up at: https://rapidapi.com/
# Subscribe to: "Indian Railway IRCTC" by naveen/IRCTC  OR
#               "Indian Railways" by railapi
#
# Recommended (free tier available):
#   https://rapidapi.com/indianrailways/api/indian-railway-irctc/
#   https://rapidapi.com/makeopensource/api/indian-railways5/
#
RAPIDAPI_KEY  = ""         # e.g. "abc123def456..."   (your RapidAPI key, same for all)
RAPIDAPI_HOST = "indian-railway-irctc.p.rapidapi.com"

# Alternative: Rail API (railwayapi.com mirror on RapidAPI)
# RAPIDAPI_HOST = "indian-railways5.p.rapidapi.com"


# ── 3. FEATURE FLAGS ──────────────────────────────────────────────────────────
# Set to True once you have added the key above
USE_GOOGLE_MAPS       = bool(GOOGLE_MAPS_API_KEY)
USE_MAPBOX            = bool(MAPBOX_TOKEN) and not USE_GOOGLE_MAPS
USE_LIVE_RAILWAY_API  = bool(RAPIDAPI_KEY)

# Auto-refresh interval in seconds (0 = disabled)
LIVE_REFRESH_SECONDS  = 30
