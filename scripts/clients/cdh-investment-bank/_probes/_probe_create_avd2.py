#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from ultimate_collector.core.client_config import activate_client  # noqa: E402
from ultimate_collector.core.config import Config  # noqa: E402

activate_client("cdh-investment-bank")
cfg = Config()
base = cfg.BASE_URL.rstrip("/") if hasattr(cfg, "BASE_URL") else None
# Config may use different attr
for attr in ("BASE_URL", "API_BASE_URL", "API_URL"):
    if hasattr(cfg, attr) and getattr(cfg, attr):
        base = str(getattr(cfg, attr)).rstrip("/")
        break
print("base", base, "auth", cfg.AUTH_TYPE)

headers = {
    "Accept": "application/json",
    "x-api-key": cfg.API_KEY,
    "Content-Type": "application/json",
}
url = f"{base}/api/{cfg.API_VERSION}/resources/performance/review_processes"

# List templates
for path in [
    "performance/review_process_templates",
    "performance/review_templates",
    "performance/templates",
]:
    u = f"{base}/api/{cfg.API_VERSION}/resources/{path}"
    r = requests.get(u, headers=headers, timeout=30)
    print("GET", path, r.status_code, r.text[:200])

payloads = [
    {"author_access_id": "7487594", "name": "CDH AVD probe E"},
    {
        "author_access_id": "7487594",
        "name": "CDH AVD probe F",
        "company_id": "203284",
    },
    {
        "author_access_id": "7487594",
        "name": "CDH AVD probe G",
        "reviewer_strategies": ["self"],
    },
]

for p in payloads:
    r = requests.post(url, headers=headers, json=p, timeout=30)
    print("POST json", p.get("name"), r.status_code, r.text[:500])

# form-urlencoded style
headers2 = {**headers, "Content-Type": "application/x-www-form-urlencoded"}
form = {"author_access_id": "7487594", "name": "CDH AVD probe H"}
r = requests.post(url, headers=headers2, data=form, timeout=30)
print("POST form", r.status_code, r.text[:500])

# create_from_template
url_t = f"{base}/api/{cfg.API_VERSION}/resources/performance/review_processes/create_from_template"
for tid in ["1", "2", "3", "180"]:
    r = requests.post(
        url_t,
        headers=headers,
        json={
            "author_access_id": "7487594",
            "template_id": tid,
            "template_type": "predefined",
            "name": f"CDH AVD from template {tid}",
        },
        timeout=30,
    )
    print("from_template", tid, r.status_code, r.text[:400])

# Can we update name of existing draft 341926?
url_u = f"{base}/api/{cfg.API_VERSION}/resources/performance/review_processes/update_name"
r = requests.post(
    url_u,
    headers=headers,
    json={"id": "341926", "name": "AVD 180 - HCD Scorecard closeout - FY 2025 PROBE"},
    timeout=30,
)
print("update_name draft", r.status_code, r.text[:400])
