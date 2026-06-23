"""Smartup HTTP client — retry, rate-limit, date-chunking."""

from __future__ import annotations

import os
import time
from datetime import date, timedelta
from typing import Any, Iterator

import requests
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from .auth import build_headers
from .config import Endpoint
from .utils import env_float, env_int, fmt_date_ddmmyyyy, get_logger

log = get_logger(__name__)


class SmartupAPIError(RuntimeError):
    pass


def _base_url() -> str:
    return os.getenv("SMARTUP_BASE_URL", "https://smartup.online").rstrip("/")


def _session() -> requests.Session:
    s = requests.Session()
    return s


_RETRY = dict(
    stop=stop_after_attempt(env_int("HTTP_MAX_RETRIES", 5)),
    wait=wait_exponential(multiplier=2, min=2, max=60),
    retry=retry_if_exception_type((
        requests.ConnectionError,
        requests.Timeout,
        SmartupAPIError,
    )),
    reraise=True,
)


@retry(**_RETRY)
def _request(
    method: str,
    url: str,
    *,
    headers: dict[str, str],
    params: dict[str, Any] | None = None,
    json_body: dict[str, Any] | None = None,
    timeout: int | None = None,
) -> requests.Response:
    timeout = timeout or env_int("REQUEST_TIMEOUT", 120)
    log.info("HTTP %s %s params=%s body=%s", method, url, params, json_body)
    resp = requests.request(
        method, url,
        headers=headers,
        params=params,
        json=json_body,
        timeout=timeout,
    )
    if resp.status_code in (429,) or resp.status_code >= 500:
        ra = resp.headers.get("Retry-After")
        if ra:
            try:
                time.sleep(min(int(float(ra)), 60))
            except ValueError:
                pass
        raise SmartupAPIError(
            f"HTTP {resp.status_code} from {url}: {resp.text[:300]}"
        )
    resp.raise_for_status()
    return resp


def fetch(
    endpoint: Endpoint,
    *,
    params: dict[str, Any] | None = None,
    json_body: dict[str, Any] | None = None,
    filial_id: str | None = None,
) -> Any:
    """Bitta so'rov yuborib JSON javobini qaytaradi.

    Agar `response_key` o'rnatilgan bo'lsa, faqat shu kalitning qiymatini qaytaradi
    (odatda list). Aks holda butun JSON qaytariladi (probe uchun).
    """
    url = _base_url() + endpoint.url_suffix
    fid = filial_id or (endpoint.filial_ids[0] if endpoint.filial_ids else "")
    headers = build_headers(endpoint.project_code, fid)

    # Bir nechta endpoint POST'ni talab qilishi mumkin; default GET.
    # Date-filter mavjud bo'lsa POST + json_body afzal (Smartup pattern).
    method = "POST" if json_body is not None else "GET"

    resp = _request(method, url, headers=headers, params=params, json_body=json_body)
    pause = env_float("REQUEST_PAUSE_SECONDS", 0.5)
    if pause > 0:
        time.sleep(pause)

    try:
        data = resp.json()
    except ValueError as e:
        raise SmartupAPIError(f"Non-JSON response from {url}: {resp.text[:300]}") from e

    if endpoint.response_key:
        return data.get(endpoint.response_key) or []
    return data


def daterange_chunks(
    start: date, end: date, step_days: int = 30,
) -> Iterator[tuple[date, date]]:
    """[start..end] oraliqni chunklarga bo'ladi (inclusive)."""
    cur = start
    while cur <= end:
        nxt = min(cur + timedelta(days=step_days - 1), end)
        yield cur, nxt
        cur = nxt + timedelta(days=1)


def fetch_transactional_window(
    endpoint: Endpoint,
    begin: date,
    end: date,
    *,
    filial_id: str | None = None,
) -> list[dict[str, Any]]:
    """Transactional endpointni date oynasi bilan so'rash.

    Date-filter parametrlari nomi `endpoint.begin_date_field` / `end_date_field`'da
    bo'lishi kerak (4-bosqich probe natijasi). Topilmagan bo'lsa, bir nechta keng
    tarqalgan nomlardan birini avtomatik sinaymiz va birinchi muvaffaqiyatlisini
    eslab qolamiz emas (DAG run uchun config qat'iy bo'lishi kerak).
    """
    if not endpoint.begin_date_field or not endpoint.end_date_field:
        raise SmartupAPIError(
            f"Endpoint {endpoint.name}: begin/end date-field nomlari probe qilinmagan. "
            "Avval 4-bosqich (diagnostika) ni yurgizing."
        )
    body = {
        endpoint.begin_date_field: fmt_date_ddmmyyyy(begin),
        endpoint.end_date_field: fmt_date_ddmmyyyy(end),
    }
    data = fetch(endpoint, json_body=body, filial_id=filial_id)
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and endpoint.response_key:
        return data.get(endpoint.response_key) or []
    return []
