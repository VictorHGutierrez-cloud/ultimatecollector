#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from ultimate_collector.core.client_config import activate_client  # noqa: E402

activate_client("cdh-investment-bank")
sys.path.insert(0, str(ROOT / "clients" / "cdh-investment-bank"))
from api_helpers import CdhApi  # noqa: E402

api = CdhApi()
ids = ["349630", "349631", "349632", "349633", "349634", "349635", "349636"]
for pid in ids:
    # try DELETE
    url = api.client._build_url(api.resource(f"performance/review_processes/{pid}"))
    headers = api.client._get_headers()
    r = api.client.session.delete(url, headers=headers, timeout=30)
    print("DELETE", pid, r.status_code, r.text[:200])
