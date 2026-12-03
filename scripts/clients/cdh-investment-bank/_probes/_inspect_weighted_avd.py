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
from api_helpers import CdhApi, save_json  # noqa: E402

api = CdhApi()
# 270 with weighted scores
for pid in ("342071", "342042", "341926"):
    st, body = api.get(f"performance/review_questionnaire_by_strategies/{pid}")
    print("GET", pid, st)
    if st != 200:
        # try list filter
        items = api.list_all(
            "performance/review_questionnaire_by_strategies",
            params={"performance_review_process_ids[]": pid},
        )
        print(" list", len(items))
        if items:
            body = items[0]
        else:
            continue
    out = ROOT / "clients" / "cdh-investment-bank" / "run_log" / f"questionnaire_{pid}.json"
    save_json(out, body)
    content = None
    if isinstance(body, dict):
        sq = body.get("self_questionnaire") or body.get("manager_questionnaire") or {}
        content = sq.get("content") if isinstance(sq, dict) else None
        if content is None and "data" in body:
            data = body["data"]
            if isinstance(data, list) and data:
                sq = data[0].get("self_questionnaire") or {}
                content = sq.get("content")
    if content:
        first = content[0]
        print(" first section keys:", sorted(first.keys()))
        print(json.dumps(first, indent=2)[:1200])
    st2, body2 = api.get(f"performance/review_processes/{pid}")
    print(" process keys sample:", sorted((body2 or {}).keys())[:40] if isinstance(body2, dict) else body2)
    if isinstance(body2, dict):
        for k, v in body2.items():
            if "weight" in k.lower() or "score" in k.lower() or "strateg" in k.lower():
                print(" ", k, ":", v)
