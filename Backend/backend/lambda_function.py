import json

from live import LiveUnavailable
from risk import assess
from trip import assess_trip, connection_options, get_stops


def _reply(status, body):
    return {
        "statusCode": status,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(body),
    }


def _flag(value):
    return str(value).lower() in ("1", "true", "yes")


def lambda_handler(event, context):
    q = event.get("queryStringParameters") or {}
    path = event.get("rawPath", "/assess")
    live = _flag(q.get("live", "0"))
    try:
        extra = max(0.0, min(float(q.get("extra", 0)), 240.0))  # simulated fog delay (min)
        if path == "/assess":
            return _reply(200, assess(
                arr_a=q["arr"],
                dep_b=q["dep"],
                delay_a=float(q.get("delay", 0)),
                minutes_since_update=float(q.get("age", 0)),
                station_size=q.get("size", "medium"),
                luggage=_flag(q.get("luggage", "0")),
                delay_b=float(q.get("delay_b", 0)),
            ))
        if path == "/stops":
            return _reply(200, get_stops(q["train"], live))
        if path == "/trip":
            age = float(q["age"]) if "age" in q and not live else None
            return _reply(200, assess_trip(
                q["train"], q["station"], q["dep"],
                size=q.get("size", "medium"),
                luggage=_flag(q.get("luggage", "0")),
                age=age,
                live=live,
                train_b=q.get("train_b"),
                extra=extra,
            ))
        if path == "/options":
            age = float(q["age"]) if "age" in q and not live else None
            return _reply(200, connection_options(
                q["train"], q["station"], q["to"].upper(),
                size=q.get("size", "medium"),
                luggage=_flag(q.get("luggage", "0")),
                age=age,
                live=live,
                extra=extra,
            ))
        return _reply(404, {"error": "Unknown path " + path})
    except LiveUnavailable as e:
        return _reply(503, {"error": str(e)})
    except FileNotFoundError:
        return _reply(404, {"error": "No saved data for that request yet"})
    except (KeyError, ValueError) as e:
        return _reply(400, {"error": f"Bad input ({e})"})