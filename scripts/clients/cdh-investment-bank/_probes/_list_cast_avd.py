#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ultimate_collector.core.client_config import activate_client  # noqa: E402

activate_client("cdh-investment-bank")
sys.path.insert(0, str(ROOT / "clients" / "cdh-investment-bank"))
from api_helpers import CdhApi  # noqa: E402

api = CdhApi()
emps = api.list_all("employees/employees")
keys = ("nqabile", "chisomo", "thandiwe", "hellen", "yamikani", "kondwani", "agnes")
for e in emps:
    name = f"{e.get('first_name', '')} {e.get('last_name', '')}".strip()
    if any(k in name.lower() for k in keys) or "demo" in (e.get("email") or "").lower():
        print(
            e.get("id"),
            e.get("access_id"),
            name,
            e.get("email"),
            "mgr",
            e.get("manager_id"),
            "co",
            e.get("company_id"),
        )
print("total_emps", len(emps))
procs = api.list_all("performance/review_processes")
for p in procs:
    print("PROC", p.get("id"), p.get("name"), p.get("status"), "errors", p.get("start_validation_errors"))
print("total_procs", len(procs))
