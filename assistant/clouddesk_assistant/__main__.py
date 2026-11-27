import os

import uvicorn

from clouddesk_assistant.http_api import create_app


def main() -> None:
    port = int(os.environ.get("PORT", "8090"))
    uvicorn.run(create_app(), host="0.0.0.0", port=port)


if __name__ == "__main__":
    main()
