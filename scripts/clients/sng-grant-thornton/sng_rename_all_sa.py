#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Renomeia TODOS os employees ativos que ainda têm nomes genéricos
para nomes sul-africanos (mantém o cast SNG já personalizado).

Uso:
  python scripts/clients/sng-grant-thornton/sng_rename_all_sa.py --apply
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from ultimate_collector.core.client_config import activate_client  # noqa: E402

activate_client("sng-grant-thornton")

CLIENT_DIR = ROOT / "clients" / "sng-grant-thornton"
sys.path.insert(0, str(CLIENT_DIR))
from api_helpers import (  # noqa: E402
    RUN_LOG_DIR,
    SngApi,
    emp_name,
    load_catalog,
    normalize_name,
    save_json,
)

# Pool de nomes SA (diversos: Nguni, Sotho, Afrikaans, Indian SA, English SA)
FEMALE: List[Tuple[str, str]] = [
    ("Thandiwe", "Ndlovu"),
    ("Zanele", "Khumalo"),
    ("Naledi", "Molefe"),
    ("Palesa", "Dube"),
    ("Boitumelo", "Sithole"),
    ("Nthabiseng", "Mokoena"),
    ("Refilwe", "Mahlangu"),
    ("Karabo", "Radebe"),
    ("Lindiwe", "Ngwenya"),
    ("Nosipho", "Cele"),
    ("Ayesha", "Patel"),
    ("Priya", "Naidoo"),
    ("Anisha", "Pillay"),
    ("Michelle", "Botha"),
    ("Carla", "van Wyk"),
    ("Elmarie", "du Plessis"),
    ("Simone", "Abrahams"),
    ("Natasha", "Jacobs"),
]

MALE: List[Tuple[str, str]] = [
    ("Sibusiso", "Dlamini"),
    ("Bongani", "Ngcobo"),
    ("Tshepo", "Mokoena"),
    ("Kagiso", "Modise"),
    ("Lwazi", "Mthembu"),
    ("Andile", "Ntuli"),
    ("Musa", "Zungu"),
    ("Thulani", "Mabaso"),
    ("Katlego", "Sephuma"),
    ("Vusi", "Mahlangu"),
    ("Riaan", "Botha"),
    ("Pieter", "van Niekerk"),
    ("Jacques", "du Toit"),
    ("Farhaan", "Khan"),
    ("Yusuf", "Ismail"),
    ("Dinesh", "Govender"),
    ("Ryan", "Williams"),
    ("Brandon", "October"),
]


def guess_gender(emp: dict) -> str:
    g = (emp.get("gender") or "").lower()
    if g in ("female", "male"):
        return g
    # fallback by first name heuristics for None
    first = (emp.get("first_name") or "").lower()
    female_hints = {
        "nadia",
        "susan",
        "sarah",
        "laura",
        "daisy",
        "clara",
        "megan",
        "sophie",
        "samantha",
        "natalie",
        "nora",
        "hannah",
        "isabel",
        "felicity",
        "diana",
        "amelia",
        "alice",
        "bernarda",
    }
    return "female" if first in female_hints else "male"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", required=True)
    args = parser.parse_args()
    assert args.apply

    api = SngApi()
    catalog = load_catalog()
    keep = {normalize_name(p["full_name"]) for p in catalog["cast"]}

    employees = api.list_all("employees/employees")
    active = [
        e
        for e in employees
        if e.get("active") is not False and not e.get("terminated_on")
    ]
    to_rename = [
        e for e in sorted(active, key=lambda x: emp_name(x)) if normalize_name(emp_name(e)) not in keep
    ]

    female_pool = list(FEMALE)
    male_pool = list(MALE)
    used = set(keep)

    log: Dict[str, Any] = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "renames": [],
        "errors": [],
    }

    for emp in to_rename:
        gender = guess_gender(emp)
        pool = female_pool if gender == "female" else male_pool
        if not pool:
            # overflow: invent from remaining opposite / recycle with suffix avoided
            pool = FEMALE if gender == "female" else MALE
            first, last = pool[len(log["renames"]) % len(pool)]
            last = f"{last}"
        else:
            first, last = pool.pop(0)

        last_final = last
        full = f"{first} {last_final}"
        suffix = 2
        while normalize_name(full) in used:
            last_final = f"{last} {suffix}"
            full = f"{first} {last_final}"
            suffix += 1
        used.add(normalize_name(full))

        payload = {
            "id": str(emp["id"]),
            "first_name": first,
            "last_name": last_final,
        }

        st, body = api.put(f"employees/employees/{emp['id']}", payload)
        ok = st in (200, 201)
        print(f"{'OK' if ok else 'FAIL'} {emp_name(emp)} -> {full} ({st})")
        entry = {
            "employee_id": emp.get("id"),
            "from": emp_name(emp),
            "to": full,
            "gender": gender,
            "status": st,
        }
        log["renames"].append(entry)
        if not ok:
            log["errors"].append({"payload": payload, "body": body})

    log["finished_at"] = datetime.now(timezone.utc).isoformat()
    log["renamed_count"] = len([r for r in log["renames"] if r["status"] in (200, 201)])
    out = RUN_LOG_DIR / "rename_all_sa_latest.json"
    save_json(out, log)

    # Also write a simple markdown map for the demo
    md_lines = [
        "# South African rename map",
        "",
        f"Generated: `{log['finished_at']}`",
        "",
        "| From | To |",
        "|------|----|",
    ]
    for r in log["renames"]:
        md_lines.append(f"| {r['from']} | {r['to']} |")
    md_path = CLIENT_DIR / "sa_rename_map.md"
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(f"Wrote {out}")
    print(f"Wrote {md_path}")
    print(f"Renamed: {log['renamed_count']} / {len(to_rename)}")
    return 1 if log["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
