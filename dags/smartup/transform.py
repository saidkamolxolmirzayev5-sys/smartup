"""Tozalash funksiyalari — sof (pure), test'ga oson.

5-bo'limdagi 5 ta jadval uchun aniq mart sxemalari shu yerda implement qilinadi.
Qolgan endpointlar uchun generic transform (drop nested + dedup).
"""

from __future__ import annotations

from typing import Iterable

import pandas as pd

from .config import Endpoint


# 5.1 mart.products ustun tartibi (qat'iy)
PRODUCTS_COLUMNS: tuple[str, ...] = (
    "product_id", "code", "name", "short_name",
    "weight_netto", "weight_brutto", "litr",
    "box_type_code", "box_quant",
    "producer_code", "measure_code", "order_no",
    "article_code", "barcodes", "gtin", "ikpu", "tnved",
    "marking_group_code",
)

# 5.4 mart.orders ustun tartibi (51 ta)
ORDERS_COLUMNS: tuple[str, ...] = (
    "filial_code", "external_id", "deal_id", "invoice_external_id", "subfilial_code",
    "deal_time", "delivery_number", "delivery_date", "booked_date", "total_amount",
    "room_id", "room_code", "room_name", "robot_code", "lap_code",
    "sales_manager_id", "sales_manager_code", "sales_manager_name",
    "expeditor_id", "expeditor_code", "expeditor_name",
    "person_id", "person_code", "person_name", "person_local_code",
    "person_latitude", "person_longitude", "person_tin",
    "currency_code", "owner_person_code", "manager_code", "van_code",
    "contract_code", "contract_number", "invoice_number", "payment_type_code",
    "deal_margin_kind", "deal_margin_value", "visit_payment_type_code",
    "note", "deal_note", "status", "with_marking", "self_shipment",
    "delivery_address_short", "delivery_address_full", "marking_attaching_method",
    "visit_id", "total_weight_netto", "total_weight_brutto", "total_litre",
)

# 5.5 mart.contracts
CONTRACTS_COLUMNS: tuple[str, ...] = (
    "contract_id", "filial_code", "code", "contract_date", "contract_number",
    "name", "person_code", "currency_code", "expiry_date", "note",
    "initial_amount", "initial_expiry_date", "state", "is_main",
)

INVENTORY_PRICES_COLUMNS: tuple[str, ...] = ("inventory_code", "inventory_barcode")
INVENTORY_PRICE_DETAIL_COLUMNS: tuple[str, ...] = (
    "inventory_code", "price_type_code", "card_code", "price",
)


# --- helpers ---------------------------------------------------------------

def _to_dt(s: pd.Series, fmt: str) -> pd.Series:
    return pd.to_datetime(s, format=fmt, errors="coerce")


def _flatten_barcodes(v) -> str | None:
    if v is None:
        return None
    if isinstance(v, list):
        if not v:
            return None
        # massiv elementlari dict bo'lishi mumkin (masalan {"barcode": "..."})
        out = []
        for item in v:
            if isinstance(item, dict):
                out.append(str(item.get("barcode") or item.get("code") or ""))
            else:
                out.append(str(item))
        out = [x for x in out if x]
        return ",".join(out) if out else None
    return str(v)


def _ensure_columns(df: pd.DataFrame, cols: Iterable[str]) -> pd.DataFrame:
    """Yetishmagan ustunlarni None bilan to'ldir va qat'iy tartibda qaytar."""
    for c in cols:
        if c not in df.columns:
            df[c] = None
    return df[list(cols)]


def _normalize_nulls(df: pd.DataFrame) -> pd.DataFrame:
    """Bo'sh string'larni None'ga aylantir, NaN'larni saqla (DB'da NULL bo'ladi)."""
    obj_cols = df.select_dtypes(include=["object"]).columns
    for c in obj_cols:
        df[c] = df[c].where(df[c] != "", None)
    return df


def _dedup(df: pd.DataFrame, pk: Iterable[str]) -> pd.DataFrame:
    pk_list = [c for c in pk if c in df.columns]
    if not pk_list:
        return df
    return df.drop_duplicates(subset=pk_list, keep="last").reset_index(drop=True)


# --- mart transforms -------------------------------------------------------

def transform_products(records: list[dict]) -> pd.DataFrame:
    df = pd.json_normalize(records)
    df = df.drop(columns=[c for c in ("groups", "inventory_kinds", "sector_codes") if c in df.columns])

    if "barcodes" in df.columns:
        df["barcodes"] = df["barcodes"].map(_flatten_barcodes)

    df = _ensure_columns(df, PRODUCTS_COLUMNS)
    df = _normalize_nulls(df)
    df = _dedup(df, ("product_id",))
    return df


def transform_contracts(records: list[dict]) -> pd.DataFrame:
    df = pd.json_normalize(records)
    df = _ensure_columns(df, CONTRACTS_COLUMNS)

    for c in ("contract_date", "expiry_date", "initial_expiry_date"):
        df[c] = _to_dt(df[c], "%d.%m.%Y").dt.date

    df = _normalize_nulls(df)
    df = _dedup(df, ("contract_id",))
    return df


def transform_orders(records: list[dict]) -> pd.DataFrame:
    df = pd.json_normalize(records)
    df = _ensure_columns(df, ORDERS_COLUMNS)

    df["deal_time"] = _to_dt(df["deal_time"], "%d.%m.%Y %H:%M:%S")
    for c in ("delivery_date", "booked_date"):
        df[c] = _to_dt(df[c], "%d.%m.%Y").dt.date

    df = _normalize_nulls(df)
    df = _dedup(df, ("deal_id",))
    return df


def transform_product_price(records: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """`product_price` nested → (inventory_prices, inventory_price_detail).

    Kutilgan raw struktura (probe'da tasdiqlanadi):
      [{ "inventory_code": "...", "inventory_barcode": "...",
         "prices": [ {"price_type_code": "...", "card_code": "...", "price": ...}, ... ] }]
    """
    parents: list[dict] = []
    children: list[dict] = []

    for rec in records:
        inv_code = rec.get("inventory_code") or rec.get("code")
        parents.append({
            "inventory_code": inv_code,
            "inventory_barcode": rec.get("inventory_barcode") or rec.get("barcode"),
        })
        prices = (
            rec.get("prices")
            or rec.get("price")
            or rec.get("inventory_prices")
            or []
        )
        if not isinstance(prices, list):
            continue
        for p in prices:
            children.append({
                "inventory_code": inv_code,
                "price_type_code": p.get("price_type_code") or p.get("type_code"),
                "card_code": p.get("card_code"),
                "price": p.get("price") or p.get("value"),
            })

    parent_df = pd.DataFrame(parents)
    child_df = pd.DataFrame(children)

    parent_df = _ensure_columns(parent_df, INVENTORY_PRICES_COLUMNS)
    child_df = _ensure_columns(child_df, INVENTORY_PRICE_DETAIL_COLUMNS)

    parent_df = _normalize_nulls(parent_df)
    child_df = _normalize_nulls(child_df)

    parent_df = _dedup(parent_df, INVENTORY_PRICES_COLUMNS[:1])
    child_df = _dedup(child_df, INVENTORY_PRICE_DETAIL_COLUMNS[:3])
    return parent_df, child_df


def transform_generic(records: list[dict], endpoint: Endpoint) -> pd.DataFrame:
    """Excel namunasi bo'lmagan endpointlar uchun zaxira transform.

    - flatten
    - registry.drop_columns'ni tashla
    - dedup PK bo'yicha
    """
    df = pd.json_normalize(records)
    if endpoint.drop_columns:
        df = df.drop(columns=[c for c in endpoint.drop_columns if c in df.columns])
    df = _normalize_nulls(df)
    df = _dedup(df, endpoint.pk)
    return df
