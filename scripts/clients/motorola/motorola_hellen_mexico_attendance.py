#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Motorola — limpar ponto da Hellen e popular cenários México (extras / domingo / festivo).

Fonte: e-mail do cliente + Excel "Ejemplo reporte incidencias.xlsx" (2q Sep 2026).
Hellen Factorial id: 7629134

Modelo de horas:
- Dias úteis com OT: jornada base 08:00–16:00 (8h) + horas extras do exemplo.
- Domingo / festivo: só as horas do exemplo (sem base 8h).

Uso (raiz do repo):
  python scripts/clients/motorola/motorola_hellen_mexico_attendance.py --dry-run
  python scripts/clients/motorola/motorola_hellen_mexico_attendance.py --apply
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
HELLEN_ID = "7629134"
TZ = ZoneInfo("America/Mexico_City")
RUN_LOG = ROOT / "clients" / CLIENT_ID / "run_log"

# Pacote de teste (não dá para metar TODOS os colaboradores no mesmo dia sem conflito).
# Cobre: corte de quinzena + 9h dobles/triples, prima dominical, festivo 16/Sep, domingo 12h.
BASE_WEEKDAY_HOURS = 8
BASE_START = (8, 0)  # 08:00

SCENARIOS: List[Dict[str, Any]] = [
    # Oscar 13019424 — semana cortada pela quinzena (e-mail)
    {
        "date": "2026-09-09",
        "ot_hours": 4,
        "kind": "weekday_ot",
        "tag": "oscar_prev_edge",
        "note": "Oscar: 4h OT qua 9 (caiu na quinzena anterior no relato)",
    },
    {
        "date": "2026-09-10",
        "ot_hours": 4,
        "kind": "weekday_ot",
        "tag": "oscar_thu",
        "note": "Oscar: 4h OT qui 10",
    },
    {
        "date": "2026-09-11",
        "ot_hours": 3,
        "kind": "weekday_ot",
        "tag": "oscar_fri_split",
        "note": "Oscar: 3h OT sex 11 — 1h doble + 2h triple se a semana já tinha 8h dobles",
    },
    # Marlene 13024765 — stress de extras (Excel 2q; e-mail ~24h/semana)
    {
        "date": "2026-09-12",
        "ot_hours": 12,
        "kind": "weekday_ot",
        "tag": "marlene_sat",
        "note": "Marlene: 12h extras sáb 12 (semana 10-13)",
    },
    # Prima dominical — Luis 13004783 / Armando 13030723
    {
        "date": "2026-09-13",
        "total_hours": 8,
        "kind": "sunday",
        "tag": "prima_domingo_1",
        "note": "Domingo trabalhado — prima dominical 25% (1º domingo)",
    },
    # Anallancy-ish: extras sem estourar 9h na semana 14-20
    {
        "date": "2026-09-14",
        "ot_hours": 5,
        "kind": "weekday_ot",
        "tag": "anallancy_mon",
        "note": "Extras 5h (caminho dobles sem >9 na semana)",
    },
    {
        "date": "2026-09-15",
        "ot_hours": 4,
        "kind": "weekday_ot",
        "tag": "anallancy_tue",
        "note": "Extras 4h (total semana até aqui 9h dobles)",
    },
    # Festivo 16/Sep México — Esequiel 12h
    {
        "date": "2026-09-16",
        "total_hours": 12,
        "kind": "holiday",
        "tag": "festivo_12h",
        "note": "16 Sep festivo oficial MX — 12h laboradas (Esequiel)",
    },
    {
        "date": "2026-09-18",
        "ot_hours": 12,
        "kind": "weekday_ot",
        "tag": "marlene_thu_w2",
        "note": "Marlene: 12h extras (semana 14-20)",
    },
    {
        "date": "2026-09-19",
        "ot_hours": 12,
        "kind": "weekday_ot",
        "tag": "marlene_fri_w2",
        "note": "Marlene: 12h extras (semana 14-20)",
    },
    # Victoria 13020981 — domingo 20 com 12h (9 dobles + 3 triples)
    {
        "date": "2026-09-20",
        "total_hours": 12,
        "kind": "sunday",
        "tag": "victoria_domingo_12h",
        "note": "Victoria: 12h domingo — 9 dobles + 3 triples na semana",
    },
    {
        "date": "2026-09-25",
        "ot_hours": 12,
        "kind": "weekday_ot",
        "tag": "marlene_fri_w3",
        "note": "Marlene: 12h extras (semana 21-25)",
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


def list_hellen_shifts(api: Api) -> List[Dict[str, Any]]:
    shifts: List[Dict[str, Any]] = []
    cursor = None
    seen = set()
    while True:
        params: Dict[str, Any] = {"employee_ids[]": HELLEN_ID, "limit": 100}
        if cursor:
            params["after"] = cursor
        st, body = api.get("attendance/shifts", params)
        if st != 200:
            raise RuntimeError(f"list shifts failed: {st} {body}")
        data = (body or {}).get("data") or []
        for s in data:
            sid = str(s.get("id"))
            if sid in seen:
                continue
            if str(s.get("employee_id")) != str(HELLEN_ID):
                continue
            seen.add(sid)
            shifts.append(s)
        meta = (body or {}).get("meta") or {}
        if not meta.get("has_next_page"):
            # some tenants return >limit without cursor; break if no growth
            if not meta.get("end_cursor") or meta.get("end_cursor") == cursor:
                break
            cursor = meta.get("end_cursor")
        else:
            cursor = meta.get("end_cursor")
        if not cursor:
            break
        # safety
        if len(shifts) > 20000:
            break
    return shifts


def scenario_to_shift(sc: Dict[str, Any]) -> Dict[str, Any]:
    d = date.fromisoformat(sc["date"])
    start_h, start_m = BASE_START
    if sc["kind"] == "weekday_ot":
        total = BASE_WEEKDAY_HOURS + float(sc["ot_hours"])
    else:
        total = float(sc["total_hours"])

    # Evitar atravessar meia-noite (confunde domingo / festivo / referência do dia).
    # Se 08:00 + total > 24h, começa mais cedo no mesmo dia.
    end_minutes = start_h * 60 + start_m + int(round(total * 60))
    if end_minutes > 24 * 60:
        start_h = 0
        start_m = 0
        end_minutes = int(round(total * 60))
        if end_minutes > 24 * 60:
            raise ValueError(f"Turno >24h não suportado: {sc}")

    cin_dt = datetime(d.year, d.month, d.day, start_h, start_m, tzinfo=TZ)
    cout_dt = cin_dt + timedelta(minutes=int(round(total * 60)))
    if cout_dt.date() != d:
        raise ValueError(f"clock_out saiu do dia {d}: {cin_dt} → {cout_dt}")

    obs = f"[MX-TEST:{sc['tag']}] {sc['note']}"
    return {
        "employee_id": HELLEN_ID,
        "date": d.isoformat(),
        "clock_in": cin_dt.isoformat(),
        "clock_out": cout_dt.isoformat(),
        "workable": True,
        "observations": obs,
        "_meta": {
            "kind": sc["kind"],
            "tag": sc["tag"],
            "total_hours": total,
            "ot_hours": sc.get("ot_hours"),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--skip-delete", action="store_true", help="Não apaga turnos existentes")
    args = parser.parse_args()
    if not args.dry_run and not args.apply:
        print("Use --dry-run ou --apply")
        return 2

    activate_client(CLIENT_ID)
    api = Api()
    planned = [scenario_to_shift(sc) for sc in SCENARIOS]

    print(f"Hellen id={HELLEN_ID}")
    existing = list_hellen_shifts(api)
    print(f"Turnos atuais da Hellen: {len(existing)}")
    print(f"Turnos planejados: {len(planned)}")
    for p in planned:
        m = p["_meta"]
        print(f"  {p['date']}  {m['total_hours']}h  [{m['tag']}]  {p['clock_in']} → {p['clock_out']}")

    result: Dict[str, Any] = {
        "started_at": datetime.now().isoformat(timespec="seconds"),
        "mode": "apply" if args.apply else "dry-run",
        "hellen_id": HELLEN_ID,
        "existing_count": len(existing),
        "planned": [{k: v for k, v in p.items()} for p in planned],
        "deleted": [],
        "created": [],
        "failed_delete": [],
        "failed_create": [],
    }

    if args.dry_run:
        out = RUN_LOG / f"hellen_mx_attendance_dryrun_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        RUN_LOG.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        (RUN_LOG / "hellen_mx_attendance_latest.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"Dry-run OK — nada gravado. Log: {out}")
        return 0

    # APPLY
    if not args.skip_delete:
        print(f"Apagando {len(existing)} turnos…")
        for i, s in enumerate(existing, 1):
            sid = s.get("id")
            st, body = api.delete(f"attendance/shifts/{sid}")
            row = {"id": sid, "date": s.get("date"), "status": st}
            if st in (200, 204):
                result["deleted"].append(row)
            else:
                row["body"] = body
                result["failed_delete"].append(row)
                if len(result["failed_delete"]) <= 5:
                    print(f"  DELETE FAIL {sid}: {st} {body}")
            if i % 50 == 0:
                print(f"  … {i}/{len(existing)}")
                time.sleep(0.3)
            else:
                time.sleep(0.03)
        print(f"Apagados: {len(result['deleted'])}  falhas: {len(result['failed_delete'])}")

    print("Criando turnos de teste…")
    for p in planned:
        payload = {k: v for k, v in p.items() if not k.startswith("_")}
        st, body = api.post("attendance/shifts", payload)
        row = {"date": p["date"], "tag": p["_meta"]["tag"], "status": st, "payload": payload}
        if st in (200, 201):
            row["response"] = body
            result["created"].append(row)
            print(f"  OK {p['date']} [{p['_meta']['tag']}]")
        else:
            row["body"] = body
            result["failed_create"].append(row)
            print(f"  FAIL {p['date']}: {st} {body}")
        time.sleep(0.08)

    result["finished_at"] = datetime.now().isoformat(timespec="seconds")
    result["summary"] = {
        "deleted": len(result["deleted"]),
        "failed_delete": len(result["failed_delete"]),
        "created": len(result["created"]),
        "failed_create": len(result["failed_create"]),
    }
    RUN_LOG.mkdir(parents=True, exist_ok=True)
    out = RUN_LOG / f"hellen_mx_attendance_apply_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    (RUN_LOG / "hellen_mx_attendance_latest.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("=== DONE ===")
    print(result["summary"])
    print(f"Log: {out}")
    return 0 if not result["failed_create"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
