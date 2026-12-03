"""Airflow DAG: run the orders pipeline every morning.

Each step is its own task so a failure is easy to spot and retry
(for example, if the FX API is down, only `extract_fx` is retried).
Set ORDERS_PIPELINE_HOME to the folder where this repo is cloned.
"""
import os
from datetime import datetime, timedelta

from airflow import DAG
try:  # Airflow 3
    from airflow.providers.standard.operators.bash import BashOperator
except ImportError:  # Airflow 2
    from airflow.operators.bash import BashOperator

REPO = os.environ.get("ORDERS_PIPELINE_HOME", "/opt/airflow/orders-elt-pipeline")

default_args = {
    "owner": "data-eng",
    "retries": 2,
    "retry_delay": timedelta(minutes=10),
}

with DAG(
    dag_id="orders_daily",
    description="Load daily order files, convert to USD, build reporting tables",
    start_date=datetime(2026, 11, 1),
    schedule="0 6 * * *",  # 6 AM every day
    catchup=False,
    default_args=default_args,
    tags=["orders", "dbt"],
) as dag:
    extract_fx = BashOperator(
        task_id="extract_fx",
        bash_command=f"cd {REPO} && python -m pipeline.run --step extract",
    )
    load_raw = BashOperator(
        task_id="load_raw",
        bash_command=f"cd {REPO} && python -m pipeline.run --step load",
    )
    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=f"cd {REPO} && python -m pipeline.run --step transform",
    )

    extract_fx >> load_raw >> dbt_build
