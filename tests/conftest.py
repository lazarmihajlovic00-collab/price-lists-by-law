import os
import sys
from datetime import UTC, datetime
from pathlib import Path

import psycopg
import pytest
from moto.server import ThreadedMotoServer

sys.path.insert(0, str(Path(__file__).parents[1]))

from ingestion import steps  # noqa: E402
from ingestion.settings import Settings  # noqa: E402

TEST_DSN = os.environ.get("TEST_DSN", "postgresql://postgres:postgres@localhost:5432/pipeline_test")


@pytest.fixture(scope="session")
def s3_url():
    server = ThreadedMotoServer(ip_address="127.0.0.1", port=0)
    server.start()
    host, port = server.get_host_and_port()
    yield f"http://{host}:{port}"
    server.stop()


@pytest.fixture
def settings(s3_url):
    """A real PostgreSQL with an empty raw schema, and an S3 server in memory."""
    if not TEST_DSN.rsplit("/", 1)[-1].endswith("_test"):
        pytest.exit("TEST_DSN must point to a database whose name ends with _test", returncode=2)
    with psycopg.connect(TEST_DSN) as conn:
        conn.execute("drop schema if exists raw cascade")
    return Settings(TEST_DSN, s3_url, "landing", "test", "test", "eu-central-1")


@pytest.fixture
def query(settings):
    def run(sql: str) -> list[tuple]:
        with psycopg.connect(settings.warehouse_dsn) as conn:
            return conn.execute(sql).fetchall()

    return run


@pytest.fixture
def day():
    return lambda number: datetime(2026, 12, number, 12, tzinfo=UTC)


@pytest.fixture
def discover(settings):
    def run(run_at, *names):
        resources = [
            {
                "resource_id": name,
                "dataset_id": f"dataset-{name}",
                "publisher": f"Retailer {name}",
                "title": f"cene_proizvoda_{name}.csv",
                "url": f"https://example.com/{name}.csv",
            }
            for name in names
        ]
        return steps.discover(settings, run_at, find=lambda: resources)

    return run
