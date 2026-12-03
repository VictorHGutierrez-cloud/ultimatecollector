"""Summarize Hellen Sept pull with HH:MM hour math."""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

SRC = Path("clients/motorola/run_log/hellen_sept_pull.json")


def hours_for(row):
    cin = row.get("clock_in")
    cout = row.get("clock_out")
    d = row.get("date")
    if not cin or not cout or not d:
        return None
    try:
        if "T" in str(cin):
            a = datetime.fromisoformat(str(cin).replace("Z", "+00:00"))
            b = datetime.fromisoformat(str(cout).replace("Z", "+00:00"))
            return round((b - a).total_seconds() / 3600, 2)
        ah, am = map(int, str(cin).split(":")[:2])
        bh, bm = map(int, str(cout).split(":")[:2])
        a = datetime.fromisoformat(d + "T00:00:00") + timedelta(hours=ah, minutes=am)
        b = datetime.fromisoformat(d + "T00:00:00") + timedelta(hours=bh, minutes=bm)
        if b < a:
            b += timedelta(days=1)
        return round((b - a).total_seconds() / 3600, 2)
    except Exception:
        return None


def main() -> None:
    data = json.loads(SRC.read_text(encoding="utf-8"))
    by = defaultdict(list)
    for r in data["rows"]:
        r["hours_calc"] = hours_for(r)
        by[r["date"]].append(r)

    print("Hellen September 2026 — o que a API mostra")
    print("total_shifts", len(data["rows"]))
    print()
    grand = 0.0
    seeded = 0.0
    manual = 0.0
    for d in sorted(by):
        items = by[d]
        total = round(sum(i["hours_calc"] or 0 for i in items), 2)
        grand += total
        wd = date.fromisoformat(d).strftime("%a")
        details = []
        is_seed = False
        for i in items:
            details.append(f"{i['clock_in']}-{i['clock_out']}({i['hours_calc']}h)")
            obs = i.get("observations") or ""
            if "MX-TEST" in obs:
                is_seed = True
        if is_seed:
            seeded += total
            mark = "SEED"
        else:
            manual += total
            mark = "TEU"
        print(f"{d} {wd}  blocks={len(items)}  hours={total:5.2f}  [{mark}]  {' + '.join(details)}")

    print()
    print(f"TOTAL bruto clock setembro: {grand:.2f}h")
    print(f"  dos quais SEED (MX-TEST): {seeded:.2f}h")
    print(f"  dos quais TEUS (manual UI): {manual:.2f}h")
    print()
    print("Padrao TEU: 3 blocos 08:00-12:00 + 12:00-12:30 + 12:30-16:30 = 8.5h/dia")


if __name__ == "__main__":
    main()
