"""Confirm a ticket create is delivered on the ticket.created subscription."""

from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import time
import urllib.error
import urllib.request

from checks import require_event


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ticket", default="")
    parser.add_argument("--customer", default=os.environ.get("SMOKE_CUSTOMER_ID", ""))
    parser.add_argument("--subscription", default="ticket.created.delivery")
    args = parser.parse_args()
    if not args.customer or not args.ticket:
        print("Live event delivery was not run. Set SMOKE_CUSTOMER_ID to an active customer.")
        return
    token = identity_token(args.ticket.rstrip("/"))
    ticket_id = create_ticket(args.ticket.rstrip("/"), args.customer, token)
    deadline = time.time() + 40
    while time.time() < deadline:
        for data, attributes in pull(args.subscription):
            if not data:
                continue
            try:
                body = require_event(data, attributes, "ticket.created")
            except ValueError:
                continue
            if body.get("ticketId") == ticket_id:
                print(f"ticket.created delivered for {ticket_id}")
                return
        time.sleep(3)
    raise SystemExit(f"ticket.created was not delivered for {ticket_id}")


def messages_from_pull(payload: list) -> list[tuple[bytes, dict]]:
    found = []
    for item in payload:
        message = item.get("message") or {}
        raw = message.get("data") or ""
        data = base64.b64decode(raw) if raw else b""
        found.append((data, message.get("attributes") or {}))
    return found


def create_ticket(base: str, customer_id: str, token: str) -> str:
    body = json.dumps(
        {
            "customerId": customer_id,
            "subject": "Deployment smoke ticket",
            "description": "Created to confirm ticket.created delivery.",
            "queue": "general",
            "priority": "low",
            "channel": "portal",
            "category": "other",
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        f"{base}/api/tickets",
        data=body,
        method="POST",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            saved = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise SystemExit(f"create ticket returned {error.code}: {detail}") from error
    ticket_id = saved.get("ticketId")
    if not ticket_id:
        raise SystemExit("create ticket did not return ticketId")
    return ticket_id


def pull(subscription: str) -> list[tuple[bytes, dict]]:
    completed = subprocess.run(
        [
            "gcloud",
            "pubsub",
            "subscriptions",
            "pull",
            subscription,
            "--auto-ack",
            "--limit=10",
            "--format=json",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    text = completed.stdout.strip() or "[]"
    return messages_from_pull(json.loads(text))


def identity_token(audience: str) -> str:
    completed = subprocess.run(
        ["gcloud", "auth", "print-identity-token", f"--audiences={audience}"],
        check=True,
        capture_output=True,
        text=True,
    )
    return completed.stdout.strip()


if __name__ == "__main__":
    main()
