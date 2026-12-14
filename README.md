# LibSeat booking spike (Q3)

Two versions of the same booking endpoint, so the cost of doing a slow confirmation
inside the request can be measured against doing it on a queue.

- `POST /v1/bookings` runs the 300 ms confirmation inside the request and returns
  `{"status": "confirmed"}`.
- `POST /v2/bookings` puts the confirmation on a queue drained by a worker thread and
  returns `{"status": "received"}` straight away.
- `GET /queue` reports how many confirmations are still waiting and how many finished.
  Read it right after a run to see the backlog variant 2 leaves behind.

Both endpoints call the same `confirm()` function, so the work being done is identical.

## Install

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Run the server

```bash
uvicorn app:app --host 127.0.0.1 --port 8003
```

## Run the load tests

One variable changes per run: either `VARIANT` or `-u`. Everything else stays fixed.

```bash
VARIANT=v1 locust -f locustfile.py --headless -u 100 -r 10 -t 60s -H http://127.0.0.1:8003
VARIANT=v1 locust -f locustfile.py --headless -u 200 -r 10 -t 60s -H http://127.0.0.1:8003
VARIANT=v1 locust -f locustfile.py --headless -u 400 -r 10 -t 60s -H http://127.0.0.1:8003
VARIANT=v2 locust -f locustfile.py --headless -u 100 -r 10 -t 60s -H http://127.0.0.1:8003
VARIANT=v2 locust -f locustfile.py --headless -u 200 -r 10 -t 60s -H http://127.0.0.1:8003
VARIANT=v2 locust -f locustfile.py --headless -u 400 -r 10 -t 60s -H http://127.0.0.1:8003
```

Drop `--headless` to use the Locust web interface at http://localhost:8089, which is
where the report screenshots came from.

Restart the server between variant 2 runs, otherwise the backlog from the previous run
is still draining and the `/queue` counts belong to more than one test.

## Results measured on a 2 vCPU VM

Python 3.13.18, FastAPI 0.168.0, Uvicorn 0.54.0 (one worker), Locust 2.48.0 over loopback.

| Variant | Users | Requests | Failures | Median | p95 | Max | Req/s | Meets p95 <= 1 s |
|---|---|---|---|---|---|---|---|---|
| v1 in-request | 100 | 3,098 | 0 | 302 ms | 310 ms | 396 ms | 55.5 | yes |
| v1 in-request | 200 | 5,657 | 0 | 302 ms | 320 ms | 390 ms | 110.1 | yes |
| v1 in-request | 400 | 6,516 | 0 | 1,100 ms | 1,600 ms | 1,619 ms | 132.6 | no |
| v2 queued | 100 | 3,724 | 0 | 2 ms | 5 ms | 35 ms | 66.3 | yes |
| v2 queued | 200 | 6,838 | 0 | 2 ms | 5 ms | 37 ms | 132.0 | yes |
| v2 queued | 400 | 11,001 | 0 | 2 ms | 7 ms | 50 ms | 266.7 | yes |

Screenshots of every run are in `screenshots/`.

Variant 1 holds up to 200 users because FastAPI runs synchronous endpoints in a thread
pool of 40, which gives a ceiling near 133 requests per second. At 400 users demand
passes that ceiling and the wait shows up in the response time.

Variant 2 answers fast but one worker finishes only 3.33 confirmations per second. `GET
/queue` read straight after each run, with the server restarted beforehand:

| Users | Accepted | Actually confirmed | Still waiting | Time to clear |
|---|---|---|---|---|
| 100 | 3,724 | 257 | 3,466 | about 17 min |
| 200 | 6,838 | 256 | 6,581 | about 33 min |
| 400 | 11,001 | 256 | 10,746 | about 54 min |

The queue is in memory, so stopping the process discards every waiting item.
