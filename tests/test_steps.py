"""The ingestion steps against a real PostgreSQL and an S3 server in memory."""

import psycopg
import pytest
import requests

from ingestion import http, steps

from .test_price_file import ROW, content


def response(status=200, body=b"", **headers):
    result = requests.Response()
    result.status_code, result._content = status, body
    result.headers.update({name.replace("_", "-"): value for name, value in headers.items()})
    return result


class Server:
    """Gives the prepared answers one by one and remembers the request headers."""

    def __init__(self, *answers):
        self.answers, self.seen = list(answers), []

    def __call__(self, url, headers):
        self.seen.append(headers)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def ingest(settings, run_at, resource, server):
    landed = steps.fetch(settings, run_at, resource, get=server)
    return steps.load(settings, run_at, landed) if landed else None


def test_unchanged_file_is_not_loaded_again(settings, query, day, discover):
    server = Server(
        response(body=content(ROW), ETag='"v1"'),
        response(status=304),
        response(body=content(ROW)),  # a server that ignores If-None-Match
    )
    [shop] = discover(day(1), "a")
    assert ingest(settings, day(1), shop, server) == 1
    assert ingest(settings, day(2), shop, server) is None
    assert ingest(settings, day(3), shop, server) is None
    assert server.seen[0] == {}
    assert server.seen[1] == {"If-None-Match": '"v1"'}
    assert query("select outcome from raw.fetches order by run_at") == [
        ("new",),
        ("unchanged",),
        ("unchanged",),
    ]


def test_new_version_replaces_the_old_rows(settings, query, day, discover):
    server = Server(response(body=content(ROW, ROW)), response(body=content(ROW)))
    [shop] = discover(day(1), "a")
    ingest(settings, day(1), shop, server)
    ingest(settings, day(2), shop, server)
    assert query("select count(*), count(distinct sha256) from raw.price_rows") == [(1, 1)]
    assert query("select count(*) from raw.files") == [(2,)]


def test_repeating_a_load_changes_nothing(settings, query, day, discover):
    [shop] = discover(day(1), "a")
    landed = steps.fetch(settings, day(1), shop, get=Server(response(body=content(ROW, "bad"))))
    for _ in range(2):
        steps.load(settings, day(1), landed)
    assert query(
        "select (select count(*) from raw.price_rows), (select count(*) from raw.malformed_rows)"
    ) == [(1, 1)]


def test_file_that_was_not_loaded_is_downloaded_again(settings, day, discover):
    [shop] = discover(day(1), "a")
    steps.fetch(settings, day(1), shop, get=Server(response(body=content(ROW), ETag='"v1"')))
    # The load of day 1 never ran. Day 2 must not send the ETag, or the file would be lost.
    server = Server(response(body=content(ROW), ETag='"v1"'))
    assert ingest(settings, day(2), shop, server) == 1
    assert server.seen == [{}]


def test_error_page_does_not_remove_the_last_good_prices(settings, query, day, discover):
    server = Server(response(body=content(ROW)), response(body=b"<html>maintenance</html>"))
    [shop] = discover(day(1), "a")
    ingest(settings, day(1), shop, server)
    assert ingest(settings, day(2), shop, server) == 0
    assert query("select count(*) from raw.price_rows") == [(1,)]
    assert query("select is_price_list from raw.files order by first_seen_at") == [
        (True,),
        (False,),
    ]


def test_crash_during_a_load_keeps_the_previous_version(
    settings, query, day, discover, monkeypatch
):
    [shop] = discover(day(1), "a")
    ingest(settings, day(1), shop, Server(response(body=content(ROW, ROW))))
    landed = steps.fetch(settings, day(2), shop, get=Server(response(body=content(ROW))))
    monkeypatch.setattr(steps.warehouse, "fingerprints", lambda rows: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        steps.load(settings, day(2), landed)
    assert query("select count(*) from raw.price_rows") == [(2,)]
    assert query("select count(*) from raw.files") == [(1,)]


def test_changed_monthly_snapshot_leaves_two_fingerprints(settings, query, day, discover):
    changed = ROW.replace("159.99;159.99", "149.99;159.99")
    server = Server(response(body=content(ROW)), response(body=content(changed)))
    [shop] = discover(day(1), "a")
    ingest(settings, day(1), shop, server)
    ingest(settings, day(2), shop, server)
    assert query(
        "select list_date, count(distinct fingerprint) from raw.list_fingerprints group by 1"
    ) == [("01-12-2026", 2)]


def test_one_broken_server_is_tolerated_but_not_many(settings, day, discover):
    shops = discover(day(1), "a", "b", "c", "d", "e")
    for shop in shops[:4]:
        ingest(settings, day(1), shop, Server(response(body=content(ROW))))
    with pytest.raises(steps.DownloadFailed, match="404"):
        steps.fetch(settings, day(1), shops[4], get=Server(response(status=404)))
    assert steps.check_run(settings, day(1)) == {"listed": 5, "usable": 4, "new": 4}

    # Four of five again, but one of them sends an error page: that is not a usable file.
    discover(day(2), "a", "b", "c", "d", "e")
    for shop in shops[:3]:
        ingest(settings, day(2), shop, Server(response(body=content(ROW))))
    ingest(settings, day(2), shops[3], Server(response(body=b"<html>maintenance</html>")))
    with pytest.raises(steps.TooFewFiles, match="3 of 5"):
        steps.check_run(settings, day(2))

    discover(day(3), "a", "b", "c", "d", "e")
    with pytest.raises(http.SourceUnavailable):
        steps.fetch(settings, day(3), shops[0], get=Server(http.SourceUnavailable("timeout")))
    with pytest.raises(steps.TooFewFiles, match="0 of 5"):
        steps.check_run(settings, day(3))


def test_raw_can_be_rebuilt_from_the_landing_zone(settings, query, day, discover):
    server = Server(response(body=content(ROW)), response(body=content(ROW, ROW)))
    [shop] = discover(day(1), "a")
    ingest(settings, day(1), shop, server)
    ingest(settings, day(2), shop, server)
    with psycopg.connect(settings.warehouse_dsn) as conn:
        conn.execute("truncate raw.price_rows, raw.files, raw.list_fingerprints")
    assert steps.rebuild_raw(settings) == 1
    assert query("select count(*) from raw.price_rows") == [(2,)]


def test_empty_portal_answer_is_an_error(settings, day):
    with pytest.raises(steps.TooFewFiles, match="no price lists"):
        steps.discover(settings, day(1), find=list)


class Session:
    def __init__(self, *answers):
        self.answers = list(answers)

    def get(self, *args, **kwargs):
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def test_retries_follow_retry_after():
    waits = []
    session = Session(response(429, Retry_After="30"), requests.Timeout(), response(200))
    assert http.get("https://x.test", session=session, sleep=waits.append).status_code == 200
    assert waits == [30, 4]


def test_missing_file_is_not_retried():
    assert http.get("https://x.test", session=Session(response(404))).status_code == 404
