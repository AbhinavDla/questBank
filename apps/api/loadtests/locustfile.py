"""Pretend users on a busy morning. Never point this at production.

1. uv run python -m questbank.seed --load 500
2. Start the API with SESSION_COOKIE_SECURE=false: this client, unlike a browser,
   won't send a secure cookie to http://localhost.
3. uvx locust -f loadtests/locustfile.py --host http://localhost:8000 \
       --headless -u 200 -r 20 -t 45s --reset-stats
"""

from itertools import count

from locust import HttpUser, between, task
from locust.exception import StopUser

numbers = count()


class MorningCheckIn(HttpUser):
    wait_time = between(1, 5)  # think time: real people pause between taps

    def on_start(self) -> None:
        """Log in once. Argon2 is slow on purpose and would hide the rest."""
        email = f"load{next(numbers) % 500}@example.com"
        response = self.client.post(
            "/auth/login", json={"email": email, "password": "load-test-password"}
        )
        if response.status_code != 200:
            raise StopUser

    @task(5)
    def open_today(self) -> None:
        self.client.get("/today")

    @task(1)
    def read_ledger(self) -> None:
        self.client.get("/ledger/summary")
