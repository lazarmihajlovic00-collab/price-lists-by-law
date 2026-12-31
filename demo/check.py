"""Checks the warehouse after the demo. The expected numbers follow from demo/portal.py.

python demo/check.py 1     after the first day
python demo/check.py 2     after the second day
"""

import os
import sys

import psycopg

# question, SQL, answer after day 1, answer after day 2
CHECKS = [
    (
        "downloads by outcome in the last run",
        """select outcome, count(*)::int from raw.fetches
           where run_at = (select max(run_at) from raw.fetches) group by 1 order by 1""",
        [("new", 10)],
        # zeta is down and iota has nothing new. The HTML page of delta counts as a new file.
        [("failed", 1), ("new", 8), ("unchanged", 1)],
    ),
    (
        "files that are not price lists",
        "select count(*)::int from raw.files where not is_price_list",
        [(0,)],
        [(1,)],
    ),
    (
        "prices of the two broken retailers are still there",
        """select count(*)::int from raw.price_rows
           where resource_id in ('delta-file', 'zeta-file')""",
        [(80,)],
        [(80,)],
    ),
    (
        "chains that only copy the shelf price into the unit price",
        """select chain_id from marts.mart_chain_scorecard
           where unit_price_verdict = 'copy of the shelf price'""",
        [("beta",)],
        [("beta",)],
    ),
    (
        "rows in quarantine",
        "select quarantine_reason, count(*)::int from marts.fct_quarantined_rows group by 1",
        [("no price", 5)],
        [("no price", 5)],
    ),
    (
        "rewritten monthly snapshots",
        "select chain_id, list_date from marts.fct_snapshot_changes",
        [],
        [("beta", "01-11-2026")],
    ),
    (
        "history of yogurt in the first shop",
        """select regular_price::float, seen_from::text, is_current from marts.fct_price_history
           where chain_id = 'alfa' and barcode = '8600000000011' order by seen_from""",
        [(100.0, "2026-09-01", False), (110.0, "2026-10-01", True)],
        [(100.0, "2026-09-01", False), (110.0, "2026-10-01", True)],
    ),
    (
        "price periods of coffee in the first shop",
        """select count(*)::int from marts.fct_price_history
           where chain_id = 'alfa' and barcode = '8600000000035'""",
        [(1,)],
        [(2,)],
    ),
    (
        "products that can be compared in at least five chains",
        "select count(*)::int from marts.mart_price_comparison",
        [(8,)],
        [(8,)],
    ),
]


def main(day: int) -> int:
    failed = 0
    with psycopg.connect(os.environ["WAREHOUSE_DSN"]) as conn:
        for question, sql, *expected in CHECKS:
            found = conn.execute(sql).fetchall()
            ok = found == expected[day - 1]
            failed += not ok
            print(
                "ok  " if ok else "FAIL", question, "" if ok else f"{found} <> {expected[day - 1]}"
            )
    return failed


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1])))
