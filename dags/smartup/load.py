"""PostgreSQL load — idempotent yozish (full-reload yoki upsert/delete-insert)."""

from __future__ import annotations

import json
import os
from datetime import date, datetime
from typing import Iterable

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from .utils import fmt_date_ddmmyyyy, get_logger

log = get_logger(__name__)


def get_engine() -> Engine:
    url = os.getenv("TARGET_DB_URL")
    if not url:
        raise RuntimeError("TARGET_DB_URL .env'da o'rnatilmagan")
    return create_engine(url, pool_pre_ping=True, future=False)


# --- raw layer -------------------------------------------------------------

def land_raw(
    engine: Engine,
    endpoint_name: str,
    records: list[dict] | dict,
) -> int:
    """JSON javobni `raw.<endpoint_name>`'ga `_extracted_at` bilan land qiladi.

    Jadval ddl.sql'da yaratilgan (payload JSONB, _extracted_at TIMESTAMP).
    """
    if isinstance(records, dict):
        records = [records]
    if not records:
        return 0
    now = datetime.utcnow()
    with engine.begin() as conn:
        conn.execute(
            text(f"""
                INSERT INTO raw.{endpoint_name} (payload, _extracted_at)
                VALUES (CAST(:p AS JSONB), :t)
            """),
            [{"p": json.dumps(rec, ensure_ascii=False, default=str), "t": now}
             for rec in records],
        )
    return len(records)


# --- mart layer ------------------------------------------------------------

def _qualify(schema: str, table: str) -> str:
    return f'"{schema}"."{table}"'


def truncate_and_insert(
    engine: Engine,
    df: pd.DataFrame,
    schema: str,
    table: str,
) -> int:
    """Reference (full reload) — bitta transaction'da TRUNCATE + INSERT."""
    if df.empty:
        log.warning("truncate_and_insert: %s.%s — bo'sh DataFrame, faqat truncate", schema, table)
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE TABLE {_qualify(schema, table)}"))
        if not df.empty:
            df.to_sql(
                table, conn, schema=schema,
                if_exists="append", index=False,
                method="multi", chunksize=1000,
            )
    return len(df)


def upsert(
    engine: Engine,
    df: pd.DataFrame,
    schema: str,
    table: str,
    pk: Iterable[str],
) -> int:
    """INSERT ... ON CONFLICT (pk) DO UPDATE (idempotent)."""
    if df.empty:
        return 0
    pk_list = list(pk)
    cols = list(df.columns)
    quoted_cols = ", ".join(f'"{c}"' for c in cols)
    placeholders = ", ".join(f":{c}" for c in cols)
    update_cols = [c for c in cols if c not in pk_list]
    set_clause = ", ".join(f'"{c}" = EXCLUDED."{c}"' for c in update_cols)
    pk_clause = ", ".join(f'"{c}"' for c in pk_list)

    sql = (
        f"INSERT INTO {_qualify(schema, table)} ({quoted_cols}) "
        f"VALUES ({placeholders}) "
        f"ON CONFLICT ({pk_clause}) "
    )
    sql += "DO UPDATE SET " + set_clause if update_cols else "DO NOTHING"

    payload = df.where(pd.notnull(df), None).to_dict(orient="records")
    with engine.begin() as conn:
        conn.execute(text(sql), payload)
    return len(payload)


def delete_window_and_insert(
    engine: Engine,
    df: pd.DataFrame,
    schema: str,
    table: str,
    date_column: str,
    begin: date | datetime,
    end: date | datetime,
) -> int:
    """Transactional idempotency: oyna ichidagi yozuvlarni o'chir + insert."""
    with engine.begin() as conn:
        conn.execute(
            text(
                f'DELETE FROM {_qualify(schema, table)} '
                f'WHERE "{date_column}" >= :b AND "{date_column}" < :e_excl'
            ),
            {
                "b": begin,
                "e_excl": (end if isinstance(end, datetime) else
                           datetime.combine(end, datetime.min.time())).replace(hour=23, minute=59, second=59),
            },
        )
        if not df.empty:
            df.to_sql(
                table, conn, schema=schema,
                if_exists="append", index=False,
                method="multi", chunksize=1000,
            )
    return len(df)
