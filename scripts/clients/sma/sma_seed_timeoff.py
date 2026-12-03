#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Contadores de licença da SMA, a partir do manual de RH (2020) e do formulário de agosto de 2024.

Vacation, Sick, Departmental, No Pay, e os que o manual também tem:
Special Sick, Maternity, Study Leave.

Uso:
  python scripts/clients/sma/sma_seed_timeoff.py --apply
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from ultimate_collector.core.client_config import activate_client  # noqa: E402

activate_client("sma")

CLIENT_DIR = ROOT / "clients" / "sma"
sys.path.insert(0, str(CLIENT_DIR))
from api_helpers import RUN_LOG_DIR, DemoApi, save_json  # noqa: E402

COMPANY_ID = "209664"
POLICY_NAME = "SMA Leave"
EFFECTIVE_AT = "2026-04-01"


def cents(days: float) -> int:
    return int(round(days * 100))


def unwrap(body: Any) -> Dict:
    if not isinstance(body, dict):
        return {}
    data = body.get("data") or body
    if isinstance(data, list):
        return data[0] if data else {}
    return data if isinstance(data, dict) else {}


def find_by_name(items: List[Dict], name: str) -> Optional[Dict]:
    wanted = name.strip().lower()
    for item in items:
        if str(item.get("name") or "").strip().lower() == wanted:
            return item
    return None


class SmaTimeOff:
    def __init__(self) -> None:
        self.api = DemoApi()
        self.log: Dict[str, Any] = {
            "started_at": datetime.now(timezone.utc).isoformat(),
            "actions": [],
            "errors": [],
        }

    def action(self, name: str, detail: Any = None) -> None:
        self.log["actions"].append({"action": name, "detail": detail})
        print(f"- {name}: {detail}")

    def error(self, name: str, detail: Any = None) -> None:
        self.log["errors"].append({"action": name, "detail": detail})
        print(f"! ERROR {name}: {detail}")

    def ensure_leave_type(self, spec: Dict[str, Any]) -> Optional[str]:
        existing = find_by_name(self.api.list_all("timeoff/leave_types"), spec["name"])
        if existing:
            self.action("leave_type_exists", {"name": spec["name"], "id": existing.get("id")})
            return str(existing["id"])
        payload = {
            "name": spec["name"],
            "identifier": "custom",
            "color": spec["color"],
            "company_id": COMPANY_ID,
            "accrues": True,
            "approval_required": True,
            "workable": False,
            "payable": spec["payable"],
            "visibility": True,
            "editable": True,
            "details_required": False,
            "attachment": spec.get("attachment", False),
            "is_attachment_mandatory": False,
            "allow_endless": spec.get("allow_endless", False),
            "half_days_units_enabled": True,
        }
        status, body = self.api.post("timeoff/leave_types", payload)
        created = unwrap(body)
        if status in (200, 201) and created.get("id"):
            self.action("created_leave_type", {"name": spec["name"], "id": created["id"]})
            return str(created["id"])
        self.error("leave_type_failed", {"name": spec["name"], "status": status, "body": str(body)[:400]})
        return None

    def ensure_policy(self) -> Optional[str]:
        existing = find_by_name(self.api.list_all("timeoff/policies"), POLICY_NAME)
        if existing:
            self.action("policy_exists", {"id": existing.get("id")})
            return str(existing["id"])
        status, body = self.api.post(
            "timeoff/policies",
            {
                "name": POLICY_NAME,
                "main": False,
                "description": (
                    "SMA leave from the 2020 HR manual and the August 2024 leave form. "
                    "Vacation follows the financial year (April). Sick and Departmental follow the calendar year."
                ),
                "company_id": COMPANY_ID,
            },
        )
        created = unwrap(body)
        if status in (200, 201) and created.get("id"):
            self.action("created_policy", {"id": created["id"]})
            return str(created["id"])
        self.error("policy_failed", {"status": status, "body": str(body)[:400]})
        return None

    def allowance_payload(
        self,
        *,
        policy_id: str,
        leave_type_id: str,
        name: str,
        days: float,
        carry_days: float,
        max_days: float,
        cycle_start: str,
        unlimited: bool = False,
    ) -> Dict[str, Any]:
        return {
            "name": name,
            "timeoff_policy_id": policy_id,
            "leave_type_ids": [leave_type_id],
            "allowance_type": "days",
            "days_type": "working_days",
            "available_days": "all_days",
            "accrued_units_availability": "current_cycle",
            "count_holiday_as_workable": False,
            "cycle_start": cycle_start,
            "cycle_length": 12,
            "frequency": "yearly",
            "holiday_allowance_in_cents": 0 if unlimited else cents(days),
            "maximum_amount_in_cents": None if unlimited else cents(max_days),
            "carry_over_units_in_cents": 0 if unlimited else cents(carry_days),
            "expire_in_months": 12,
            "unlimited_carry_over": False,
            "unlimited_carry_over_expiration": False,
            "unlimited_holidays": unlimited,
            "unlimited_accrued_hours": False,
            "negative_counter_type": "negative_counter_disabled",
            "proration_type": "proration_disabled",
            "pto_proratio_enabled": False,
            "rounding": "decimals",
            "source_units": "base_units",
            "tenure_periods": [],
            "tenure_periods_enabled": False,
            "tenure_period_transition": "beginning_of_cycle",
            "send_notification": False,
        }

    def ensure_allowance(self, payload: Dict[str, Any]) -> Optional[str]:
        existing = find_by_name(self.api.list_all("timeoff/allowances"), payload["name"])
        if existing and str(existing.get("timeoff_policy_id")) == str(payload["timeoff_policy_id"]):
            self.action("allowance_exists", {"name": payload["name"], "id": existing.get("id")})
            return str(existing["id"])
        attempts = [payload]
        if payload["cycle_start"] != "jan":
            attempts.append({**payload, "cycle_start": "jan"})
        last = None
        for attempt in attempts:
            status, body = self.api.post("timeoff/allowances", attempt)
            created = unwrap(body)
            last = (status, body, attempt["cycle_start"])
            if status in (200, 201) and created.get("id"):
                self.action(
                    "created_allowance",
                    {
                        "name": attempt["name"],
                        "id": created["id"],
                        "cycle_start": created.get("cycle_start") or attempt["cycle_start"],
                        "days": (created.get("holiday_allowance_in_cents") or 0) / 100,
                        "unlimited": created.get("unlimited_holidays"),
                    },
                )
                return str(created["id"])
        self.error(
            "allowance_failed",
            {"name": payload["name"], "status": last[0] if last else None, "body": str(last[1])[:500] if last else None},
        )
        return None

    def assign_people(self, policy_id: str) -> None:
        employees = [
            e
            for e in self.api.list_all("employees/employees")
            if e.get("active") and not e.get("terminated_on")
        ]
        existing = self.api.list_all("timeoff/policy_assignments")
        already = {
            str(row.get("employee_id"))
            for row in existing
            if str(row.get("timeoff_policy_id")) == policy_id
        }
        ok = 0
        for emp in employees:
            eid = str(emp["id"])
            if eid in already:
                continue
            status, body = self.api.post(
                "timeoff/policy_assignments",
                {
                    "timeoff_policy_id": policy_id,
                    "employee_id": eid,
                    "effective_at": EFFECTIVE_AT,
                },
            )
            if status in (200, 201):
                ok += 1
            else:
                self.error(
                    "assign_failed",
                    {"employee_id": eid, "status": status, "body": str(body)[:300]},
                )
        self.action("policy_assigned", {"new": ok, "already": len(already), "active": len(employees)})

    def run(self) -> int:
        print("=== SMA time off counters (APPLY) ===")
        types = [
            {"name": "Vacation", "color": "1F6FEB", "payable": True},
            {"name": "Sick", "color": "CF222E", "payable": True, "attachment": True},
            {"name": "Departmental", "color": "0E8A6A", "payable": True},
            {"name": "No Pay", "color": "6E7781", "payable": False, "allow_endless": True},
            {"name": "Special Sick", "color": "E36209", "payable": True, "attachment": True},
            {"name": "Maternity", "color": "BF3989", "payable": True},
            {"name": "Study Leave", "color": "8250DF", "payable": False, "allow_endless": True},
        ]
        type_ids: Dict[str, str] = {}
        for spec in types:
            tid = self.ensure_leave_type(spec)
            if tid:
                type_ids[spec["name"]] = tid

        policy_id = self.ensure_policy()
        if not policy_id:
            self._save()
            return 1

        # days, carry, max, cycle, unlimited
        # Vacation base = grades 1-7 with under 15 years (15 days). Carryover cap is 5 days.
        counters = [
            ("Vacation", 15, 5, 20, "apr", False),
            ("Sick", 10, 0, 10, "jan", False),
            ("Departmental", 10, 0, 10, "jan", False),
            ("No Pay", 0, 0, 0, "jan", True),
            ("Special Sick", 0, 0, 0, "jan", False),
            ("Maternity", 40, 0, 40, "jan", False),
            ("Study Leave", 0, 0, 0, "jan", True),
        ]
        for name, days, carry, maximum, cycle, unlimited in counters:
            leave_id = type_ids.get(name)
            if not leave_id:
                continue
            self.ensure_allowance(
                self.allowance_payload(
                    policy_id=policy_id,
                    leave_type_id=leave_id,
                    name=name,
                    days=days,
                    carry_days=carry,
                    max_days=maximum,
                    cycle_start=cycle,
                    unlimited=unlimited,
                )
            )

        self.assign_people(policy_id)
        self._save()
        print(f"Actions: {len(self.log['actions'])} | Errors: {len(self.log['errors'])}")
        return 1 if self.log["errors"] else 0

    def _save(self) -> None:
        self.log["finished_at"] = datetime.now(timezone.utc).isoformat()
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        path = RUN_LOG_DIR / f"timeoff_{stamp}.json"
        save_json(path, self.log)
        save_json(RUN_LOG_DIR / "timeoff_latest.json", self.log)
        print(f"Wrote {path}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Create SMA time off counters")
    parser.add_argument("--apply", action="store_true", required=True)
    parser.parse_args()
    return SmaTimeOff().run()


if __name__ == "__main__":
    raise SystemExit(main())
