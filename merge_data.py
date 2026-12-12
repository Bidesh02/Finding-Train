import json
import os
import math
import pickle
import time
from collections import defaultdict

# ── Color palette & type normalization ───────────────────────────────────────
TYPE_MAPPING = {
    "Raj": "Rajdhani",
    "Rajdhani": "Rajdhani",
    "Shtb": "Shatabdi",
    "Shatabdi": "Shatabdi",
    "JShtb": "Jan Shatabdi",
    "Drnt": "Duronto",
    "Duronto": "Duronto",
    "SF": "Superfast",
    "Superfast": "Superfast",
    "Exp": "Express",
    "Express": "Express",
    "Mail": "Mail/Express",
    "Mail/Express": "Mail/Express",
    "GR": "Garib Rath",
    "Garib Rath": "Garib Rath",
    "SKr": "Sampark Kranti",
    "MEMU": "MEMU",
    "DEMU": "DEMU",
    "Pass": "Passenger",
    "Passenger": "Passenger",
    "Hyd": "Hyderabad MMTS",
    "Del": "Delhi Suburban",
    "Klkt": "Kolkata Circular",
    "Toy": "Hill Railway",
    "Tejas": "Tejas",
    "Vande Bharat": "Vande Bharat",
}

TYPE_COLORS = {
    "Rajdhani":       "#facc15",
    "Shatabdi":       "#38bdf8",
    "Vande Bharat":   "#34d399",
    "Duronto":        "#a78bfa",
    "Superfast":      "#fb923c",
    "Express":        "#60a5fa",
    "Mail/Express":   "#94a3b8",
    "Jan Shatabdi":   "#f472b6",
    "Sampark Kranti": "#e879f9",
    "Garib Rath":     "#fbbf24",
    "Passenger":      "#4ade80",
    "MEMU":           "#2dd4bf",
    "DEMU":           "#22d3ee",
    "Hyderabad MMTS": "#c084fc",
    "Delhi Suburban": "#818cf8",
    "Kolkata Circular": "#a3e635",
    "Hill Railway":   "#f87171",
    "Tejas":          "#f87171",
    "Special":        "#cbd5e1",
    "Other":          "#94a3b8",
}

def clean_train_type(raw_type, train_name=""):
    raw = (raw_type or "").strip()
    name_upper = (train_name or "").upper()
    
    if raw in TYPE_MAPPING:
        return TYPE_MAPPING[raw]
    
    # Infer from name
    if "RAJDHANI" in name_upper:
        return "Rajdhani"
    elif "SHATABDI" in name_upper:
        return "Shatabdi"
    elif "VANDE BHARAT" in name_upper:
        return "Vande Bharat"
    elif "DURONTO" in name_upper:
        return "Duronto"
    elif "GARIB RATH" in name_upper:
        return "Garib Rath"
    elif "JAN SHATABDI" in name_upper:
        return "Jan Shatabdi"
    elif "SAMPARK KRANTI" in name_upper:
        return "Sampark Kranti"
    elif "SF " in name_upper or "SUPERFAST" in name_upper or name_upper.endswith(" SF"):
        return "Superfast"
    elif "PASSENGER" in name_upper or "PASS" in name_upper:
        return "Passenger"
    elif "MEMU" in name_upper:
        return "MEMU"
    elif "DEMU" in name_upper or "DMU" in name_upper:
        return "DEMU"
    elif "MMTS" in name_upper:
        return "Hyderabad MMTS"
    elif "EXPRESS" in name_upper or "EXP" in name_upper:
        return "Express"
    elif "MAIL" in name_upper:
        return "Mail/Express"
    
    return "Express" if raw else "Other"

def haversine(c1, c2):
    """Straight-line distance in km between two (lat, lon) points."""
    lat1, lon1 = c1
    lat2, lon2 = c2
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2.0) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlon / 2.0) ** 2)
    return R * 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))

def clean_station_name(name):
    if not name:
        return ""
    words = str(name).strip().split()
    return " ".join(w.capitalize() if not w.isupper() or len(w) > 4 else w.title() for w in words)

def run_merge():
    print("=" * 60)
    print("STEP 1: Loading raw data files from archive/...")
    start_time = time.time()
    
    base_dir = os.path.dirname(os.path.abspath(__file__))
    archive_dir = os.path.join(base_dir, "archive")
    
    los_path = os.path.join(archive_dir, "list_of_stations.json")
    stn_path = os.path.join(archive_dir, "stations.json")
    trn_path = os.path.join(archive_dir, "trains.json")
    sch_path = os.path.join(archive_dir, "schedules.json")
    
    with open(los_path, "r", encoding="utf-8") as f:
        los_raw = json.load(f)
    print(f"  Loaded list_of_stations.json: {len(los_raw)} records")

    with open(stn_path, "r", encoding="utf-8") as f:
        stn_raw = json.load(f)
    print(f"  Loaded stations.json: {len(stn_raw.get('features', []))} features")

    with open(trn_path, "r", encoding="utf-8") as f:
        trn_raw = json.load(f)
    print(f"  Loaded trains.json: {len(trn_raw.get('features', []))} features")

    with open(sch_path, "r", encoding="utf-8") as f:
        sch_raw = json.load(f)
    print(f"  Loaded schedules.json: {len(sch_raw)} records")

    print(f"Raw data load completed in {time.time() - start_time:.2f}s\n")

    # ── STEP 2: Process & Merge Stations ──────────────────────────────────────
    print("STEP 2: Merging stations...")
    station_db = {}
    station_coords = {}

    # 2a. Seed from list_of_stations.json
    for item in los_raw:
        code = str(item.get("station_code", "")).strip().upper()
        if not code:
            continue
        raw_name = item.get("station_name", "")
        station_db[code] = {
            "code": code,
            "name": clean_station_name(raw_name),
            "region_code": item.get("region_code", ""),
            "state": None,
            "zone": None,
            "address": None,
            "lat": None,
            "lon": None,
        }

    # 2b. Merge with GeoJSON stations.json
    for feat in stn_raw.get("features", []):
        props = feat.get("properties", {}) or {}
        code = str(props.get("code", "")).strip().upper()
        if not code:
            continue
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates")
        lat, lon = (None, None)
        if coords and len(coords) >= 2:
            try:
                lon = float(coords[0])
                lat = float(coords[1])
            except (ValueError, TypeError):
                lat, lon = (None, None)

        if code not in station_db:
            station_db[code] = {
                "code": code,
                "name": clean_station_name(props.get("name", code)),
                "region_code": None,
                "state": props.get("state"),
                "zone": props.get("zone"),
                "address": props.get("address"),
                "lat": lat,
                "lon": lon,
            }
        else:
            entry = station_db[code]
            if props.get("name") and (not entry["name"] or entry["name"].isupper()):
                entry["name"] = clean_station_name(props["name"])
            if props.get("state"):
                entry["state"] = props["state"]
            if props.get("zone"):
                entry["zone"] = props["zone"]
            if props.get("address"):
                entry["address"] = props["address"]
            if lat is not None and lon is not None:
                entry["lat"] = lat
                entry["lon"] = lon

        if lat is not None and lon is not None:
            station_coords[code] = (lat, lon)

    print(f"  Total unique stations merged: {len(station_db)}")
    print(f"  Stations with exact GPS coordinates: {len(station_coords)}")

    # ── STEP 3: Group schedules by train number ───────────────────────────────
    print("\nSTEP 3: Organizing train schedules...")
    schedules_by_train = defaultdict(list)
    for s in sch_raw:
        tno = str(s.get("train_number", "")).strip()
        if tno:
            schedules_by_train[tno].append(s)

    # ── STEP 4: Infill missing station coordinates along train routes ─────────
    print("STEP 4: Inferring missing coordinates along train routes...")
    inferred_count = 0
    for tno, stops in schedules_by_train.items():
        # Sort stops by schedule id
        stops_sorted = sorted(stops, key=lambda x: x.get("id", 0))
        n_stops = len(stops_sorted)
        for i, stp in enumerate(stops_sorted):
            code = str(stp.get("station_code", "")).strip().upper()
            if not code or code in station_coords:
                continue

            # Look backwards for previous known coordinate
            prev_coord, prev_idx = None, -1
            for p in range(i - 1, -1, -1):
                pcode = str(stops_sorted[p].get("station_code", "")).strip().upper()
                if pcode in station_coords:
                    prev_coord = station_coords[pcode]
                    prev_idx = p
                    break

            # Look forwards for next known coordinate
            next_coord, next_idx = None, -1
            for nx in range(i + 1, n_stops):
                ncode = str(stops_sorted[nx].get("station_code", "")).strip().upper()
                if ncode in station_coords:
                    next_coord = station_coords[ncode]
                    next_idx = nx
                    break

            # Interpolate if both ends found
            if prev_coord and next_coord and next_idx > prev_idx:
                ratio = (i - prev_idx) / float(next_idx - prev_idx)
                lat = round(prev_coord[0] + (next_coord[0] - prev_coord[0]) * ratio, 6)
                lon = round(prev_coord[1] + (next_coord[1] - prev_coord[1]) * ratio, 6)
                station_coords[code] = (lat, lon)
                if code in station_db:
                    station_db[code]["lat"] = lat
                    station_db[code]["lon"] = lon
                inferred_count += 1
            elif prev_coord:
                station_coords[code] = prev_coord
                if code in station_db:
                    station_db[code]["lat"] = prev_coord[0]
                    station_db[code]["lon"] = prev_coord[1]
                inferred_count += 1
            elif next_coord:
                station_coords[code] = next_coord
                if code in station_db:
                    station_db[code]["lat"] = next_coord[0]
                    station_db[code]["lon"] = next_coord[1]
                inferred_count += 1

    print(f"  Inferred coordinates for {inferred_count} route station points.")
    print(f"  Total stations now with coordinates: {len(station_coords)}")

    # ── STEP 5: Merge Trains, Schedules, and Route Coordinates ────────────────
    print("\nSTEP 5: Building merged train database...")
    train_db = {}
    
    # Process features from trains.json
    for feat in trn_raw.get("features", []):
        props = feat.get("properties", {}) or {}
        num = str(props.get("number", "")).strip()
        if not num:
            continue

        name = props.get("name", f"Train {num}").strip()
        raw_type = props.get("type", "")
        clean_type = clean_train_type(raw_type, name)
        color = TYPE_COLORS.get(clean_type, "#94a3b8")
        
        from_code = str(props.get("from_station_code", "")).strip().upper()
        from_name = clean_station_name(props.get("from_station_name", from_code))
        to_code = str(props.get("to_station_code", "")).strip().upper()
        to_name = clean_station_name(props.get("to_station_name", to_code))
        
        reported_dist = props.get("distance", 0)
        try:
            reported_dist = float(reported_dist) if reported_dist else 0
        except:
            reported_dist = 0
            
        geom = feat.get("geometry") or {}
        line_coords = geom.get("coordinates", [])

        # Process schedules for this train
        train_stops = schedules_by_train.get(num, [])
        train_stops_sorted = sorted(train_stops, key=lambda x: x.get("id", 0))

        route_codes = []
        route_names = []
        scheduled_times = []
        detailed_schedules = []

        for stp in train_stops_sorted:
            scode = str(stp.get("station_code", "")).strip().upper()
            sname = stp.get("station_name")
            if not sname and scode in station_db:
                sname = station_db[scode]["name"]
            sname = clean_station_name(sname or scode)
            
            arr = stp.get("arrival")
            arr_clean = None if (not arr or arr == "None") else arr
            dep = stp.get("departure")
            dep_clean = None if (not dep or dep == "None") else dep
            day = stp.get("day", 1)

            coord = station_coords.get(scode, (20.5937, 78.9629))
            
            # Formatted display time (prefer dep, fallback to arr)
            disp_time = dep_clean[:5] if dep_clean else (arr_clean[:5] if arr_clean else "--:--")

            route_codes.append(scode)
            route_names.append(sname)
            scheduled_times.append(disp_time)
            detailed_schedules.append({
                "station_code": scode,
                "station_name": sname,
                "day": day,
                "arrival": arr_clean,
                "departure": dep_clean,
                "lat": coord[0],
                "lon": coord[1],
            })

        # If schedules were missing, fallback to from and to
        if not route_codes:
            route_codes = [from_code, to_code]
            route_names = [from_name, to_name]
            scheduled_times = [str(props.get("departure", ""))[:5], str(props.get("arrival", ""))[:5]]

        # Calculate cumulative distances
        calc_dists = [0.0]
        for idx in range(1, len(route_codes)):
            c1 = station_coords.get(route_codes[idx - 1])
            c2 = station_coords.get(route_codes[idx])
            if c1 and c2:
                seg_d = haversine(c1, c2)
            else:
                seg_d = 40.0
            calc_dists.append(calc_dists[-1] + seg_d)

        # Scale distances to reported distance if available
        total_calc = calc_dists[-1] if calc_dists else 0
        if reported_dist > 0 and total_calc > 0:
            scale = reported_dist / total_calc
            base_distances = [round(d * scale) for d in calc_dists]
            base_distances[-1] = int(reported_dist)
        else:
            base_distances = [round(d) for d in calc_dists]

        # Update detailed_schedules with distance
        for i, s in enumerate(detailed_schedules):
            s["distance_km"] = base_distances[i] if i < len(base_distances) else 0

        # Initial simulated current_station_index (middle or 1/3 progress)
        cur_idx = max(0, min(len(route_codes) - 1, len(route_codes) // 3))

        train_db[num] = {
            "id": num,
            "number": num,
            "name": name,
            "type": clean_type,
            "color": color,
            "zone": props.get("zone", ""),
            "from_station_code": from_code,
            "from_station_name": from_name,
            "to_station_code": to_code,
            "to_station_name": to_name,
            "departure": props.get("departure"),
            "arrival": props.get("arrival"),
            "duration_h": props.get("duration_h", 0),
            "duration_m": props.get("duration_m", 0),
            "distance": base_distances[-1] if base_distances else reported_dist,
            "return_train": props.get("return_train"),
            "classes": props.get("classes", ""),
            "route": route_codes,
            "route_names": route_names,
            "scheduled_times": scheduled_times,
            "schedules": detailed_schedules,
            "base_distances": base_distances,
            "current_station_index": cur_idx,
            "line_coords": line_coords,
        }

    print(f"  Successfully processed and merged {len(train_db)} trains!")

    # ── STEP 6: Save Merged Datasets ──────────────────────────────────────────
    print("\nSTEP 6: Saving merged data artifacts...")
    
    # 6a. Save fast binary pickle for high-performance python loading
    merged_pkl_path = os.path.join(base_dir, "merged_train_database.pkl")
    with open(merged_pkl_path, "wb") as f:
        pickle.dump({
            "TRAIN_DB": train_db,
            "STATION_COORDS": station_coords,
            "STATION_DB": station_db,
            "TYPE_COLORS": TYPE_COLORS,
        }, f, protocol=pickle.HIGHEST_PROTOCOL)
    print(f"  Saved fast binary cache: {merged_pkl_path} ({os.path.getsize(merged_pkl_path) / (1024*1024):.1f} MB)")

    # 6b. Save stations JSON
    stations_json_path = os.path.join(base_dir, "merged_stations.json")
    with open(stations_json_path, "w", encoding="utf-8") as f:
        json.dump(station_db, f)
    print(f"  Saved merged stations: {stations_json_path} ({os.path.getsize(stations_json_path) / (1024*1024):.1f} MB)")

    print(f"\nAll operations completed successfully in {time.time() - start_time:.2f}s!")
    return train_db, station_coords, station_db

if __name__ == "__main__":
    run_merge()
