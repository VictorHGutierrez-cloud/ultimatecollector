#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Restore CEO name to Agnes Dire (was overwritten to Thandiwe Phiri by CDH cast)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from ultimate_collector.core.client_config import activate_client  # noqa: E402

activate_client("sng-grant-thornton")

CLIENT_DIR = ROOT / "clients" / "sng-grant-thornton"
sys.path.insert(0, str(CLIENT_DIR))
from api_helpers import SngApi, emp_name, normalize_name, save_json, RUN_LOG_DIR  # noqa: E402


def main() -> int:
    api = SngApi()
    employees = api.list_all("employees/employees")
    target = None
    for e in employees:
        email = (e.get("email") or "").lower()
        name = normalize_name(emp_name(e))
        if email.startswith("hellen@") or name == normalize_name("Thandiwe Phiri"):
            # Prefer the hellen@ identity (original Hellen Howard / Agnes slot)
            if email.startswith("hellen@"):
                target = e
                break
            if target is None:
                target = e

    if not target:
        print("ERROR: could not find Thandiwe Phiri / hellen@ employee")
        return 1

    before = emp_name(target)
    payload = {
        "first_name": "Agnes",
        "last_name": "Dire",
    }
    st, body = api.put(f"employees/employees/{target['id']}", payload)
    after_list = api.list_all("employees/employees")
    after = next((emp_name(e) for e in after_list if str(e.get("id")) == str(target["id"])), "?")

    report = {
        "employee_id": target["id"],
        "email": target.get("email"),
        "before": before,
        "after": after,
        "status": st,
        "ok": st in (200, 201) and normalize_name(after) == normalize_name("Agnes Dire"),
        "body": body if st not in (200, 201) else None,
    }
    path = RUN_LOG_DIR / "fix_agnes_dire_latest.json"
    save_json(path, report)
    print(f"Before: {before}")
    print(f"After:  {after}")
    print(f"Status: {st}")
    print(f"Wrote {path}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
