"""Endpoint registry for Smartup ETL.

Har endpoint uchun config-driven konfiguratsiya. 13-bo'lim bo'yicha runtime
probe orqali aniqlanishi kerak bo'lgan maydonlar:
  - response_key  : JSON javobning top-level kaliti
  - begin_date_field / end_date_field : transactional uchun date-filtr nomlari
  - nested children strukturasi
Probe natijalari shu yerga yoziladi.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional


def _default_filials() -> list[str]:
    raw = os.getenv("SMARTUP_DEFAULT_FILIAL_IDS", "86401")
    return [x.strip() for x in raw.split(",") if x.strip()]


DEFAULT_PROJECT_CODE = os.getenv("SMARTUP_DEFAULT_PROJECT_CODE", "trade")


@dataclass
class Endpoint:
    name: str
    url_suffix: str                      # "/b/anor/mxsx/mr/inventory$export"
    kind: str                            # "reference" | "transactional" | "nested_split"
    pk: tuple[str, ...]                  # primary key column(s) in mart
    response_key: Optional[str] = None   # top-level JSON key (probe'da to'ldiriladi)
    project_code: str = DEFAULT_PROJECT_CODE
    filial_ids: list[str] = field(default_factory=_default_filials)
    drop_columns: tuple[str, ...] = ()
    nested_children: tuple[str, ...] = ()  # nested_split uchun

    # transactional uchun
    date_field: Optional[str] = None           # mart'dagi sana ustuni
    begin_date_field: Optional[str] = None     # API parametri (probe'da)
    end_date_field: Optional[str] = None       # API parametri (probe'da)

    # mart jadval nomi (default = name)
    mart_table: Optional[str] = None

    def table(self) -> str:
        return self.mart_table or self.name


# ---------------------------------------------------------------------------
# 4.1 Reference (kunlik FULL reload)
# ---------------------------------------------------------------------------
REFERENCE_ENDPOINTS: list[Endpoint] = [
    Endpoint(
        name="products",
        url_suffix="/b/anor/mxsx/mr/inventory$export",
        kind="reference",
        pk=("product_id",),
        response_key="inventory",  # tasdiqlangan
        project_code="trade",
        drop_columns=("groups", "inventory_kinds", "sector_codes"),
    ),
    Endpoint(
        name="price_type",
        url_suffix="/b/anor/api/v2/mkr/price_type$export",
        kind="reference",
        pk=("code",),
        project_code="anor",
    ),
    Endpoint(
        name="service",
        url_suffix="/b/anor/mxsx/mr/service$export",
        kind="reference",
        pk=("code",),
        project_code="anor",
    ),
    Endpoint(
        name="product_group",
        url_suffix="/b/anor/mxsx/mr/product_group$export",
        kind="reference",
        pk=("code",),
        project_code="anor",
    ),
    Endpoint(
        name="producer",
        url_suffix="/b/anor/mxsx/mr/producer$export",
        kind="reference",
        pk=("code",),
        project_code="anor",
    ),
    Endpoint(
        name="legal_person",
        url_suffix="/b/anor/mxsx/mr/legal_person$export",
        kind="reference",
        pk=("code",),
        project_code="anor",
    ),
    Endpoint(
        name="natural_person",
        url_suffix="/b/anor/mxsx/mr/natural_person$export",
        kind="reference",
        pk=("code",),
        project_code="anor",
    ),
    Endpoint(
        name="person_group",
        url_suffix="/b/anor/mxsx/mr/person_group$export",
        kind="reference",
        pk=("code",),
        project_code="anor",
    ),
    Endpoint(
        name="room",
        url_suffix="/b/anor/mxsx/mrf/room$export",
        kind="reference",
        pk=("code",),
        project_code="anor",
    ),
    Endpoint(
        name="contracts",
        url_suffix="/b/anor/mxsx/mkf/contract$export",
        kind="reference",
        pk=("contract_id",),
        project_code="anor",
    ),
    Endpoint(
        name="return_reason",
        url_suffix="/b/anor/mxsx/mdeal/return_reason$export",
        kind="reference",
        pk=("code",),
        project_code="anor",
    ),
    Endpoint(
        name="balance",
        url_suffix="/b/anor/mxsx/mkw/balance$export",
        kind="reference",  # stock snapshot
        pk=("inventory_code", "warehouse_code"),
        project_code="anor",
    ),
    Endpoint(
        name="equipment_balance",
        url_suffix="/b/trade/txs/tvt/equipment_balance$export_data",  # DIQQAT: boshqacha suffiks
        kind="reference",
        pk=("equipment_code",),
        project_code="trade",
    ),
]


# ---------------------------------------------------------------------------
# 4.3 Nested split (product_price)
# ---------------------------------------------------------------------------
NESTED_ENDPOINTS: list[Endpoint] = [
    Endpoint(
        name="product_price",
        url_suffix="/b/anor/api/v2/mkf/product_price$export",
        kind="nested_split",
        pk=("inventory_code",),
        project_code="anor",
        nested_children=("inventory_price_detail",),
    ),
]


# ---------------------------------------------------------------------------
# 4.2 Transactional (incremental, sana chunk'lari)
# ---------------------------------------------------------------------------
TRANSACTIONAL_ENDPOINTS: list[Endpoint] = [
    Endpoint(
        name="orders",
        url_suffix="/b/trade/txs/tdeal/logistics$export",
        kind="transactional",
        pk=("deal_id",),
        project_code="trade",
        date_field="deal_time",
    ),
    Endpoint(
        name="visit",
        url_suffix="/b/trade/txs/tvt/visit$export",
        kind="transactional",
        pk=("visit_id",),
        project_code="trade",
        date_field="visit_date",
    ),
    Endpoint(
        name="cashin",
        url_suffix="/b/trade/txs/tcs/cashin$export",
        kind="transactional",
        pk=("cashin_id",),
        project_code="trade",
        date_field="cashin_date",
    ),
    Endpoint(
        name="deal_return",
        url_suffix="/b/anor/mxsx/mdeal/return$export",
        kind="transactional",
        pk=("return_id",),
        project_code="anor",
        date_field="return_date",
    ),
    Endpoint(
        name="fm_movement",
        url_suffix="/b/anor/mxsx/mfm/movement$export",
        kind="transactional",
        pk=("movement_id",),
        project_code="anor",
        date_field="movement_date",
    ),
    Endpoint(
        name="kw_movement",
        url_suffix="/b/anor/mxsx/mkw/movement$export",
        kind="transactional",
        pk=("movement_id",),
        project_code="anor",
        date_field="movement_date",
    ),
    Endpoint(
        name="stocktaking",
        url_suffix="/b/anor/mxsx/mkw/stocktaking$export",
        kind="transactional",
        pk=("stocktaking_id",),
        project_code="anor",
        date_field="stocktaking_date",
    ),
    Endpoint(
        name="writeoff",
        url_suffix="/b/anor/mxsx/mkw/writeoff$export",
        kind="transactional",
        pk=("writeoff_id",),
        project_code="anor",
        date_field="writeoff_date",
    ),
    Endpoint(
        name="kw_return",
        url_suffix="/b/anor/mxsx/mkw/return$export",
        kind="transactional",
        pk=("return_id",),
        project_code="anor",
        date_field="return_date",
    ),
    Endpoint(
        name="input",
        url_suffix="/b/anor/mxsx/mkw/input$export",
        kind="transactional",
        pk=("input_id",),
        project_code="anor",
        date_field="input_date",
    ),
    Endpoint(
        name="purchase",
        url_suffix="/b/anor/mxsx/mkw/purchase$export",
        kind="transactional",
        pk=("purchase_id",),
        project_code="anor",
        date_field="purchase_date",
    ),
    Endpoint(
        name="bank_operation",
        url_suffix="/b/anor/mxsx/mkcs/bank_operation$export",
        kind="transactional",
        pk=("operation_id",),
        project_code="anor",
        date_field="operation_date",
    ),
    Endpoint(
        name="equipment_movement",
        url_suffix="/b/anor/mxsx/mqpf/equipment_movement$export",
        kind="transactional",
        pk=("movement_id",),
        project_code="anor",
        date_field="movement_date",
    ),
]


ALL_ENDPOINTS: list[Endpoint] = (
    REFERENCE_ENDPOINTS + NESTED_ENDPOINTS + TRANSACTIONAL_ENDPOINTS
)


def get_endpoint(name: str) -> Endpoint:
    for ep in ALL_ENDPOINTS:
        if ep.name == name:
            return ep
    raise KeyError(f"Endpoint not found: {name}")
