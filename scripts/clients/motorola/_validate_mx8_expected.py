"""Local math check of MX-8 examples vs email gabarito (quinzena 10–25 Sep)."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Dict, List, Tuple

# Import cast plans
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from motorola_seed_mx_8_examples import CAST, HOLIDAY, build_day_plan  # type: ignore

DATE_INIT = date(2026, 9, 10)
DATE_END = date(2026, 9, 25)
LOOKBACK = DATE_INIT - timedelta(days=6)
BASE = 8.0
MAX_DOBLES = 9.0

EXPECTED = {
    "13020981": {  # Victoria Sunday 12h
        "dobles": 9.0,
        "triples": 3.0,
        "dias_dobles": 1,
        "dias_triples": 1,
        "semanas_dobles": 1,
        "prima_days": 1,  # also a Sunday worked
        "festivo": 0.0,
    },
    "13022755": {  # Anallancy 18h all doubles
        "dobles": 18.0,
        "triples": 0.0,
        "dias_dobles": 7,
        "dias_triples": 0,
        "semanas_dobles": 3,
        "prima_days": 0,
        "festivo": 0.0,
    },
    "13024765": {  # Marlene 27+33
        "dobles": 27.0,
        "triples": 33.0,
        "dias_dobles": 3,  # 11, 18, 25 Sep (primeiro dia de cada semana consome as 9h)
        "dias_triples": 5,  # 11,12,18,19,25
        "semanas_dobles": 3,
        "prima_days": 0,
        "festivo": 0.0,
    },
    "13019424": {  # Oscar: 1 doble + 2 triples in THIS quincena
        "dobles": 1.0,
        "triples": 2.0,
        "dias_dobles": 1,
        "dias_triples": 1,
        "semanas_dobles": 1,
        "prima_days": 0,
        "festivo": 0.0,
    },
    "13004783": {  # Luis 2 Sundays
        "prima_days": 2,
        "festivo": 0.0,
    },
    "13030723": {  # Armando 1 Sunday
        "prima_days": 1,
        "festivo": 0.0,
    },
    "13021892": {  # Esequiel festivo 12h
        "prima_days": 0,
        "festivo": 12.0,
        "dobles": 0.0,
        "triples": 0.0,
    },
    "13028172": {  # Rosa festivo 8h
        "prima_days": 0,
        "festivo": 8.0,
        "dobles": 0.0,
        "triples": 0.0,
    },
}


def week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())


def classify_days(plan: Dict[str, dict]) -> List[Tuple[date, float, float, float, int, float]]:
    """Return rows: date, horas, ot, festivo, prima, for lookback..end."""
    rows = []
    d = LOOKBACK
    while d <= DATE_END:
        key = d.isoformat()
        info = plan.get(key)
        horas = float(info["hours"]) if info else 0.0
        is_festivo = 1 if d == HOLIDAY else 0
        prima = 1 if d.weekday() == 6 and horas > 0 else 0
        if is_festivo:
            festivo = horas
            ot = 0.0
        elif d.weekday() >= 5:  # sat/sun
            festivo = 0.0
            ot = horas
        else:
            festivo = 0.0
            ot = max(0.0, horas - BASE)
        rows.append((d, horas, ot, festivo, prima))
        d += timedelta(days=1)
    return rows


def split_ot(rows):
    # accumulate by week
    acum = {}
    out = []
    for d, horas, ot, festivo, prima in rows:
        wk = week_start(d)
        before = acum.get(wk, 0.0)
        after = before + ot
        dobles = max(0.0, min(MAX_DOBLES, after) - min(MAX_DOBLES, before))
        triples = ot - dobles
        acum[wk] = after
        out.append(
            {
                "date": d,
                "horas": horas,
                "ot": ot,
                "dobles": dobles,
                "triples": triples,
                "festivo": festivo,
                "prima": prima,
                "week": wk,
            }
        )
    return out


def main() -> None:
    print(f"Quinzena {DATE_INIT} → {DATE_END} (lookback {LOOKBACK})")
    ok_all = True
    for person in CAST:
        plan = build_day_plan(person)
        rows = classify_days(plan)
        split = split_ot(rows)
        in_period = [r for r in split if DATE_INIT <= r["date"] <= DATE_END]
        got = {
            "dobles": round(sum(r["dobles"] for r in in_period), 2),
            "triples": round(sum(r["triples"] for r in in_period), 2),
            "dias_dobles": sum(1 for r in in_period if r["dobles"] > 0),
            "dias_triples": sum(1 for r in in_period if r["triples"] > 0),
            "semanas_dobles": len({r["week"] for r in in_period if r["dobles"] > 0}),
            "prima_days": sum(r["prima"] for r in in_period),
            "festivo": round(sum(r["festivo"] for r in in_period), 2),
            "ot_total": round(sum(r["ot"] for r in in_period), 2),
        }
        exp = EXPECTED[person["code"]]
        print(f"\n{person['code']} {person['tag']}")
        print(f"  got: {got}")
        mismatches = []
        for k, v in exp.items():
            if got.get(k) != v:
                mismatches.append(f"{k}: got {got.get(k)} expected {v}")
        if mismatches:
            ok_all = False
            print("  MISMATCH:", "; ".join(mismatches))
        else:
            print("  OK vs gabarito")

    print("\nALL OK" if ok_all else "\nSOME MISMATCHES — review seed plan")


if __name__ == "__main__":
    main()
