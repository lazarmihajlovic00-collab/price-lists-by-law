"""One ingestion run without Airflow, for a quick test: python -m demo.ingest"""

from datetime import UTC, datetime

from ingestion import http, steps
from ingestion.settings import Settings

settings, run_at = Settings.from_env(), datetime.now(UTC)
for resource in steps.discover(settings, run_at):
    try:
        landed = steps.fetch(settings, run_at, resource)
        print(resource["resource_id"], steps.load(settings, run_at, landed) if landed else "same")
    except (http.SourceUnavailable, steps.DownloadFailed) as error:
        print(resource["resource_id"], error)
print(steps.check_run(settings, run_at))
