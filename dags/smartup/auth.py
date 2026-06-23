"""HTTP Basic auth + Smartup-specific headers."""

from __future__ import annotations

import base64
import os


def _credentials() -> tuple[str, str]:
    user = os.getenv("SMARTUP_USERNAME")
    pwd = os.getenv("SMARTUP_PASSWORD")
    if not user or not pwd:
        raise RuntimeError(
            "SMARTUP_USERNAME / SMARTUP_PASSWORD .env'da yoki Airflow Connection'da o'rnatilmagan"
        )
    return user, pwd


def build_headers(project_code: str, filial_id: str) -> dict[str, str]:
    user, pwd = _credentials()
    token = base64.b64encode(f"{user}:{pwd}".encode()).decode()
    return {
        "Authorization": f"Basic {token}",
        "project_code": project_code,
        "filial_id": str(filial_id),
        "Accept": "application/json",
    }
