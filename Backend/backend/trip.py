"""Connect saved live data to the Fog Mode risk engine.

Usage (run from the Fog-mode folder):
  python <path>/trip.py stops 12919
  python <path>/trip.py check 12919 RAU 12:30 [small|medium|junction] [luggage]
"""
import json
import sys
from datetime import datetime
from pathlib import Path

from risk import assess

SAMPLES = Path(__file__).parent / "samples"


def load(train_no):
    path = SAMPLES / f"{train_no}_live.json"
    return json.loads(path.read_text(encoding="utf-8"))["data"]


def hhmm(iso):
    return datetime.fromisoformat(iso).strftime("%H:%M")


def find_stop(data, code):
    for stop in data["route"]:
        if stop["stationCode"] == code:
            return stop
    return None


def minutes_since(iso):
    updated = datetime.fromisoformat(iso)
    now = datetime.now(updated.tzinfo)
    return max(0.0, (now - updated).total_seconds() / 60)


def list_stops(train_no):
    data = load(train_no)
    for s in data["route"]:
        print(f'{s["stationCode"]:<6} {s["stationName"]:<28} '
              f'arr {s.get("scheduledArrival")}  dep {s.get("scheduledDeparture")}')


def check(train_a, station, dep_b, size="medium", luggage=False):
    data = load(train_a)
    stop = find_stop(data, station)
    if stop is None or not stop.get("scheduledArrival"):
        print(f"{station} has no arrival time on train {train_a}. Run the 'stops' command to pick one.")
        return
    delay = data.get("delayMinutes") or 0
    age = minutes_since(data["lastUpdatedAt"])
    result = assess(
        arr_a=hhmm(stop["scheduledArrival"]),
        dep_b=dep_b,
        delay_a=delay,
        minutes_since_update=age,
        station_size=size,
        luggage=luggage,
    )
    print(f"Train {train_a} reaches {station} at {hhmm(stop['scheduledArrival'])} "
          f"(late by {delay} min, data {age:.0f} min old)")
    print(f"Train B leaves at {dep_b}, buffer {result['buffer_min']} min")
    print(f"=> {result['signal'].upper()}  confidence {result['confidence']}%  "
          f"slack {result['slack_min']} min")


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "stops":
        list_stops(args[1])
    elif len(args) >= 4 and args[0] == "check":
        size = args[4] if len(args) > 4 and args[4] in ("small", "medium", "junction") else "medium"
        check(args[1], args[2], args[3], size, "luggage" in args[4:])
    else:
        print(__doc__)