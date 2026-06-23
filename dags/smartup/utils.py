"""Umumiy yordamchi funksiyalar."""

from __future__ import annotations

import logging
import os
from datetime import date, datetime


def get_logger(name: str) -> logging.Logger:
    log = logging.getLogger(name)
    if not log.handlers:
        h = logging.StreamHandler()
        h.setFormatter(logging.Formatter(
            "%(asctime)s %(levelname)s [%(name)s] %(message)s"
        ))
        log.addHandler(h)
    log.setLevel(os.getenv("LOG_LEVEL", "INFO"))
    return log


def fmt_date_ddmmyyyy(d: date | datetime) -> str:
    """Smartup standart sana formati: DD.MM.YYYY."""
    return d.strftime("%d.%m.%Y")


def parse_date_ddmmyyyy(s: str) -> date:
    return datetime.strptime(s, "%d.%m.%Y").date()


def env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    return int(raw) if raw not in (None, "") else default


def env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    return float(raw) if raw not in (None, "") else default
