"""HTTP GET with retries, shared by the portal client and the file download."""

import logging
import time

import requests

log = logging.getLogger(__name__)

USER_AGENT = "price-lists-by-law/0.1"
RETRY_STATUS = {429, 500, 502, 503, 504}


class SourceUnavailable(RuntimeError):
    """The source kept failing after all attempts."""


def get(
    url: str,
    params: dict | None = None,
    headers: dict | None = None,
    session: requests.Session | None = None,
    attempts: int = 4,
    timeout: float = 90,
    sleep=time.sleep,
) -> requests.Response:
    """Returns any answer that is not worth retrying, also 304 and 404. The caller decides."""
    session = session or requests.Session()
    last_error = ""
    for attempt in range(attempts):
        wait = 2.0 * 2**attempt
        try:
            response = session.get(
                url,
                params=params,
                headers={"User-Agent": USER_AGENT} | (headers or {}),
                timeout=timeout,
            )
        except (requests.ConnectionError, requests.Timeout) as error:
            last_error = type(error).__name__
        else:
            if response.status_code not in RETRY_STATUS:
                return response
            last_error = f"HTTP {response.status_code}"
            retry_after = response.headers.get("Retry-After", "")
            if retry_after.isdigit():
                wait = max(wait, float(retry_after))
        if attempt < attempts - 1:
            log.warning("%s from %s, next attempt in %.0f s", last_error, url, wait)
            sleep(wait)
    raise SourceUnavailable(f"{last_error} after {attempts} attempts: {url}")
