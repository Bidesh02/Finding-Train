from flask import Flask, send_from_directory, jsonify, request
import pandas as pd
import numpy as np
import joblib
import datetime
import time
import os

from train_data import TRAIN_DB, STATION_COORDS, STATION_DB, TYPE_COLORS
from live_api import fetch_live_train_status, simulate_live_status
from where_is_the_train import locate_train, search_trains, search_stations, find_trains_between, station_live_board, network_analysis, get_live_active_trains

try:
    from config import USE_LIVE_RAILWAY_API
except ImportError:
    USE_LIVE_RAILWAY_API = False

app = Flask(__name__, static_url_path='', static_folder='static')

# Load AI Model
try:
    model = joblib.load('dynamic_eta_model.pkl')
except Exception as e:
    model = None

# Precompute cached trains list for high-performance instant loading
print(f"Building fast search cache for {len(TRAIN_DB)} trains...")
_CACHED_TRAINS_LIST = []
for k, v in TRAIN_DB.items():
    r_codes = v.get("route", [])
    r_names = v.get("route_names", [])
    dists = v.get("base_distances", [0])
    _CACHED_TRAINS_LIST.append({
        "id": k,
        "name": v.get("name", ""),
        "type": v.get("type", "Express"),
        "color": v.get("color", "#94a3b8"),
        "route_start": r_names[0] if r_names else "",
        "route_end": r_names[-1] if r_names else "",
        "route_codes": [str(c).lower() for c in r_codes],
        "route_names": [str(n).lower() for n in r_names],
        "stops_count": len(r_codes),
        "total_distance": dists[-1] if dists else 0
    })
print(f"Search cache ready ({len(_CACHED_TRAINS_LIST)} trains loaded).")


@app.route('/')
def index():
    return app.send_static_file('index.html')


@app.route('/api/stats')
def get_stats():
    all_types = sorted(list(set(v.get("type", "Express") for v in TRAIN_DB.values())))
    return jsonify({
        "trains_count": len(TRAIN_DB),
        "stations_count": len(STATION_COORDS),
        "categories_count": len(all_types),
        "categories": all_types,
        "model_active": model is not None,
        "api_active": USE_LIVE_RAILWAY_API
    })


@app.route('/api/trains')
def get_trains():
    """Serves instant precomputed light train mapping for UI autocomplete & cards."""
    return jsonify(_CACHED_TRAINS_LIST)


@app.route('/api/train/<train_id>')
def get_train_details(train_id):
    train_id = str(train_id).strip()
    if train_id not in TRAIN_DB:
        return jsonify({"error": f"Train {train_id} not found"}), 404
        
    d = TRAIN_DB[train_id]
    
    # Request parameters
    current_delay = int(request.args.get('delay', 15))
    avg_speed = int(request.args.get('speed', 70))
    
    # Check Live API if enabled
    live_data = None
    if USE_LIVE_RAILWAY_API:
        live_data = fetch_live_train_status(train_id)

    # Use Where-Is-The-Train Advanced Positioning Engine
    train_loc = locate_train(train_id, delay_minutes=current_delay, speed_kmph=avg_speed)
    pos = train_loc.get("current_position", {})

    if live_data and live_data.get("source") == "live":
        display_delay = live_data["delay_minutes"]
        display_speed = live_data["speed_kmph"]
        data_source = "live"
        next_stn_name = live_data["next_station"]
        next_stn_code = live_data["next_code"]
    else:
        display_delay = pos.get("delay_minutes", current_delay)
        display_speed = pos.get("speed_kmph", avg_speed)
        data_source = "simulation"
        next_stn_name = pos.get("next_station", "")
        next_stn_code = pos.get("next_station_code", "")

    # Dynamic AI ETA Model prediction if available
    dist_to_next = pos.get("dist_to_next_km", 40)
    if model:
        weather_cond = int(request.args.get('weather', 0))
        cong_level = int(request.args.get('congestion', 2))
        
        df = pd.DataFrame({
            'distance_to_station_km': [dist_to_next],
            'current_delay_minutes': [display_delay],
            'average_route_speed_kmph': [display_speed],
            'weather_condition': [weather_cond],
            'route_congestion_level': [cong_level]
        })
        try:
            pred_minutes = model.predict(df)[0]
            now = datetime.datetime.now()
            eta = now + datetime.timedelta(minutes=float(pred_minutes))
            eta_time = eta.strftime("%I:%M %p")
            eta_min = int(round(pred_minutes))
        except Exception:
            eta_time = pos.get("eta_next_station", "--:--")
            eta_min = pos.get("eta_next_minutes", 30)
    else:
        eta_time = pos.get("eta_next_station", "--:--")
        eta_min = pos.get("eta_next_minutes", 30)

    covered_dist = pos.get("covered_dist_km", 0)
    total_dist = pos.get("total_dist_km", 0)
    train_lat = pos.get("lat", 20.5937)
    train_lon = pos.get("lon", 78.9629)

    return jsonify({
        "train": d,
        "live": {
            "source": data_source,
            "status": train_loc.get("status", "RUNNING"),
            "delay": display_delay,
            "speed": display_speed,
            "next_station_name": next_stn_name,
            "next_station_code": next_stn_code,
            "last_passed_station": pos.get("last_passed_station", ""),
            "last_passed_code": pos.get("last_passed_code", ""),
            "covered_dist": covered_dist,
            "total_dist": total_dist,
            "remaining_dist": pos.get("remaining_dist_km", 0),
            "progress_percent": pos.get("progress_percent", 0),
            "eta_time": eta_time,
            "eta_min": eta_min,
            "last_updated": train_loc.get("last_updated", datetime.datetime.now().strftime("%I:%M:%S %p")),
            "lat": train_lat,
            "lon": train_lon
        },
        "stations": train_loc.get("timeline", []),
        "line_coords": train_loc.get("line_coords", [])
    })


@app.route('/api/search')
def api_search():
    """Search trains by query string (train number, name, type, source, destination)."""
    q = request.args.get('q', '').strip()
    limit = int(request.args.get('limit', 20))
    return jsonify(search_trains(q, limit=limit))


@app.route('/api/stations/search')
def api_search_stations():
    """Search stations by code, name, or state with live suggestions."""
    q = request.args.get('q', '').strip()
    limit = int(request.args.get('limit', 10))
    return jsonify(search_stations(q, limit=limit))


@app.route('/api/between')
def api_between():
    """Find direct trains connecting two stations."""
    src = request.args.get('from', '').strip()
    dst = request.args.get('to', '').strip()
    if not src or not dst:
        return jsonify({"error": "Parameters 'from' and 'to' are required."}), 400
    return jsonify(find_trains_between(src, dst))


@app.route('/api/station/<station_code>')
def api_station_board(station_code):
    """Get live arrivals and departures board for a station."""
    return jsonify(station_live_board(station_code))


@app.route('/api/network/analysis')
def api_network_analysis():
    """Comprehensive pan-India railway network analytics."""
    return jsonify(network_analysis())


@app.route('/api/trains/live_active')
def api_live_active_trains():
    """Live positions and telemetry for currently active trains across India."""
    limit = int(request.args.get('limit', 150))
    category = request.args.get('category', None)
    return jsonify(get_live_active_trains(limit=limit, category=category))


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
