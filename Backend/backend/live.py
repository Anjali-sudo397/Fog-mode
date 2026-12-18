"""Fetch a train's live status from RailRadar (used when Replay mode is off).

The API key is read from the RAILRADAR_KEY environment variable. It is never
stored in the code or in git. Results are cached for 90 seconds so repeated
clicks do not use up the free 500 requests a month.
"""
import json
import os
import time
import urllib.error
import urllib.request

BASE = "https://api.railradar.in/v1"
CACHE_SECONDS = 90
_cache = {}


class LiveUnavailable(Exception):
    """Live data could not be fetched. The message is safe to show to the user."""


def fetch_live(train_no):
    now = time.time()
    hit = _cache.get(train_no)
    if hit and now - hit[0] < CACHE_SECONDS:
        return hit[1]

    key = os.environ.get("RAILRADAR_KEY", "").strip()
    if not key:
        raise LiveUnavailable("Live data is not set up. Add RAILRADAR_KEY to env.json.")

    req = urllib.request.Request(
        f"{BASE}/trains/{train_no}/live",
        headers={"Authorization": f"Bearer {key}", "User-Agent": "fog-mode/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            body = json.load(resp)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise LiveUnavailable("RailRadar rejected the API key. Check env.json.")
        if e.code == 404:
            raise LiveUnavailable(f"RailRadar has no live data for train {train_no}.")
        if e.code == 429:
            raise LiveUnavailable("RailRadar request limit reached. Turn on Replay mode.")
        raise LiveUnavailable(f"RailRadar returned an error ({e.code}).")
    except (urllib.error.URLError, TimeoutError):
        raise LiveUnavailable("Could not reach RailRadar. Check the internet connection.")

    data = body.get("data")
    if not data or not data.get("route"):
        raise LiveUnavailable(f"No live route data for train {train_no} right now.")
    _cache[train_no] = (now, data)
    return data