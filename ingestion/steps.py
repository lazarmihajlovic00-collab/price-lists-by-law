"""The steps of the ingestion DAG as plain functions. Arguments and results are small, for XCom."""

import hashlib
import logging
from datetime import datetime

import psycopg

from ingestion import http, portal, price_file, warehouse
from ingestion.landing import Landing
from ingestion.settings import Settings

log = logging.getLogger(__name__)

MIN_SHARE_OF_FILES = 0.8


class DownloadFailed(RuntimeError):
    pass


class TooFewFiles(RuntimeError):
    pass


def discover(settings: Settings, run_at: datetime, find=portal.find_price_lists) -> list[dict]:
    Landing(settings).ensure_bucket()
    resources = find()
    if not resources:
        raise TooFewFiles("the portal returned no price lists, its API or the titles have changed")
    with psycopg.connect(settings.warehouse_dsn) as conn:
        warehouse.create_raw_tables(conn)
        warehouse.save_resources(conn, run_at, resources)
    return resources


def fetch(settings: Settings, run_at: datetime, resource: dict, get=http.get) -> dict | None:
    """Lands a new version of a file and returns where it is, or None when nothing changed."""
    resource_id = resource["resource_id"]
    with psycopg.connect(settings.warehouse_dsn, autocommit=True) as conn:
        before = warehouse.previous_fetch(conn, resource_id, run_at)
        conditions = {"If-None-Match": before["etag"], "If-Modified-Since": before["last_modified"]}
        try:
            response = get(
                resource["url"],
                headers={name: value for name, value in conditions.items() if value},
            )
            if response.status_code not in (200, 304):
                raise DownloadFailed(f"HTTP {response.status_code}")
        except (http.SourceUnavailable, DownloadFailed) as error:
            warehouse.save_fetch(conn, run_at, resource_id, outcome="failed", detail=str(error))
            raise

        if response.status_code == 304:
            warehouse.save_fetch(conn, run_at, resource_id, outcome="unchanged", **before)
            return None

        content = response.content
        sha256 = hashlib.sha256(content).hexdigest()
        key = f"price_lists/{resource_id}/{sha256}.csv.gz"
        result = {
            "sha256": sha256,
            "bytes": len(content),
            "etag": response.headers.get("ETag"),
            "last_modified": response.headers.get("Last-Modified"),
            "landing_key": key,
        }
        if sha256 == before["sha256"]:  # many servers ignore the conditions and send it all again
            warehouse.save_fetch(conn, run_at, resource_id, outcome="unchanged", **result)
            return None
        Landing(settings).write(key, content)
        warehouse.save_fetch(conn, run_at, resource_id, outcome="new", **result)
    return {"resource_id": resource_id, "sha256": sha256, "landing_key": key}


def load(settings: Settings, run_at: datetime, landed: dict) -> int:
    problem = parsed = None
    try:
        parsed = price_file.parse(Landing(settings).read(landed["landing_key"]))
    except price_file.NotAPriceList as error:
        problem = str(error)
        log.warning("%s: %s", landed["resource_id"], problem)
    with psycopg.connect(settings.warehouse_dsn) as conn:
        warehouse.save_file(conn, **landed, seen_at=run_at, parsed=parsed, problem=problem)
    return len(parsed.rows) if parsed else 0


def check_run(settings: Settings, run_at: datetime) -> dict:
    """One broken server must not stop the others, but dbt must not run on a half-empty day."""
    with psycopg.connect(settings.warehouse_dsn) as conn:
        listed, usable, new = conn.execute(
            """
            select count(*),
                   count(*) filter (where f.outcome <> 'failed' and files.is_price_list),
                   count(*) filter (where f.outcome = 'new')
            from raw.resources as r
            left join raw.fetches as f using (run_at, resource_id)
            left join raw.files on files.resource_id = f.resource_id and files.sha256 = f.sha256
            where r.run_at = %s
            """,
            (run_at,),
        ).fetchone()
    log.info("%d files listed, %d usable, %d new", listed, usable, new)
    if usable < MIN_SHARE_OF_FILES * listed:
        raise TooFewFiles(f"only {usable} of {listed} files are usable price lists")
    return {"listed": listed, "usable": usable, "new": new}


def rebuild_raw(settings: Settings) -> int:
    """Loads the newest landed version of every file again, without calling the retailers.

    Needed after a change in the parser, or when the raw schema is lost.
    """
    with psycopg.connect(settings.warehouse_dsn) as conn:
        newest = conn.execute(
            """
            select distinct on (resource_id) resource_id, sha256, landing_key, run_at
            from raw.fetches
            where outcome <> 'failed'
            order by resource_id, run_at desc
            """
        ).fetchall()
    for resource_id, sha256, landing_key, run_at in newest:
        landed = {"resource_id": resource_id, "sha256": sha256, "landing_key": landing_key}
        load(settings, run_at, landed)
    return len(newest)


if __name__ == "__main__":  # python -m ingestion.steps
    logging.basicConfig(level=logging.INFO)
    print(rebuild_raw(Settings.from_env()), "files loaded from the landing zone")
