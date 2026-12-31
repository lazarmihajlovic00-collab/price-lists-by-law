"""Every day at noon: find the price lists on the portal, download what changed, load it."""

import os

import pendulum
from airflow.exceptions import AirflowSkipException
from airflow.sdk import Asset, dag, get_current_context, task, task_group

from ingestion import steps
from ingestion.settings import Settings

RAW_PRICES = Asset("raw_price_rows")


def run_at():
    return get_current_context()["dag_run"].run_after


@dag(
    dag_id="price_lists_ingest",
    # Most retailers publish between 03:00 and 09:00 UTC.
    schedule=os.environ.get("INGEST_SCHEDULE") or "0 12 * * *",
    start_date=pendulum.datetime(2026, 12, 30, tz="UTC"),
    catchup=False,  # a file always shows today, a past day cannot be downloaded any more
    max_active_runs=1,
    tags=["ingestion"],
    doc_md=__doc__,
)
def price_lists_ingest():
    @task
    def discover() -> list[dict]:
        return steps.discover(Settings.from_env(), run_at())

    @task_group
    def price_list(resource: dict):
        """One copy of this group per retailer, so a failed download only stops its own load."""

        @task(max_active_tis_per_dagrun=6, map_index_template="{{ publisher }}")
        def fetch(resource: dict) -> dict:
            get_current_context()["publisher"] = resource["publisher"]
            landed = steps.fetch(Settings.from_env(), run_at(), resource)
            if landed is None:
                raise AirflowSkipException("the file has not changed")
            return landed

        @task(max_active_tis_per_dagrun=4)
        def load(landed: dict) -> int:
            return steps.load(Settings.from_env(), run_at(), landed)

        load(fetch(resource))

    # The asset starts dbt. It is only updated when enough files arrived.
    @task(trigger_rule="all_done", outlets=[RAW_PRICES], retries=0)
    def check_run() -> dict:
        return steps.check_run(Settings.from_env(), run_at())

    price_list.expand(resource=discover()) >> check_run()


price_lists_ingest()
