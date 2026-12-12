"""
analyze_trains.py — Command-Line Analysis & Reporting Tool for Indian Railways
Analyzes "Where is the Train" across 5,208 trains and 13,000+ stations.
"""

import argparse
import json
import os
import sys
from where_is_the_train import (
    locate_train,
    find_trains_between,
    station_live_board,
    search_trains,
    network_analysis,
    TRAIN_DB,
    STATION_COORDS,
    STATION_DB
)

def print_banner():
    print("=" * 75)
    print(" 🚆  WHERE IS THE TRAIN — INDIAN RAILWAYS ANALYTICS ENGINE")
    print("     Merged dataset: 5,208 Trains · 417,080 Schedules · 13,479 Stations")
    print("=" * 75)

def cmd_locate(train_id: str, delay: int = 0, speed: int = None):
    print(f"\n🔍 Locating Train #{train_id} (Delay: {delay} min)...")
    res = locate_train(train_id, delay_minutes=delay, speed_kmph=speed)
    if "error" in res:
        print(f"❌ Error: {res['error']}")
        return

    pos = res["current_position"]
    print("-" * 60)
    print(f"🚆 Train Name:     {res['name']} (#{res['train_id']})")
    print(f"🏷️  Type / Zone:    {res['type']}  |  Zone: {res.get('zone', 'N/A')}")
    print(f"🚦 Status:         {res['status']}")
    print(f"📍 GPS Location:   Lat {pos['lat']:.5f}, Lon {pos['lon']:.5f}")
    print(f"🛤️  Current Leg:    {pos['last_passed_station']} ({pos['last_passed_code']}) ➔ {pos['next_station']} ({pos['next_station_code']})")
    print(f"⚡ Current Speed:  {pos['speed_kmph']} km/h")
    print(f"⏱️  Current Delay:  {pos['delay_minutes']} minutes")
    print(f"🎯 Next Station:   {pos['next_station']} in {pos['eta_next_minutes']} mins (ETA: {pos['eta_next_station']})")
    print(f"🏁 Destination:    {pos['destination']} ({pos['destination_code']})")
    print(f"📊 Progress:       {pos['covered_dist_km']} km / {pos['total_dist_km']} km ({pos['progress_percent']}%)")
    print(f"🔄 Last Updated:   {res['last_updated']}")
    print("-" * 60)
    
    print("\n📋 Next 5 Stops on Timeline:")
    timeline = res.get("timeline", [])
    upcoming = [s for s in timeline if s["status"] in ("current", "upcoming")]
    for s in upcoming[:5]:
        marker = "📍 [CURRENT]" if s["status"] == "current" else "➡️ [UPCOMING]"
        print(f"  {marker:<14} {s['name']:<24} ({s['code']})  Sched: {s['sched']:<5}  Est: {s['estimated']:<5}  Dist: {s['dist']:>4} km  Platform {s['platform']}")

def cmd_between(source: str, destination: str):
    print(f"\n🔍 Searching direct trains from '{source}' to '{destination}'...")
    trains = find_trains_between(source, destination)
    print(f"✅ Found {len(trains)} direct trains:")
    print("-" * 75)
    print(f"{'Train #':<8} {'Train Name':<30} {'Type':<12} {'Dep':<7} {'Arr':<7} {'Dist':<8} {'Stops'}")
    print("-" * 75)
    for t in trains[:20]:
        print(f"{t['train_id']:<8} {t['train_name'][:28]:<30} {t['type']:<12} {t['departure']:<7} {t['arrival']:<7} {str(t['distance_km'])+' km':<8} {t['stops_between']}")
    if len(trains) > 20:
        print(f"... and {len(trains) - 20} more trains.")

def cmd_station(station_code: str):
    print(f"\n🏢 Live Arrival & Departure Board for Station: {station_code.upper()}...")
    board = station_live_board(station_code)
    print(f"Station: {board['station_name']} ({board['station_code']})")
    print(f"Total Passing Trains: {board['total_passing_trains']}")
    
    print("\n⬇️  Upcoming Arrivals (Sample):")
    print(f"{'Train #':<8} {'Train Name':<30} {'From':<22} {'Sched Arr':<10} {'Platform'}")
    print("-" * 75)
    for a in board["active_arrivals"][:8]:
        print(f"{a['train_id']:<8} {a['train_name'][:28]:<30} {(a['from'] or '')[:20]:<22} {a['scheduled_arr']:<10} Track {a['platform']}")

    print("\n⬆️  Upcoming Departures (Sample):")
    print(f"{'Train #':<8} {'Train Name':<30} {'To':<22} {'Sched Dep':<10} {'Platform'}")
    print("-" * 75)
    for d in board["active_departures"][:8]:
        print(f"{d['train_id']:<8} {d['train_name'][:28]:<30} {(d['to'] or '')[:20]:<22} {d['scheduled_dep']:<10} Track {d['platform']}")

def cmd_network():
    print("\n📊 Generating Pan-India Railway Network Analytics...")
    net = network_analysis()
    print("-" * 60)
    print(f"🚆 Total Trains:             {net['total_trains']}")
    print(f"🗺️  Total Stations with GPS:  {net['total_stations_geo']}")
    print(f"📚 Total Stations Catalog:   {net['total_stations_catalog']}")
    print(f"📏 Average Route Distance:   {net['route_distances']['avg_km']} km (Min: {net['route_distances']['min_km']} km, Max: {net['route_distances']['max_km']} km)")
    print(f"🛑 Average Stops per Route:  {net['stops_per_route']['avg']} stops (Max: {net['stops_per_route']['max']} stops)")
    print("-" * 60)
    print("Train Types Distribution:")
    for k, v in net["train_types_distribution"].items():
        print(f"  • {k:<18} : {v:>4} trains")
    print("\nRailway Zones Distribution:")
    for k, v in net["railway_zones_distribution"].items():
        print(f"  • {k:<10} : {v:>4} trains")

def main():
    print_banner()
    parser = argparse.ArgumentParser(description="Indian Railways Train Tracking & Analytics")
    parser.add_argument("--locate", type=str, help="Locate train by number (e.g. 12301)")
    parser.add_argument("--delay", type=int, default=15, help="Simulate late delay in minutes (default: 15)")
    parser.add_argument("--speed", type=int, default=None, help="Override average speed in km/h")
    parser.add_argument("--between", nargs=2, metavar=("SRC", "DST"), help="Find direct trains between two stations (codes or names)")
    parser.add_argument("--station", type=str, help="Station live board by code (e.g. NDLS)")
    parser.add_argument("--search", type=str, help="Search trains by name, number, or category")
    parser.add_argument("--network", action="store_true", help="Display pan-India railway network analysis")
    
    args = parser.parse_args()

    if args.locate:
        cmd_locate(args.locate, delay=args.delay, speed=args.speed)
    elif args.between:
        cmd_between(args.between[0], args.between[1])
    elif args.station:
        cmd_station(args.station)
    elif args.search:
        print(f"\n🔍 Searching for '{args.search}'...")
        res = search_trains(args.search, limit=15)
        print(f"Found {len(res)} trains:")
        for t in res:
            print(f"  • #{t['id']:<6} {t['name']:<32} [{t['type']}] : {t['from']} ➔ {t['to']}")
    elif args.network:
        cmd_network()
    else:
        # Default run: locate 12301 and show network
        cmd_locate("12301", delay=15)
        cmd_network()

if __name__ == "__main__":
    main()
