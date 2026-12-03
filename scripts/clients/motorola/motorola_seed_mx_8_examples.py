#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Motorola — mapear 8 colaboradores + popular clock-in dos exemplos México.

Exemplos do cliente (Employee ID Motorola HR):
  13020981 Victoria  — domingo 20/Sep 12h (9 dobles + 3 triples)
  13022755 Anallancy — 18h extras sem passar 9h/semana (todas dobles)
  13024765 Marlene   — 60h extras (27 dobles + 33 triples)
  13019424 Oscar     — semana cortada pela quinzena (1 doble + 2 triples nesta q)
  13004783 Luis      — 2 domingos (prima dominical)
  13030723 Armando   — 1 domingo (prima dominical)
  13021892 Esequiel  — festivo 16/Sep 12h
  13028172 Rosa      — festivo 16/Sep 8h

Uso (raiz do repo):
  python scripts/clients/motorola/motorola_seed_mx_8_examples.py --dry-run
  python scripts/clients/motorola/motorola_seed_mx_8_examples.py --apply
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from ultimate_collector.core.api_client import APIClient
from ultimate_collector.core.client_config import activate_client
from ultimate_collector.core.config import Config

CLIENT_ID = "motorola"
TZ = ZoneInfo("America/Mexico_City")
RUN_LOG = ROOT / "clients" / CLIENT_ID / "run_log"
HOLIDAY = date(2026, 9, 16)
RANGE_START = date(2026, 8, 27)
RANGE_END = date(2026, 9, 25)
BASE_HOURS = 8.0
BASE_START = (8, 0)  # 08:00

# Sandbox Factorial ids (skip Hellen 7629134) → cast MX
CAST: List[Dict[str, Any]] = [
    {
        "factorial_id": "7629137",
        "code": "13020981",
        "first_name": "Victoria Yulissa",
        "last_name": "De la Cruz Vazquez",
        "tag": "victoria",
        # date -> overtime hours beyond 8h weekday; sat/sun/holiday = total hours that day
        "ot_weekdays": {},
        "special_days": {
            "2026-09-20": {"kind": "sunday_ot", "hours": 12.0},  # all OT
        },
    },
    {
        "factorial_id": "7629139",
        "code": "13022755",
        "first_name": "Anallancy",
        "last_name": "Olivos Quiroz",
        "tag": "anallancy",
        "ot_weekdays": {
            "2026-09-10": 4.0,
            "2026-09-11": 2.0,
            "2026-09-14": 5.0,
            "2026-09-15": 4.0,
            "2026-09-22": 1.0,
            "2026-09-23": 1.0,
            "2026-09-24": 1.0,
        },
        "special_days": {},
    },
    {
        "factorial_id": "7629141",
        "code": "13024765",
        "first_name": "Marlene",
        "last_name": "Reyes Ramirez",
        "tag": "marlene",
        "ot_weekdays": {
            "2026-09-11": 12.0,
            "2026-09-18": 12.0,
            "2026-09-25": 12.0,
        },
        "special_days": {
            "2026-09-12": {"kind": "saturday_ot", "hours": 12.0},
            "2026-09-19": {"kind": "saturday_ot", "hours": 12.0},
        },
    },
    {
        "factorial_id": "7629142",
        "code": "13019424",
        "first_name": "Oscar",
        "last_name": "Rutiaga Uribe",
        "tag": "oscar",
        # Sep 8+9 = 8h na 1ª quinzena; Sep 11 = 3h nesta quinzena (1 doble + 2 triples)
        "ot_weekdays": {
            "2026-09-08": 4.0,
            "2026-09-09": 4.0,
            "2026-09-11": 3.0,
        },
        "special_days": {},
    },
    {
        "factorial_id": "7629144",
        "code": "13004783",
        "first_name": "Luis Miguel",
        "last_name": "Llamas Bugarin",
        "tag": "luis",
        "ot_weekdays": {},
        "special_days": {
            "2026-09-13": {"kind": "sunday_prima", "hours": 8.0},
            "2026-09-20": {"kind": "sunday_prima", "hours": 8.0},
        },
    },
    {
        "factorial_id": "7629146",
        "code": "13030723",
        "first_name": "Armando",
        "last_name": "Lopez Borrego",
        "tag": "armando",
        "ot_weekdays": {},
        "special_days": {
            "2026-09-13": {"kind": "sunday_prima", "hours": 8.0},
        },
    },
    {
        "factorial_id": "7629148",
        "code": "13021892",
        "first_name": "Esequiel Isai",
        "last_name": "Molina Castillo",
        "tag": "esequiel",
        "ot_weekdays": {},
        "special_days": {
            "2026-09-16": {"kind": "holiday", "hours": 12.0},
        },
    },
    {
        "factorial_id": "7629150",
        "code": "13028172",
        "first_name": "Rosa Jenifer",
        "last_name": "Cruz Padilla",
        "tag": "rosa",
        "ot_weekdays": {},
        "special_days": {
            "2026-09-16": {"kind": "holiday", "hours": 8.0},
        },
    },
]


class Api:
    def __init__(self) -> None:
        self.config = Config()
        self.client = APIClient()
        self.prefix = f"api/{self.config.API_VERSION}/resources"

    def _url(self, path: str) -> str:
        return self.client._build_url(f"{self.prefix}/{path.lstrip('/')}")

    def get(self, path: str, params: Optional[Dict] = None) -> Tuple[int, Any]:
        r = self.client.session.get(
            self._url(path),
            headers=self.client._get_headers(),
            params=params,
            timeout=self.config.REQUEST_TIMEOUT,
        )
        try:
            body = r.json() if r.content else None
        except Exception:
            body = {"raw": r.text[:1000]}
        return r.status_code, body

    def post(self, path: str, data: Optional[Dict] = None) -> Tuple[int, Any]:
        r = self.client.session.post(
            self._url(path),
            headers=self.client._get_headers(),
            json=data,
            timeout=self.config.REQUEST_TIMEOUT,
        )
        try:
            body = r.json() if r.content else None
        except Exception:
            body = {"raw": r.text[:1000]}
        return r.status_code, body

    def put(self, path: str, data: Optional[Dict] = None) -> Tuple[int, Any]:
        r = self.client.session.put(
            self._url(path),
            headers=self.client._get_headers(),
            json=data,
            timeout=self.config.REQUEST_TIMEOUT,
        )
        try:
            body = r.json() if r.content else None
        except Exception:
            body = {"raw": r.text[:1000]}
        return r.status_code, body

    def delete(self, path: str) -> Tuple[int, Any]:
        r = self.client.session.delete(
            self._url(path),
            headers=self.client._get_headers(),
            timeout=self.config.REQUEST_TIMEOUT,
        )
        try:
            body = r.json() if r.content else None
        except Exception:
            body = {"raw": (r.text or "")[:1000]}
        return r.status_code, body


def daterange(start: date, end: date):
    cur = start
    while cur <= end:
        yield cur
        cur += timedelta(days=1)


def shift_payload(employee_id: str, d: date, total_hours: float, note: str) -> Dict[str, Any]:
    start_h, start_m = BASE_START
    end_minutes = start_h * 60 + start_m + int(round(total_hours * 60))
    if end_minutes > 24 * 60:
        start_h, start_m = 0, 0
        end_minutes = int(round(total_hours * 60))
        if end_minutes > 24 * 60:
            raise ValueError(f"turno >24h em {d}")
    cin = datetime(d.year, d.month, d.day, start_h, start_m, tzinfo=TZ)
    cout = cin + timedelta(minutes=int(round(total_hours * 60)))
    if cout.date() != d:
        # force same-day by starting at midnight
        cin = datetime(d.year, d.month, d.day, 0, 0, tzinfo=TZ)
        cout = cin + timedelta(minutes=int(round(total_hours * 60)))
    return {
        "employee_id": employee_id,
        "date": d.isoformat(),
        "clock_in": cin.isoformat(),
        "clock_out": cout.isoformat(),
        "workable": True,
        "observations": note,
    }


def build_day_plan(person: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Return map date_iso -> {hours, note, kind}."""
    plan: Dict[str, Dict[str, Any]] = {}
    ot = person.get("ot_weekdays") or {}
    special = person.get("special_days") or {}

    for d in daterange(RANGE_START, RANGE_END):
        key = d.isoformat()
        wd = d.weekday()  # Mon=0
        if key in special:
            sp = special[key]
            plan[key] = {
                "hours": float(sp["hours"]),
                "kind": sp["kind"],
                "note": f"[MX8:{person['tag']}:{sp['kind']}] code={person['code']}",
            }
            continue
        if d == HOLIDAY:
            # holiday not worked by this person
            continue
        if wd >= 5:
            # weekend without special → skip
            continue
        # weekday base 8h + optional OT
        extra = float(ot.get(key, 0.0))
        total = BASE_HOURS + extra
        plan[key] = {
            "hours": total,
            "kind": "weekday_base_ot" if extra else "weekday_base",
            "note": f"[MX8:{person['tag']}:base] code={person['code']} ot={extra}",
        }
    return plan


def list_employee_shifts(api: Api, employee_id: str) -> List[Dict[str, Any]]:
    shifts: List[Dict[str, Any]] = []
    cursor = None
    seen = set()
    while True:
        params: Dict[str, Any] = {"employee_ids[]": employee_id, "limit": 100}
        if cursor:
            params["after"] = cursor
        st, body = api.get("attendance/shifts", params)
        if st != 200:
            raise RuntimeError(f"list shifts {employee_id}: {st} {body}")
        data = (body or {}).get("data") or []
        for s in data:
            sid = str(s.get("id"))
            if sid in seen:
                continue
            if str(s.get("employee_id")) != str(employee_id):
                continue
            seen.add(sid)
            shifts.append(s)
        meta = (body or {}).get("meta") or {}
        nxt = meta.get("end_cursor")
        if not meta.get("has_next_page") or not nxt or nxt == cursor:
            break
        cursor = nxt
        if len(shifts) > 20000:
            break
    return shifts


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--skip-rename", action="store_true")
    parser.add_argument("--skip-delete", action="store_true")
    args = parser.parse_args()
    if not args.dry_run and not args.apply:
        print("Use --dry-run ou --apply")
        return 2

    activate_client(CLIENT_ID)
    api = Api()

    result: Dict[str, Any] = {
        "started_at": datetime.now().isoformat(timespec="seconds"),
        "mode": "apply" if args.apply else "dry-run",
        "cast": [],
        "renames": [],
        "deleted": [],
        "created": [],
        "failed": [],
    }

    # Build plans
    for person in CAST:
        day_plan = build_day_plan(person)
        entry = {
            "factorial_id": person["factorial_id"],
            "code": person["code"],
            "name": f"{person['first_name']} {person['last_name']}",
            "tag": person["tag"],
            "days": len(day_plan),
            "total_hours": round(sum(v["hours"] for v in day_plan.values()), 2),
            "plan_preview": {
                k: {"hours": v["hours"], "kind": v["kind"]}
                for k, v in sorted(day_plan.items())
                if v["kind"] != "weekday_base"
            },
        }
        result["cast"].append(entry)
        print(
            f"{person['code']} {person['tag']} -> factorial {person['factorial_id']} "
            f"days={entry['days']} hours={entry['total_hours']}"
        )
        for k, v in sorted(entry["plan_preview"].items()):
            print(f"    {k}  {v['hours']}h  [{v['kind']}]")

    if args.dry_run:
        RUN_LOG.mkdir(parents=True, exist_ok=True)
        out = RUN_LOG / f"mx_8_examples_dryrun_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        (RUN_LOG / "mx_8_examples_latest.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"Dry-run OK — {out}")
        return 0

    # APPLY — rename + company_identifier
    if not args.skip_rename:
        print("Atualizando nomes + company_identifier…")
        for person in CAST:
            payload = {
                "id": person["factorial_id"],
                "first_name": person["first_name"],
                "last_name": person["last_name"],
                "company_identifier": person["code"],
            }
            st, body = api.put(f"employees/employees/{person['factorial_id']}", payload)
            row = {"code": person["code"], "factorial_id": person["factorial_id"], "status": st}
            if st not in (200, 201):
                row["body"] = body
                result["failed"].append({"step": "rename", **row})
                print(f"  RENAME FAIL {person['code']}: {st} {body}")
            else:
                result["renames"].append(row)
                print(f"  OK rename {person['code']} <- {person['factorial_id']}")
            time.sleep(0.05)

    # Delete Aug–Sep shifts for each cast member
    if not args.skip_delete:
        print("Apagando turnos Aug/Sep 2026 dos 8…")
        for person in CAST:
            eid = person["factorial_id"]
            shifts = list_employee_shifts(api, eid)
            to_del = [
                s
                for s in shifts
                if str(s.get("date") or "").startswith("2026-08")
                or str(s.get("date") or "").startswith("2026-09")
            ]
            print(f"  {person['code']}: {len(to_del)} shifts to delete")
            for i, s in enumerate(to_del, 1):
                st, body = api.delete(f"attendance/shifts/{s.get('id')}")
                if st in (200, 204):
                    result["deleted"].append({"id": s.get("id"), "date": s.get("date"), "code": person["code"]})
                else:
                    result["failed"].append(
                        {"step": "delete", "id": s.get("id"), "status": st, "body": body, "code": person["code"]}
                    )
                if i % 40 == 0:
                    time.sleep(0.25)
                else:
                    time.sleep(0.02)

    # Create shifts
    print("Criando turnos…")
    for person in CAST:
        day_plan = build_day_plan(person)
        eid = person["factorial_id"]
        for key, info in sorted(day_plan.items()):
            d = date.fromisoformat(key)
            payload = shift_payload(eid, d, info["hours"], info["note"])
            st, body = api.post("attendance/shifts", payload)
            row = {
                "code": person["code"],
                "date": key,
                "hours": info["hours"],
                "kind": info["kind"],
                "status": st,
            }
            if st in (200, 201):
                result["created"].append(row)
            else:
                row["body"] = body
                result["failed"].append({"step": "create", **row})
                print(f"  FAIL {person['code']} {key}: {st} {body}")
            time.sleep(0.04)
        print(f"  done {person['code']} ({len(day_plan)} days)")

    result["finished_at"] = datetime.now().isoformat(timespec="seconds")
    result["summary"] = {
        "renamed": len(result["renames"]),
        "deleted": len(result["deleted"]),
        "created": len(result["created"]),
        "failed": len(result["failed"]),
    }
    RUN_LOG.mkdir(parents=True, exist_ok=True)
    out = RUN_LOG / f"mx_8_examples_apply_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    (RUN_LOG / "mx_8_examples_latest.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("=== DONE ===")
    print(result["summary"])
    print(f"Log: {out}")
    return 0 if not result["failed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
