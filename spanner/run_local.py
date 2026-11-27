"""Create the local emulator database, seed it, and run the M1 checks.

This process is a one-shot tool. It does not listen for requests.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from pathlib import Path

from google.cloud import spanner
from google.cloud.spanner_admin_database_v1.types import DatabaseDialect

from spanner.constants import (
    DATABASE_ID,
    EMULATOR_HOST,
    INSTANCE_CONFIG,
    INSTANCE_ID,
    PROJECT_ID,
)
from spanner.seed import build_world, insert_world
from spanner.verify import CheckFailure, verify

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "spanner" / "schema.sql"
DOCKER_DESKTOP = Path(r"C:\Program Files\Docker\Docker\Docker Desktop.exe")
GRPC_PORT = 9010


def load_ddl(path: Path) -> list[str]:
    kept: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        kept.append(line)
    statements = [part.strip() for part in "\n".join(kept).split(";")]
    return [statement for statement in statements if statement]


def port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(1)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def run_docker(args: list[str], timeout: int) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def docker_ready() -> bool:
    try:
        result = run_docker(["docker", "info"], timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0


def container_running() -> bool:
    try:
        result = run_docker(
            [
                "docker", "ps",
                "--filter", "name=clouddesk-spanner-emulator",
                "--filter", "status=running",
                "--format", "{{.ID}}",
            ],
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0 and bool(result.stdout.strip())


def wait_until(predicate, seconds: int, label: str) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(2)
    raise SystemExit(f"Timed out waiting for {label}.")


def ensure_emulator() -> None:
    if container_running() and port_open(GRPC_PORT):
        print("Spanner emulator is already running.", flush=True)
        return
    if port_open(GRPC_PORT) and not container_running():
        raise SystemExit(
            "localhost:9010 is open, but clouddesk-spanner-emulator is not the listener."
        )
    if not docker_ready():
        if not DOCKER_DESKTOP.exists():
            raise SystemExit("Docker Desktop is required to run the Spanner emulator on Windows.")
        print("Starting Docker Desktop...", flush=True)
        subprocess.Popen(
            [str(DOCKER_DESKTOP)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        wait_until(docker_ready, 180, "the Docker engine")
    print("Starting the Spanner emulator...", flush=True)
    result = subprocess.run(
        ["docker", "compose", "up", "-d"],
        cwd=ROOT,
        check=False,
        text=True,
        timeout=180,
    )
    if result.returncode != 0:
        raise SystemExit("docker compose up failed.")
    wait_until(lambda: port_open(GRPC_PORT), 90, "localhost:9010")


def retry(label: str, fn, attempts: int = 30):
    last: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except Exception as exc:
            last = exc
            print(f"  {label} is not ready ({attempt}/{attempts}): {exc.__class__.__name__}", flush=True)
            time.sleep(2)
    raise RuntimeError(f"{label} failed") from last


def make_client() -> spanner.Client:
    os.environ["SPANNER_EMULATOR_HOST"] = EMULATOR_HOST
    os.environ["SPANNER_DISABLE_BUILTIN_METRICS"] = "true"
    return spanner.Client(project=PROJECT_ID, disable_builtin_metrics=True)


def recreate_database(client: spanner.Client, statements: list[str]):
    instance = client.instance(
        INSTANCE_ID,
        configuration_name=INSTANCE_CONFIG,
        display_name="CloudDesk",
        node_count=1,
    )

    def create_instance() -> None:
        if not instance.exists():
            print("Creating emulator instance...", flush=True)
            instance.create().result(120)

    retry("instance", create_instance)
    database = instance.database(DATABASE_ID)
    if database.exists():
        print("Dropping existing database...", flush=True)
        database.drop()
    database = instance.database(
        DATABASE_ID,
        ddl_statements=statements,
        database_dialect=DatabaseDialect.GOOGLE_STANDARD_SQL,
    )
    print("Applying schema...", flush=True)
    for index, statement in enumerate(statements, start=1):
        print(f"  {index}. {statement.splitlines()[0]}", flush=True)
    try:
        database.create().result(240)
    except Exception as exc:
        raise SystemExit(f"Applying schema failed:\n{exc}") from exc
    return database


def main() -> None:
    sys.stdout.reconfigure(line_buffering=True)
    print(
        "CloudDesk Spanner emulator\n"
        f"  host: {EMULATOR_HOST}\n"
        f"  project: {PROJECT_ID}\n"
        f"  instance: {INSTANCE_ID}\n"
        f"  database: {DATABASE_ID}",
        flush=True,
    )
    ensure_emulator()
    statements = load_ddl(SCHEMA_PATH)
    client = make_client()
    database = recreate_database(client, statements)
    print("Building seed...", flush=True)
    world = build_world()
    insert_world(database, world)
    try:
        verify(database, world)
    except CheckFailure as exc:
        print(f"\nFAILED: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    print("\nAll Spanner checks passed.", flush=True)


if __name__ == "__main__":
    main()
