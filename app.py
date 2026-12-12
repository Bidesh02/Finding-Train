import streamlit as st
import pandas as pd
import joblib
import datetime
import json
import math
import time

# Import the comprehensive train database
from train_data import TRAIN_DB, STATION_COORDS, TYPE_COLORS
from live_api   import fetch_live_train_status, simulate_live_status

# Import config (API keys & feature flags)
try:
    from config import (
        GOOGLE_MAPS_API_KEY, MAPBOX_TOKEN,
        USE_GOOGLE_MAPS, USE_MAPBOX, USE_LIVE_RAILWAY_API,
        LIVE_REFRESH_SECONDS
    )
except ImportError:
    GOOGLE_MAPS_API_KEY = MAPBOX_TOKEN = ""
    USE_GOOGLE_MAPS = USE_MAPBOX = USE_LIVE_RAILWAY_API = False
    LIVE_REFRESH_SECONDS = 30

# ─────────────────────────────────────────────────────────────────────────────
# 1. PAGE CONFIG
# ─────────────────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Find the Train 🚆",
    layout="wide",
    page_icon="🚆",
    initial_sidebar_state="expanded"
)

# ─────────────────────────────────────────────────────────────────────────────
# 2. GLOBAL CSS
# ─────────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&display=swap');
html, body, .stApp { background:#060b16 !important; color:#e2e8f0; font-family:'Inter',sans-serif !important; }
header, footer { visibility:hidden; }
.block-container { padding:1rem 2rem 2rem !important; max-width:1350px !important; }

/* Header */
.app-header {
    background:linear-gradient(135deg,#0a1628 0%,#0f2d6b 40%,#0c4a6e 100%);
    border:1px solid rgba(59,130,246,0.25); border-radius:20px; padding:26px 36px; margin-bottom:22px;
    box-shadow:0 8px 40px rgba(0,0,0,0.6),inset 0 1px 0 rgba(255,255,255,0.06);
    display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;
}
.header-title { font-size:2rem; font-weight:900; color:#fff; margin:0; letter-spacing:-1px; }
.header-sub   { color:#38bdf8; font-size:0.9rem; font-weight:500; margin:4px 0 0; }
.live-badge   {
    background:rgba(34,197,94,0.12); border:1px solid rgba(34,197,94,0.4);
    border-radius:12px; padding:8px 18px; display:flex; align-items:center; gap:10px;
}
.live-dot { width:9px; height:9px; background:#22c55e; border-radius:50%;
    animation:blink 1.4s ease-in-out infinite; box-shadow:0 0 8px #22c55e; }
@keyframes blink { 0%,100%{opacity:1;} 50%{opacity:0.3;} }
.live-time { font-size:1rem; font-weight:700; color:#a7f3d0; font-variant-numeric:tabular-nums; }

/* ── LIVE TICKER ── */
.ticker-wrap {
    background:rgba(34,197,94,0.07); border:1px solid rgba(34,197,94,0.25);
    border-radius:12px; overflow:hidden; height:38px; margin-bottom:18px;
    display:flex; align-items:center; padding:0 16px;
}
.ticker-label {
    background:rgba(34,197,94,0.2); color:#86efac; font-size:0.7rem; font-weight:800;
    letter-spacing:1.5px; text-transform:uppercase; padding:4px 10px;
    border-radius:8px; margin-right:14px; white-space:nowrap; flex-shrink:0;
}
.ticker-text {
    color:#a7f3d0; font-size:0.82rem; font-weight:600; white-space:nowrap;
    overflow:hidden; animation:scroll-left 28s linear infinite;
}
@keyframes scroll-left {
    0%   { transform: translateX(100%); }
    100% { transform: translateX(-100%); }
}

/* ── LIVE DASHBOARD PANEL ── */
.live-panel {
    background:linear-gradient(135deg,rgba(6,11,22,0.95) 0%,rgba(10,22,52,0.95) 100%);
    border:1px solid rgba(34,197,94,0.3); border-radius:20px; padding:24px 28px;
    margin-bottom:20px; position:relative; overflow:hidden;
    box-shadow:0 0 40px rgba(34,197,94,0.08),0 8px 32px rgba(0,0,0,0.5);
}
.live-panel::before {
    content:''; position:absolute; inset:0; border-radius:20px;
    background:radial-gradient(ellipse at 20% 50%,rgba(34,197,94,0.05) 0%,transparent 60%);
    pointer-events:none;
}
.live-panel-head {
    display:flex; justify-content:space-between; align-items:center;
    margin-bottom:20px; flex-wrap:wrap; gap:10px;
}
.live-panel-title {
    font-size:0.72rem; font-weight:800; color:#22c55e;
    letter-spacing:2px; text-transform:uppercase; display:flex; align-items:center; gap:8px;
}
.pulse-dot {
    width:8px; height:8px; background:#22c55e; border-radius:50%;
    animation:blink 1.4s ease-in-out infinite; box-shadow:0 0 8px #22c55e;
    display:inline-block;
}
.updated-tag {
    font-size:0.72rem; color:#475569; background:rgba(255,255,255,0.04);
    border:1px solid rgba(255,255,255,0.07); border-radius:8px; padding:4px 10px;
}
.api-tag {
    font-size:0.7rem; font-weight:700; padding:4px 10px; border-radius:8px;
    display:inline-flex; align-items:center; gap:5px;
}
.api-live { background:rgba(34,197,94,0.15); border:1px solid rgba(34,197,94,0.3); color:#86efac; }
.api-sim  { background:rgba(250,204,21,0.12); border:1px solid rgba(250,204,21,0.3); color:#fde68a; }

/* Live metrics grid */
.lm-grid { display:grid; grid-template-columns:repeat(4,1fr); gap:14px; margin-bottom:16px; }
.lm-card {
    background:rgba(255,255,255,0.03); border:1px solid rgba(255,255,255,0.07);
    border-radius:14px; padding:16px 14px; text-align:center;
    transition:border-color 0.2s,transform 0.2s;
}
.lm-card:hover { border-color:rgba(34,197,94,0.25); transform:translateY(-2px); }
.lm-card.highlight { border-color:rgba(34,197,94,0.3); background:rgba(34,197,94,0.05); }
.lm-icon { font-size:1.4rem; margin-bottom:6px; }
.lm-val  { font-size:1.4rem; font-weight:800; color:#22c55e; line-height:1; font-variant-numeric:tabular-nums; }
.lm-val.warn { color:#f87171; }
.lm-val.ok   { color:#22c55e; }
.lm-val.info { color:#38bdf8; }
.lm-val.gold { color:#facc15; }
.lm-lbl  { font-size:0.68rem; color:#64748b; margin-top:5px; font-weight:600;
    text-transform:uppercase; letter-spacing:0.5px; }
.lm-sub  { font-size:0.72rem; color:#475569; margin-top:4px; }

/* Next station card */
.next-stn-card {
    background:rgba(59,130,246,0.07); border:1px solid rgba(59,130,246,0.2);
    border-radius:14px; padding:16px 20px; display:flex; align-items:center;
    justify-content:space-between; flex-wrap:wrap; gap:12px; margin-bottom:16px;
}
.next-stn-label { font-size:0.7rem; font-weight:700; color:#64748b;
    letter-spacing:1.5px; text-transform:uppercase; margin-bottom:4px; }
.next-stn-name  { font-size:1.15rem; font-weight:800; color:#93c5fd; }
.next-stn-code  { font-size:0.78rem; color:#475569; font-weight:600;
    background:rgba(71,85,105,0.3); border-radius:6px; padding:2px 8px; margin-left:8px; }
.eta-pill {
    background:rgba(34,197,94,0.12); border:1.5px solid rgba(34,197,94,0.35);
    border-radius:12px; padding:10px 18px; text-align:center;
}
.eta-time { font-size:1.2rem; font-weight:800; color:#86efac; }
.eta-min  { font-size:0.75rem; color:#4ade80; margin-top:3px; }

/* GPS live coords card */
.gps-card {
    background:rgba(168,85,247,0.06); border:1px solid rgba(168,85,247,0.2);
    border-radius:14px; padding:14px 18px; display:flex; align-items:center;
    gap:16px; flex-wrap:wrap; margin-bottom:16px;
}
.gps-icon { font-size:1.6rem; }
.gps-val  { font-size:0.9rem; font-weight:700; color:#c4b5fd; font-variant-numeric:tabular-nums; }
.gps-lbl  { font-size:0.68rem; color:#6b21a8; font-weight:600; text-transform:uppercase; letter-spacing:0.5px; }
.signal-bar { display:flex; gap:3px; align-items:flex-end; margin-left:auto; }
.sb { width:5px; border-radius:2px; background:rgba(255,255,255,0.12); }
.sb.on { background:#a78bfa; }

/* Platform card */
.platform-card {
    background:rgba(251,191,36,0.07); border:1px solid rgba(251,191,36,0.2);
    border-radius:14px; padding:14px 18px; display:flex;
    align-items:center; gap:14px; margin-bottom:4px;
}
.plat-num { font-size:2rem; font-weight:900; color:#fbbf24; }
.plat-lbl { font-size:0.7rem; font-weight:700; color:#92400e; letter-spacing:1px; text-transform:uppercase; }
.plat-stn { font-size:0.88rem; font-weight:600; color:#fde68a; }

/* Section labels */
.sec-lbl { font-size:0.72rem; font-weight:700; color:#475569;
    letter-spacing:1.5px; text-transform:uppercase; margin-bottom:10px; }

/* Train banner */
.train-banner {
    border-radius:16px; padding:22px 28px; margin-bottom:20px;
    display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;
    position:relative; overflow:hidden; border:1px solid rgba(255,255,255,0.08);
}
.train-name-big { font-size:1.5rem; font-weight:800; color:#fff; margin:0; }
.train-meta     { font-size:0.88rem; color:#93c5fd; margin:4px 0 0; font-weight:500; }
.badge { padding:8px 18px; border-radius:20px; font-size:0.82rem; font-weight:700;
    display:inline-flex; align-items:center; gap:7px; }
.badge-ontime   { background:rgba(34,197,94,0.15);  border:1.5px solid #22c55e; color:#86efac; }
.badge-delayed  { background:rgba(239,68,68,0.15);  border:1.5px solid #ef4444; color:#fca5a5; }
.badge-arriving { background:rgba(250,204,21,0.15); border:1.5px solid #facc15; color:#fef08a; }

/* Stats */
.stats-grid { display:grid; grid-template-columns:repeat(6,1fr); gap:12px; margin-bottom:20px; }
.stat-card {
    background:rgba(255,255,255,0.04); border:1px solid rgba(255,255,255,0.08);
    border-radius:14px; padding:16px 14px; text-align:center;
    transition:border-color 0.2s,transform 0.2s;
}
.stat-card:hover { border-color:rgba(59,130,246,0.3); transform:translateY(-2px); }
.stat-icon { font-size:1.3rem; margin-bottom:6px; }
.stat-val  { font-size:1.25rem; font-weight:800; color:#60a5fa; line-height:1; }
.stat-lbl  { font-size:0.7rem; color:#64748b; margin-top:5px; font-weight:600;
    text-transform:uppercase; letter-spacing:0.5px; }

/* Progress */
.prog-wrap { background:rgba(255,255,255,0.04); border:1px solid rgba(255,255,255,0.08);
    border-radius:14px; padding:18px 22px; margin-bottom:20px; }
.prog-header { display:flex; justify-content:space-between; align-items:center; margin-bottom:10px; }
.prog-title  { font-size:0.8rem; font-weight:700; color:#64748b; letter-spacing:0.8px; text-transform:uppercase; }
.prog-pct    { font-size:1rem; font-weight:800; color:#38bdf8; }
.prog-bar    { background:rgba(255,255,255,0.06); border-radius:8px; height:12px; overflow:hidden; }
.prog-fill   { height:100%; border-radius:8px;
    background:linear-gradient(90deg,#22c55e 0%,#3b82f6 60%,#a855f7 100%); }
.prog-stns   { display:flex; justify-content:space-between; margin-top:8px; }
.prog-stn    { font-size:0.72rem; color:#475569; font-weight:500; }

/* Map wrap */
.map-wrap { border-radius:16px; overflow:hidden; border:1px solid rgba(59,130,246,0.2);
    box-shadow:0 8px 40px rgba(0,0,0,0.5); margin-bottom:20px; }

/* Timeline */
.tl-wrap  { background:rgba(255,255,255,0.025); border:1px solid rgba(255,255,255,0.07);
    border-radius:20px; padding:28px 32px; box-shadow:0 4px 32px rgba(0,0,0,0.4); }
.tl-head  { font-size:0.75rem; font-weight:700; color:#475569; letter-spacing:1.5px;
    text-transform:uppercase; margin-bottom:28px; padding-bottom:14px;
    border-bottom:1px solid rgba(255,255,255,0.06); }
.tl-list  { list-style:none; margin:0; padding:0; }
.tl-item  { display:flex; gap:20px; position:relative; }
.tl-item:not(:last-child) .tl-line { position:absolute; left:21px; top:44px;
    width:3px; bottom:0; background:rgba(71,85,105,0.4); z-index:0; }
.tl-item.passed:not(:last-child)  .tl-line { background:linear-gradient(to bottom,#22c55e88,#22c55e22); }
.tl-item.current:not(:last-child) .tl-line { background:linear-gradient(to bottom,#facc1588,rgba(71,85,105,0.3)); }
.tl-dot-col { width:44px; flex-shrink:0; display:flex; align-items:center; justify-content:center;
    position:relative; z-index:1; padding-top:12px; }
.tl-dot { width:20px; height:20px; border-radius:50%; border:3px solid #0f172a; flex-shrink:0; }
.tl-item.passed  .tl-dot { background:#22c55e; box-shadow:0 0 0 5px rgba(34,197,94,0.12); }
.tl-item.current .tl-dot { background:#facc15; border-color:#ea580c;
    animation:dotGlow 1.5s ease-in-out infinite; }
.tl-item.upcoming .tl-dot { background:#1e293b; border-color:#334155; }
@keyframes dotGlow {
    0%,100%{box-shadow:0 0 0 5px rgba(250,204,21,0.15),0 0 16px rgba(250,204,21,0.5);}
    50%{box-shadow:0 0 0 10px rgba(250,204,21,0.07),0 0 30px rgba(250,204,21,0.7);}
}
.tl-content { flex:1; padding:10px 0 28px; border-bottom:1px solid rgba(255,255,255,0.04); }
.tl-item:last-child .tl-content { border-bottom:none; padding-bottom:6px; }
.tl-top  { display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:6px; }
.stn-name { font-size:1.05rem; font-weight:700; color:#cbd5e1; margin:0; }
.stn-name.p-clr { color:#86efac; } .stn-name.c-clr { color:#fde68a; }
.stn-code { font-size:0.72rem; color:#475569; font-weight:600; margin-left:7px;
    background:rgba(71,85,105,0.3); border-radius:5px; padding:1px 6px; }
.stn-sch  { font-size:0.78rem; color:#475569; background:rgba(255,255,255,0.04);
    border-radius:8px; padding:3px 10px; font-weight:500; }
.stn-stat { font-size:0.82rem; margin-top:5px; font-weight:600; }
.stn-stat.ps { color:#4ade80; } .stn-stat.cs { color:#fbbf24; } .stn-stat.us { color:#60a5fa; }
.stn-dist { font-size:0.72rem; color:#334155; margin-top:3px; }
.cur-pill { display:flex; align-items:center; gap:8px;
    background:rgba(250,204,21,0.08); border:1px solid rgba(250,204,21,0.25);
    border-radius:10px; padding:9px 14px; margin-top:10px;
    font-size:0.85rem; font-weight:600; color:#fef08a; }

/* Category pill buttons */
.cat-grid { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:16px; }

/* Available trains grid */
.trains-grid { display:grid; grid-template-columns:repeat(3,1fr); gap:12px; }
.tc { background:rgba(255,255,255,0.03); border-radius:14px;
    border:1px solid rgba(255,255,255,0.07); padding:16px 18px;
    transition:transform 0.2s,border-color 0.2s; }
.tc:hover { transform:translateY(-2px); border-color:rgba(59,130,246,0.3); }
.tc-name  { font-size:0.95rem; font-weight:700; color:#f1f5f9; }
.tc-num   { font-size:0.78rem; font-weight:600; margin:4px 0; }
.tc-route { font-size:0.74rem; color:#64748b; }
.tc-info  { font-size:0.7rem; color:#475569; margin-top:4px; }

/* Streamlit overrides */
div[data-testid="stTextInput"] input {
    background:rgba(255,255,255,0.05) !important; border:1.5px solid rgba(255,255,255,0.12) !important;
    border-radius:12px !important; color:#f1f5f9 !important;
    font-family:'Inter',sans-serif !important; font-size:1rem !important; font-weight:600 !important;
}
div[data-testid="stTextInput"] input:focus {
    border-color:rgba(59,130,246,0.6) !important; box-shadow:0 0 0 3px rgba(59,130,246,0.15) !important;
}
div[data-testid="stButton"] button {
    background:linear-gradient(135deg,#1d4ed8 0%,#0284c7 100%) !important;
    border:none !important; border-radius:12px !important; color:#fff !important;
    font-weight:700 !important; font-family:'Inter',sans-serif !important;
    transition:all 0.2s ease !important; box-shadow:0 4px 14px rgba(29,78,216,0.4) !important;
}
div[data-testid="stButton"] button:hover {
    transform:translateY(-2px) !important; box-shadow:0 8px 24px rgba(29,78,216,0.55) !important;
}
section[data-testid="stSidebar"] { background:#080e1c !important; border-right:1px solid rgba(255,255,255,0.05) !important; }
section[data-testid="stSidebar"] label,section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] span { color:#94a3b8 !important; }
section[data-testid="stSidebar"] h3 { color:#f1f5f9 !important; }
.info-box { background:rgba(14,116,144,0.12); border:1px solid rgba(14,116,144,0.35);
    border-radius:10px; padding:11px 16px; color:#a5f3fc; font-size:0.88rem; margin-bottom:14px; }
.warn-box { background:rgba(239,68,68,0.10); border:1px solid rgba(239,68,68,0.3);
    border-radius:10px; padding:11px 16px; color:#fca5a5; font-size:0.88rem; margin-bottom:14px; }
.api-info-box { background:rgba(34,197,94,0.07); border:1px solid rgba(34,197,94,0.25);
    border-radius:10px; padding:11px 16px; color:#86efac; font-size:0.82rem; margin-bottom:14px; }
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────────────────────
# 3. LOAD AI MODEL
# ─────────────────────────────────────────────────────────────────────────────
@st.cache_resource
def load_model():
    try:
        return joblib.load('dynamic_eta_model.pkl')
    except Exception:
        return None

model = load_model()

# ─────────────────────────────────────────────────────────────────────────────
# 4. GPS MAP BUILDER (Leaflet.js + optional Google Maps / Mapbox)
# ─────────────────────────────────────────────────────────────────────────────
def get_train_position(route, cur):
    c = STATION_COORDS.get(route[cur])
    if not c:
        return (20.5937, 78.9629)
    lat1, lon1 = c
    if cur + 1 < len(route):
        n = STATION_COORDS.get(route[cur + 1])
        if n:
            lat2, lon2 = n
            # animate position using current second
            prog = (time.time() % 120) / 120.0 * 0.5
            return (lat1 + (lat2 - lat1) * prog, lon1 + (lon2 - lon1) * prog)
    return (lat1, lon1)


def build_map_html(route, names, cur, color, train_lat, train_lon):
    stations = []
    for i, code in enumerate(route):
        c = STATION_COORDS.get(code)
        if c:
            status = "passed" if i < cur else ("current" if i == cur else "upcoming")
            stations.append({"name": names[i], "code": code,
                             "lat": c[0], "lon": c[1], "status": status})
    sj = json.dumps(stations)

    # Choose tile layer based on config
    if USE_GOOGLE_MAPS and GOOGLE_MAPS_API_KEY:
        tile_layer = (
            f"// Google Maps\n"
            f"const gmap = new google.maps.Map(document.getElementById('map'),{{"
            f"center:{{lat:{round(train_lat,5)},lng:{round(train_lon,5)}}},zoom:6,mapTypeId:'roadmap',"
            f"styles:[{{featureType:'all',stylers:[{{invert_lightness:true}},{{'saturation':-30}}]}}]}});"
        )
        extra_scripts = f"<script src='https://maps.googleapis.com/maps/api/js?key={GOOGLE_MAPS_API_KEY}'></script>"
    else:
        # OpenStreetMap Voyager tiles — shows city/area names, FREE, no API key needed
        tile_layer = (
            "const map=L.map('map',{zoomControl:true,attributionControl:true}).setView([TL,TN],6);"
            "L.tileLayer('https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png',"
            "{subdomains:'abcd',maxZoom:19,"
            "attribution:'&copy; <a href=\'https://www.openstreetmap.org/copyright\'>OpenStreetMap</a> &copy; <a href=\'https://carto.com\'>CARTO</a>'}).addTo(map);"
        )
        extra_scripts = (
            "<link rel='stylesheet' href='https://unpkg.com/leaflet@1.9.4/dist/leaflet.css'/>"
            "<script src='https://unpkg.com/leaflet@1.9.4/dist/leaflet.js'></script>"
        )

    html = (
        "<!DOCTYPE html><html><head>"
        "<meta charset='utf-8'/>"
        + extra_scripts +
        "<style>"
        "*{margin:0;padding:0;box-sizing:border-box;}"
        "body{background:#060b16;font-family:Inter,sans-serif;}"
        "#map{width:100%;height:460px;}"
        "#gbar{background:rgba(6,11,22,0.95);border-bottom:1px solid rgba(255,255,255,0.08);"
        "padding:10px 18px;display:flex;align-items:center;gap:12px;flex-wrap:wrap;}"
        ".gl{color:#475569;font-size:11px;font-weight:700;letter-spacing:1px;text-transform:uppercase;}"
        "#gs{color:#fbbf24;font-size:12px;font-weight:600;}"
        "#ds{color:#86efac;font-size:12px;font-weight:700;margin-left:auto;}"
        "#api-tag{font-size:10px;padding:2px 8px;border-radius:6px;"
        "background:rgba(34,197,94,0.15);color:#86efac;border:1px solid rgba(34,197,94,0.3);}"
        ".leaflet-popup-content-wrapper{background:#1e293b!important;border:1px solid #334155!important;"
        "border-radius:10px!important;box-shadow:0 8px 24px rgba(0,0,0,0.5)!important;}"
        ".leaflet-popup-content{color:#f1f5f9!important;font-family:Inter,sans-serif!important;margin:10px 14px!important;}"
        ".leaflet-popup-tip{background:#1e293b!important;}"
        ".leaflet-control-zoom a{background:#1e293b!important;color:#94a3b8!important;border-color:#334155!important;}"
        "@keyframes tp{0%,100%{transform:scale(1);}50%{transform:scale(1.1);}}"
        "@keyframes up{0%,100%{transform:scale(1);opacity:1;}50%{transform:scale(1.3);opacity:0.7;}}"
        "</style></head><body>"
        "<div id='gbar'>"
        "<span class='gl'>📡 GPS</span>"
        "<span id='gs'>Requesting your location...</span>"
        "<span id='ds'></span>"
        "<span id='api-tag'>" + ("🌐 Google Maps" if USE_GOOGLE_MAPS else "🗺️ OpenStreetMap") + "</span>"
        "</div>"
        "<div id='map'></div>"
        "<script>"
        "const ST=" + sj + ";"
        "const TL=" + str(round(train_lat, 6)) + ";"
        "const TN=" + str(round(train_lon, 6)) + ";"
        + tile_layer +
        "const pc=ST.filter(s=>s.status==='passed'||s.status==='current').map(s=>[s.lat,s.lon]);"
        "const ci=ST.findIndex(s=>s.status==='current');"
        "const uc=ST.filter((_,i)=>i>=ci).map(s=>[s.lat,s.lon]);"
        "if(pc.length>1)L.polyline(pc,{color:'#22c55e',weight:5,opacity:0.85}).addTo(map);"
        "if(uc.length>1)L.polyline(uc,{color:'#3b82f6',weight:3,opacity:0.5,dashArray:'10,7'}).addTo(map);"
        "ST.forEach(s=>{"
        "let bg='#1e293b',bd='#334155',sz=10,gl='';"
        "if(s.status==='passed'){bg='#22c55e';bd='#16a34a';sz=11;gl='0 0 6px #22c55e';}"
        "if(s.status==='current'){bg='#facc15';bd='#ea580c';sz=15;gl='0 0 14px #facc15,0 0 30px rgba(250,204,21,0.4)';}"
        "if(s.status==='upcoming'){bg='#1e3a5f';bd='#3b82f6';sz=10;}"
        "const ic=L.divIcon({html:`<div style='width:${sz}px;height:${sz}px;border-radius:50%;"
        "background:${bg};border:2.5px solid ${bd};box-shadow:${gl};'></div>`,"
        "className:'',iconAnchor:[sz/2,sz/2]});"
        "const pc2=`<b style='font-size:13px;'>${s.name}</b><br>"
        "<span style='color:#94a3b8;font-size:11px;'>${s.code} · "
        "<span style='color:${s.status===\"passed\"?\"#4ade80\":s.status===\"current\"?\"#fbbf24\":\"#60a5fa\"};"
        "font-weight:700;text-transform:uppercase;'>${s.status}</span></span><br>"
        "<span style='color:#475569;font-size:10px;'>Lat:${s.lat.toFixed(4)},Lon:${s.lon.toFixed(4)}</span>`;"
        "L.marker([s.lat,s.lon],{icon:ic}).addTo(map).bindPopup(pc2);});"
        "const ti=L.divIcon({html:`<div style='font-size:30px;animation:tp 2s ease-in-out infinite;"
        "filter:drop-shadow(0 0 10px rgba(250,204,21,0.9));'>🚆</div>`,"
        "className:'',iconAnchor:[15,15]});"
        "L.marker([TL,TN],{icon:ti,zIndexOffset:2000}).addTo(map)"
        ".bindPopup(`<b style='color:#fde68a;font-size:13px;'>🚆 Train is HERE</b><br>"
        "<span style='color:#94a3b8;font-size:11px;'>GPS: ${TL.toFixed(5)}, ${TN.toFixed(5)}</span>`)"
        ".openPopup();"
        "function hav(a,b,c,d){"
        "const R=6371,dl=(c-a)*Math.PI/180,dn=(d-b)*Math.PI/180;"
        "const x=Math.sin(dl/2)**2+Math.cos(a*Math.PI/180)*Math.cos(c*Math.PI/180)*Math.sin(dn/2)**2;"
        "return R*2*Math.atan2(Math.sqrt(x),Math.sqrt(1-x));}"
        "const gs=document.getElementById('gs'),ds=document.getElementById('ds');"
        "if(navigator.geolocation){"
        "navigator.geolocation.getCurrentPosition(function(p){"
        "const ul=p.coords.latitude,un=p.coords.longitude,ac=p.coords.accuracy;"
        "const ui=L.divIcon({html:`<div style='width:18px;height:18px;border-radius:50%;"
        "background:#3b82f6;border:3px solid #fff;"
        "box-shadow:0 0 0 6px rgba(59,130,246,0.25);animation:up 2s ease-in-out infinite;'></div>`,"
        "className:'',iconAnchor:[9,9]});"
        "L.marker([ul,un],{icon:ui,zIndexOffset:1500}).addTo(map)"
        ".bindPopup(`<b style='color:#93c5fd;'>📍 Your Location</b><br>"
        "<span style='color:#94a3b8;font-size:11px;'>"
        "Lat:${ul.toFixed(5)},Lon:${un.toFixed(5)}<br>Accuracy:±${Math.round(ac)}m</span>`);"
        "L.circle([ul,un],{radius:ac,color:'#3b82f6',fillColor:'#3b82f6',fillOpacity:0.07,weight:1}).addTo(map);"
        "L.polyline([[ul,un],[TL,TN]],{color:'#a78bfa',weight:2,opacity:0.5,dashArray:'6,6'}).addTo(map);"
        "const d=hav(ul,un,TL,TN);"
        "gs.style.color='#86efac';"
        "gs.innerHTML=`✅ GPS Active · Lat:${ul.toFixed(4)}, Lon:${un.toFixed(4)}`;"
        "ds.innerHTML=`📐 You are <b>${d.toFixed(0)} km</b> from train`;},"
        "function(e){const m={1:'Permission denied',2:'GPS unavailable',3:'GPS timeout'};"
        "gs.style.color='#fca5a5';gs.innerHTML='⚠️ '+(m[e.code]||'GPS error');},"
        "{enableHighAccuracy:true,timeout:12000,maximumAge:0});"
        "}else{gs.innerHTML='❌ Geolocation not supported';}"
        "</script></body></html>"
    )
    return html


# ─────────────────────────────────────────────────────────────────────────────
# 5. SIDEBAR
# ─────────────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### ⚙️ Simulation Settings")
    current_delay = st.slider("Delay (minutes)", 0, 180, 25, 5)
    avg_speed     = st.slider("Avg Speed (km/h)", 40, 130, 65, 5)
    weather_map   = {"☀️ Clear": 0, "🌧️ Rain": 1, "🌫️ Fog": 2}
    weather_label = st.selectbox("Weather", list(weather_map.keys()))
    weather_cond  = weather_map[weather_label]
    cong_map      = {"🟢 Low":1,"🟡 Moderate":2,"🟠 High":3,"🔴 Very High":4,"⛔ Severe":5}
    cong_label    = st.selectbox("Congestion", list(cong_map.keys()), index=1)
    cong_level    = cong_map[cong_label]

    st.markdown("---")

    # Auto-refresh toggle
    st.markdown("### 🔄 Live Refresh")
    auto_refresh = st.toggle("Auto-refresh (30s)", value=False)
    if auto_refresh:
        st.markdown("<div class='api-info-box'>🟢 Live refresh enabled — page updates every 30 seconds.</div>",
                    unsafe_allow_html=True)

    st.markdown("---")

    # API Status
    st.markdown("### 🔑 API Status")
    if USE_LIVE_RAILWAY_API:
        st.markdown("<div class='api-info-box'>✅ <b>Railway API Active</b><br>Live data from RapidAPI.</div>",
                    unsafe_allow_html=True)
    else:
        st.markdown(
            "<div class='warn-box'>⚠️ <b>Railway API Not Set</b><br>"
            "Add your RapidAPI key in <code>config.py</code>.<br>"
            "Running in simulation mode.</div>",
            unsafe_allow_html=True
        )

    if USE_GOOGLE_MAPS:
        st.markdown("<div class='api-info-box'>🗺️ <b>Google Maps Active</b></div>", unsafe_allow_html=True)
    else:
        st.markdown("<div class='info-box'>🗺️ Using free OpenStreetMap tiles.</div>", unsafe_allow_html=True)

    if model is None:
        st.markdown("""<div class='warn-box'>⚠️ <b>AI Model Missing</b><br>
Run <code>python train_model.py</code></div>""", unsafe_allow_html=True)
    else:
        st.markdown("""<div class='info-box'>✅ <b>AI Model Active</b><br>
ETA predictions enabled.</div>""", unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("### 📊 Database Stats")
    all_types = sorted(set(v["type"] for v in TRAIN_DB.values()))
    st.markdown(
        "<div style='font-size:0.84rem;line-height:2;'>"
        + f"🚆 <b style='color:#f1f5f9;'>{len(TRAIN_DB)}</b> trains loaded<br>"
        + f"📍 <b style='color:#f1f5f9;'>{len(STATION_COORDS)}</b> stations mapped<br>"
        + f"🗂️ <b style='color:#f1f5f9;'>{len(all_types)}</b> categories<br>"
        + "</div>", unsafe_allow_html=True
    )

    st.markdown("---")
    st.markdown("### 🗺️ Legend")
    st.markdown("""
<div style='font-size:0.84rem;line-height:2.4;'>
🟡 &nbsp;<b style='color:#fde68a'>🚆 Train</b> — current GPS position<br>
🔵 &nbsp;<b style='color:#93c5fd'>📍 You</b> — your device GPS<br>
🟢 &nbsp;<b style='color:#86efac'>Passed</b> — departed station<br>
⚫ &nbsp;<b style='color:#94a3b8'>Upcoming</b> — next stations
</div>""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────────────────────
# 6. HEADER  (live JS clock — ticks every second like a mobile phone)
# ─────────────────────────────────────────────────────────────────────────────
now = datetime.datetime.now()
_header_html = f"""
<!DOCTYPE html><html><head>
<meta charset='utf-8'>
<link href='https://fonts.googleapis.com/css2?family=Inter:wght@500;700;800;900&display=swap' rel='stylesheet'>
<style>
*{{margin:0;padding:0;box-sizing:border-box;}}
body{{background:transparent;font-family:'Inter',sans-serif;}}
.hdr{{
  background:linear-gradient(135deg,#0a1628 0%,#0f2d6b 40%,#0c4a6e 100%);
  border:1px solid rgba(59,130,246,0.25);border-radius:20px;padding:22px 32px;
  box-shadow:0 8px 40px rgba(0,0,0,0.6),inset 0 1px 0 rgba(255,255,255,0.06);
  display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;
}}
.title{{font-size:1.9rem;font-weight:900;color:#fff;letter-spacing:-1px;}}
.sub{{color:#38bdf8;font-size:0.88rem;font-weight:500;margin:5px 0 0;}}
.badge{{
  background:rgba(34,197,94,0.12);border:1px solid rgba(34,197,94,0.4);
  border-radius:14px;padding:10px 20px;display:flex;align-items:center;gap:12px;
}}
.dot{{width:10px;height:10px;background:#22c55e;border-radius:50%;flex-shrink:0;
  animation:blink 1.4s ease-in-out infinite;box-shadow:0 0 10px #22c55e;}}
@keyframes blink{{0%,100%{{opacity:1;}}50%{{opacity:0.25;}}}}
.clock{{font-size:1.1rem;font-weight:800;color:#a7f3d0;font-variant-numeric:tabular-nums;
  letter-spacing:0.5px;white-space:nowrap;}}
.datestr{{font-size:0.75rem;color:#6ee7b7;font-weight:500;margin-top:2px;text-align:right;}}
</style></head><body>
<div class='hdr'>
  <div>
    <div class='title'>🚆 Find the Train</div>
    <div class='sub'>Live GPS Map &nbsp;·&nbsp; AI ETA &nbsp;·&nbsp; {len(TRAIN_DB)} Trains &nbsp;·&nbsp; {len(STATION_COORDS)} Stations Across India</div>
  </div>
  <div class='badge'>
    <div class='dot'></div>
    <div>
      <div class='clock' id='clk'>--:--:-- --</div>
      <div class='datestr' id='dte'>-- --- ----</div>
    </div>
  </div>
</div>
<script>
function pad(n){{return n<10?'0'+n:String(n);}}
function tick(){{
  const n=new Date();
  let h=n.getHours(),m=n.getMinutes(),s=n.getSeconds();
  const ap=h>=12?'PM':'AM'; h=h%12||12;
  document.getElementById('clk').textContent=pad(h)+':'+pad(m)+':'+pad(s)+' '+ap;
  const mo=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  document.getElementById('dte').textContent=pad(n.getDate())+' '+mo[n.getMonth()]+' '+n.getFullYear();
  setTimeout(tick,1000);
}}
tick();
</script>
</body></html>
"""
st.html(_header_html)

# ─────────────────────────────────────────────────────────────────────────────
# 7. SEARCH + CATEGORY FILTER
# ─────────────────────────────────────────────────────────────────────────────
if "last_search" not in st.session_state:
    st.session_state.last_search = "12301"
if "cat_filter" not in st.session_state:
    st.session_state.cat_filter = "All"
if "selected_train" not in st.session_state:
    st.session_state.selected_train = None

# Category filter row — with active-state highlight per column
all_cats = ["All"] + sorted(set(v["type"] for v in TRAIN_DB.values()))

# Inject active-button CSS for the currently selected category
active_cat = st.session_state.cat_filter
for idx, cat in enumerate(all_cats):
    _c = TYPE_COLORS.get(cat, "#60a5fa")
    if cat == active_cat:
        # nth-child targets the column div; override button style inside it
        st.markdown(
            f"<style>"
            f"div[data-testid='column']:nth-child({idx+1}) div[data-testid='stButton'] button{{"
            f"background:{_c}22!important;"
            f"border:2px solid {_c}!important;"
            f"color:{_c}!important;"
            f"box-shadow:0 0 14px {_c}44!important;"
            f"transform:translateY(-2px)!important;"
            f"}}"
            f"</style>",
            unsafe_allow_html=True
        )

cat_cols = st.columns(len(all_cats))
for i, cat in enumerate(all_cats):
    with cat_cols[i]:
        c = TYPE_COLORS.get(cat, "#60a5fa")
        if st.button(cat, key=f"cat_{cat}", use_container_width=True):
            st.session_state.cat_filter = cat
            st.rerun()

# Apply category filter
filtered_db = {
    k: v for k, v in TRAIN_DB.items()
    if st.session_state.cat_filter == "All" or v["type"] == st.session_state.cat_filter
}

# ── Search Bar ───────────────────────────────────────────────────────────
st.markdown("<div class='sec-lbl' style='margin-top:14px;'>🔍 &nbsp;Search Train Number or Name</div>",
            unsafe_allow_html=True)
col1, col2 = st.columns([5, 1])
with col1:
    train_input = st.text_input("Train Number", value=st.session_state.last_search,
                                placeholder="Type train number, name, or route (e.g. 12301, Rajdhani, Mumbai)…",
                                label_visibility="collapsed")
with col2:
    search_clicked = st.button("🔍 Find Train", use_container_width=True)

# ── Live Autocomplete Suggestions ────────────────────────────────────────
query = train_input.strip().lower()
suggestions = []
if query and query != st.session_state.get("selected_train", ""):
    for k, v in filtered_db.items():
        if (query in k.lower()
            or query in v["name"].lower()
            or query in v["type"].lower()
            or any(query in stn.lower() for stn in v.get("route_names", []))):
            suggestions.append((k, v))
        if len(suggestions) >= 8:
            break

if suggestions and query:
    st.markdown("""
    <style>
    .sug-container {
        background:rgba(15,23,42,0.95); border:1px solid rgba(59,130,246,0.25);
        border-radius:16px; padding:6px; margin-bottom:18px;
        box-shadow:0 12px 40px rgba(0,0,0,0.5);
        backdrop-filter:blur(20px);
    }
    .sug-header {
        font-size:0.7rem; font-weight:700; color:#475569;
        letter-spacing:1.5px; text-transform:uppercase;
        padding:10px 16px 6px; display:flex; align-items:center; gap:8px;
    }
    .sug-count {
        background:rgba(59,130,246,0.15); color:#60a5fa;
        border-radius:8px; padding:2px 8px; font-size:0.68rem; font-weight:700;
    }
    </style>
    """, unsafe_allow_html=True)

    total_matches = sum(1 for k, v in filtered_db.items()
                        if query in k.lower()
                        or query in v["name"].lower()
                        or query in v["type"].lower()
                        or any(query in stn.lower() for stn in v.get("route_names", [])))
    extra_text = f" of {total_matches}" if total_matches > 8 else ""

    st.markdown(
        "<div class='sug-container'>"
        "<div class='sug-header'>✨ Suggestions "
        f"<span class='sug-count'>Showing {len(suggestions)}{extra_text}</span>"
        "</div></div>",
        unsafe_allow_html=True
    )

    sug_cols = st.columns(min(len(suggestions), 4))
    for idx, (k, v) in enumerate(suggestions):
        c = v["color"]
        with sug_cols[idx % min(len(suggestions), 4)]:
            route_str = v['route_names'][0] + " → " + v['route_names'][-1]
            stops_info = str(len(v['route'])) + " stops · " + str(v['base_distances'][-1]) + " km"

            st.markdown(
                f"<div style='background:rgba(255,255,255,0.03);border:1px solid {c}33;"
                f"border-left:3px solid {c};border-radius:12px;padding:12px 14px;"
                f"margin-bottom:4px;'>"
                f"<div style='font-size:0.92rem;font-weight:700;color:#f1f5f9;'>{v['name']}</div>"
                f"<div style='font-size:0.76rem;font-weight:600;color:{c};margin:3px 0;'>"
                f"{v['type']} · #{k}</div>"
                f"<div style='font-size:0.72rem;color:#64748b;'>{route_str}</div>"
                f"<div style='font-size:0.68rem;color:#475569;margin-top:2px;'>{stops_info}</div>"
                f"</div>",
                unsafe_allow_html=True
            )
            if st.button(f"Select #{k}", key=f"sug_{k}", use_container_width=True):
                st.session_state.last_search = k
                st.session_state.selected_train = k
                st.rerun()

# ── Resolve train key ────────────────────────────────────────────────────
train_key = train_input.strip()

if st.session_state.selected_train:
    train_key = st.session_state.selected_train
    st.session_state.selected_train = None

if train_key not in TRAIN_DB:
    matches = [k for k, v in TRAIN_DB.items()
               if train_key.lower() in v["name"].lower()
               or train_key.lower() in v["type"].lower()
               or train_key.lower() in k.lower()]
    if len(matches) == 1:
        train_key = matches[0]

if search_clicked:
    st.session_state.last_search = train_key

# ─────────────────────────────────────────────────────────────────────────────
# 8. MAIN DISPLAY
# ─────────────────────────────────────────────────────────────────────────────
if train_key in TRAIN_DB:
    d     = TRAIN_DB[train_key]
    route = d["route"];   names  = d["route_names"]
    cur   = d["current_station_index"]
    dists = d["base_distances"];   scheds = d["scheduled_times"]
    color = d["color"];   total_dist   = dists[-1]
    covered_dist = dists[min(cur, len(dists)-1)]
    progress_pct = int((covered_dist / total_dist) * 100) if total_dist else 0
    stops_left   = len(route) - cur - 1

    # ── Fetch live data ───────────────────────────────────────────────────
    live_data = None
    if USE_LIVE_RAILWAY_API:
        live_data = fetch_live_train_status(train_key)

    # Always compute simulated data (used as fallback or supplement)
    sim_data = simulate_live_status(d, current_delay, avg_speed)

    # Merge: prefer live API values when available
    if live_data and live_data.get("source") == "live":
        display_delay  = live_data["delay_minutes"]
        display_speed  = live_data["speed_kmph"]
        data_source    = "live"
        next_stn_name  = live_data["next_station"]
        next_stn_code  = live_data["next_code"]
    else:
        display_delay  = sim_data["delay_minutes"]
        display_speed  = sim_data["speed_kmph"]
        data_source    = "simulation"
        next_stn_name  = sim_data["next_station"]
        next_stn_code  = sim_data["next_code"]

    # Status badge
    if display_delay > 10:
        badge = f'<span class="badge badge-delayed">🔴 Delayed &nbsp;{display_delay} min</span>'
    elif cur == len(route) - 1:
        badge = '<span class="badge badge-arriving">🏁 At Destination</span>'
    else:
        badge = '<span class="badge badge-ontime">🟢 On Time</span>'

    # ── Live Ticker ───────────────────────────────────────────────────────
    ticker_msg = (
        f"🚆 LIVE UPDATE · Train #{train_key} — {d['name']}  &nbsp;·&nbsp; "
        f"📍 Currently at: {names[cur]}  &nbsp;·&nbsp; "
        f"➡️ Next: {next_stn_name}  &nbsp;·&nbsp; "
        f"⚡ Speed: {display_speed} km/h  &nbsp;·&nbsp; "
        f"⏱️ Delay: {display_delay} min  &nbsp;·&nbsp; "
        f"🎯 ETA: {sim_data['eta_time']}  &nbsp;·&nbsp; "
        f"🕐 As of: {sim_data['last_updated']}  &nbsp;·&nbsp; "
        f"📡 Source: {'RapidAPI Live' if data_source == 'live' else 'Simulation Mode'}  &nbsp;·&nbsp;  "
        f"📏 {covered_dist:,} km covered of {total_dist:,} km total"
    )
    st.markdown(
        f"<div class='ticker-wrap'>"
        f"<span class='ticker-label'>🔴 LIVE</span>"
        f"<span class='ticker-text'>{ticker_msg}</span>"
        f"</div>",
        unsafe_allow_html=True
    )

    # ── Train Banner ──────────────────────────────────────────────────────
    st.markdown(
        "<div class='train-banner' style='background:linear-gradient(135deg,"
        + color + "18 0%,rgba(12,74,110,0.8) 100%);border-color:" + color + "33;'>"
        "<div style='position:absolute;inset:0;border-radius:16px;"
        "background:linear-gradient(135deg," + color + "18 0%,rgba(12,74,110,0.7) 100%);'></div>"
        "<div style='position:relative;z-index:1;'>"
        "<div class='train-name-big'>🚆 &nbsp;" + d['name'] + "</div>"
        "<div class='train-meta'>Train #" + train_key + " &nbsp;·&nbsp; "
        "<span style='color:" + color + ";font-weight:700;'>" + d['type'] + "</span>"
        " &nbsp;·&nbsp; " + names[0] + " → " + names[-1] + "</div>"
        "</div>"
        "<div style='position:relative;z-index:1;'>" + badge + "</div>"
        "</div>",
        unsafe_allow_html=True
    )

    # ── Stats Grid ────────────────────────────────────────────────────────
    dc = '#f87171' if display_delay > 10 else '#4ade80'
    st.markdown(
        "<div class='stats-grid'>"
        f"<div class='stat-card'><div class='stat-icon'>📏</div><div class='stat-val'>{total_dist:,}</div><div class='stat-lbl'>Total km</div></div>"
        f"<div class='stat-card'><div class='stat-icon'>✅</div><div class='stat-val'>{covered_dist:,}</div><div class='stat-lbl'>Covered km</div></div>"
        f"<div class='stat-card'><div class='stat-icon'>🎯</div><div class='stat-val'>{total_dist-covered_dist:,}</div><div class='stat-lbl'>Remaining km</div></div>"
        f"<div class='stat-card'><div class='stat-icon'>📍</div><div class='stat-val'>{len(route)}</div><div class='stat-lbl'>Total Stops</div></div>"
        f"<div class='stat-card'><div class='stat-icon'>⏭️</div><div class='stat-val'>{stops_left}</div><div class='stat-lbl'>Stops Left</div></div>"
        f"<div class='stat-card'><div class='stat-icon'>⏱️</div><div class='stat-val' style='color:{dc};'>{display_delay}</div><div class='stat-lbl'>Delay (min)</div></div>"
        "</div>",
        unsafe_allow_html=True
    )

    # ── LIVE UPDATE PANEL ─────────────────────────────────────────────────
    api_tag_html = (
        "<span class='api-tag api-live'>🟢 RapidAPI Live</span>" if data_source == "live"
        else "<span class='api-tag api-sim'>🟡 Simulation Mode</span>"
    )
    st.markdown(
        "<div class='live-panel'>"
        "<div class='live-panel-head'>"
        f"<div class='live-panel-title'><span class='pulse-dot'></span> Live Train Update</div>"
        f"<div style='display:flex;gap:8px;align-items:center;'>"
        f"{api_tag_html}"
        f"<span class='updated-tag'>🕐 {sim_data['last_updated']}</span>"
        f"</div></div>",
        unsafe_allow_html=True
    )

    # Live metrics grid
    sp_color = "ok" if display_speed > 30 else "warn"
    dl_color = "warn" if display_delay > 10 else "ok"
    eta_color = "info"

    st.markdown(
        "<div class='lm-grid'>"
        f"<div class='lm-card highlight'>"
        f"<div class='lm-icon'>⚡</div>"
        f"<div class='lm-val {sp_color}'>{display_speed}</div>"
        f"<div class='lm-lbl'>Current Speed</div>"
        f"<div class='lm-sub'>km/h</div>"
        f"</div>"

        f"<div class='lm-card'>"
        f"<div class='lm-icon'>⏱️</div>"
        f"<div class='lm-val {dl_color}'>{display_delay}</div>"
        f"<div class='lm-lbl'>Delay</div>"
        f"<div class='lm-sub'>minutes</div>"
        f"</div>"

        f"<div class='lm-card'>"
        f"<div class='lm-icon'>📏</div>"
        f"<div class='lm-val info'>{sim_data['dist_to_next_km']}</div>"
        f"<div class='lm-lbl'>Dist to Next</div>"
        f"<div class='lm-sub'>km</div>"
        f"</div>"

        f"<div class='lm-card'>"
        f"<div class='lm-icon'>🎯</div>"
        f"<div class='lm-val gold'>{sim_data['eta_minutes']}</div>"
        f"<div class='lm-lbl'>ETA to Next</div>"
        f"<div class='lm-sub'>minutes</div>"
        f"</div>"
        "</div>",
        unsafe_allow_html=True
    )

    # Next station card
    st.markdown(
        "<div class='next-stn-card'>"
        "<div>"
        "<div class='next-stn-label'>➡️ &nbsp;Next Station</div>"
        f"<div><span class='next-stn-name'>{next_stn_name}</span>"
        f"<span class='next-stn-code'>{next_stn_code}</span></div>"
        f"<div style='font-size:0.78rem;color:#475569;margin-top:4px;'>"
        f"📏 {sim_data['dist_to_next_km']} km ahead &nbsp;·&nbsp; 🚉 Platform {sim_data['platform']}</div>"
        "</div>"
        "<div class='eta-pill'>"
        f"<div class='eta-time'>{sim_data['eta_time']}</div>"
        f"<div class='eta-min'>~{sim_data['eta_minutes']} min away</div>"
        "</div>"
        "</div>",
        unsafe_allow_html=True
    )

    # GPS coordinates card
    signal = sim_data['signal']
    sb_bars = "".join(
        f"<div class='sb {'on' if j <= ['Weak','Moderate','Strong'].index(signal) * 2 else ''}' "
        f"style='height:{12+j*5}px;'></div>"
        for j in range(5)
    )
    st.markdown(
        "<div class='gps-card'>"
        "<div class='gps-icon'>📡</div>"
        "<div>"
        "<div class='gps-lbl'>Live GPS Coordinates</div>"
        f"<div class='gps-val'>Lat: {sim_data['live_lat']}° &nbsp;·&nbsp; Lon: {sim_data['live_lon']}°</div>"
        f"<div style='font-size:0.72rem;color:#6b21a8;margin-top:3px;'>Signal: {signal}</div>"
        "</div>"
        f"<div class='signal-bar'>{sb_bars}</div>"
        "</div>",
        unsafe_allow_html=True
    )

    # Close live panel
    st.markdown("</div>", unsafe_allow_html=True)

    # ── GPS Map ───────────────────────────────────────────────────────────
    train_lat, train_lon = get_train_position(route, cur)
    st.markdown("<div class='sec-lbl'>🛰️ &nbsp;Live GPS Map</div>", unsafe_allow_html=True)
    st.markdown("<div class='map-wrap'>", unsafe_allow_html=True)
    st.html(build_map_html(route, names, cur, color, train_lat, train_lon))
    st.markdown("</div>", unsafe_allow_html=True)

    # ── Progress Bar ──────────────────────────────────────────────────────
    st.markdown(
        "<div class='prog-wrap'>"
        "<div class='prog-header'>"
        "<span class='prog-title'>📍 Journey Progress</span>"
        f"<span class='prog-pct'>{progress_pct}% Complete</span>"
        "</div>"
        f"<div class='prog-bar'><div class='prog-fill' style='width:{progress_pct}%;'></div></div>"
        "<div class='prog-stns'>"
        f"<span class='prog-stn'>🚦 {names[0]}</span>"
        f"<span class='prog-stn'>🏁 {names[-1]}</span>"
        "</div></div>",
        unsafe_allow_html=True
    )

    # ── Station Timeline ──────────────────────────────────────────────────
    items = ""
    for i, (code, full) in enumerate(zip(route, names)):
        sch  = scheds[i] if i < len(scheds) else "—"
        dist = dists[i]  if i < len(dists)  else 0

        if i < cur:
            ic, nc, sc_ = "passed", "p-clr", "ps"
            st_ = "✅ Departed"
            dt  = str(dist) + " km from origin"
            ex  = ""
        elif i == cur:
            ic, nc, sc_ = "current", "c-clr", "cs"
            st_ = "🟡 Train is here now"
            dt  = str(dist) + " km from origin"
            ex  = (
                "<div class='cur-pill'>🚂 &nbsp;Departed <b>" + full +
                "</b> &nbsp;·&nbsp; Next: <b style='color:#fde68a;'>" + names[i+1] + "</b></div>"
                if i + 1 < len(route) else
                "<div class='cur-pill'>🏁 &nbsp;Final destination reached!</div>"
            )
        else:
            ic, nc, sc_ = "upcoming", "", "us"
            da = dist - dists[cur]
            if model is not None:
                inp = pd.DataFrame([{
                    'distance_to_station_km':   da,
                    'current_delay_minutes':    display_delay,
                    'average_route_speed_kmph': avg_speed,
                    'weather_condition':        weather_cond,
                    'route_congestion_level':   cong_level
                }])
                em = float(model.predict(inp)[0])
                et = now + datetime.timedelta(minutes=em)
                st_ = f"🔵 ETA: {et.strftime('%I:%M %p')} (~{int(em)} min)"
            else:
                st_ = "⏳ ETA unavailable (run train_model.py)"
            dt  = str(dist) + " km from origin &nbsp;·&nbsp; " + str(da) + " km ahead"
            ex  = ""

        items += (
            "<li class='tl-item " + ic + "'>"
            "<div class='tl-line'></div>"
            "<div class='tl-dot-col'><div class='tl-dot'></div></div>"
            "<div class='tl-content'>"
            "<div class='tl-top'>"
            "<div><span class='stn-name " + nc + "'>" + full + "</span>"
            "<span class='stn-code'>" + code + "</span></div>"
            "<span class='stn-sch'>Sch: " + sch + "</span>"
            "</div>"
            "<div class='stn-stat " + sc_ + "'>" + st_ + "</div>"
            "<div class='stn-dist'>" + dt + "</div>"
            + ex +
            "</div></li>"
        )

    st.markdown("<div class='sec-lbl'>📍 &nbsp;Station Timeline</div>", unsafe_allow_html=True)
    st.markdown(
        "<div class='tl-wrap'>"
        "<div class='tl-head'>📍 Station Timeline &nbsp;·&nbsp; " + str(len(route)) + " Stops</div>"
        "<ul class='tl-list'>" + items + "</ul>"
        "</div>",
        unsafe_allow_html=True
    )

    st.markdown(
        "<div style='text-align:center;color:#334155;font-size:0.75rem;margin-top:16px;'>"
        "🔄 Last updated: " + now.strftime('%I:%M:%S %p') + " &nbsp;·&nbsp; "
        + ("📡 RapidAPI Live" if data_source == "live" else "🟡 Simulation Mode") +
        " &nbsp;·&nbsp; AI-Powered ETA"
        "</div>",
        unsafe_allow_html=True
    )

    # ── Auto-refresh (30 seconds) ─────────────────────────────────────────
    if auto_refresh:
        time.sleep(30)
        st.rerun()

# ─────────────────────────────────────────────────────────────────────────────
# NOT FOUND — show filtered train grid
# ─────────────────────────────────────────────────────────────────────────────
else:
    if train_key and train_key not in ["12301"]:
        st.markdown(
            "<div class='warn-box'>⚠️ <b>Train &quot;" + train_key +
            "&quot; not found.</b> Type a train name or number to see suggestions.</div>",
            unsafe_allow_html=True
        )

    cat_label = st.session_state.cat_filter
    show_db   = filtered_db if cat_label != "All" else TRAIN_DB

    st.markdown(
        "<div style='font-size:0.75rem;font-weight:700;color:#475569;"
        "letter-spacing:1.5px;text-transform:uppercase;margin-bottom:16px;"
        "margin-top:8px;'>🗂️ &nbsp;" + cat_label + " Trains (" + str(len(show_db)) + ")</div>",
        unsafe_allow_html=True
    )

    cols = st.columns(3)
    for idx, (k, v) in enumerate(show_db.items()):
        c = v["color"]
        with cols[idx % 3]:
            st.markdown(
                "<div class='tc' style='border-left:3px solid " + c + ";'>"
                "<div class='tc-name'>" + v['name'] + "</div>"
                "<div class='tc-num' style='color:" + c + ";'>" + v['type'] + " &nbsp;·&nbsp; #" + k + "</div>"
                "<div class='tc-route'>" + v['route_names'][0] + " → " + v['route_names'][-1] + "</div>"
                "<div class='tc-info'>" + str(len(v['route'])) + " stops &nbsp;·&nbsp; " +
                str(v['base_distances'][-1]) + " km</div>"
                "</div>",
                unsafe_allow_html=True
            )