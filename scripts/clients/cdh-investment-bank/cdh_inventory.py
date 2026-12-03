#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Inventário da conta Factorial — CDH Investment Bank (company 203284)."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from ultimate_collector.core.client_config import activate_client  # noqa: E402

activate_client("cdh-investment-bank")

CDH_CLIENT_DIR = ROOT / "clients" / "cdh-investment-bank"
sys.path.insert(0, str(CDH_CLIENT_DIR))
from api_helpers import (  # noqa: E402
    DEMO_DIR,
    RUN_LOG_DIR,
    CdhApi,
    load_catalog,
    normalize_name,
    save_json,
)


def probe(api: CdhApi, path: str) -> dict:
    status, body = api.get(path, params={"limit": 5})
    count = None
    sample = []
    if status == 200 and isinstance(body, dict):
        data = body.get("data") or []
        if isinstance(data, list):
            count = len(data)
            sample = data[:3]
        elif isinstance(data, dict):
            count = 1
            sample = [data]
    return {
        "path": path,
        "status": status,
        "ok": status == 200,
        "sample_count": count,
        "error": None if status == 200 else body,
        "sample": sample,
    }


def emp_name(e: dict) -> str:
    return e.get("full_name") or f"{e.get('first_name', '')} {e.get('last_name', '')}".strip()


def main() -> int:
    api = CdhApi()
    catalog = load_catalog()

    print("=== CDH Investment Bank Inventory ===")
    print(f"BASE_URL={api.config.BASE_URL}")
    print(f"API_VERSION={api.version}")
    print(f"COMPANY_FOCUS={catalog.get('company_id')}")
    print(f"SCOPE={catalog.get('scope')} YEAR={catalog.get('year')}")

    endpoints = [
        "api_public/credentials",
        "employees/employees",
        "teams/teams",
        "locations/locations",
        "companies/legal_entities",
        "performance/review_processes",
    ]
    probes = {ep: probe(api, ep) for ep in endpoints}

    employees = api.list_all("employees/employees") if probes["employees/employees"]["ok"] else []
    teams = api.list_all("teams/teams") if probes["teams/teams"]["ok"] else []
    locations = api.list_all("locations/locations") if probes["locations/locations"]["ok"] else []

    cast_names = {normalize_name(p["full_name"]) for p in catalog["cast"]}
    rename_from = {normalize_name(p.get("rename_from") or "") for p in catalog["cast"]}
    cast_hits = []
    rename_hits = []
    for e in employees:
        n = normalize_name(emp_name(e))
        if n in cast_names:
            cast_hits.append(emp_name(e))
        if n in rename_from:
            rename_hits.append(emp_name(e))

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "company_id": catalog.get("company_id"),
        "probes": {k: {kk: vv for kk, vv in v.items() if kk != "sample"} for k, v in probes.items()},
        "counts": {
            "employees": len(employees),
            "teams": len(teams),
            "locations": len(locations),
        },
        "cast_already_present": cast_hits,
        "rename_sources_found": rename_hits,
        "employee_names": [emp_name(e) for e in employees[:80]],
        "team_names": [t.get("name") for t in teams[:40]],
        "cascading_goals_planned": len(catalog.get("cascading_goals") or []),
    }
    save_json(RUN_LOG_DIR / "inventory.json", payload)

    report_lines = [
        "# CDH Investment Bank — Inventory",
        "",
        f"- Generated: {payload['generated_at']}",
        f"- Company: {catalog.get('company_id')}",
        f"- Employees: {len(employees)}",
        f"- Teams: {len(teams)}",
        f"- Locations: {len(locations)}",
        f"- Cast already present: {', '.join(cast_hits) or '(none)'}",
        f"- Rename sources found: {', '.join(rename_hits) or '(none)'}",
        f"- Cascading goals planned in catalog: {payload['cascading_goals_planned']}",
        "",
        "## Endpoint probes",
        "",
    ]
    for ep, info in probes.items():
        report_lines.append(f"- `{ep}` → status {info['status']} ok={info['ok']}")
    report_path = DEMO_DIR / "inventory_report.md"
    report_path.write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    print(f"Wrote {RUN_LOG_DIR / 'inventory.json'}")
    print(f"Wrote {report_path}")
    print(f"Rename sources found: {rename_hits}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
