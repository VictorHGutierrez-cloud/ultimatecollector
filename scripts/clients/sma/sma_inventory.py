#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Inventário leve da conta SMA (company 209664). Só leitura."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from ultimate_collector.core.client_config import activate_client  # noqa: E402

activate_client("sma")

CLIENT_DIR = ROOT / "clients" / "sma"
sys.path.insert(0, str(CLIENT_DIR))
from api_helpers import RUN_LOG_DIR, DemoApi, emp_name, save_json  # noqa: E402


def main() -> int:
    api = DemoApi()
    print("=== SMA inventory ===")
    employees = api.list_all("employees/employees")
    teams = api.list_all("teams/teams")
    locations = api.list_all("locations/locations")
    legal_entities = api.list_all("companies/legal_entities")
    groups = api.list_all("posts/groups")
    active = [e for e in employees if e.get("active") and not e.get("terminated_on")]
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "company_id": "209664",
        "counts": {
            "employees": len(employees),
            "active_employees": len(active),
            "teams": len(teams),
            "locations": len(locations),
            "legal_entities": len(legal_entities),
            "post_groups": len(groups),
        },
        "active_employees": [
            {"id": e.get("id"), "name": emp_name(e), "email": e.get("email"), "location_id": e.get("location_id")}
            for e in active
        ],
        "locations": [
            {"id": loc.get("id"), "name": loc.get("name"), "city": loc.get("city"), "country": loc.get("country"), "main": loc.get("main")}
            for loc in locations
        ],
        "teams": [{"id": team.get("id"), "name": team.get("name")} for team in teams],
        "legal_entities": [
            {"id": le.get("id"), "legal_name": le.get("legal_name"), "currency": le.get("currency"), "country": le.get("country")}
            for le in legal_entities
        ],
        "post_groups": [{"id": group.get("id"), "title": group.get("title")} for group in groups],
    }
    save_json(RUN_LOG_DIR / "inventory.json", payload)
    print(
        f"employees={len(employees)} active={len(active)} teams={len(teams)} "
        f"locations={len(locations)} legal_entities={len(legal_entities)}"
    )
    print(f"Wrote {RUN_LOG_DIR / 'inventory.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
