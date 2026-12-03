#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Probe minimal review_process create payloads."""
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

candidates = [
    {
        "name": "CDH AVD probe A ascii",
        "author_access_id": 7487594,
        "reviewer_strategies": ["self", "manager"],
        "target_strategy": "manual_selection",
        "arguments": [7488278],
        "ends_at": "2026-04-30T23:59:59Z",
    },
    {
        "name": "CDH AVD probe B strings",
        "author_access_id": "7487594",
        "reviewer_strategies": ["self", "manager"],
        "target_strategy": "manual_selection",
        "arguments": ["7488278"],
        "ends_at": "2026-04-30T23:59:59.000Z",
        "description": "probe",
        "agreements_enabled": True,
        "employee_score_enabled": True,
        "employee_potential_score_enabled": False,
        "competencies_assessments_enabled": False,
    },
    {
        "name": "CDH AVD probe C by_employees",
        "author_access_id": "7487594",
        "reviewer_strategies": ["self", "manager"],
        "target_strategy": "by_employees",
        "arguments": ["7016345"],
        "ends_at": "2026-04-30T23:59:59Z",
    },
    {
        "name": "CDH AVD probe D minimal no target",
        "author_access_id": "7487594",
        "reviewer_strategies": ["self", "manager"],
        "ends_at": "2026-04-30T23:59:59Z",
    },
]

for i, payload in enumerate(candidates):
    st, body = api.post("performance/review_processes", payload)
    print(f"=== try {i} status={st} ===")
    print(json.dumps(body, ensure_ascii=False)[:800])
    if st in (200, 201) and isinstance(body, dict) and body.get("id"):
        print("SUCCESS id", body["id"])
        break
