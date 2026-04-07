import subprocess
import time

import psycopg2
import pytest


def _postgres_ready(host, port, user, password, dbname, timeout=30):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            conn = psycopg2.connect(
                host=host, port=port, user=user, password=password, dbname=dbname
            )
            conn.close()
            return True
        except psycopg2.OperationalError:
            time.sleep(0.5)
    return False


def pytest_configure(config):  # noqa: ARG001
    """Start the test database container before any test collection or setup."""
    import os

    if not os.environ.get("CI"):
        subprocess.run(
            ["docker", "compose", "up", "-d", "--wait"],
            check=True,
            capture_output=True,
        )
    host = os.environ.get("POSTGRES_HOST", "localhost")
    port = int(os.environ.get("POSTGRES_PORT", "5433"))
    user = os.environ.get("POSTGRES_USER", "silk_mcp")
    password = os.environ.get("POSTGRES_PASSWORD", "silk_mcp")
    dbname = os.environ.get("POSTGRES_DB", "silk_mcp_test")

    if not _postgres_ready(host, port, user, password, dbname):
        pytest.exit("PostgreSQL did not become ready in time.", returncode=1)
