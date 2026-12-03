#!/usr/bin/env python3
from datetime import date

cases = [
    ("Charles Carter", "2026-12-01", "2026-12-18", 20),
    ("Felicity Ford", "2026-08-03", "2026-08-18", 25),
    ("Steven Scott ESL", "2026-01-05", "2026-01-18", 20),
    ("Diana Davis", "2026-08-10", "2026-08-20", 20),
    ("Bernarda Baker", "2026-06-01", "2026-06-07", 20),
    ("Clara Cooper", "2026-06-25", "2026-06-26", 20),
]

print("name | cal | >14 | A | C_new")
for name, s, f, tier in cases:
    d0 = date.fromisoformat(s)
    d1 = date.fromisoformat(f)
    cal = (d1 - d0).days + 1
    rate = tier / 365.0
    a = round(cal * rate, 4)
    pause = cal > 14
    c = a if pause else 0.0
    print(f"{name} | {cal} | {pause} | {a} | {c}")
