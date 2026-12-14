"""LibSeat booking spike: confirmation inside the request vs confirmation on a queue."""
import queue
import threading
import time
import uuid

from fastapi import FastAPI

app = FastAPI(title="LibSeat booking spike")

CONFIRM_SECONDS = 0.3          # the slow confirmation step measured in the lecture
work_queue: "queue.Queue[dict]" = queue.Queue()
confirmed: dict[str, str] = {}


def confirm(booking: dict) -> None:
    """Stand-in for the slow confirmation call (email gateway, seat ledger write)."""
    time.sleep(CONFIRM_SECONDS)
    confirmed[booking["booking_id"]] = "confirmed"


def worker() -> None:
    while True:
        confirm(work_queue.get())
        work_queue.task_done()


threading.Thread(target=worker, daemon=True).start()


@app.post("/v1/bookings")
def create_booking_v1(seat_id: int = 1):
    """Variant 1: the student waits for the confirmation to finish."""
    booking = {"booking_id": str(uuid.uuid4()), "seat_id": seat_id}
    confirm(booking)
    return {"status": "confirmed", "booking_id": booking["booking_id"]}


@app.post("/v2/bookings")
def create_booking_v2(seat_id: int = 1):
    """Variant 2: the seat is held, the confirmation is handed to a worker thread."""
    booking = {"booking_id": str(uuid.uuid4()), "seat_id": seat_id}
    work_queue.put(booking)
    return {"status": "received", "booking_id": booking["booking_id"]}


@app.get("/queue")
def queue_depth():
    return {"waiting": work_queue.qsize(), "confirmed": len(confirmed)}
