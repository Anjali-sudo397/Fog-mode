import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

BASE = "https://api.railradar.in/v1"
SAMPLES = Path(__file__).parent / "samples"


def get_live(train_no):
    key = os.environ["RAILRADAR_KEY"]
    req = urllib.request.Request(
        f"{BASE}/trains/{train_no}/live",
        headers={"Authorization": f"Bearer {key}", "User-Agent": "fog-mode/1.0"},
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.load(resp)


if __name__ == "__main__":
    train = sys.argv[1] if len(sys.argv) > 1 else "12919"
    try:
        result = get_live(train)
    except urllib.error.HTTPError as e:
        print("HTTP error", e.code, e.read().decode()[:500])
        sys.exit(1)

    SAMPLES.mkdir(exist_ok=True)
    out = SAMPLES / f"{train}_live.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")

    data = result.get("data", {})
    print("Saved", out)
    print("status:", data.get("status"),
          "| delayMinutes:", data.get("delayMinutes"),
          "| lastUpdatedAt:", data.get("lastUpdatedAt"))
    for stop in data.get("route", [])[:3]:
        print(stop.get("stationCode"), stop.get("scheduledArrival"),
              stop.get("scheduledDeparture"), stop.get("delayDeparture"))
