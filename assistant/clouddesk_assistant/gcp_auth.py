import os
import time
from urllib.parse import urlparse

import httpx

_tokens: dict[str, tuple[str, float]] = {}


def authorization_header(base_url: str) -> dict[str, str]:
    """Attach a Cloud Run ID token only when CLOUD_RUN_AUTH=true. Local calls stay anonymous."""
    if os.environ.get("CLOUD_RUN_AUTH") != "true":
        return {}
    parsed = urlparse(base_url)
    audience = f"{parsed.scheme}://{parsed.netloc}"
    return {"Authorization": f"Bearer {_identity_token(audience)}"}


def _identity_token(audience: str) -> str:
    cached = _tokens.get(audience)
    now = time.time()
    if cached and cached[1] > now:
        return cached[0]
    response = httpx.get(
        "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/identity",
        params={"audience": audience},
        headers={"Metadata-Flavor": "Google"},
        timeout=5,
    )
    response.raise_for_status()
    token = response.text
    _tokens[audience] = (token, now + 20 * 60)
    return token
