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
pid = "349637"
candidates = [
    {"id": pid, "ends_at": "2026-04-30T00:00:00Z"},
    {"id": pid, "ends_at": "2026-04-30T00:00:00.000Z"},
    {"id": pid, "ends_at": "2026-04-30"},
    {"id": pid, "ends_at": "2026-12-31T00:00:00Z"},
    {"id": pid, "ends_at": "2027-01-31T00:00:00Z"},
]
for c in candidates:
    st, body = api.post("performance/review_processes/update_deadline", c)
    print(c["ends_at"], st, json.dumps(body, ensure_ascii=False)[:250])
    if st in (200, 201):
        break

# schedule endpoint
st, body = api.post(
    "performance/review_processes/update_schedule",
    {"id": pid, "ends_at": "2026-04-30T00:00:00Z"},
)
print("schedule", st, json.dumps(body, ensure_ascii=False)[:300])

# verify questionnaire has weight
st, body = api.get(f"performance/review_questionnaire_by_strategies/{pid}")
content = (body or {}).get("self_questionnaire", {}).get("content") or []
print("sections", len(content))
if content:
    print("first keys", sorted(content[0].keys()))
    print("first title", content[0].get("section_title"), "weight", content[0].get("weight"))
    print("sample q types", [q.get("answer_type") for q in content[0].get("questions", [])])
