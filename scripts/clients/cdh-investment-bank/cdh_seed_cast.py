#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Seed cast mínimo CDH Investment Bank (company 203284).

Rename 5 pessoas, 3 teams, memberships, managers.
Não cria Goals nativos (UI) nem announcements/PDFs/reviews.

Uso:
  python scripts/clients/cdh-investment-bank/cdh_seed_cast.py --dry-run
  python scripts/clients/cdh-investment-bank/cdh_seed_cast.py --apply
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from ultimate_collector.core.client_config import activate_client  # noqa: E402

activate_client("cdh-investment-bank")

CDH_CLIENT_DIR = ROOT / "clients" / "cdh-investment-bank"
sys.path.insert(0, str(CDH_CLIENT_DIR))
from api_helpers import (  # noqa: E402
    RUN_LOG_DIR,
    CdhApi,
    load_catalog,
    normalize_name,
    save_json,
)


def emp_name(e: dict) -> str:
    return e.get("full_name") or f"{e.get('first_name', '')} {e.get('last_name', '')}".strip()


def _short(body: Any, limit: int = 240) -> Any:
    text = str(body)
    return text if len(text) <= limit else text[:limit] + "..."


class CdhCastSeeder:
    def __init__(self, apply: bool) -> None:
        self.apply = apply
        self.api = CdhApi()
        self.catalog = load_catalog()
        self.location_id: Optional[str] = None
        self.log: Dict[str, Any] = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "mode": "apply" if apply else "dry-run",
            "company_id": self.catalog.get("company_id"),
            "actions": [],
            "errors": [],
            "ids": {},
        }

    def action(self, name: str, detail: Any = None) -> None:
        self.log["actions"].append({"action": name, "detail": detail})
        print(f"  OK  {name}: {_short(detail)}")

    def error(self, name: str, detail: Any = None) -> None:
        self.log["errors"].append({"action": name, "detail": detail})
        print(f"  ERR {name}: {_short(detail)}")

    def ensure_location(self) -> Optional[str]:
        loc_cfg = self.catalog.get("location") or {}
        locations = self.api.list_all("locations/locations")
        wanted = normalize_name(loc_cfg.get("name"))
        for loc in locations:
            if normalize_name(loc.get("name")) == wanted and loc.get("name"):
                self.location_id = str(loc["id"])
                self.action("location_exists", {"id": loc["id"], "name": loc.get("name")})
                return self.location_id
        # Create CDH House (do not reuse unrelated demo workplaces)
        payload = {
            "company_id": str(self.catalog["company_id"]),
            "name": loc_cfg.get("name"),
            "country": loc_cfg.get("country_fallback") or "us",
            "timezone": loc_cfg.get("timezone") or "Africa/Johannesburg",
            "city": loc_cfg.get("city"),
            "state": loc_cfg.get("state"),
            "postal_code": loc_cfg.get("postal_code"),
            "address_line_one": loc_cfg.get("address_line_one"),
            "phone_number": loc_cfg.get("phone_number"),
            "main": True,
        }
        if not self.apply:
            self.action("dry_create_location", payload)
            self.location_id = "dry-location"
            return self.location_id
        st, body = self.api.post("locations/locations", payload)
        if st in (200, 201) and isinstance(body, dict) and body.get("id"):
            self.location_id = str(body["id"])
            self.action("created_location", {"id": self.location_id})
        else:
            self.error("create_location_failed", {"status": st, "body": body})
        return self.location_id

    def ensure_cast(self) -> Dict[str, dict]:
        employees = self.api.list_all("employees/employees")
        by_name = {normalize_name(emp_name(e)): e for e in employees}
        by_email = {
            normalize_name(e.get("email") or e.get("login_email") or ""): e
            for e in employees
            if e.get("email") or e.get("login_email")
        }
        resolved: Dict[str, dict] = {}

        for person in self.catalog["cast"]:
            emp = by_name.get(normalize_name(person["full_name"]))
            if not emp and person.get("email"):
                emp = by_email.get(normalize_name(person["email"]))

            if not emp and person.get("rename_from"):
                source = by_name.get(normalize_name(person["rename_from"]))
                if source:
                    payload = {
                        "id": str(source["id"]),
                        "first_name": person["first_name"],
                        "last_name": person["last_name"],
                    }
                    if not self.apply:
                        self.action(
                            "dry_rename_employee",
                            {"from": person["rename_from"], **payload},
                        )
                        emp = {**source, **payload, "full_name": person["full_name"]}
                    else:
                        st, body = self.api.put(
                            f"employees/employees/{source['id']}", payload
                        )
                        if st in (200, 201):
                            self.action(
                                "renamed_employee",
                                {
                                    "from": person["rename_from"],
                                    "to": person["full_name"],
                                    "id": source["id"],
                                },
                            )
                            emp = body if isinstance(body, dict) else {**source, **payload}
                            by_name[normalize_name(person["full_name"])] = emp
                        else:
                            self.error(
                                "rename_employee_failed",
                                {"status": st, "body": body, "payload": payload},
                            )

            if not emp:
                self.error(
                    "cast_employee_missing",
                    {
                        "full_name": person["full_name"],
                        "rename_from": person.get("rename_from"),
                    },
                )
                continue

            if emp.get("active") is False or emp.get("terminated_on"):
                self.error(
                    "cast_inactive",
                    {
                        "full_name": person["full_name"],
                        "terminated_on": emp.get("terminated_on"),
                    },
                )
                continue

            if self.apply and self.location_id and not str(self.location_id).startswith("dry-"):
                if str(emp.get("location_id")) != str(self.location_id):
                    updates = {"id": str(emp["id"]), "location_id": self.location_id}
                    st, body = self.api.put(f"employees/employees/{emp['id']}", updates)
                    self.action(
                        "aligned_location",
                        {"name": person["full_name"], "status": st},
                    )
                    if st in (200, 201) and isinstance(body, dict):
                        emp = body

            resolved[person["full_name"]] = {
                **person,
                "employee_id": str(emp["id"]),
                "access_id": str(emp.get("access_id")),
                "current_manager_id": str(emp["manager_id"]) if emp.get("manager_id") else None,
            }

        self.log["ids"]["cast"] = {
            k: {
                "employee_id": v["employee_id"],
                "access_id": v["access_id"],
                "team_key": v["team_key"],
                "star_scorecard": bool(v.get("star_scorecard")),
            }
            for k, v in resolved.items()
        }
        return resolved

    def ensure_teams(self, cast: Dict[str, dict]) -> Dict[str, str]:
        teams = self.api.list_all("teams/teams")
        by_name = {normalize_name(t.get("name")): t for t in teams if t.get("name")}
        team_ids: Dict[str, str] = {}

        for team in self.catalog["teams"]:
            existing = by_name.get(normalize_name(team["name"]))
            if existing:
                team_ids[team["key"]] = str(existing["id"])
                self.action(
                    "team_exists",
                    {"key": team["key"], "id": existing["id"], "name": team["name"]},
                )
                continue
            payload = {
                "name": team["name"],
                "description": f"CDH cascading goals demo team ({team['key']})",
            }
            if not self.apply:
                self.action("dry_create_team", payload)
                team_ids[team["key"]] = f"dry-{team['key']}"
                continue
            status, body = self.api.post("teams/teams", payload)
            if status in (200, 201) and isinstance(body, dict) and body.get("id"):
                team_ids[team["key"]] = str(body["id"])
                self.action("created_team", {"id": body["id"], "name": team["name"]})
            else:
                self.error(
                    "create_team_failed",
                    {"status": status, "body": body, "payload": payload},
                )

        memberships = self.api.list_all("teams/memberships")
        membership_index = {
            (str(m.get("team_id")), str(m.get("employee_id"))): m for m in memberships
        }
        lead_by_team = {t["key"]: t.get("lead") for t in self.catalog["teams"]}

        for person in cast.values():
            team_key = person["team_key"]
            team_id = team_ids.get(team_key)
            if not team_id or str(team_id).startswith("dry-"):
                self.action("dry_skip_membership", person["full_name"])
                continue
            key = (team_id, person["employee_id"])
            is_lead = lead_by_team.get(team_key) == person["full_name"]
            if key in membership_index:
                self.action(
                    "membership_exists",
                    {"employee": person["full_name"], "team_id": team_id, "lead": is_lead},
                )
                continue
            payload = {
                "team_id": team_id,
                "employee_id": person["employee_id"],
                "lead": is_lead,
            }
            if not self.apply:
                self.action("dry_create_membership", payload)
                continue
            status, body = self.api.post("teams/memberships", payload)
            if status in (200, 201):
                self.action(
                    "created_membership",
                    {"employee": person["full_name"], "team_id": team_id, "lead": is_lead},
                )
            else:
                self.error(
                    "create_membership_failed",
                    {"status": status, "body": body, "payload": payload},
                )

        self.log["ids"]["teams"] = team_ids
        return team_ids

    def update_managers(self, cast: Dict[str, dict]) -> None:
        for employee_name, manager_name in self.catalog["manager_map"].items():
            emp = cast.get(employee_name)
            if not emp:
                continue
            desired_manager_id = None
            if manager_name:
                mgr = cast.get(manager_name)
                if not mgr:
                    self.error(
                        "manager_missing_in_cast",
                        {"employee": employee_name, "manager": manager_name},
                    )
                    continue
                desired_manager_id = mgr["employee_id"]
            if emp.get("current_manager_id") == desired_manager_id:
                self.action(
                    "manager_ok",
                    {"employee": employee_name, "manager_id": desired_manager_id},
                )
                continue
            payload = {"id": emp["employee_id"], "manager_id": desired_manager_id}
            if not self.apply:
                self.action("dry_update_manager", {"employee": employee_name, **payload})
                continue
            status, body = self.api.put(
                f"employees/employees/{emp['employee_id']}", payload
            )
            if status in (200, 201):
                self.action(
                    "updated_manager",
                    {"employee": employee_name, "manager_id": desired_manager_id},
                )
            else:
                self.error(
                    "update_manager_failed",
                    {"status": status, "body": body, "payload": payload},
                )

    def run(self) -> int:
        print(f"=== CDH cast seed ({'APPLY' if self.apply else 'DRY-RUN'}) ===")
        self.ensure_location()
        cast = self.ensure_cast()
        self.ensure_teams(cast)
        self.update_managers(cast)

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        mode = "apply" if self.apply else "dryrun"
        out = RUN_LOG_DIR / f"seed_cast_{mode}_{stamp}.json"
        latest = RUN_LOG_DIR / "seed_cast_latest.json"
        save_json(out, self.log)
        save_json(latest, self.log)
        print(f"Wrote {out}")
        print(f"Errors: {len(self.log['errors'])}")
        return 1 if self.log["errors"] else 0


def main() -> int:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--dry-run", action="store_true")
    group.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    return CdhCastSeeder(apply=args.apply).run()


if __name__ == "__main__":
    raise SystemExit(main())
