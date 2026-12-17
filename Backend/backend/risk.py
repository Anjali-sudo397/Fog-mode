"""Fog Mode risk engine: is this train connection safe?

Pure Python, no AWS needed. Times are "HH:MM" strings, delays are minutes.
"""
from datetime import datetime, timedelta
from math import erf, sqrt

# Minutes needed to change platforms, by station size.
BUFFERS = {"small": 5, "medium": 10, "junction": 15}
LUGGAGE_EXTRA = 10  # extra minutes if traveling with luggage or elders


def _to_dt(hhmm, base):
    hour, minute = map(int, hhmm.split(":"))
    return base.replace(hour=hour, minute=minute, second=0, microsecond=0)


def assess(arr_a, dep_b, delay_a, minutes_since_update,
           station_size="medium", luggage=False, delay_b=0):
    """Return signal (green/amber/red), confidence (0-100) and slack."""
    base = datetime(2026, 1, 1)
    a = _to_dt(arr_a, base)
    b = _to_dt(dep_b, base)
    if b < a:  # Train B leaves after midnight
        b += timedelta(days=1)

    buffer = BUFFERS.get(station_size, BUFFERS["medium"])
    if luggage:
        buffer += LUGGAGE_EXTRA

    # Spare minutes after delays and platform-change time.
    slack = (b - a).total_seconds() / 60 + delay_b - delay_a - buffer

    # Uncertainty grows with stale data and with bigger delays.
    sigma = 4 + 0.2 * minutes_since_update + 0.1 * max(delay_a, 0)

    # Chance that slack is >= 0 (normal curve).
    confidence = 0.5 * (1 + erf(slack / (sigma * sqrt(2))))

    if confidence >= 0.80:
        signal = "green"
    elif confidence >= 0.50:
        signal = "amber"
    else:
        signal = "red"

    return {
        "signal": signal,
        "confidence": round(confidence * 100),
        "slack_min": round(slack, 1),
        "buffer_min": buffer,
    }


if __name__ == "__main__":
    for delay in (10, 20, 40):
        print(f"Train A late by {delay:>2} min ->", assess("14:00", "14:30", delay, 5))
    print("Old data (45 min), 10 min late ->", assess("14:00", "14:30", 10, 45))
    print("With luggage, 10 min late     ->", assess("14:00", "14:30", 10, 5, luggage=True))