"""Save the trains running between two stations (uses 1 RailRadar request).

Usage:  python fetch_between.py UJN BPL 2026-12-17
"""
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

BASE = "https://api.railradar.in/v1"
SAMPLES = Path(__file__).parent / "samples"


def get_between(src, dst, date):
    key = os.environ["RAILRADAR_KEY"]
    req = urllib.request.Request(
        f"{BASE}/trains/between/{src}/{dst}?date={date}",
        headers={"Authorization": f"Bearer {key}", "User-Agent": "fog-mode/1.0"},
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.load(resp)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print(__doc__)
        sys.exit(1)
    src, dst, date = sys.argv[1].upper(), sys.argv[2].upper(), sys.argv[3]
    try:
        result = get_between(src, dst, date)
    except urllib.error.HTTPError as e:
        print("HTTP error", e.code, e.read().decode()[:500])
        sys.exit(1)

    SAMPLES.mkdir(exist_ok=True)
    out = SAMPLES / f"between_{src}_{dst}.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")

    data = result.get("data", {})
    trains = data.get("trains", [])
    print("Saved", out)
    print("trains found:", data.get("count"), "| saved:", len(trains))
    for t in trains[:4]:
        print(t.get("train", {}).get("number"), t.get("train", {}).get("name"),
              "| dep", t.get("from", {}).get("departure"),
              "| arr", t.get("to", {}).get("arrival"))