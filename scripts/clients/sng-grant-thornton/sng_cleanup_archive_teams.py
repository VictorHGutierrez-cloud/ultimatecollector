#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Realoca pessoas dos times (Archive) para times SNG e apaga os times antigos.

Uso:
  python scripts/clients/sng-grant-thornton/sng_cleanup_archive_teams.py --apply
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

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


def delete_membership(api: SngApi, membership_id: str) -> int:
    url = api.client._build_url(api.resource(f"teams/memberships/{membership_id}"))
    response = api.client.session.delete(url, headers=api.client._get_headers(), timeout=60)
    return response.status_code


def delete_team(api: SngApi, team_id: str) -> tuple[int, Any]:
    url = api.client._build_url(api.resource(f"teams/teams/{team_id}"))
    response = api.client.session.delete(url, headers=api.client._get_headers(), timeout=60)
    try:
        body = response.json() if response.content else None
    except Exception:
        body = {"raw": response.text[:500]}
    return response.status_code, body


def target_sng_key(archive_name: str) -> str:
    n = archive_name.lower()
    if "people" in n:
        return "people"
    if any(x in n for x in ("corporate", "manager", "finance", "executive")):
        return "executive"
    if any(x in n for x in ("marketing", "design", "technology", "development", "advisory")):
        return "advisory"
    if any(x in n for x in ("tax",)):
        return "tax"
    # retail, sales, trainees, warehouse, default
    return "assurance"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", required=True)
    args = parser.parse_args()
    assert args.apply

    api = SngApi()
    catalog = load_catalog()
    log: Dict[str, Any] = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "actions": [],
        "errors": [],
    }

    teams = api.list_all("teams/teams")
    sng_by_key = {}
    for tdef in catalog["teams"]:
        match = next(
            (t for t in teams if normalize_name(t.get("name")) == normalize_name(tdef["name"])),
            None,
        )
        if match:
            sng_by_key[tdef["key"]] = str(match["id"])
    print("SNG team ids:", sng_by_key)

    archive_teams = [t for t in teams if str(t.get("name", "")).startswith("(Archive)")]
    archive_ids = {str(t["id"]) for t in archive_teams}
    sng_ids = set(sng_by_key.values())

    employees = api.list_all("employees/employees")
    active = {
        str(e["id"]): e
        for e in employees
        if e.get("active") is not False and not e.get("terminated_on")
    }
    by_name = {normalize_name(emp_name(e)): e for e in employees}

    # Preferred team for cast from catalog
    preferred: Dict[str, str] = {}
    for person in catalog["cast"]:
        emp = by_name.get(normalize_name(person["full_name"]))
        if not emp:
            continue
        key = person.get("team_key")
        if key in sng_by_key:
            preferred[str(emp["id"])] = sng_by_key[key]

    memberships = api.list_all("teams/memberships")
    # Map employee -> current SNG memberships
    in_sng: Set[str] = set()
    for m in memberships:
        if str(m.get("team_id")) in sng_ids:
            in_sng.add(str(m.get("employee_id")))

    # Heuristic target for people still only on archive teams
    archive_home: Dict[str, str] = {}
    for t in archive_teams:
        key = target_sng_key(str(t.get("name") or ""))
        tid = sng_by_key.get(key)
        if not tid:
            continue
        for eid in t.get("employee_ids") or []:
            eid = str(eid)
            if eid not in preferred:
                archive_home.setdefault(eid, tid)

    # 1) Ensure everyone active is on an SNG team
    for eid, emp in active.items():
        if eid in in_sng:
            continue
        target = preferred.get(eid) or archive_home.get(eid) or sng_by_key.get("assurance")
        if not target:
            continue
        payload = {"team_id": target, "employee_id": eid, "lead": False}
        st, body = api.post("teams/memberships", payload)
        ok = st in (200, 201)
        print(f"- add {emp_name(emp)} -> team {target} ({st})")
        log["actions"].append(
            {"action": "added_to_sng", "employee_id": eid, "team_id": target, "status": st}
        )
        if ok:
            in_sng.add(eid)
        else:
            log["errors"].append({"add_membership": body, "employee_id": eid})

    # Also ensure cast preferred team membership exists (even if already in another SNG)
    memberships = api.list_all("teams/memberships")
    membership_index = {
        (str(m.get("team_id")), str(m.get("employee_id"))): m for m in memberships
    }
    for person in catalog["cast"]:
        emp = by_name.get(normalize_name(person["full_name"]))
        if not emp:
            continue
        eid = str(emp["id"])
        key = person.get("team_key")
        tid = sng_by_key.get(key)
        if not tid:
            continue
        if (tid, eid) in membership_index:
            continue
        is_lead = any(
            t.get("lead") == person["full_name"] for t in catalog["teams"] if t.get("key") == key
        )
        st, body = api.post(
            "teams/memberships",
            {"team_id": tid, "employee_id": eid, "lead": bool(is_lead)},
        )
        print(f"- ensure cast {person['full_name']} on {key} lead={is_lead} ({st})")
        log["actions"].append(
            {
                "action": "ensure_cast_membership",
                "employee": person["full_name"],
                "team_key": key,
                "status": st,
            }
        )
        if st not in (200, 201):
            log["errors"].append({"ensure_cast": body, "employee": person["full_name"]})

    # 2) Remove ALL memberships from archive teams
    memberships = api.list_all("teams/memberships")
    removed = 0
    for m in memberships:
        if str(m.get("team_id")) not in archive_ids:
            continue
        st = delete_membership(api, str(m["id"]))
        print(f"- remove archive membership {m.get('id')} emp={m.get('employee_id')} team={m.get('team_id')} ({st})")
        log["actions"].append(
            {
                "action": "removed_archive_membership",
                "membership_id": m.get("id"),
                "employee_id": m.get("employee_id"),
                "team_id": m.get("team_id"),
                "status": st,
            }
        )
        if st in (200, 204):
            removed += 1
        else:
            log["errors"].append({"remove_membership": m.get("id"), "status": st})

    # 3) Delete archive teams (retry after emptying)
    teams = api.list_all("teams/teams")
    deleted = 0
    for t in teams:
        if not str(t.get("name", "")).startswith("(Archive)"):
            continue
        # strip any leftover members first
        for eid in list(t.get("employee_ids") or []):
            # find membership id
            memberships = api.list_all("teams/memberships")
            for m in memberships:
                if str(m.get("team_id")) == str(t["id"]) and str(m.get("employee_id")) == str(eid):
                    delete_membership(api, str(m["id"]))
        st, body = delete_team(api, str(t["id"]))
        print(f"- delete team {t.get('name')} ({st})")
        log["actions"].append(
            {"action": "deleted_archive_team", "id": t.get("id"), "name": t.get("name"), "status": st}
        )
        if st in (200, 204):
            deleted += 1
        else:
            log["errors"].append({"delete_team": t.get("name"), "status": st, "body": body})

    # Verify
    teams = api.list_all("teams/teams")
    remaining_archive = [t.get("name") for t in teams if str(t.get("name", "")).startswith("(Archive)")]
    sng_now = [
        {"name": t.get("name"), "members": len(t.get("employee_ids") or []), "leads": t.get("lead_ids")}
        for t in teams
        if str(t.get("name", "")).startswith("SNG")
    ]
    log["removed_memberships"] = removed
    log["deleted_teams"] = deleted
    log["remaining_archive"] = remaining_archive
    log["sng_teams"] = sng_now
    log["finished_at"] = datetime.now(timezone.utc).isoformat()
    out = RUN_LOG_DIR / "cleanup_archive_teams_latest.json"
    save_json(out, log)
    print(f"Wrote {out}")
    print("Remaining archive:", remaining_archive)
    print("SNG teams now:")
    for row in sng_now:
        print(" ", row)
    return 1 if remaining_archive or log["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
