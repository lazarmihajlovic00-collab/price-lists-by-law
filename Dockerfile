FROM apache/airflow:3.4.1-python3.12

USER root
# dbt gets its own environment, because its dependencies clash with those of Airflow.
RUN python -m venv /opt/dbt-venv && chown -R airflow:0 /opt/dbt-venv

USER airflow
COPY requirements-dbt.txt requirements-airflow.txt /tmp/
RUN /opt/dbt-venv/bin/pip install --no-cache-dir -r /tmp/requirements-dbt.txt \
    && pip install --no-cache-dir -r /tmp/requirements-airflow.txt

COPY --chown=airflow:0 ingestion /opt/airflow/ingestion
COPY --chown=airflow:0 sql /opt/airflow/sql
COPY --chown=airflow:0 dags /opt/airflow/dags
COPY --chown=airflow:0 demo /opt/airflow/demo
COPY --chown=airflow:0 dbt /opt/airflow/dbt
# Writes target/manifest.json, which Airflow reads to draw one task per model. Needs no database.
RUN cd /opt/airflow/dbt && /opt/dbt-venv/bin/dbt parse --profiles-dir .
