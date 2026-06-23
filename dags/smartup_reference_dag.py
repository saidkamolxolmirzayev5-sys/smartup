"""Reference jadvallar — kunlik FULL reload (extract → transform → load).

Tasklar registry'dan dinamik generatsiya qilinadi.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator

from smartup.client import fetch
from smartup.config import REFERENCE_ENDPOINTS, NESTED_ENDPOINTS, Endpoint
from smartup.load import (
    get_engine, land_raw, truncate_and_insert,
)
from smartup.transform import (
    transform_contracts, transform_generic, transform_product_price,
    transform_products,
)
from smartup.utils import get_logger

log = get_logger("smartup_reference_dag")

DEFAULT_ARGS = {
    "owner": "data-eng",
    "retries": 3,
    "retry_delay": timedelta(minutes=2),
    "retry_exponential_backoff": True,
    "max_retry_delay": timedelta(minutes=20),
}


def _run_simple_reference(endpoint_name: str):
    from smartup.config import get_endpoint
    ep = get_endpoint(endpoint_name)
    records = fetch(ep)
    engine = get_engine()
    land_raw(engine, ep.name, records)

    if ep.name == "products":
        df = transform_products(records)
    elif ep.name == "contracts":
        df = transform_contracts(records)
    else:
        df = transform_generic(records, ep)

    n = truncate_and_insert(engine, df, "mart", ep.table())
    log.info("%s: %d rows -> mart.%s", ep.name, n, ep.table())


def _run_product_price():
    from smartup.config import get_endpoint
    ep = get_endpoint("product_price")
    records = fetch(ep)
    engine = get_engine()
    land_raw(engine, "product_price", records)
    parent_df, child_df = transform_product_price(records)
    truncate_and_insert(engine, parent_df, "mart", "inventory_prices")
    truncate_and_insert(engine, child_df, "mart", "inventory_price_detail")
    log.info("product_price: parent=%d child=%d", len(parent_df), len(child_df))


with DAG(
    dag_id="smartup_reference_dag",
    description="Smartup reference jadvallarni kunlik FULL reload qiladi",
    schedule="0 2 * * *",
    start_date=datetime(2024, 1, 1),
    catchup=False,
    max_active_runs=1,
    default_args=DEFAULT_ARGS,
    tags=["smartup", "reference"],
) as dag:

    for ep in REFERENCE_ENDPOINTS:
        PythonOperator(
            task_id=f"reload_{ep.name}",
            python_callable=_run_simple_reference,
            op_args=[ep.name],
        )

    for ep in NESTED_ENDPOINTS:
        if ep.name == "product_price":
            PythonOperator(
                task_id="reload_product_price",
                python_callable=_run_product_price,
            )
