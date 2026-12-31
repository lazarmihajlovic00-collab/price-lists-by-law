"""Writes to the raw schema. Every function can be repeated with the same result."""

from datetime import datetime
from pathlib import Path

import psycopg

from ingestion.price_file import COLUMNS, PriceFile, fingerprints

DDL = Path(__file__).parents[1] / "sql" / "raw_tables.sql"


def create_raw_tables(conn: psycopg.Connection) -> None:
    conn.execute(DDL.read_text())


def save_resources(conn: psycopg.Connection, run_at: datetime, resources: list[dict]) -> None:
    with conn.cursor() as cursor:
        cursor.executemany(
            """
            insert into raw.resources (run_at, resource_id, dataset_id, publisher, title, url)
            values (%(run_at)s, %(resource_id)s, %(dataset_id)s, %(publisher)s, %(title)s, %(url)s)
            on conflict (run_at, resource_id) do nothing
            """,
            [resource | {"run_at": run_at} for resource in resources],
        )


def previous_fetch(conn: psycopg.Connection, resource_id: str, run_at: datetime) -> dict:
    """The last good download before this run whose content is really in the database."""
    row = conn.execute(
        """
        select f.sha256, f.etag, f.last_modified, f.landing_key
        from raw.fetches as f
        inner join raw.files using (resource_id, sha256)
        where f.resource_id = %s and f.run_at < %s and f.outcome <> 'failed'
        order by f.run_at desc
        limit 1
        """,
        (resource_id, run_at),
    ).fetchone()
    return dict(
        zip(("sha256", "etag", "last_modified", "landing_key"), row or (None,) * 4, strict=True)
    )


def save_fetch(conn: psycopg.Connection, run_at: datetime, resource_id: str, **values) -> None:
    fields = ("outcome", "detail", "sha256", "bytes", "etag", "last_modified", "landing_key")
    conn.execute(
        f"""
        insert into raw.fetches (run_at, resource_id, {", ".join(fields)})
        values (%s, %s, {", ".join(["%s"] * len(fields))})
        on conflict (run_at, resource_id) do update
            set {", ".join(f"{name} = excluded.{name}" for name in fields)}
        """,
        (run_at, resource_id, *(values.get(name) for name in fields)),
    )


def save_file(
    conn: psycopg.Connection,
    resource_id: str,
    sha256: str,
    landing_key: str,
    seen_at: datetime,
    parsed: PriceFile | None,
    problem: str | None = None,
) -> None:
    """Replaces the rows of a file in one transaction, so a crash leaves the previous version.

    When the new content is not a price list, the previous rows stay as well.
    """
    with conn.transaction():
        conn.execute(
            """
            insert into raw.files (
                resource_id, sha256, landing_key, first_seen_at, is_price_list, problem, encoding,
                delimiter, header, header_is_standard, nul_characters, row_count, malformed_count
            )
            values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            on conflict (resource_id, sha256) do update
                -- The parser may have learned to read a file that it refused before.
                set is_price_list = excluded.is_price_list,
                    problem = excluded.problem,
                    encoding = excluded.encoding,
                    delimiter = excluded.delimiter,
                    header = excluded.header,
                    header_is_standard = excluded.header_is_standard,
                    nul_characters = excluded.nul_characters,
                    row_count = excluded.row_count,
                    malformed_count = excluded.malformed_count,
                    loaded_at = now()
            """,
            (
                resource_id,
                sha256,
                landing_key,
                seen_at,
                parsed is not None,
                problem,
                *(
                    (
                        parsed.encoding,
                        parsed.delimiter,
                        parsed.header,
                        parsed.header_is_standard,
                        parsed.nul_characters,
                        len(parsed.rows),
                        len(parsed.malformed),
                    )
                    if parsed
                    else (None,) * 7
                ),
            ),
        )
        if parsed is None:
            return
        for table in ("price_rows", "malformed_rows"):
            conn.execute(f"delete from raw.{table} where resource_id = %s", (resource_id,))
        with conn.cursor() as cursor:
            names = ", ".join(["resource_id", "sha256", "row_number", *COLUMNS])
            with cursor.copy(f"copy raw.price_rows ({names}) from stdin") as copy:
                for row_number, values in parsed.rows:
                    copy.write_row((resource_id, sha256, row_number, *values))
            cursor.executemany(
                "insert into raw.malformed_rows values (%s, %s, %s, %s, %s)",
                [(resource_id, sha256, *bad) for bad in parsed.malformed],
            )
            cursor.executemany(
                """
                insert into raw.list_fingerprints
                values (%s, %s, %s, %s, %s, %s, %s, %s)
                on conflict do nothing
                """,
                [
                    (resource_id, sha256, *fingerprint, seen_at)
                    for fingerprint in fingerprints(parsed.rows)
                ],
            )
