"""
scripts/log_generator.py

Generates realistic synthetic log lines for a handful of fake services and
POSTs them to the IncidentCopilot /ingest endpoint at a configurable rate.

Usage:
    python log_generator.py --rate 5 --duration 60 \
        --url http://localhost:8000/ingest

    # Inject a 20-event near-identical DB-timeout burst after 10s, for
    # testing anomaly clustering in later stages:
    python log_generator.py --rate 5 --duration 60 --anomaly-burst --burst-at 10
"""
import argparse
import random
import time
from datetime import datetime, timezone

import httpx

SERVICES = ["checkout-api", "payments-worker", "auth-service", "inventory-api"]

LEVELS_WEIGHTED = [
    ("INFO", 70),
    ("WARN", 20),
    ("ERROR", 10),
]

NORMAL_MESSAGES = {
    "checkout-api": [
        "Order {order_id} created successfully",
        "Cart {cart_id} checked out in {ms}ms",
        "Applied discount code to order {order_id}",
        "Inventory reserved for order {order_id}",
    ],
    "payments-worker": [
        "Payment {payment_id} processed successfully",
        "Charged card ending {card_last4} for ${amount}",
        "Refund issued for payment {payment_id}",
        "Webhook delivered for payment {payment_id}",
    ],
    "auth-service": [
        "User {user_id} logged in",
        "Token refreshed for user {user_id}",
        "Password reset requested for user {user_id}",
        "Session {session_id} validated",
    ],
    "inventory-api": [
        "Stock level updated for SKU {sku}",
        "Restock event processed for SKU {sku}",
        "Warehouse {warehouse_id} sync completed",
    ],
}

WARN_MESSAGES = {
    "checkout-api": ["Cart {cart_id} abandoned after {ms}ms"],
    "payments-worker": ["Payment {payment_id} retried (attempt {attempt})"],
    "auth-service": ["Repeated login failure for user {user_id}"],
    "inventory-api": ["Low stock warning for SKU {sku}"],
}

ERROR_MESSAGES = {
    "checkout-api": ["Failed to create order {order_id}: upstream timeout"],
    "payments-worker": ["Payment {payment_id} failed: gateway error"],
    "auth-service": ["Auth token validation failed for user {user_id}"],
    "inventory-api": ["Failed to update stock for SKU {sku}: lock timeout"],
}

DB_TIMEOUT_MESSAGE = "DB query timeout after 5000ms on connection pool 'primary' (op=SELECT)"


def _rand_field(name: str) -> str:
    if name in ("order_id", "cart_id", "payment_id", "session_id"):
        return f"{random.randint(100000, 999999)}"
    if name == "user_id":
        return f"u_{random.randint(1000, 9999)}"
    if name == "ms":
        return str(random.randint(20, 800))
    if name == "card_last4":
        return f"{random.randint(1000, 9999)}"
    if name == "amount":
        return f"{random.uniform(5, 500):.2f}"
    if name == "sku":
        return f"SKU-{random.randint(1000, 9999)}"
    if name == "warehouse_id":
        return f"wh-{random.randint(1, 5)}"
    if name == "attempt":
        return str(random.randint(2, 4))
    return "unknown"


def _fill_template(template: str) -> str:
    out = template
    while "{" in out:
        start = out.index("{")
        end = out.index("}", start)
        field = out[start + 1 : end]
        out = out[:start] + _rand_field(field) + out[end + 1 :]
    return out


def weighted_level() -> str:
    levels, weights = zip(*LEVELS_WEIGHTED)
    return random.choices(levels, weights=weights, k=1)[0]


def make_normal_log() -> dict:
    service = random.choice(SERVICES)
    level = weighted_level()
    pool = {
        "INFO": NORMAL_MESSAGES,
        "WARN": WARN_MESSAGES,
        "ERROR": ERROR_MESSAGES,
    }[level]
    template = random.choice(pool.get(service, NORMAL_MESSAGES[service]))
    return {
        "service": service,
        "level": level,
        "message": _fill_template(template),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def make_db_timeout_log(service: str | None = None) -> dict:
    return {
        "service": service or "payments-worker",
        "level": "ERROR",
        "message": DB_TIMEOUT_MESSAGE,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def post_logs(client: httpx.Client, url: str, logs: list[dict]) -> None:
    payload = logs[0] if len(logs) == 1 else logs
    try:
        resp = client.post(url, json=payload, timeout=5)
        if resp.status_code not in (200, 202):
            print(f"[log_generator] unexpected status {resp.status_code}: {resp.text}")
    except httpx.HTTPError as exc:
        print(f"[log_generator] request failed: {exc}")


def run(args: argparse.Namespace) -> None:
    interval = 1.0 / args.rate if args.rate > 0 else 0
    elapsed = 0.0
    burst_fired = False

    with httpx.Client() as client:
        while args.duration <= 0 or elapsed < args.duration:
            if (
                args.anomaly_burst
                and not burst_fired
                and elapsed >= args.burst_at
            ):
                burst_service = random.choice(SERVICES)
                burst_logs = [
                    make_db_timeout_log(service=burst_service)
                    for _ in range(args.burst_size)
                ]
                print(
                    f"[log_generator] firing anomaly burst: {args.burst_size} "
                    f"DB-timeout errors on '{burst_service}' over {args.burst_window}s"
                )
                # Spread the burst across burst_window seconds.
                per_event_sleep = args.burst_window / max(args.burst_size, 1)
                for log in burst_logs:
                    post_logs(client, args.url, [log])
                    time.sleep(per_event_sleep)
                burst_fired = True
                elapsed += args.burst_window
                continue

            post_logs(client, args.url, [make_normal_log()])
            time.sleep(interval)
            elapsed += interval

    print("[log_generator] done")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="IncidentCopilot synthetic log generator")
    parser.add_argument("--url", default="http://localhost:8000/ingest", help="Ingest endpoint URL")
    parser.add_argument("--rate", type=float, default=5.0, help="Logs per second")
    parser.add_argument("--duration", type=float, default=60.0, help="Run duration in seconds (<=0 = forever)")
    parser.add_argument("--anomaly-burst", action="store_true", help="Inject a DB-timeout anomaly burst")
    parser.add_argument("--burst-at", type=float, default=10.0, help="Seconds into the run to fire the burst")
    parser.add_argument("--burst-size", type=int, default=20, help="Number of near-identical errors in the burst")
    parser.add_argument("--burst-window", type=float, default=5.0, help="Seconds over which the burst is spread")
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
