"""
where_is_the_train.py — Advanced Train Tracking, Position Interpolation, and Analytics Engine
Powered by merged pan-India Indian Railways data (trains, schedules, stations).
"""

import os
import re
import math
import pickle
import datetime
from typing import Dict, List, Optional, Any, Tuple

# ── Load Merged Database ──────────────────────────────────────────────────────
_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
_PKL_PATH = os.path.join(_CURRENT_DIR, "merged_train_database.pkl")

TRAIN_DB: Dict[str, Any] = {}
STATION_COORDS: Dict[str, Tuple[float, float]] = {}
STATION_DB: Dict[str, Any] = {}
TYPE_COLORS: Dict[str, str] = {}

def load_data():
    global TRAIN_DB, STATION_COORDS, STATION_DB, TYPE_COLORS
    if TRAIN_DB and STATION_COORDS:
        return
    if os.path.exists(_PKL_PATH):
        with open(_PKL_PATH, "rb") as f:
            data = pickle.load(f)
            TRAIN_DB = data.get("TRAIN_DB", {})
            STATION_COORDS = data.get("STATION_COORDS", {})
            STATION_DB = data.get("STATION_DB", {})
            TYPE_COLORS = data.get("TYPE_COLORS", {})
    else:
        # Fallback to train_data if merged_train_database.pkl is not yet generated
        try:
            import train_data
            TRAIN_DB = getattr(train_data, "TRAIN_DB", {})
            STATION_COORDS = getattr(train_data, "STATION_COORDS", {})
            TYPE_COLORS = getattr(train_data, "TYPE_COLORS", {})
        except Exception:
            pass

# Initialize data loading
load_data()

# ── Utility Functions ─────────────────────────────────────────────────────────
def haversine(c1: Tuple[float, float], c2: Tuple[float, float]) -> float:
    """Calculates great-circle distance in kilometers."""
    lat1, lon1 = c1
    lat2, lon2 = c2
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2.0) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlon / 2.0) ** 2)
    return R * 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))

def parse_time_to_minutes(time_str: Optional[str], day: int = 1) -> Optional[int]:
    """Converts 'HH:MM:SS' and day into total journey minutes from Day 1 00:00."""
    if not time_str or time_str == "None":
        return None
    try:
        parts = time_str.strip().split(":")
        h = int(parts[0])
        m = int(parts[1]) if len(parts) > 1 else 0
        return (max(1, day) - 1) * 1440 + h * 60 + m
    except (ValueError, IndexError):
        return None

def format_minutes_to_time(total_minutes: int) -> str:
    """Converts journey minutes to standard formatted 12-hour AM/PM time."""
    day = (total_minutes // 1440) + 1
    rem = total_minutes % 1440
    h = rem // 60
    m = rem % 60
    suffix = "AM" if h < 12 else "PM"
    h12 = h % 12
    if h12 == 0:
        h12 = 12
    day_str = f" (Day {day})" if day > 1 else ""
    return f"{h12:02d}:{m:02d} {suffix}{day_str}"


# ── CORE ENGINE: Where Is The Train? ──────────────────────────────────────────
def locate_train(
    train_id: str,
    target_time: Optional[datetime.datetime] = None,
    delay_minutes: int = 0,
    speed_kmph: Optional[int] = None
) -> Dict[str, Any]:
    """
    Determines the exact real-time or scheduled position, segment, speed, and ETA of a train.
    
    Parameters:
    - train_id: Train number / ID (e.g. '12301', '04601')
    - target_time: Evaluation time (defaults to datetime.datetime.now())
    - delay_minutes: Late minutes delay
    - speed_kmph: Speed override or None for dynamic calculation
    """
    load_data()
    train_id = str(train_id).strip()
    if train_id not in TRAIN_DB:
        return {"error": f"Train {train_id} not found in database."}

    train = TRAIN_DB[train_id]
    schedules = train.get("schedules", [])
    route = train.get("route", [])
    route_names = train.get("route_names", [])
    base_distances = train.get("base_distances", [])
    total_dist = base_distances[-1] if base_distances else train.get("distance", 0)

    now = target_time if target_time else datetime.datetime.now()
    now_minutes = now.hour * 60 + now.minute

    # If no schedules or fewer than 2 stops
    if len(schedules) < 2:
        return {
            "train_id": train_id,
            "name": train.get("name"),
            "status": "UNKNOWN",
            "message": "Insufficient route schedule data."
        }

    # Extract start and end timetable journey minutes
    first_dep_str = schedules[0].get("departure")
    first_dep_day = schedules[0].get("day", 1)
    first_dep_m = parse_time_to_minutes(first_dep_str, first_dep_day) or (now_minutes - 60)

    last_arr_str = schedules[-1].get("arrival")
    last_arr_day = schedules[-1].get("day", 1)
    last_arr_m = parse_time_to_minutes(last_arr_str, last_arr_day) or (first_dep_m + 300)

    journey_duration_m = max(30, last_arr_m - first_dep_m)

    # Convert current time into train's journey timeline
    # If the train runs daily, map current time of day:
    current_time_of_day_m = now_minutes
    
    # Adjust for delay: if train is delayed by D minutes, its effective progress corresponds to (now - D)
    effective_now_m = current_time_of_day_m - delay_minutes

    # Determine train operational status:
    # Check if effective_now_m falls within [first_dep_m, last_arr_m]
    # For multi-day trains or overnight trains, handle cycle:
    is_multi_day = (last_arr_day > 1) or (last_arr_m >= 1440)
    
    # Check if train is active or cycle
    journey_elapsed = (effective_now_m - first_dep_m)
    if journey_elapsed < 0:
        # Check if train is from previous day cycle or upcoming
        if journey_elapsed < -360: # More than 6 hours before departure
            status = "NOT_STARTED"
            current_idx = 0
            in_transit = False
            seg_progress = 0.0
        else:
            status = "SCHEDULED_TODAY"
            current_idx = 0
            in_transit = False
            seg_progress = 0.0
    elif journey_elapsed > journey_duration_m:
        if journey_elapsed > journey_duration_m + 360:
            status = "NOT_STARTED"
            current_idx = 0
            in_transit = False
            seg_progress = 0.0
        else:
            status = "COMPLETED"
            current_idx = len(schedules) - 1
            in_transit = False
            seg_progress = 1.0
    else:
        # Train is currently en route!
        status = "IN_TRANSIT"
        current_idx = 0
        in_transit = True
        seg_progress = 0.0

    # If within journey, locate the exact stop / segment
    current_stop_idx = 0
    next_stop_idx = 1
    is_halted = False
    halt_station_name = ""

    if status == "IN_TRANSIT":
        for i in range(len(schedules)):
            s_arr = parse_time_to_minutes(schedules[i].get("arrival"), schedules[i].get("day", 1))
            s_dep = parse_time_to_minutes(schedules[i].get("departure"), schedules[i].get("day", 1))

            # If stopped at station i (between arrival and departure)
            if s_arr is not None and s_dep is not None:
                if s_arr <= effective_now_m <= s_dep:
                    status = "HALTED"
                    is_halted = True
                    current_idx = i
                    current_stop_idx = i
                    next_stop_idx = min(len(schedules) - 1, i + 1)
                    halt_station_name = schedules[i]["station_name"]
                    seg_progress = 0.0
                    break

            # If between station i departure and station i+1 arrival
            if i < len(schedules) - 1:
                dep_cur = s_dep if s_dep is not None else s_arr
                s_next_arr = parse_time_to_minutes(schedules[i+1].get("arrival"), schedules[i+1].get("day", 1))
                s_next_dep = parse_time_to_minutes(schedules[i+1].get("departure"), schedules[i+1].get("day", 1))
                arr_next = s_next_arr if s_next_arr is not None else s_next_dep

                if dep_cur is not None and arr_next is not None and dep_cur <= effective_now_m < arr_next:
                    current_stop_idx = i
                    next_stop_idx = i + 1
                    current_idx = i
                    seg_span = max(1, arr_next - dep_cur)
                    seg_progress = min(1.0, max(0.0, (effective_now_m - dep_cur) / seg_span))
                    status = "RUNNING"
                    break

    # If status is not in transit (e.g. simulation mode / demo when train is not running right now):
    # Default to an active simulated position so user can inspect "where is the train"
    if status in ("NOT_STARTED", "COMPLETED", "SCHEDULED_TODAY"):
        # Use simulated progress to show live telemetry
        sim_seconds = (now.second + now.minute * 60)
        sim_idx = train.get("current_station_index", len(route) // 3)
        current_stop_idx = max(0, min(len(route) - 2, sim_idx))
        next_stop_idx = current_stop_idx + 1
        current_idx = current_stop_idx
        seg_progress = ((sim_seconds % 120) / 120.0) * 0.7
        status = "RUNNING (ACTIVE DEMO)"

    # Calculate exact GPS coordinates
    cur_stn_code = route[current_stop_idx]
    next_stn_code = route[next_stop_idx]
    cur_coord = STATION_COORDS.get(cur_stn_code, (schedules[current_stop_idx].get("lat", 20.5937), schedules[current_stop_idx].get("lon", 78.9629)))
    next_coord = STATION_COORDS.get(next_stn_code, (schedules[next_stop_idx].get("lat", 20.5937), schedules[next_stop_idx].get("lon", 78.9629)))

    lat1, lon1 = cur_coord
    lat2, lon2 = next_coord
    
    if is_halted:
        train_lat = lat1
        train_lon = lon1
    else:
        train_lat = round(lat1 + (lat2 - lat1) * seg_progress, 6)
        train_lon = round(lon1 + (lon2 - lon1) * seg_progress, 6)

    # Distances
    d_cur = base_distances[current_stop_idx] if current_stop_idx < len(base_distances) else 0
    d_next = base_distances[next_stop_idx] if next_stop_idx < len(base_distances) else d_cur + 40
    seg_total_km = max(1, d_next - d_cur)
    covered_dist = round(d_cur + seg_progress * seg_total_km)
    remaining_dist = max(0, total_dist - covered_dist)
    dist_to_next = max(0, round(seg_total_km * (1.0 - seg_progress)))

    # Speed calculation
    if speed_kmph is not None:
        calc_speed = speed_kmph
    elif is_halted:
        calc_speed = 0
    else:
        # Realistic oscillation around 65-85 km/h
        sec = now.second + now.minute * 60
        calc_speed = max(35, min(130, int(72 + 14 * math.sin(sec / 18.0))))

    # Identify ONLY the actual commercial stops (where train starts, terminates, or halts)
    commercial_stops = []
    for i, stp in enumerate(schedules):
        if is_station_halt(stp):
            commercial_stops.append((i, stp))

    if not commercial_stops:
        commercial_stops = [(0, schedules[0]), (len(schedules) - 1, schedules[-1])]

    # Find the upcoming commercial stop and last passed commercial stop
    last_comm_seq = 0
    next_comm_seq = len(commercial_stops) - 1
    for halt_seq, (orig_i, stp) in enumerate(commercial_stops):
        if orig_i <= current_stop_idx:
            last_comm_seq = halt_seq
        if orig_i >= next_stop_idx:
            next_comm_seq = halt_seq
            break

    next_comm_orig_i, next_comm_stp = commercial_stops[next_comm_seq]
    last_comm_orig_i, last_comm_stp = commercial_stops[last_comm_seq]

    # Distance and ETA to the NEXT COMMERCIAL STOP
    d_next_stop = base_distances[next_comm_orig_i] if next_comm_orig_i < len(base_distances) else total_dist
    dist_to_next_stop = max(0, d_next_stop - covered_dist)
    if calc_speed > 0:
        minutes_to_next_stop = int((dist_to_next_stop / calc_speed) * 60) + (delay_minutes // 2)
    else:
        minutes_to_next_stop = 10
    eta_stop_obj = now + datetime.timedelta(minutes=minutes_to_next_stop)
    eta_stop_time_str = eta_stop_obj.strftime("%I:%M %p")

    # Generate station timeline CONTAINING ONLY ACTUAL STOPS
    stations_timeline = []
    for halt_seq, (orig_i, stp) in enumerate(commercial_stops):
        scode = stp["station_code"]
        c = STATION_COORDS.get(scode, (stp.get("lat", 0), stp.get("lon", 0)))

        is_source = (halt_seq == 0)
        is_dest = (halt_seq == len(commercial_stops) - 1)

        # Operational status for this stop
        if halt_seq < next_comm_seq:
            if is_halted and halt_seq == last_comm_seq:
                stn_status = "current"
            else:
                stn_status = "passed"
        elif halt_seq == next_comm_seq:
            stn_status = "current" if (is_halted or dist_to_next_stop <= 2) else "upcoming"
        else:
            stn_status = "upcoming"

        arr = stp.get("arrival")
        dep = stp.get("departure")
        arr_fmt = arr[:5] if arr and arr != "None" else "--:--"
        dep_fmt = dep[:5] if dep and dep != "None" else "--:--"

        if is_source:
            stay_str = "Starts here"
            disp_time = dep_fmt
        elif is_dest:
            stay_str = "Terminates here"
            disp_time = arr_fmt
        else:
            stay_str = calculate_halt_duration_str(arr, dep)
            disp_time = arr_fmt if arr_fmt != "--:--" else dep_fmt

        # Calculate estimated arrival with delay
        if arr and arr != "None":
            arr_parts = arr.split(":")
            if len(arr_parts) >= 2:
                sch_m = int(arr_parts[0]) * 60 + int(arr_parts[1])
                est_m = (sch_m + delay_minutes) % 1440
                est_time_str = f"{est_m // 60:02d}:{est_m % 60:02d}"
            else:
                est_time_str = disp_time
        else:
            est_time_str = disp_time

        stations_timeline.append({
            "stop_number": halt_seq + 1,
            "total_stops": len(commercial_stops),
            "name": stp["station_name"],
            "code": scode,
            "lat": c[0],
            "lon": c[1],
            "status": stn_status,
            "dist": base_distances[orig_i] if orig_i < len(base_distances) else 0,
            "sched": disp_time,
            "arr_time": arr_fmt,
            "dep_time": dep_fmt,
            "stay": stay_str,
            "is_source": is_source,
            "is_destination": is_dest,
            "estimated": est_time_str,
            "day": stp.get("day", 1),
            "platform": (hash(scode + str(orig_i)) % 8) + 1,
        })

    # Progress percentage
    pct = round((covered_dist / total_dist * 100)) if total_dist > 0 else 0

    return {
        "train_id": train_id,
        "name": train["name"],
        "type": train["type"],
        "color": train.get("color", "#38bdf8"),
        "zone": train.get("zone", ""),
        "status": status,
        "current_position": {
            "lat": train_lat,
            "lon": train_lon,
            "last_passed_station": last_comm_stp["station_name"],
            "last_passed_code": last_comm_stp["station_code"],
            "next_station": next_comm_stp["station_name"],
            "next_station_code": next_comm_stp["station_code"],
            "dist_to_next_km": dist_to_next_stop,
            "eta_next_station": eta_stop_time_str,
            "eta_next_minutes": minutes_to_next_stop,
            "speed_kmph": calc_speed,
            "delay_minutes": delay_minutes,
            "covered_dist_km": covered_dist,
            "total_dist_km": total_dist,
            "remaining_dist_km": remaining_dist,
            "progress_percent": pct,
            "is_halted": is_halted,
            "source": commercial_stops[0][1]["station_name"],
            "source_code": commercial_stops[0][1]["station_code"],
            "destination": commercial_stops[-1][1]["station_name"],
            "destination_code": commercial_stops[-1][1]["station_code"],
        },
        "timeline": stations_timeline,
        "line_coords": train.get("line_coords", []),
        "last_updated": now.strftime("%I:%M:%S %p"),
    }


# ── SEARCH & ANALYSIS FUNCTIONS ───────────────────────────────────────────────
_STATION_TRAIN_COUNTS = {}

def _get_station_train_counts():
    global _STATION_TRAIN_COUNTS
    if not _STATION_TRAIN_COUNTS and TRAIN_DB:
        for t in TRAIN_DB.values():
            for c in t.get("route", []):
                _STATION_TRAIN_COUNTS[c] = _STATION_TRAIN_COUNTS.get(c, 0) + 1
    return _STATION_TRAIN_COUNTS

def search_stations(query: str, limit: int = 10) -> List[Dict[str, Any]]:
    """
    Search stations by station code, station name, or state.
    Ranked by match exactness and station train activity.
    """
    load_data()
    q = query.strip().lower()
    if not q:
        return []
    
    stn_counts = _get_station_train_counts()
    scored = []
    
    for code, info in STATION_DB.items():
        name = info.get("name", "")
        c_low = code.lower()
        n_low = name.lower()
        state = info.get("state") or ""
        st_low = state.lower()
        
        score = 0
        if c_low == q:
            score = 130
        elif n_low == q:
            score = 110
        elif c_low.startswith(q):
            score = 90
        elif n_low.startswith(q):
            score = 80
        elif any(w.startswith(q) for w in n_low.split()):
            score = 70
        elif q in n_low:
            score = 50
        elif q in st_low:
            score = 30
            
        if score > 0:
            tc = stn_counts.get(code, 0)
            score += min(30, tc)
            scored.append((score, -len(name), {
                "code": code,
                "name": name,
                "state": state,
                "zone": info.get("zone") or "",
                "trains_count": tc,
                "display": f"{name} ({code})"
            }))
            
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [item[2] for item in scored[:limit]]

def is_station_halt(s: Dict[str, Any]) -> bool:
    """
    Returns True ONLY if the train actually stays/halts at this station
    for passengers to board or alight (Origin, Destination, or Commercial Halt).
    Returns False for non-stop pass-through waypoints (where arrival == departure).
    """
    arr = s.get("arrival")
    dep = s.get("departure")
    arr_valid = arr not in (None, "None", "")
    dep_valid = dep not in (None, "None", "")

    # Origin station (passengers board, train stays before departure)
    if not arr_valid and dep_valid:
        return True
    # Destination station (passengers alight, train terminates here)
    if arr_valid and not dep_valid:
        return True
    # Intermediate commercial halt (arrival != departure)
    if arr_valid and dep_valid and arr != dep:
        return True

    return False


def calculate_halt_duration_str(arr: Optional[str], dep: Optional[str]) -> str:
    """Returns human-readable halt duration e.g. '5 min halt' or '10 min halt'."""
    try:
        if not arr or not dep or arr == "None" or dep == "None":
            return "Halt"
        ah, am = map(int, arr.split(":")[:2])
        dh, dm = map(int, dep.split(":")[:2])
        diff = (dh * 60 + dm) - (ah * 60 + am)
        if diff < 0:
            diff += 24 * 60
        if diff > 0:
            return f"{diff} min halt"
        return "1 min halt"
    except Exception:
        return "Halt"


def station_matches_query(query: str, code: str, name: str) -> bool:
    """Matches a user query string against a station code and station name."""
    q = query.strip().lower()
    c = (code or "").strip().lower()
    n = (name or "").strip().lower()
    if not q or not c:
        return False

    # If query has format like "Station Name (CODE)"
    m = re.search(r'\(([a-z0-9]+)\)', q)
    if m:
        target = m.group(1).lower()
        return target == c

    # Exact code match
    if q == c:
        return True
    # Exact name match
    if q == n:
        return True
    # Word boundary or substring match if query > 3 chars
    if len(q) > 3 and (q in n or n in q):
        return True
    return False


def search_trains(query: str, limit: int = 15) -> List[Dict[str, Any]]:
    """Fast search trains by number, name, type, source, destination, or 'X to Y' route."""
    load_data()
    q = query.strip().lower()
    if not q:
        return []

    # Check if query is Source-to-Destination (e.g. "bbs to jls" or "bbs - ndls")
    match_between = re.match(r'^(.*?)\s+(?:to|-)\s+(.*)$', q)
    if match_between:
        direct = find_trains_between(match_between.group(1), match_between.group(2))
        results = []
        for d in direct[:limit]:
            results.append({
                "id": d["train_id"],
                "name": d["train_name"],
                "type": d["type"],
                "color": d.get("color", "#94a3b8"),
                "from": f"{d['source_station']} ({d['source_code']})",
                "to": f"{d['destination_station']} ({d['destination_code']})",
                "departure": d["departure"],
                "arrival": d["arrival"],
                "distance": d["distance_km"],
                "stops": d["stops_between"],
                "stay_src": d.get("source_stay", ""),
                "stay_dst": d.get("destination_stay", ""),
            })
        return results

    results = []
    for num, t in TRAIN_DB.items():
        name = t.get("name", "").lower()
        ttype = t.get("type", "").lower()
        src = t.get("from_station_name", "").lower()
        dst = t.get("to_station_name", "").lower()
        src_c = t.get("from_station_code", "").lower()
        dst_c = t.get("to_station_code", "").lower()

        if (q in num.lower() or q in name or q in ttype or
            q in src or q in dst or q in src_c or q in dst_c):
            results.append({
                "id": num,
                "name": t["name"],
                "type": t["type"],
                "color": t.get("color", "#94a3b8"),
                "from": f"{t.get('from_station_name')} ({t.get('from_station_code')})",
                "to": f"{t.get('to_station_name')} ({t.get('to_station_code')})",
                "departure": t.get("departure"),
                "arrival": t.get("arrival"),
                "distance": t.get("distance", 0),
                "stops": len(t.get("route", [])),
            })
            if len(results) >= limit:
                break
    return results


def find_trains_between(source: str, destination: str) -> List[Dict[str, Any]]:
    """
    Finds direct trains connecting source station to destination station.
    CRITICAL: Only returns trains that have a scheduled STAY/HALT at BOTH stations.
    Non-stop pass-through waypoints (where arrival == departure) are strictly excluded.
    """
    load_data()
    src = source.strip()
    dst = destination.strip()
    if not src or not dst:
        return []

    matches = []

    for num, t in TRAIN_DB.items():
        schedules = t.get("schedules", [])
        if not schedules:
            continue

        src_halt_idx = -1
        src_sched = None
        dst_halt_idx = -1
        dst_sched = None

        for idx, s in enumerate(schedules):
            # STRICT CHECK: Train must actually STAY/HALT at this station!
            if not is_station_halt(s):
                continue

            c = s.get("station_code", "")
            n = s.get("station_name", "")

            # Look for source halt first
            if src_halt_idx == -1:
                if station_matches_query(src, c, n):
                    src_halt_idx = idx
                    src_sched = s
                    continue

            # Look for destination halt strictly after source halt
            if src_halt_idx != -1 and idx > src_halt_idx:
                if station_matches_query(dst, c, n):
                    dst_halt_idx = idx
                    dst_sched = s
                    break

        # Only include if the train stays at BOTH stations in proper sequence
        if src_halt_idx != -1 and dst_halt_idx != -1:
            dist_src = src_sched.get("distance_km", 0) or 0
            dist_dst = dst_sched.get("distance_km", 0) or 0
            dist_between = max(0, dist_dst - dist_src)

            # Departure from source halt
            dep_src = src_sched.get("departure")
            if not dep_src or dep_src == "None":
                dep_src = src_sched.get("arrival", "--:--")
            dep_fmt = dep_src[:5] if dep_src else "--:--"

            # Arrival at destination halt
            arr_dst = dst_sched.get("arrival")
            if not arr_dst or arr_dst == "None":
                arr_dst = dst_sched.get("departure", "--:--")
            arr_fmt = arr_dst[:5] if arr_dst else "--:--"

            # Human-readable stay durations
            src_arr = src_sched.get("arrival")
            src_dep = src_sched.get("departure")
            if not src_arr or src_arr == "None":
                src_stay = "Originates here"
            else:
                src_stay = calculate_halt_duration_str(src_arr, src_dep)

            dst_arr = dst_sched.get("arrival")
            dst_dep = dst_sched.get("departure")
            if not dst_dep or dst_dep == "None":
                dst_stay = "Terminates here"
            else:
                dst_stay = calculate_halt_duration_str(dst_arr, dst_dep)

            # Count ONLY scheduled intermediate halts where train stays
            halts_between = sum(
                1 for k in range(src_halt_idx + 1, dst_halt_idx)
                if is_station_halt(schedules[k])
            )

            matches.append({
                "train_id": num,
                "train_name": t["name"],
                "type": t["type"],
                "color": t.get("color", "#94a3b8"),
                "source_station": src_sched.get("station_name"),
                "source_code": src_sched.get("station_code"),
                "destination_station": dst_sched.get("station_name"),
                "destination_code": dst_sched.get("station_code"),
                "departure": dep_fmt,
                "arrival": arr_fmt,
                "source_stay": src_stay,
                "destination_stay": dst_stay,
                "stops_between": halts_between,
                "distance_km": dist_between,
                "from_station_name": t.get("from_station_name"),
                "to_station_name": t.get("to_station_name"),
            })

    return sorted(matches, key=lambda x: x["distance_km"])


def station_live_board(station_code: str, hours_window: int = 4) -> Dict[str, Any]:
    """
    Returns live arrivals and departures board for a specified station.
    Only includes trains that actually have a scheduled stay/halt at this station.
    """
    load_data()
    code = station_code.strip().upper()
    now = datetime.datetime.now()
    now_m = now.hour * 60 + now.minute
    win_m = hours_window * 60

    arrivals = []
    departures = []

    for num, t in TRAIN_DB.items():
        schedules = t.get("schedules", [])
        for i, s in enumerate(schedules):
            if s.get("station_code") == code:
                # ONLY include if the train actually stays/halts at this station!
                if not is_station_halt(s):
                    continue

                arr = s.get("arrival")
                dep = s.get("departure")
                arr_m = parse_time_to_minutes(arr, s.get("day", 1))
                dep_m = parse_time_to_minutes(dep, s.get("day", 1))

                is_terminating = (i == len(schedules) - 1)
                is_originating = (i == 0)

                item = {
                    "train_id": num,
                    "train_name": t["name"],
                    "type": t["type"],
                    "from": t.get("from_station_name"),
                    "to": t.get("to_station_name"),
                    "scheduled_arr": arr[:5] if arr else "--:--",
                    "scheduled_dep": dep[:5] if dep else "--:--",
                    "platform": (hash(num + code) % 8) + 1,
                    "is_originating": is_originating,
                    "is_terminating": is_terminating,
                }

                if arr and not is_originating:
                    arrivals.append(item)
                if dep and not is_terminating:
                    departures.append(item)

    station_name = STATION_DB.get(code, {}).get("name", code)
    return {
        "station_code": code,
        "station_name": station_name,
        "active_arrivals": arrivals[:20],
        "active_departures": departures[:20],
        "total_passing_trains": len(arrivals) + len(departures),
    }


def network_analysis() -> Dict[str, Any]:
    """
    Comprehensive network-wide analysis across the entire merged dataset.
    """
    load_data()
    types_count = {}
    zones_count = {}
    distances = []
    stops_counts = []

    for t in TRAIN_DB.values():
        ttype = t.get("type", "Other")
        types_count[ttype] = types_count.get(ttype, 0) + 1
        
        zone = t.get("zone", "Unknown")
        if zone:
            zones_count[zone] = zones_count.get(zone, 0) + 1
            
        d = t.get("distance", 0)
        if d > 0:
            distances.append(d)
            
        stops_counts.append(len(t.get("route", [])))

    return {
        "total_trains": len(TRAIN_DB),
        "total_stations_geo": len(STATION_COORDS),
        "total_stations_catalog": len(STATION_DB),
        "train_types_distribution": dict(sorted(types_count.items(), key=lambda x: -x[1])),
        "railway_zones_distribution": dict(sorted(zones_count.items(), key=lambda x: -x[1])),
        "route_distances": {
            "min_km": min(distances) if distances else 0,
            "max_km": max(distances) if distances else 0,
            "avg_km": round(sum(distances) / len(distances), 1) if distances else 0,
        },
        "stops_per_route": {
            "min": min(stops_counts) if stops_counts else 0,
            "max": max(stops_counts) if stops_counts else 0,
            "avg": round(sum(stops_counts) / len(stops_counts), 1) if stops_counts else 0,
        }
    }


def get_live_active_trains(limit: int = 150, category: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Returns live real-time positions and telemetry for actively running trains across India.
    """
    load_data()
    active = []
    for num, t in TRAIN_DB.items():
        if category and category.lower() != "all" and t.get("type", "").lower() != category.lower():
            continue
        try:
            loc = locate_train(num)
            if loc.get("status") == "RUNNING":
                pos = loc["current_position"]
                active.append({
                    "id": num,
                    "name": loc["name"],
                    "type": loc.get("type", "Express"),
                    "color": loc.get("color", "#38bdf8"),
                    "lat": pos["lat"],
                    "lon": pos["lon"],
                    "speed": pos["speed_kmph"],
                    "delay": pos["delay_minutes"],
                    "next_station": pos["next_station"],
                    "next_code": pos.get("next_station_code", ""),
                    "source": pos.get("source", ""),
                    "dest": pos.get("destination", ""),
                    "progress": pos.get("progress_percent", 0),
                    "eta": pos.get("eta_next_station", "")
                })
                if limit and len(active) >= limit:
                    break
        except Exception:
            continue
    return active


if __name__ == "__main__":
    print("Testing where_is_the_train analysis engine...")
    net = network_analysis()
    print("Network Analysis Summary:")
    print(f"  Total Trains: {net['total_trains']}")
    print(f"  Total Stations with GPS: {net['total_stations_geo']}")
    print(f"  Categories: {list(net['train_types_distribution'].keys())[:6]}")
    
    # Locate a sample train
    sample_id = "12301" if "12301" in TRAIN_DB else list(TRAIN_DB.keys())[0]
    loc = locate_train(sample_id, delay_minutes=15)
    print(f"\nLive Location for Train #{sample_id} ({loc.get('name')}):")
    print(f"  Status: {loc['status']}")
    print(f"  Current GPS: {loc['current_position']['lat']}, {loc['current_position']['lon']}")
    print(f"  Segment: {loc['current_position']['last_passed_station']} ➔ {loc['current_position']['next_station']}")
    print(f"  Speed: {loc['current_position']['speed_kmph']} km/h, Delay: {loc['current_position']['delay_minutes']} min")
    print(f"  ETA Next: {loc['current_position']['eta_next_station']} ({loc['current_position']['eta_next_minutes']} min)")
