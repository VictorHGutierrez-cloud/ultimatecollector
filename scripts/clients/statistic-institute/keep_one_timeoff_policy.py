#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Make the SIJ Vacation policy the one in force.

The API key can update an assignment but cannot delete one (403 Forbidden).
Factorial treats the later assignment as the policy that replaces the earlier
one. When the old template policy starts on the same day as SIJ, or later,
this script moves the old start date to the day before the SIJ start date.

It does not remove the historical line. It does not take away someone's only
policy, and it does not assign a policy to someone who has none.

Usage (repo root):
  python scripts/clients/statistic-institute/keep_one_timeoff_policy.py --dry-run
  python scripts/clients/statistic-institute/keep_one_timeoff_policy.py
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from ultimate_collector.core.client_config import activate_client
from ultimate_collector.core.config import Config

CLIENT_ID = "statistic-institute"
RUN_LOG = ROOT / "clients" / CLIENT_ID / "run_log"


def _load_api_class():
    path = Path(__file__).resolve().parent / "reset_timeoff_clean_2026.py"
    spec = importlib.util.spec_from_file_location("reset_timeoff_clean_2026", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.Api


def _is_sij(name: str) -> bool:
    return "sij vacation" in (name or "").lower()


def _rank(name: str, effective_at: str) -> tuple:
    """Prefer classic SIJ 15/20/21/25 over Worked Time, then the latest start."""
    lowered = (name or "").lower()
    if "worked" in lowered:
        kind = 1
    elif "sij vacation" in lowered:
        kind = 0
    else:
        kind = 2
    digits = (effective_at or "").replace("-", "")[:8]
    start = int(digits) if digits.isdigit() else 0
    return (kind, -start)


def plan(api) -> Dict[str, Any]:
    assignments = api.list_all("timeoff/policy_assignments")
    policies = api.list_all("timeoff/policies")
    employees = api.list_all("employees/employees")
    pol_name = {str(p.get("id")): (p.get("name") or "") for p in policies}
    emp_name = {
        str(e.get("id")): (e.get("full_name") or f"{e.get('first_name', '')} {e.get('last_name', '')}").strip()
        for e in employees
    }

    by_emp: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for row in assignments:
        eid = str(row.get("employee_id") or "")
        if not eid:
            continue
        named = dict(row)
        named["policy_name"] = pol_name.get(str(row.get("timeoff_policy_id")), "")
        named["employee_name"] = emp_name.get(eid, eid)
        by_emp[eid].append(named)

    delete_rows: List[Dict[str, Any]] = []
    kept: List[Dict[str, Any]] = []
    already_one: List[Dict[str, Any]] = []
    no_sij_multi: List[Dict[str, Any]] = []

    for eid, rows in by_emp.items():
        sij = [r for r in rows if _is_sij(r.get("policy_name") or "")]
        other = [r for r in rows if not _is_sij(r.get("policy_name") or "")]
        if len(rows) == 1:
            already_one.append(
                {
                    "employee_id": eid,
                    "employee_name": rows[0].get("employee_name"),
                    "policy_name": rows[0].get("policy_name"),
                    "effective_at": rows[0].get("effective_at"),
                }
            )
            continue
        if not sij:
            no_sij_multi.append(
                {
                    "employee_id": eid,
                    "employee_name": rows[0].get("employee_name"),
                    "policies": [r.get("policy_name") for r in rows],
                }
            )
            continue
        sij_sorted = sorted(sij, key=lambda r: _rank(r.get("policy_name") or "", r.get("effective_at") or ""))
        keep = sij_sorted[0]
        kept.append(
            {
                "employee_id": eid,
                "employee_name": keep.get("employee_name"),
                "assignment_id": keep.get("id"),
                "policy_name": keep.get("policy_name"),
                "effective_at": keep.get("effective_at"),
            }
        )
        for extra in sij_sorted[1:] + other:
            delete_rows.append(
                {
                    "employee_id": eid,
                    "employee_name": extra.get("employee_name"),
                    "assignment_id": extra.get("id"),
                    "policy_id": extra.get("timeoff_policy_id"),
                    "policy_name": extra.get("policy_name"),
                    "effective_at": extra.get("effective_at"),
                    "kept_policy": keep.get("policy_name"),
                    "kept_effective_at": keep.get("effective_at"),
                }
            )

    missing = [
        {"employee_id": eid, "employee_name": emp_name.get(eid, eid)}
        for eid in emp_name
        if eid not in by_emp
    ]
    return {
        "assignments_total": len(assignments),
        "employees_total": len(emp_name),
        "delete": delete_rows,
        "keep": kept,
        "already_one": already_one,
        "no_sij_but_several": no_sij_multi,
        "no_policy": missing,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    activate_client(CLIENT_ID)
    Config.reload()
    api = _load_api_class()()
    result = plan(api)
    result["dry_run"] = args.dry_run
    result["started_at"] = datetime.now(timezone.utc).isoformat()

    to_shift = []
    already_before = []
    for row in result["delete"]:
        old_day = (row.get("effective_at") or "")[:10]
        keep_day = (row.get("kept_effective_at") or "")[:10]
        if not old_day or not keep_day:
            row["skip"] = "missing date"
            already_before.append(row)
            continue
        if old_day < keep_day:
            row["skip"] = "already starts before SIJ"
            already_before.append(row)
            continue
        new_day = (datetime.strptime(keep_day, "%Y-%m-%d").date() - timedelta(days=1)).isoformat()
        row["new_effective_at"] = new_day
        to_shift.append(row)
    result["shift"] = to_shift
    result["already_before_sij"] = already_before

    print(f"Assignments: {result['assignments_total']}")
    print(f"Old policies to move one day before SIJ: {len(to_shift)}")
    print(f"Old policies already before SIJ: {len(already_before)}")
    print(f"SIJ policy kept for: {len(result['keep'])}")
    print(f"Already one policy: {len(result['already_one'])}")
    print(f"Several policies but none is SIJ (left untouched): {len(result['no_sij_but_several'])}")
    print(f"No policy at all (left untouched): {len(result['no_policy'])}")

    if not args.dry_run:
        shifted = []
        for row in to_shift:
            payload = {
                "id": int(row["assignment_id"]),
                "timeoff_policy_id": int(row["policy_id"]),
                "effective_at": row["new_effective_at"],
            }
            status, body = api.put(f"timeoff/policy_assignments/{row['assignment_id']}", payload)
            row_out = dict(row)
            row_out["status"] = status
            if status not in (200, 201):
                row_out["body"] = body
                print(f"FAIL {row['employee_name']} {row['policy_name']}: {status}")
            else:
                print(
                    f"{row['employee_name']}: {row['policy_name']} "
                    f"{row['effective_at']} -> {row['new_effective_at']} "
                    f"(SIJ {row['kept_policy']} from {row['kept_effective_at']})"
                )
            shifted.append(row_out)
        result["shifted"] = shifted
        ok = sum(1 for row in shifted if row["status"] in (200, 201))
        print(f"Updated: {ok}/{len(shifted)}")

    RUN_LOG.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = RUN_LOG / f"keep_one_policy_{'dryrun' if args.dry_run else 'apply'}_{stamp}.json"
    latest = RUN_LOG / "keep_one_policy_latest.json"
    text = json.dumps(result, indent=2, default=str)
    out.write_text(text, encoding="utf-8")
    latest.write_text(text, encoding="utf-8")
    print(f"Log: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
