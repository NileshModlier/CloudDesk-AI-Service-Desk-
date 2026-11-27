"""Call each Cloud Run service health route. Private services need an identity token."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import urllib.error
import urllib.request

from checks import require_health


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ticket")
    parser.add_argument("--assistant")
    parser.add_argument("--portal")
    args = parser.parse_args()
    targets = (
        ("ticket", args.ticket, True),
        ("assistant", args.assistant, True),
        ("portal", args.portal, False),
    )
    for service, url, private in targets:
        if not url:
            continue
        token = identity_token(url) if private or os.environ.get("SMOKE_USE_GCLOUD") == "true" else ""
        if private and not token:
            token = identity_token(url)
        body = get_json(url.rstrip("/") + "/health", token if private else "")
        require_health(body, service)
        print(f"{service} health ok")


def identity_token(audience: str) -> str:
    if os.environ.get("SMOKE_USE_GCLOUD") != "true":
        return os.environ.get("SMOKE_ID_TOKEN", "")
    completed = subprocess.run(
        ["gcloud", "auth", "print-identity-token", f"--audiences={audience.rstrip('/')}"],
        check=True,
        capture_output=True,
        text=True,
    )
    return completed.stdout.strip()


def get_json(url: str, token: str) -> dict:
    request = urllib.request.Request(url)
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise SystemExit(f"{url} returned {error.code}: {detail}") from error


if __name__ == "__main__":
    main()
