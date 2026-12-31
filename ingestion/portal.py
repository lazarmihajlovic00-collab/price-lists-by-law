"""Finds the published price lists through the API of the national open data portal."""

import os
import re
from collections.abc import Iterator

from ingestion.http import get

# demo/portal.py imitates this API with invented retailers.
URL = os.environ.get("PORTAL_URL") or "https://data.gov.rs/api/1/datasets/"

# Every price list carries the tag "cene" (prices), but so do about 50 other datasets, such as web
# shops and utility fees. The title or the description has to mention the rulebook.
TAG = "cene"
RULEBOOK = re.compile(r"правилник|pravilnik", re.IGNORECASE)
PRICE_LIST = re.compile(r"ценовни|cenovni|aktivne cene", re.IGNORECASE)


def _pages(tag: str) -> Iterator[dict]:
    params = {"tag": tag, "page_size": 100, "page": 1}
    while True:
        response = get(URL, params=params)
        response.raise_for_status()
        body = response.json()
        yield from body["data"]
        if not body.get("next_page"):
            return
        params["page"] += 1


def is_rulebook_price_list(dataset: dict) -> bool:
    text = f"{dataset['title']} {dataset.get('description') or ''}"
    return bool(RULEBOOK.search(text) and PRICE_LIST.search(dataset["title"]))


def find_price_lists(pages=_pages) -> list[dict]:
    """One dictionary per CSV file, sorted, so that repeated runs give the same order."""
    datasets = {}
    for dataset in pages(TAG):
        if dataset.get("organization") and is_rulebook_price_list(dataset):
            datasets[dataset["id"]] = dataset  # by id, because a page can shift between requests
    return sorted(
        (
            {
                "resource_id": resource["id"],
                "dataset_id": dataset["id"],
                "publisher": dataset["organization"]["name"].strip(),
                "title": resource["title"].strip(),
                "url": resource["url"],
            }
            for dataset in datasets.values()
            for resource in dataset["resources"]
            if (resource.get("format") or "").lower() == "csv"
        ),
        key=lambda item: (item["publisher"], item["resource_id"]),
    )
