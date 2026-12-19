"""Connect saved live data to the Fog Mode risk engine.

Command line (run from anywhere):
  python trip.py stops 12919
  python trip.py check 12919 UJN 14:30 [small|medium|junction] [luggage]
"""
import json
import sys
from datetime import datetime
from pathlib import Path

from live import LiveUnavailable, fetch_live
from risk import assess

SAMPLES = Path(__file__).parent / "samples"


def load(train_no, live=False):
    """Train data: fresh from RailRadar (live=True) or the saved sample file."""
    if live:
        return fetch_live(train_no)
    path = SAMPLES / f"{train_no}_live.json"
    return json.loads(path.read_text(encoding="utf-8"))["data"]


def hhmm(iso):
    return datetime.fromisoformat(iso).strftime("%H:%M")


def minutes_since(iso):
    updated = datetime.fromisoformat(iso)
    now = datetime.now(updated.tzinfo)
    return max(0.0, (now - updated).total_seconds() / 60)


def get_stops(train_no, live=False):
    """Stops that have an arrival time, for the station dropdown."""
    data = load(train_no, live)
    return [
        {"code": s["stationCode"], "name": s["stationName"], "arr": hhmm(s["scheduledArrival"])}
        for s in data["route"]
        if s.get("scheduledArrival")
    ]


def train_b_delay(train_b, station):
    """How late Train B leaves `station`, from live data. None if unknown."""
    try:
        data = load(train_b, True)
    except LiveUnavailable:
        return None
    stop = next((s for s in data["route"] if s["stationCode"] == station), None)
    delay = (stop or {}).get("delayDeparture")
    if delay is None:
        delay = data.get("delayMinutes")
    if delay is None:
        return None
    return max(0, delay)  # trains do not leave early


def assess_trip(train_a, station, dep_b, size="medium", luggage=False, age=None, live=False,
                train_b=None, extra=0):
    """Risk for changing at `station` onto a train leaving at dep_b (HH:MM).

    With live=True and a train_b number, Train B's own delay is looked up too.
    Otherwise Train B is assumed to be on time.
    `extra` adds simulated fog delay (minutes) to Train A, for the "what if" slider.
    """
    data = load(train_a, live)
    stop = next((s for s in data["route"] if s["stationCode"] == station), None)
    if stop is None or not stop.get("scheduledArrival"):
        raise ValueError(f"{station} has no arrival time on train {train_a}")
    delay = (data.get("delayMinutes") or 0) + extra
    data_age = minutes_since(data["lastUpdatedAt"]) if age is None else age
    delay_b = train_b_delay(train_b, station) if (live and train_b) else None
    result = assess(
        arr_a=hhmm(stop["scheduledArrival"]),
        dep_b=dep_b,
        delay_a=delay,
        minutes_since_update=data_age,
        station_size=size,
        luggage=luggage,
        delay_b=delay_b or 0,
    )
    result.update({
        "train": train_a,
        "station": station,
        "station_name": stop["stationName"],
        "arr": hhmm(stop["scheduledArrival"]),
        "dep": dep_b,
        "delay": delay,
        "extra_delay": extra,
        "data_age_min": round(data_age),
        "source": "live" if live else "saved",
        "train_b": train_b if delay_b is not None else None,
        "delay_b": delay_b if delay_b is not None else 0,
        "b_source": "live" if delay_b is not None else "assumed",
    })
    return result


def _clock(value):
    """'14:20' or an ISO timestamp -> 'HH:MM'."""
    return datetime.fromisoformat(value).strftime("%H:%M") if "T" in value else value[:5]


MAX_WAIT_MIN = 8 * 60  # show onward trains leaving within 8 hours of Train A's arrival


def _minutes_after(arr, dep):
    """Minutes from `arr` to the next time the clock shows `dep` (wraps past midnight)."""
    a = int(arr[:2]) * 60 + int(arr[3:5])
    d = int(dep[:2]) * 60 + int(dep[3:5])
    return (d - a) % 1440


def load_between(src, dst):
    path = SAMPLES / f"between_{src}_{dst}.json"
    return json.loads(path.read_text(encoding="utf-8"))["data"]["trains"]


def connection_options(train_a, station, dest, size="medium", luggage=False, age=None, live=False,
                       extra=0):
    """Every saved onward train from `station` to `dest`, each with a signal.

    Assumes the saved trains run on the day Train A reaches `station`,
    and that Train B itself is on time.
    """
    data = load(train_a, live)
    stop = next((s for s in data["route"] if s["stationCode"] == station), None)
    if stop is None or not stop.get("scheduledArrival"):
        raise ValueError(f"{station} has no arrival time on train {train_a}")
    arr = hhmm(stop["scheduledArrival"])
    delay = (data.get("delayMinutes") or 0) + extra
    data_age = minutes_since(data["lastUpdatedAt"]) if age is None else age

    options = []
    for t in load_between(station, dest):
        if t["train"]["number"] == str(train_a):  # not a connection: it is Train A itself
            continue
        dep = _clock(t["from"]["departure"])
        gap = _minutes_after(arr, dep)
        if gap > MAX_WAIT_MIN:  # left long before Train A, or far too late to matter
            continue
        r = assess(arr, dep, delay, data_age, size, luggage)
        options.append({
            "gap": gap,
            "number": t["train"]["number"],
            "name": t["train"]["name"],
            "dep": dep,
            "arrives": _clock(t["to"]["arrival"]),
            "signal": r["signal"],
            "confidence": r["confidence"],
            "slack_min": r["slack_min"],
        })
    options.sort(key=lambda o: o["gap"])  # by waiting time, so after-midnight trains sort correctly
    for o in options:
        del o["gap"]
    # best = first green train; if none is green, the safest amber one; red is never "best"
    best = next((o["number"] for o in options if o["signal"] == "green"), None)
    if best is None:
        ambers = [o for o in options if o["signal"] == "amber"]
        if ambers:
            best = max(ambers, key=lambda o: o["confidence"])["number"]
    return {
        "station": station,
        "station_name": stop["stationName"],
        "dest": dest,
        "arr": arr,
        "delay": delay,
        "extra_delay": extra,
        "data_age_min": round(data_age),
        "source": "live" if live else "saved",
        "options": options,
        "best": best,
    }


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "stops":
        for s in get_stops(args[1]):
            print(f'{s["code"]:<6} {s["name"]:<28} arr {s["arr"]}')
    elif len(args) >= 4 and args[0] == "check":
        size = args[4] if len(args) > 4 and args[4] in ("small", "medium", "junction") else "medium"
        try:
            r = assess_trip(args[1], args[2], args[3], size, "luggage" in args[4:])
        except (ValueError, FileNotFoundError) as e:
            print("Problem:", e)
            sys.exit(1)
        print(f"Train {r['train']} reaches {r['station']} at {r['arr']} "
              f"(late by {r['delay']} min, data {r['data_age_min']} min old)")
        print(f"Train B leaves at {r['dep']}, buffer {r['buffer_min']} min")
        print(f"=> {r['signal'].upper()}  confidence {r['confidence']}%  slack {r['slack_min']} min")
    else:
        print(__doc__)