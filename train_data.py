"""
train_data.py — Unified Indian Railways Data Provider
Loads the complete merged database (5,208 trains, 9,018 station GPS coordinates, 13,479 stations).
"""

import os
import math
import pickle
from typing import Dict, Tuple, Any

TYPE_COLORS: Dict[str, str] = {
    "Rajdhani":     "#facc15",
    "Shatabdi":     "#38bdf8",
    "Vande Bharat": "#34d399",
    "Duronto":      "#a78bfa",
    "Superfast":    "#fb923c",
    "Mail/Express": "#94a3b8",
    "Jan Shatabdi": "#f472b6",
    "Humsafar":     "#818cf8",
    "Tejas":        "#f87171",
    "Garib Rath":   "#fbbf24",
}

STATION_COORDS: Dict[str, Tuple[float, float]] = {}
STATION_DB: Dict[str, Any] = {}
TRAIN_DB: Dict[str, Any] = {}


def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in km between two GPS coordinates."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def calc_distances(route_codes):
    """Calculate cumulative km distances along a list of station codes."""
    distances = [0]
    for i in range(1, len(route_codes)):
        c1, c2 = route_codes[i - 1], route_codes[i]
        p1, p2 = STATION_COORDS.get(c1), STATION_COORDS.get(c2)
        d = round(haversine(p1[0], p1[1], p2[0], p2[1])) if p1 and p2 else 50
        distances.append(distances[-1] + max(d, 5))
    return distances


# ── Load Merged Database ──────────────────────────────────────────────────────
_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
_MERGED_PKL = os.path.join(_CURRENT_DIR, "merged_train_database.pkl")

if os.path.exists(_MERGED_PKL):
    try:
        with open(_MERGED_PKL, "rb") as _f:
            _payload = pickle.load(_f)
            TYPE_COLORS.update(_payload.get("TYPE_COLORS", {}))
            STATION_COORDS.update(_payload.get("STATION_COORDS", {}))
            STATION_DB.update(_payload.get("STATION_DB", {}))
            TRAIN_DB.update(_payload.get("TRAIN_DB", {}))
    except Exception as _e:
        print(f"[Warning] Failed loading merged train database: {_e}")
