#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Renomeia TODOS os employees da Demo Polonesa para nomes poloneses
(respeitando gender na API; fallback por first_name se gender vier vazio).

Uso:
  python scripts/clients/demo-poland/poland_rename_all.py --dry-run
  python scripts/clients/demo-poland/poland_rename_all.py --apply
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

activate_client("demo-poland")

CLIENT_DIR = ROOT / "clients" / "demo-poland"
sys.path.insert(0, str(CLIENT_DIR))
from api_helpers import DemoApi, RUN_LOG_DIR, emp_name, normalize_name, save_json  # noqa: E402

# (first_name, last_name) — apelidos com forma de género quando aplicável (-ski/-ska)
FEMALE: List[Tuple[str, str]] = [
    ("Anna", "Kowalska"),
    ("Katarzyna", "Nowak"),
    ("Magdalena", "Wiśniewska"),
    ("Agnieszka", "Wójcik"),
    ("Barbara", "Kowalczyk"),
    ("Ewa", "Kamińska"),
    ("Zofia", "Lewandowska"),
    ("Julia", "Zielińska"),
    ("Natalia", "Szymańska"),
    ("Aleksandra", "Woźniak"),
    ("Marta", "Dąbrowska"),
    ("Joanna", "Kozłowska"),
    ("Monika", "Jankowska"),
    ("Karolina", "Mazur"),
    ("Paulina", "Kwiatkowska"),
    ("Weronika", "Krawczyk"),
    ("Małgorzata", "Piotrowska"),
    ("Beata", "Grabowska"),
    ("Dorota", "Nowakowska"),
    ("Iwona", "Pawłowska"),
    ("Justyna", "Michalska"),
    ("Kinga", "Nowicka"),
    ("Patrycja", "Adamczyk"),
    ("Sylwia", "Dudek"),
    ("Aneta", "Zając"),
    ("Elżbieta", "Wieczorek"),
    ("Halina", "Jabłońska"),
    ("Irena", "Król"),
    ("Jadwiga", "Majewska"),
    ("Krystyna", "Olszewska"),
    ("Lucyna", "Jaworska"),
    ("Renata", "Stępień"),
    ("Teresa", "Malinowska"),
    ("Urszula", "Witkowska"),
    ("Wanda", "Walczak"),
    ("Danuta", "Rutkowska"),
    ("Bożena", "Sikora"),
    ("Grażyna", "Baran"),
    ("Jolanta", "Górska"),
    ("Edyta", "Ostrowska"),
    ("Alicja", "Sikorska"),
    ("Izabela", "Tomaszewska"),
    ("Oliwia", "Pietrzak"),
    ("Nikola", "Wróbel"),
    ("Wiktoria", "Chmielewska"),
    ("Amelia", "Borkowska"),
    ("Helena", "Czarnecka"),
    ("Martyna", "Sadowska"),
    ("Dominika", "Kubiak"),
    ("Agata", "Maciejewska"),
]

MALE: List[Tuple[str, str]] = [
    ("Piotr", "Kowalski"),
    ("Krzysztof", "Nowak"),
    ("Andrzej", "Wiśniewski"),
    ("Tomasz", "Wójcik"),
    ("Paweł", "Kowalczyk"),
    ("Jan", "Kamiński"),
    ("Michał", "Lewandowski"),
    ("Marcin", "Zieliński"),
    ("Jakub", "Szymański"),
    ("Adam", "Woźniak"),
    ("Łukasz", "Dąbrowski"),
    ("Mateusz", "Kozłowski"),
    ("Grzegorz", "Jankowski"),
    ("Marek", "Mazur"),
    ("Stanisław", "Kwiatkowski"),
    ("Wojciech", "Krawczyk"),
    ("Robert", "Piotrowski"),
    ("Rafał", "Grabowski"),
    ("Dariusz", "Nowakowski"),
    ("Jacek", "Pawłowski"),
    ("Kamil", "Michalski"),
    ("Bartosz", "Nowicki"),
    ("Maciej", "Adamczyk"),
    ("Artur", "Dudek"),
    ("Sebastian", "Zając"),
    ("Dawid", "Wieczorek"),
    ("Ryszard", "Jabłoński"),
    ("Zbigniew", "Król"),
    ("Tadeusz", "Majewski"),
    ("Jerzy", "Olszewski"),
    ("Henryk", "Jaworski"),
    ("Karol", "Stępień"),
    ("Filip", "Malinowski"),
    ("Szymon", "Witkowski"),
    ("Damian", "Walczak"),
    ("Patryk", "Rutkowski"),
    ("Konrad", "Sikora"),
    ("Przemysław", "Baran"),
    ("Mariusz", "Górski"),
    ("Sławomir", "Ostrowski"),
    ("Dominik", "Sikorski"),
    ("Kacper", "Tomaszewski"),
    ("Oskar", "Pietrzak"),
    ("Igor", "Wróbel"),
    ("Norbert", "Chmielewski"),
    ("Adrian", "Borkowski"),
    ("Cezary", "Czarnecki"),
    ("Emil", "Sadowski"),
    ("Fabian", "Kubiak"),
    ("Hubert", "Maciejewski"),
]

FEMALE_FIRST_HINTS = {
    "hellen",
    "maria",
    "nadia",
    "adaeze",
    "rebeca",
    "greta",
    "wendy",
    "rosa",
    "priya",
    "gemma",
    "tessa",
    "elena",
    "marla",
    "sonia",
    "sabrina",
    "nina",
    "jessica",
    "ashley",
    "stephanie",
    "susan",
    "nora",
    "natalie",
    "emily",
    "sophie",
    "samantha",
    "hannah",
    "isabel",
    "sarah",
    "megan",
    "diana",
    "amelia",
    "alice",
    "bernarda",
    "felicity",
    "clara",
    "fiona",
    "laura",
    "daisy",
}


def guess_gender(emp: dict) -> str:
    g = (emp.get("gender") or "").lower().strip()
    if g in ("female", "male"):
        return g
    first = (emp.get("first_name") or "").lower().strip()
    return "female" if first in FEMALE_FIRST_HINTS else "male"


def pick_name(gender: str, female_pool: List[Tuple[str, str]], male_pool: List[Tuple[str, str]], used: set) -> Tuple[str, str]:
    pool = female_pool if gender == "female" else male_pool
    backup = FEMALE if gender == "female" else MALE
    if pool:
        first, last = pool.pop(0)
    else:
        idx = len(used) % len(backup)
        first, last = backup[idx]

    last_final = last
    full = f"{first} {last_final}"
    suffix = 2
    while normalize_name(full) in used:
        last_final = f"{last} {suffix}"
        full = f"{first} {last_final}"
        suffix += 1
    used.add(normalize_name(full))
    return first, last_final


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="Grava na API")
    parser.add_argument("--dry-run", action="store_true", help="Só planeia, não grava")
    parser.add_argument(
        "--include-terminated",
        action="store_true",
        default=True,
        help="Também renomeia desligados (default: sim)",
    )
    args = parser.parse_args()
    if not args.apply and not args.dry_run:
        parser.error("Usa --dry-run ou --apply")

    api = DemoApi()
    employees = api.list_all("employees/employees")
    targets = sorted(employees, key=lambda e: emp_name(e).lower())
    if not args.include_terminated:
        targets = [e for e in targets if not e.get("terminated_on")]

    female_pool = list(FEMALE)
    male_pool = list(MALE)
    used: set = set()

    log: Dict[str, Any] = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "mode": "apply" if args.apply else "dry-run",
        "company_id": 216506,
        "renames": [],
        "errors": [],
    }

    for emp in targets:
        gender = guess_gender(emp)
        first, last = pick_name(gender, female_pool, male_pool, used)
        full = f"{first} {last}"
        payload = {
            "id": str(emp["id"]),
            "first_name": first,
            "last_name": last,
        }
        entry: Dict[str, Any] = {
            "employee_id": emp.get("id"),
            "from": emp_name(emp),
            "to": full,
            "gender": gender,
            "terminated_on": emp.get("terminated_on"),
            "email": emp.get("email") or emp.get("login_email"),
        }

        if args.dry_run:
            entry["status"] = "dry-run"
            print(f"DRY  {emp_name(emp)} -> {full} [{gender}]")
        else:
            st, body = api.put(f"employees/employees/{emp['id']}", payload)
            ok = st in (200, 201)
            entry["status"] = st
            print(f"{'OK' if ok else 'FAIL'} {emp_name(emp)} -> {full} ({st})")
            if not ok:
                log["errors"].append({"payload": payload, "body": body})

        log["renames"].append(entry)

    log["finished_at"] = datetime.now(timezone.utc).isoformat()
    log["renamed_count"] = len(
        [r for r in log["renames"] if r["status"] in (200, 201, "dry-run")]
    )
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = RUN_LOG_DIR / f"rename_polish_{'apply' if args.apply else 'dryrun'}_{stamp}.json"
    latest = RUN_LOG_DIR / "rename_polish_latest.json"
    save_json(out, log)
    save_json(latest, log)

    md_lines = [
        "# Polish rename map — Demo Polonesa",
        "",
        f"Generated: `{log['finished_at']}` · mode: `{log['mode']}`",
        "",
        "| From | To | Gender |",
        "|------|----|--------|",
    ]
    for r in log["renames"]:
        md_lines.append(f"| {r['from']} | {r['to']} | {r['gender']} |")
    md_path = CLIENT_DIR / "polish_rename_map.md"
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print(f"Wrote {out}")
    print(f"Wrote {latest}")
    print(f"Wrote {md_path}")
    print(f"Done: {log['renamed_count']} / {len(targets)} · errors={len(log['errors'])}")
    return 1 if log["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
