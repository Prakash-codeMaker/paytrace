#!/usr/bin/env python3
"""Replay payment gateway events to a webhook endpoint.

Usage:
    python3 scripts/webhook_emitter.py --url http://localhost:3000/webhooks/payments --secret "$WEBHOOK_SECRET"

The sender deliberately models unreliable delivery by shuffling a few events,
adding duplicates, and injecting one forged signature. A non-2xx response is
retried up to three times. Standard library only.
"""
import argparse
import hashlib
import hmac
import json
import random
import time
import urllib.error
import urllib.request
from pathlib import Path


def sign(secret, body):
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def send(url, secret, evt, tamper=False, timeout=10):
    body = json.dumps(evt, separators=(",", ":")).encode()
    sig = sign(secret, body)
    if tamper:
        sig = sign(secret + "x", body)
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "Content-Type": "application/json", "X-Event-Id": evt["id"], "X-Signature": sig,
        "User-Agent": "MockGateway-Webhooks/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code
    except Exception:
        return 0


def load_source_events(path):
    with Path(path).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def wrap_events(raw, seed=7):
    events = []
    for index, row in enumerate(raw):
        data = {key: value for key, value in row.items() if key not in ("event", "at")}
        events.append({
            "id": f"evt_{seed}_{index:06d}",
            "type": row["event"],
            "created_at": row["at"],
            "data": data,
        })
    return events


def build_delivery_queue(events, seed=7):
    rng = random.Random(seed)
    queue = [(event, False) for event in events]
    if len(queue) > 1:
        for _ in range(max(1, len(queue) // 40)):
            i = rng.randrange(len(queue) - 1)
            j = min(len(queue) - 1, i + rng.randint(1, 25))
            queue[i], queue[j] = queue[j], queue[i]
    if events:
        for event in rng.sample(events, max(1, len(events) // 30)):
            queue.insert(min(len(queue), rng.randrange(len(queue)) + 1), (event, False))
        forged = {
            "id": "evt_forged_000001",
            "type": "payment.captured",
            "created_at": events[0]["created_at"],
            "data": {"gateway": "razorpay", "payment_id": "pay_FORGED000000001",
                     "order_id": "PG100001", "amount": 99999.0},
        }
        queue.insert(rng.randrange(len(queue)), (forged, True))
    return queue


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--secret", required=True)
    parser.add_argument("--events", default=str(Path(__file__).resolve().parents[1] / "data" / "webhook_events.jsonl"))
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--delay", type=float, default=0.0)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()

    raw = load_source_events(args.events)
    if args.limit:
        raw = raw[:args.limit]
    events = wrap_events(raw, args.seed)
    queue = build_delivery_queue(events, args.seed)

    ok = fail = 0
    retry = []
    for event, tamper in queue:
        code = send(args.url, args.secret, event, tamper)
        if 200 <= code < 300:
            ok += 1
        else:
            fail += 1
            if not tamper:
                retry.append(event)
        if args.delay:
            time.sleep(args.delay)
    for attempt in range(1, 4):
        if not retry:
            break
        time.sleep(2 ** attempt)
        pending, retry = retry, []
        for event in pending:
            code = send(args.url, args.secret, event)
            if 200 <= code < 300:
                ok += 1
            else:
                retry.append(event)
    print(f"Source events: {len(events)}. Delivered requests (including duplicates/forgery): {len(queue)}. "
          f"2xx responses: {ok}. Initial non-2xx responses: {fail}. "
          f"Still failing after three retries: {len(retry)}.")


if __name__ == "__main__":
    main()
