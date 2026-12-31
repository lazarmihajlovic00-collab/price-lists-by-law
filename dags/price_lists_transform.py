"""Runs after every ingestion that passed its check: one Airflow task per dbt model."""

import os
from pathlib import Path

import pendulum
from airflow.sdk import Asset, dag
from cosmos import DbtTaskGroup, ExecutionConfig, ProfileConfig, ProjectConfig, RenderConfig
from cosmos.constants import LoadMode, TestBehavior

DBT_PROJECT = Path(os.environ.get("DBT_PROJECT_DIR", "/opt/airflow/dbt"))
DBT_BIN = os.environ.get("DBT_BIN", "/opt/dbt-venv/bin/dbt")


@dag(
    schedule=[Asset("raw_price_rows")],
    start_date=pendulum.datetime(2026, 12, 30, tz="UTC"),
    catchup=False,
    max_active_runs=1,  # two builds of the same tables would collide
    tags=["dbt"],
    doc_md=__doc__,
)
def price_lists_transform():
    DbtTaskGroup(
        group_id="dbt",
        project_config=ProjectConfig(
            dbt_project_path=DBT_PROJECT,
            # Written by `dbt parse` when the image is built, so the scheduler never runs dbt.
            manifest_path=DBT_PROJECT / "target" / "manifest.json",
        ),
        profile_config=ProfileConfig(
            profile_name="price_lists",
            target_name="warehouse",
            profiles_yml_filepath=DBT_PROJECT / "profiles.yml",
        ),
        execution_config=ExecutionConfig(dbt_executable_path=DBT_BIN),
        render_config=RenderConfig(
            load_method=LoadMode.DBT_MANIFEST,
            test_behavior=TestBehavior.AFTER_EACH,
            # A test of two models has to wait for both, so it becomes a task of its own.
            should_detach_multiple_parents_tests=True,
            emit_datasets=False,  # nothing listens to them
        ),
    )


price_lists_transform()
