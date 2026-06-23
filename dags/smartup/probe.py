"""4-bosqich: jonli API'ni probe qilish.

Har endpoint turidan bittadan so'rov yuborib:
  - top-level `response_key` ni topish
  - nested strukturani ko'rib chiqish
  - transactional date-filtr parametrlari nomini sinab ko'rish

Foydalanish (loyiha root'idan):
    python -m dags.smartup.probe --all
    python -m dags.smartup.probe --name inventory
    python -m dags.smartup.probe --name logistics --probe-dates
    python -m dags.smartup.probe --all --json-out probe_results.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, timedelta
from typing import Any

import requests

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from .auth import build_headers
from .config import ALL_ENDPOINTS, Endpoint, get_endpoint
from .utils import fmt_date_ddmmyyyy, get_logger

log = get_logger("probe")

# Transactional date-filter candidate nomlar (Smartup'da keng tarqalgan)
CANDIDATE_PAIRS: list[tuple[str, str]] = [
    ("begin_date", "end_date"),
    ("begin_deal_date", "end_deal_date"),
    ("begin_modified_on", "end_modified_on"),
    ("begin_movement_date", "end_movement_date"),
    ("begin_operation_date", "end_operation_date"),
    ("begin_visit_date", "end_visit_date"),
    ("begin_cashin_date", "end_cashin_date"),
    ("begin_return_date", "end_return_date"),
    ("begin_writeoff_date", "end_writeoff_date"),
    ("begin_stocktaking_date", "end_stocktaking_date"),
    ("begin_input_date", "end_input_date"),
    ("begin_purchase_date", "end_purchase_date"),
    ("begin_bank_date", "end_bank_date"),
    ("begin_equipment_date", "end_equipment_date"),
    ("from_date", "to_date"),
    ("date_from", "date_to"),
    ("begin", "end"),
]


def _base_url() -> str:
    return os.getenv("SMARTUP_BASE_URL", "https://smartup.online").rstrip("/")


def _raw_request(ep: Endpoint, method: str = "GET", body=None):
    url = _base_url() + ep.url_suffix
    headers = build_headers(ep.project_code, ep.filial_ids[0])
    try:
        r = requests.request(
            method, url,
            headers=headers,
            json=body,
            timeout=int(os.getenv("REQUEST_TIMEOUT", "120")),
        )
        return r
    except requests.RequestException as e:
        return None, str(e)


def _summarize_value(v: Any, depth: int = 0) -> str:
    if isinstance(v, list):
        if not v:
            return "[]"
        sample = v[0]
        if isinstance(sample, dict):
            return f"list[{len(v)}] → item keys: {list(sample.keys())[:15]}"
        return f"list[{len(v)}] → {type(sample).__name__}"
    if isinstance(v, dict):
        return f"dict keys={list(v.keys())[:15]}"
    return f"{type(v).__name__}={str(v)[:60]}"


def probe_one(ep: Endpoint) -> dict:
    """Bitta endpointni probe qilib dict natija qaytaradi."""
    result: dict[str, Any] = {
        "name": ep.name,
        "url": ep.url_suffix,
        "kind": ep.kind,
        "project_code": ep.project_code,
        "http_status": None,
        "response_key": None,
        "top_level_keys": [],
        "sample_record_keys": [],
        "nested_price_key": None,
        "record_count": 0,
        "error": None,
        "date_filter": {"begin_field": None, "end_field": None},
    }

    r = _raw_request(ep)
    if isinstance(r, tuple):
        result["error"] = r[1]
        return result

    result["http_status"] = r.status_code
    if r.status_code >= 400:
        result["error"] = r.text[:300]
        return result

    try:
        data = r.json()
    except ValueError:
        result["error"] = f"Non-JSON: {r.text[:200]}"
        return result

    if isinstance(data, list):
        result["response_key"] = None  # to'g'ridan-to'g'ri list
        result["top_level_keys"] = "<list>"
        result["record_count"] = len(data)
        if data and isinstance(data[0], dict):
            result["sample_record_keys"] = list(data[0].keys())[:30]
    elif isinstance(data, dict):
        result["top_level_keys"] = list(data.keys())
        # response_key — birinchi list bo'lgan kalit
        for k, v in data.items():
            if isinstance(v, list):
                result["response_key"] = k
                result["record_count"] = len(v)
                if v and isinstance(v[0], dict):
                    result["sample_record_keys"] = list(v[0].keys())[:30]
                    # nested price massivini aniqlash (product_price uchun)
                    for field in ("prices", "price", "inventory_prices", "price_list",
                                  "items", "details", "children"):
                        if field in v[0]:
                            sub = v[0][field]
                            if isinstance(sub, list) and sub and isinstance(sub[0], dict):
                                result["nested_price_key"] = field
                                result["nested_price_sample"] = list(sub[0].keys())[:15]
                            break
                break

    return result


def probe_dates(ep: Endpoint) -> dict:
    """Date-filter parametr nomlarini sinab topadi."""
    end_d = date.today() - timedelta(days=1)
    begin_d = end_d - timedelta(days=2)

    for b_field, e_field in CANDIDATE_PAIRS:
        body = {
            b_field: fmt_date_ddmmyyyy(begin_d),
            e_field: fmt_date_ddmmyyyy(end_d),
        }
        r = _raw_request(ep, method="POST", body=body)
        if isinstance(r, tuple):
            continue
        if r.status_code == 200:
            try:
                d = r.json()
                # Ma'lumot kelganini tekshir (bo'sh list ham muvaffaqiyatli hisoblanadi)
                if isinstance(d, (list, dict)):
                    return {
                        "begin_field": b_field,
                        "end_field": e_field,
                        "http_status": 200,
                    }
            except ValueError:
                pass
    return {"begin_field": None, "end_field": None, "http_status": None}


def run_probe(names: list[str] | None = None, probe_dates_flag: bool = False) -> list[dict]:
    endpoints = ALL_ENDPOINTS
    if names:
        endpoints = [ep for ep in ALL_ENDPOINTS if ep.name in names]

    results = []
    for ep in endpoints:
        print(f"\n{'='*60}", flush=True)
        print(f"[{ep.kind.upper()}] {ep.name}", flush=True)
        print(f"  URL: {ep.url_suffix}", flush=True)
        print(f"  project_code={ep.project_code}  filial_id={ep.filial_ids[0]}", flush=True)

        res = probe_one(ep)
        print(f"  HTTP: {res['http_status']}", flush=True)

        if res["error"]:
            print(f"  ERROR: {res['error']}", flush=True)
        else:
            print(f"  response_key: {res['response_key']!r}", flush=True)
            print(f"  top_level_keys: {res['top_level_keys']}", flush=True)
            print(f"  record_count: {res['record_count']}", flush=True)
            print(f"  sample_keys: {res['sample_record_keys']}", flush=True)
            if res["nested_price_key"]:
                print(f"  nested '{res['nested_price_key']}' keys: "
                      f"{res.get('nested_price_sample', [])}", flush=True)

        if probe_dates_flag and ep.kind == "transactional":
            df = probe_dates(ep)
            res["date_filter"] = df
            print(f"  date_filter: begin={df['begin_field']}  end={df['end_field']}", flush=True)

        results.append(res)
    return results


def main(argv=None):
    p = argparse.ArgumentParser(description="Smartup API probe")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--all", action="store_true", help="Barcha endpointlarni probe qil")
    group.add_argument("--name", nargs="+", metavar="NAME", help="Endpoint nomlari")
    p.add_argument("--probe-dates", action="store_true",
                   help="Transactional endpointlar uchun date-filter nomlarini sinab topish")
    p.add_argument("--json-out", metavar="FILE",
                   help="Natijalarni JSON faylga saqlash")
    args = p.parse_args(argv)

    if not args.all and not args.name:
        p.error("--all yoki --name kerak")

    results = run_probe(
        names=args.name if args.name else None,
        probe_dates_flag=args.probe_dates,
    )

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2, default=str)
        print(f"\n✓ JSON saqlandi: {args.json_out}", flush=True)

    return results


if __name__ == "__main__":
    main()
