"""Transactional jadvallar — kunlik incremental + backfill (idempotent).

Airflow `data_interval_start`/`data_interval_end`'ni date-filter sifatida ishlatadi.
`catchup=True` + `max_active_runs=1` — backfill kunma-kun, rate-limit hurmati bilan.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator

from smartup.client import fetch_transactional_window
from smartup.config import TRANSACTIONAL_ENDPOINTS, get_endpoint
from smartup.load import delete_window_and_insert, get_engine, land_raw
from smartup.transform import transform_generic, transform_orders
from smartup.utils import get_logger, parse_date_ddmmyyyy

log = get_logger("smartup_transactional_dag")

DEFAULT_ARGS = {
    "owner": "data-eng",
    "retries": 3,
    "retry_delay": timedelta(minutes=2),
    "retry_exponential_backoff": True,
    "max_retry_delay": timedelta(minutes=30),
}

_BACKFILL_START = parse_date_ddmmyyyy(
    os.getenv("BACKFILL_START_DATE", "01.01.2024")
)


def _run_window(endpoint_name: str, data_interval_start, data_interval_end):
    ep = get_endpoint(endpoint_name)
    begin = data_interval_start.date()
    end = (data_interval_end - timedelta(seconds=1)).date()

    records = fetch_transactional_window(ep, begin, end)
    engine = get_engine()
    land_raw(engine, ep.name, records)

    if ep.name == "orders":
        df = transform_orders(records)
    else:
        df = transform_generic(records, ep)

    n = delete_window_and_insert(
        engine, df, "mart", ep.table(),
        date_column=ep.date_field, begin=begin, end=end,
    )
    log.info("%s [%s..%s]: %d rows", ep.name, begin, end, n)


with DAG(
    dag_id="smartup_transactional_dag",
    description="Smartup transactional jadvallarni kunlik incremental yangilaydi",
    schedule="0 3 * * *",
    start_date=datetime(_BACKFILL_START.year, _BACKFILL_START.month, _BACKFILL_START.day),
    catchup=True,
    max_active_runs=1,
    default_args=DEFAULT_ARGS,
    tags=["smartup", "transactional"],
) as dag:

    for ep in TRANSACTIONAL_ENDPOINTS:
        PythonOperator(
            task_id=f"window_{ep.name}",
            python_callable=_run_window,
            op_kwargs={
                "endpoint_name": ep.name,
                "data_interval_start": "{{ data_interval_start }}",
                "data_interval_end": "{{ data_interval_end }}",
            },
        )
