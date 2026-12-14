"""Load profile for the LibSeat booking spike. VARIANT selects the endpoint."""
import os
from locust import HttpUser, task, between

VARIANT = os.getenv("VARIANT", "v1")


class StudentBooking(HttpUser):
    # A student reads the seat map before tapping Book, so requests are not back to back.
    wait_time = between(1, 2)

    @task
    def book_a_seat(self):
        self.client.post(f"/{VARIANT}/bookings?seat_id=7", name=f"/{VARIANT}/bookings")
