"""Probe JSON natijasini o'qib config.py'ni avtomatik yangilaydi.

Foydalanish:
    python scripts/patch_config.py probe_results.json [--dry-run]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

CONFIG_PATH = Path(__file__).parent.parent / "dags" / "smartup" / "config.py"


def _patch_field(src: str, ep_name: str, field: str, value: str | None) -> str:
    """config.py'da Endpoint(..., field=...) satri qiymatini almashtiradi.

    Faqat `name="<ep_name>"` blokidagi `field=` ni o'zgartiradi.
    Agar maydon yo'q bo'lsa — qo'shishga urinmaydi (DDL qo'lda qo'shiladi).
    """
    if value is None:
        return src

    # Endpoint blokini topish: name="ep_name", shu blokdagi field= ni o'zgartirish.
    # Strategy: `field=None` → `field="value"` yoki `field="old"` → `field="new"`.
    pattern = (
        r'(name=["\']' + re.escape(ep_name) + r'["\'][^\)]*?)'
        r'(' + re.escape(field) + r'=)(?:None|"[^"]*"|\'[^\']*\')'
    )
    replacement = rf'\g<1>\g<2>"{value}"'
    new_src, n = re.subn(pattern, replacement, src, flags=re.DOTALL)
    if n == 0:
        print(f"  ⚠  {ep_name}.{field}: pattern topilmadi — qo'lda yangilang")
    else:
        print(f"  ✓  {ep_name}.{field} = {value!r}")
    return new_src


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("json_file", help="probe --json-out natijasi")
    p.add_argument("--dry-run", action="store_true", help="Faylni o'zgartirmasdan ko'rsat")
    args = p.parse_args(argv)

    results = json.loads(Path(args.json_file).read_text(encoding="utf-8"))
    src = CONFIG_PATH.read_text(encoding="utf-8")
    patched = src

    print(f"config.py: {CONFIG_PATH}")

    for res in results:
        name = res["name"]
        rk = res.get("response_key")
        df = res.get("date_filter", {})

        if res.get("error"):
            print(f"\n[{name}] ← ERROR: {res['error'][:120]}")
            continue

        if rk and rk != "None":
            patched = _patch_field(patched, name, "response_key", rk)

        bf = df.get("begin_field")
        ef = df.get("end_field")
        if bf:
            patched = _patch_field(patched, name, "begin_date_field", bf)
        if ef:
            patched = _patch_field(patched, name, "end_date_field", ef)

        # nested_price_key → nested_children tuple'ni yangilash kerak bo'lsa
        npk = res.get("nested_price_key")
        if npk and name == "product_price":
            print(f"  ℹ  product_price nested key: '{npk}' — transform.py'da tekshiring")

    if args.dry_run:
        print("\n--- DRY RUN: diff preview ---")
        old_lines = src.splitlines()
        new_lines = patched.splitlines()
        for i, (o, n) in enumerate(zip(old_lines, new_lines)):
            if o != n:
                print(f"  L{i+1}: {o!r}")
                print(f"       → {n!r}")
    else:
        CONFIG_PATH.write_text(patched, encoding="utf-8")
        print(f"\n✓ config.py yangilandi: {CONFIG_PATH}")


if __name__ == "__main__":
    main()
