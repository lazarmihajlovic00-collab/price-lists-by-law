#!/usr/bin/env bash
# The whole stack in Docker with invented retailers: two days, the second one with failures.
# Uses its own compose project, so it never touches the database with real prices.
set -euo pipefail
cd "$(dirname "$0")/.."

export COMPOSE_PROJECT_NAME=price-lists-demo
export PORTAL_URL=http://demo-portal:8099/api/ RETRY_DELAY_SECONDS=5
export POSTGRES_PASSWORD=demo-password LANDING_S3_ACCESS_KEY=demo-key LANDING_S3_SECRET_KEY=demo-secret
export AIRFLOW_JWT_SECRET=demo-only-secret-demo-only-secret-demo-only-secret-demo-only-secret

airflow() { docker compose exec -T airflow-scheduler airflow "$@" 2>/dev/null; }

successful_runs() {
    airflow dags list-runs "$1" --state success -o json | python3 -c '
import json, sys
print(len(json.loads(sys.stdin.read().strip().splitlines()[-1] or "[]")))' 2>/dev/null || echo 0
}

wait_for_dbt() {
    for _ in $(seq 120); do
        [ "$(successful_runs price_lists_transform)" -ge "$1" ] && return
        sleep 5
    done
    echo "price_lists_transform did not finish" >&2
    airflow dags list-runs price_lists_transform >&2
    return 1
}

docker compose --profile demo up -d --wait --quiet-pull
until airflow dags list | grep -q price_lists_transform; do sleep 3; done
airflow dags unpause price_lists_transform >/dev/null
airflow dags unpause price_lists_ingest >/dev/null

for day in 1 2; do
    curl --silent --fail "http://localhost:8099/day/$day"
    # Day 1 is the scheduled run, which starts as soon as the DAG is not paused.
    if [ "$day" = 2 ]; then airflow dags trigger price_lists_ingest >/dev/null; fi
    wait_for_dbt "$day" # nobody triggers it: Airflow starts it when the asset is updated
    docker compose exec -T airflow-scheduler python /opt/airflow/demo/check.py "$day"
done
echo "Open http://localhost:8080 or stop with: COMPOSE_PROJECT_NAME=$COMPOSE_PROJECT_NAME docker compose --profile demo down -v"
