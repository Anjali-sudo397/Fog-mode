# Fog Mode

**Will you make your connection?** Fog Mode tells a traveller whether a two-train change is safe, with a confidence score, so they know whether to stay calm or plan a backup.

Built for **Winter Hacks with AWS** (WeMakeDevs x AWS Builder Center).

## The problem

In winter fog, Indian trains run late. A traveller on Train A who must catch Train B has no clear answer to "will I make it?". Apps show a delay, but not what it means for the connection. Live data is also often stale, and most tools do not say so.

## What it does

1. Pick Train A and the station where you change trains.
2. Pick the train you want to catch (or let Fog Mode list the trains going to your destination).
3. Get a clear signal:
   - **GREEN**: you should make it
   - **AMBER**: it is a coin flip, get ready for Plan B
   - **RED**: you will probably miss it, with the next trains listed ("Plan B")
4. A **confidence %** is shown, and it drops when the live data is old.

## How the risk is worked out

```
slack = (Train B departs - Train A arrives) + Train B delay - Train A delay - buffer
```

- **buffer** is the walking and platform-change time: small station 5 min, medium 10, big junction 15, plus 10 for luggage or elders.
- **sigma** (uncertainty) = 4 + 0.2 x minutes since the last update + 0.1 x Train A delay, so older or later trains are less certain.
- **confidence** = normal CDF of slack / sigma.
- GREEN at 80% or more, AMBER at 50% or more, RED below that. These thresholds are my own choices and are easy to tune in `risk.py`.

Assumptions: Train B runs on time, and Train A's delay at the change station equals its current delay.

## Architecture

```mermaid
flowchart LR
    U[Traveller's browser] -->|HTTP GET| API[Amazon API Gateway HTTP API]
    API --> L[AWS Lambda: Fog Mode handler]
    L --> R[risk.py: confidence model]
    L --> D[(Train data: RailRadar API, saved samples for replay)]
```

## Where AWS fits

- **AWS SAM (open source)**: `template.yaml` defines the Lambda function and its HTTP API.
- **AWS Lambda**: the same `lambda_handler` runs the whole backend.
- **AWS SAM CLI + Docker**: `sam local start-api` runs the real Lambda runtime image on my laptop, so the demo shows the actual AWS Lambda execution environment at no cost.
- Ready to deploy with `sam deploy`, with API Gateway in front.

## Run it yourself

Needs Python 3.12+, Docker Desktop and AWS SAM CLI.

```
sam build
sam local start-api --port 8000
```

Then open `Frontend/index.html` in a browser.

To run without Docker:

```
python Backend/backend/local_server.py
```

## Live data and replay mode

Train data comes from the independent RailRadar API (not Indian Railways), which has a free plan of 500 requests a month. To stay inside that limit and keep the demo repeatable, responses are saved in `Backend/backend/samples/`, and the page has a **Replay mode** that treats the saved data as fresh. Turn replay off and the confidence falls as the data ages, which shows the staleness feature.

The API key is never committed. Set it in your terminal: `$env:RAILRADAR_KEY="rg_..."`.

## Limits

- Only routes with saved samples work in replay (currently Ujjain to Bhopal for Train 12919).
- Train B is assumed on time.
- The risk thresholds are tunable estimates, not validated against real outcomes.

## Project layout

```
Backend/backend/   risk model, trip logic, Lambda handler, data fetch scripts, samples
Frontend/          single-page UI
template.yaml      AWS SAM template
```

## Built by

Anjali, final-year ECE student, BIT Mesra.