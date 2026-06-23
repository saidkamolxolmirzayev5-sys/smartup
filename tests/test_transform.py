"""Transform funksiyalari uchun smoke testlar.

Excel namunalari bilan to'liq solishtirish 5-bosqichda qo'shiladi
(`products.xlsx`, `orders.xlsx`, `contracts.xlsx`, ... — yuklab berilgach).
Hozircha sxema (ustun to'plami va tartibi) tekshiriladi.
"""

from __future__ import annotations

from dags.smartup import transform as T


def test_products_schema():
    df = T.transform_products([{
        "product_id": "P1", "code": "C1", "name": "n", "short_name": "sn",
        "weight_netto": 1.0, "weight_brutto": 2.0, "litr": 0.5,
        "box_type_code": "b", "box_quant": 10, "producer_code": "pr",
        "measure_code": "m", "order_no": 1, "article_code": "a",
        "barcodes": ["111", "222"], "gtin": "g", "ikpu": "i", "tnved": "t",
        "marking_group_code": "mg",
        "groups": [{"x": 1}], "inventory_kinds": [], "sector_codes": [],
    }])
    assert tuple(df.columns) == T.PRODUCTS_COLUMNS
    assert df.loc[0, "barcodes"] == "111,222"


def test_contracts_schema_and_dates():
    df = T.transform_contracts([{
        "contract_id": "K1", "filial_code": "F", "code": "c",
        "contract_date": "01.02.2024", "contract_number": "n",
        "name": "x", "person_code": "p", "currency_code": "UZS",
        "expiry_date": "31.12.2024", "note": "",
        "initial_amount": 100, "initial_expiry_date": "01.06.2024",
        "state": "active", "is_main": True,
    }])
    assert tuple(df.columns) == T.CONTRACTS_COLUMNS
    assert str(df.loc[0, "contract_date"]) == "2024-02-01"


def test_orders_schema():
    df = T.transform_orders([{
        "deal_id": "D1", "deal_time": "01.02.2024 10:30:00",
        "delivery_date": "02.02.2024", "booked_date": "01.02.2024",
    }])
    assert tuple(df.columns) == T.ORDERS_COLUMNS
    assert str(df.loc[0, "deal_time"]) == "2024-02-01 10:30:00"


def test_product_price_nested_split():
    parent, child = T.transform_product_price([{
        "inventory_code": "I1", "inventory_barcode": "B1",
        "prices": [
            {"price_type_code": "T1", "card_code": "C1", "price": 10},
            {"price_type_code": "T2", "card_code": "C1", "price": 20},
        ],
    }])
    assert tuple(parent.columns) == T.INVENTORY_PRICES_COLUMNS
    assert tuple(child.columns) == T.INVENTORY_PRICE_DETAIL_COLUMNS
    assert len(parent) == 1 and len(child) == 2


def test_dedup_keeps_last():
    df = T.transform_products([
        {"product_id": "P1", "name": "old"},
        {"product_id": "P1", "name": "new"},
    ])
    assert len(df) == 1
    assert df.loc[0, "name"] == "new"
