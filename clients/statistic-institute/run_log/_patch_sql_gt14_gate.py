#!/usr/bin/env python3
"""Patch STATIN sqlexemplo*.txt so gap C only applies when calendar_days > 14."""
from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from ultimate_collector.core.paths import (
    SIJ_JAMAICA_SQL_DIR,
    SIJ_JAMAICA_SQL_FILENAMES,
)

NEW_RULE_HEADER = """Jamaica rule (client-confirmed — vacation accrual pause):
  • Vacation accrual PAUSES only when a blocking LOA lasts MORE THAN 14
    consecutive calendar days (calendar_days > 14).
  • Leaves with calendar_days <= 14: Jamaica accrual continues (= Factorial).
    Gap C = 0 (no manual adjustment for pause).
  • Blocking LOA families still listed for classification (vacation/sick/
    suspension/maternity/study/compassionate/special/departmental/other_loa).
  • days_in_year 365/366; rounding >= 0.50 up; SIJ tier 15/20/21/25 + 3y cap
"""


def patch(text: str) -> tuple[str, list[str]]:
    notes: list[str] = []

    def rep(old: str, new: str, label: str) -> None:
        nonlocal text
        if old in text:
            text = text.replace(old, new)
            notes.append(f"ok:{label}")
        else:
            notes.append(f"miss:{label}")

    for i, ob in enumerate(
        [
            """Jamaica rule (Business Case — Daily Leave Accrual):
  • Accrue vacation ONLY on days the employee is active (= not on blocking leave)
  • ANY blocking leave day → Jamaica accrual that day = 0 (Ex.1 sick 7d, Ex.2
    suspension 11d). Length does NOT matter for the daily stop.
  • >14 consecutive calendar days = EXTRA process flag (long vacation / ESL pack),
    NOT a gate for whether HR must adjust.
  • days_in_year 365/366; rounding >= 0.50 up; SIJ tier 15/20/21/25 + 3y cap
""",
            """Jamaica rule (Business Case):
  • ANY blocking leave day → no vacation accrual that day (length irrelevant)
  • C = sum of Factorial accrual during ALL blocking absences in the period
  • >14 = process flag only (Pause_* / Above14_* columns); does NOT gate C
""",
        ]
    ):
        rep(ob, NEW_RULE_HEADER, f"rule_header_{i}")

    rep(
        """Honest limit:
  Factorial has NO native stop_accrual on leaves. C is ALWAYS the HR adjustment
  for blocking absences — 7 days or 70 days, same math (days × rate).
""",
        """Honest limit:
  Factorial has NO native stop_accrual on leaves. When calendar_days > 14 on a
  blocking LOA, C = Factorial accrual during that absence (days × rate) for HR
  to subtract manually. Short leaves (≤14) keep C = 0.
""",
        "honest_limit",
    )

    rep(
        """Demo tips (sandbox STATIN):
  • Ex.1 Bernarda Baker sick Jun 1–7 → 2026-06-01 .. 2026-06-30
      Expect C ≈ 7 × (20/365) ≈ 0.3836  (Above_Threshold=NO, but C > 0)
  • Ex.2 Diana Davis suspension Aug → 2026-08-01 .. 2026-08-31
  • Ex.3 Charles Carter vacation Dec 1–18 → 2026-12-01 .. 2026-12-31
      Above_Threshold=YES + C ≈ 18 × rate
  • Clara Cooper Ex.4 (2-day retro) → C still > 0; HR may reverse (doc Ex.4)
""",
        """Demo tips (sandbox STATIN) — rule: C only if calendar_days > 14:
  • Ex.1 Bernarda Baker sick Jun 1–7 → C = 0 (7 ≤ 14; Above_Threshold=NO)
  • Ex.2 Diana Davis suspension Aug 10–20 → C = 0 (11 ≤ 14)
  • Ex.3 Charles Carter vacation Dec 1–18 → C ≈ 18 × (20/365) ≈ 0.9863 (YES)
  • Felicity Ford sick Aug 3–18 → C ≈ 16 × (25/365) ≈ 1.0959 (YES, if seeded)
  • Clara Cooper Ex.4 (2-day) → C = 0
  • Steven Scott ESL blocks of exactly 14 days → C = 0 (threshold is STRICTLY >14)
""",
        "demo_tips_power",
    )

    rep(
        """Demo tips:
  • Ex.1 Bernarda (Jun sick 7d) → 2026-06-01 .. 2026-06-30 → Sum_C ≈ 0.3836
  • Ex.2 Diana (Aug suspension) → 2026-08-01 .. 2026-08-31
  • Ex.3 Charles (Dec vacation) → 2026-12-01 .. 2026-12-31 → Pause flag YES + Sum_C
""",
        """Demo tips — Sum_C only from absences with calendar_days > 14:
  • Ex.1 Bernarda (Jun sick 7d) → Sum_C = 0
  • Ex.2 Diana (Aug suspension 11d) → Sum_C = 0
  • Ex.3 Charles (Dec vacation 18d) → Pause YES + Sum_C ≈ 0.9863
""",
        "demo_tips_resumo",
    )

    rep(
        "-- Daily rule: blocking leave family → no Jamaica vacation accrual that day\n"
        "        -- (length irrelevant). Matches Business Case Ex.1 / Ex.2 / opening definition.",
        "-- LOA family classifier (informational). Pause/gap gated by >14 below.",
        "comment_daily",
    )
    rep(
        "-- Process flag only: consecutive calendar days >14 (Ex.3 / ESL pack)",
        "-- GATE: blocking LOA family AND calendar_days > 14 → pause accrual / gap C",
        "comment_gate_wp",
    )
    rep(
        "-- Process flag only (>14) — does NOT gate the gap",
        "-- GATE: blocking LOA family AND calendar_days > 14 → pause accrual / gap C",
        "comment_gate_resumo",
    )

    rep(
        """        CASE
            WHEN wp.accrual_per_calendar_day IS NULL THEN NULL
            WHEN wp.leave_family IN (
                    'vacation', 'sick', 'suspension', 'maternity', 'study',
                    'compassionate', 'special', 'departmental', 'other_loa'
                 )
            THEN 0.0
            ELSE ROUND(wp.calendar_days * wp.accrual_per_calendar_day, 4)
        END AS jamaica_accrual_during_absence_raw,""",
        """        CASE
            WHEN wp.accrual_per_calendar_day IS NULL THEN NULL
            WHEN wp.leave_family IN (
                    'vacation', 'sick', 'suspension', 'maternity', 'study',
                    'compassionate', 'special', 'departmental', 'other_loa'
                 )
             AND wp.calendar_days > wp.pause_threshold_days
            THEN 0.0
            ELSE ROUND(wp.calendar_days * wp.accrual_per_calendar_day, 4)
        END AS jamaica_accrual_during_absence_raw,""",
        "jamaica_b_raw",
    )

    rep(
        """        CASE
            WHEN c.factorial_accrual_during_absence_raw IS NULL THEN NULL
            WHEN c.jamaica_blocks_accrual
            THEN c.factorial_accrual_during_absence_raw
            ELSE 0.0
        END AS gap_requires_manual_adjustment_raw,
        CASE
            WHEN c.factorial_accrual_during_absence_raw IS NULL THEN NULL
            WHEN c.jamaica_blocks_accrual
            THEN FLOOR(c.factorial_accrual_during_absence_raw + 0.5)
            ELSE 0
        END AS gap_rounded_jamaica_rule""",
        """        CASE
            WHEN c.factorial_accrual_during_absence_raw IS NULL THEN NULL
            WHEN c.jamaica_pause_applies
            THEN c.factorial_accrual_during_absence_raw
            ELSE 0.0
        END AS gap_requires_manual_adjustment_raw,
        CASE
            WHEN c.factorial_accrual_during_absence_raw IS NULL THEN NULL
            WHEN c.jamaica_pause_applies
            THEN FLOOR(c.factorial_accrual_during_absence_raw + 0.5)
            ELSE 0
        END AS gap_rounded_jamaica_rule""",
        "final_gap",
    )

    rep(
        """        -- Gap whenever Jamaica blocks daily accrual (any length)
        CASE
            WHEN p.factorial_accrual_during_absence IS NULL THEN NULL
            WHEN p.jamaica_blocks_accrual THEN p.factorial_accrual_during_absence
            ELSE 0.0
        END AS gap_manual_adjustment""",
        """        -- Gap ONLY when pause applies (blocking family AND calendar_days > 14)
        CASE
            WHEN p.factorial_accrual_during_absence IS NULL THEN NULL
            WHEN p.jamaica_pause_applies THEN p.factorial_accrual_during_absence
            ELSE 0.0
        END AS gap_manual_adjustment""",
        "resumo_gap",
    )

    rep(
        """    CASE
        WHEN jamaica_pause_applies THEN 'YES (>14 calendar days — process / ESL / long vacation flag)'
        WHEN calendar_days > pause_threshold_days
        THEN 'CALENDAR >14 but type outside Jamaica blocking list'
        ELSE 'NO (short absence — still blocks daily accrual if Leave_Family is blocking)'
    END                                                 AS "Absence_Above_Threshold",

    CASE
        WHEN jamaica_blocks_accrual THEN 'YES — Jamaica = 0 on these days; adjust C'
        ELSE 'NO — type not in blocking list'
    END                                                 AS "Blocks_Daily_Accrual",
""",
        """    CASE
        WHEN jamaica_pause_applies THEN 'YES (>14 calendar days — PAUSE accrual; adjust C)'
        WHEN calendar_days > pause_threshold_days
        THEN 'CALENDAR >14 but type outside Jamaica blocking list — C=0'
        ELSE 'NO (≤14 calendar days — accrual continues; C=0)'
    END                                                 AS "Absence_Above_Threshold",

    CASE
        WHEN jamaica_pause_applies THEN 'YES — pause gate open; Jamaica B=0; adjust C'
        WHEN jamaica_blocks_accrual THEN 'LOA family but ≤14 — accrual continues; C=0'
        ELSE 'NO — type not in blocking list'
    END                                                 AS "Pause_Gate_Applies",
""",
        "threshold_cols",
    )

    rep(
        """                'Jamaica rule: no accrual on leave days — do this whether the leave is ',
                'above or below 14 days.'
""",
        """                'Jamaica rule: pause only when leave is MORE THAN 14 calendar days.'
""",
        "action_rule_text",
    )

    rep(
        """        WHEN jamaica_blocks_accrual
         AND COALESCE(gap_requires_manual_adjustment_raw, 0) > 0 THEN
""",
        """        WHEN jamaica_pause_applies
         AND COALESCE(gap_requires_manual_adjustment_raw, 0) > 0 THEN
""",
        "action_when_pause",
    )

    rep(
        """        WHEN jamaica_blocks_accrual THEN
            'ACTION: Blocking leave found, but gap rounds to ~0 for this row. No balance change needed.'
        ELSE
            'No action. This leave type is not in the Jamaica blocking list for vacation accrual.'
""",
        """        WHEN jamaica_blocks_accrual AND calendar_days <= pause_threshold_days THEN
            'No action for pause. Leave is ≤14 calendar days — vacation accrual continues under Jamaica rule.'
        WHEN jamaica_pause_applies THEN
            'ACTION: Pause leave found, but gap rounds to ~0 for this row. No balance change needed.'
        ELSE
            'No action. This leave does not trigger the >14 pause gate.'
""",
        "action_else",
    )

    rep(
        """        WHEN jamaica_blocks_accrual THEN
            CONCAT(
                'ADJUST: ', absence_type, ' / ', leave_family,
                ' — ', CAST(calendar_days AS varchar), ' calendar days',
                ' (Factorial working ~', CAST(duration_days_factorial AS varchar), ')',
                '. Tier=', CAST(CAST(annual_vacation_days AS integer) AS varchar),
                '/yr. Factorial accrues ~', CAST(factorial_accrual_during_absence_raw AS varchar),
                '; Jamaica daily rule => B=0; gap C ~',
                CAST(gap_requires_manual_adjustment_raw AS varchar),
                CASE
                    WHEN jamaica_pause_applies THEN ' [also >14 process flag]'
                    ELSE ' [≤14 days — still adjust]'
                END,
                '. No native Factorial stop.'
            )
""",
        """        WHEN jamaica_pause_applies THEN
            CONCAT(
                'ADJUST: ', absence_type, ' / ', leave_family,
                ' — ', CAST(calendar_days AS varchar), ' calendar days',
                ' (Factorial working ~', CAST(duration_days_factorial AS varchar), ')',
                '. Tier=', CAST(CAST(annual_vacation_days AS integer) AS varchar),
                '/yr. Factorial accrues ~', CAST(factorial_accrual_during_absence_raw AS varchar),
                '; Jamaica pause (>14) => B=0; gap C ~',
                CAST(gap_requires_manual_adjustment_raw AS varchar),
                '. No native Factorial stop.'
            )
        WHEN jamaica_blocks_accrual THEN
            CONCAT(
                'NO ADJUST (pause): ', absence_type, ' / ', leave_family,
                ' — ', CAST(calendar_days AS varchar), ' calendar days ≤14. ',
                'Jamaica keeps accruing; C=0.'
            )
""",
        "conclusion_adjust",
    )

    rep(
        """                'day(s) from this employee''s vacation balance in Factorial ',
                '(Time Off → manual adjustment / incidence). ',
                'Rounded half-up for display: ',
""",
        """                'day(s) from this employee''s vacation balance in Factorial ',
                '(Time Off → manual adjustment / incidence). ',
                'Only absences with MORE THAN 14 calendar days are included. ',
                'Rounded half-up for display: ',
""",
        "resumo_action_only_gt14",
    )

    rep(
        """                'Do this whether leave was above or below 14 days.'
""",
        """                'Only absences with MORE THAN 14 calendar days contribute to this gap.'
""",
        "eleg_resumo_do_this",
    )

    rep(
        """    CASE
        WHEN calendar_days_full > pause_threshold_days
        THEN 'YES (extended pause block — full leave >14 calendar days)'
        ELSE 'NO (short leave — still blocks daily accrual on these days)'
    END                                   AS "Extended_Pause_This_Leave",
    ROUND(days_off_in_period * accrual_per_calendar_day, 4)
                                          AS "Gap_This_Leave",
    FLOOR(ROUND(days_off_in_period * accrual_per_calendar_day, 6) + 0.5)
                                          AS "Gap_This_Leave_Rounded_Half_Up",
    CASE
        WHEN COALESCE(days_off_in_period, 0) > 0
         AND accrual_per_calendar_day IS NOT NULL THEN
            CONCAT(
                'ACTION: Factorial accrued ~',
                CAST(ROUND(days_off_in_period * accrual_per_calendar_day, 4) AS varchar),
                ' vacation day(s) too much during this leave (',
                absence_type, ', ',
                CAST(days_off_in_period AS varchar),
                ' day(s) in period). Manually SUBTRACT ',
                CAST(ROUND(days_off_in_period * accrual_per_calendar_day, 4) AS varchar),
                ' day(s) from this employee''s vacation balance in Factorial ',
                '(Time Off → manual adjustment / incidence). ',
                'Do this whether the leave is above or below 14 days.'
            )
        ELSE
            'No action for this row.'
    END                                   AS "What_Client_Should_Do",
""",
        """    CASE
        WHEN calendar_days_full > pause_threshold_days
        THEN 'YES (PAUSE — full leave >14 calendar days)'
        ELSE 'NO (≤14 — accrual continues; gap C=0)'
    END                                   AS "Extended_Pause_This_Leave",
    CASE
        WHEN calendar_days_full > pause_threshold_days
        THEN ROUND(days_off_in_period * accrual_per_calendar_day, 4)
        ELSE 0.0
    END                                   AS "Gap_This_Leave",
    CASE
        WHEN calendar_days_full > pause_threshold_days
        THEN FLOOR(ROUND(days_off_in_period * accrual_per_calendar_day, 6) + 0.5)
        ELSE 0
    END                                   AS "Gap_This_Leave_Rounded_Half_Up",
    CASE
        WHEN calendar_days_full > pause_threshold_days
         AND COALESCE(days_off_in_period, 0) > 0
         AND accrual_per_calendar_day IS NOT NULL THEN
            CONCAT(
                'ACTION: Factorial accrued ~',
                CAST(ROUND(days_off_in_period * accrual_per_calendar_day, 4) AS varchar),
                ' vacation day(s) too much during this leave (',
                absence_type, ', ',
                CAST(days_off_in_period AS varchar),
                ' day(s) in period). Manually SUBTRACT ',
                CAST(ROUND(days_off_in_period * accrual_per_calendar_day, 4) AS varchar),
                ' day(s) from this employee''s vacation balance in Factorial ',
                '(Time Off → manual adjustment / incidence). ',
                'Jamaica pause gate: MORE THAN 14 calendar days.'
            )
        WHEN COALESCE(days_off_in_period, 0) > 0 THEN
            'No action for pause. Leave is ≤14 calendar days — vacation accrual continues.'
        ELSE
            'No action for this row.'
    END                                   AS "What_Client_Should_Do",
""",
        "detalhe_gap",
    )

    rep(
        """    CASE
        WHEN calendar_days_full > pause_threshold_days THEN
            CONCAT(
                'Blocking leave ', CAST(days_off_in_period AS varchar),
                ' day(s) in period. Gap ≈ ',
                CAST(ROUND(days_off_in_period * accrual_per_calendar_day, 4) AS varchar),
                '. Also qualifies as >14 extended pause for process/SQL Power.'
            )
        ELSE
            CONCAT(
                'Blocking leave ', CAST(days_off_in_period AS varchar),
                ' day(s) in period — Jamaica daily rule: NO vacation accrual on these days',
                ' even though ≤14. Gap ≈ ',
                CAST(ROUND(days_off_in_period * accrual_per_calendar_day, 4) AS varchar),
                '. Factorial does not auto-cut; adjust manually if aligning to Jamaica.'
            )
    END                                   AS "Conclusion_Eligibility"
""",
        """    CASE
        WHEN calendar_days_full > pause_threshold_days THEN
            CONCAT(
                'PAUSE leave ', CAST(days_off_in_period AS varchar),
                ' day(s) in period. Gap ≈ ',
                CAST(ROUND(days_off_in_period * accrual_per_calendar_day, 4) AS varchar),
                '. Full leave >14 calendar days — adjust manually.'
            )
        ELSE
            CONCAT(
                'Short leave ', CAST(days_off_in_period AS varchar),
                ' day(s) in period (full leave ≤14). Jamaica keeps accruing; Gap = 0.'
            )
    END                                   AS "Conclusion_Eligibility"
""",
        "detalhe_conclusion",
    )

    rep(
        """        COALESCE(SUM(CASE WHEN s.days_off_in_period > 0 THEN s.days_off_in_period ELSE 0 END), 0)
            AS days_off_raw_sum,
        COALESCE(SUM(CASE WHEN s.days_off_in_ytd > 0 THEN s.days_off_in_ytd ELSE 0 END), 0)
            AS days_off_ytd_raw_sum,
        COALESCE(SUM(CASE WHEN s.days_off_in_period > 0 THEN 1 ELSE 0 END), 0)
            AS blocking_absences_count,""",
        """        -- Only absences with full calendar length >14 contribute to pause gap
        COALESCE(SUM(CASE WHEN s.is_extended_pause_absence = 1 AND s.days_off_in_period > 0 THEN s.days_off_in_period ELSE 0 END), 0)
            AS days_off_raw_sum,
        COALESCE(SUM(CASE WHEN s.is_extended_pause_absence = 1 AND s.days_off_in_ytd > 0 THEN s.days_off_in_ytd ELSE 0 END), 0)
            AS days_off_ytd_raw_sum,
        COALESCE(SUM(CASE WHEN s.is_extended_pause_absence = 1 AND s.days_off_in_period > 0 THEN 1 ELSE 0 END), 0)
            AS blocking_absences_count,""",
        "eleg_resumo_sums",
    )

    rep(
        """PURPOSE:
  Prove EACH blocking leave that removes vacation accrual days in the period.
  Jamaica: any day on blocking leave → no vacation accrual that day
  (including absences ≤14 calendar days — Example 1 Bernarda).
""",
        """PURPOSE:
  Prove EACH leave that triggers the Jamaica pause gate (full leave >14
  calendar days). Short leaves (≤14) stay in the list with Gap=0 for audit.
""",
        "detalhe_purpose",
    )

    rep(
        """  • Bernarda Jun → Data_init=2026-06-01 Data_end=2026-06-30
      SIJ Sick Leave 1–7 → Days_Off=7 Gap≈0.3836 Extended=NO
  • Diana Aug → Data_init=2026-08-01 Data_end=2026-08-31
      SIJ Suspension 10–20 → Days_Off=11 Gap≈0.6027 Extended=NO
  • Charles Dec → Data_init=2026-12-01 Data_end=2026-12-31
      SIJ Vacation 1–18 → Days_Off=18 Gap≈0.9863 Extended=YES
""",
        """  • Bernarda Jun → Days_Off=7 Gap=0 Extended=NO (≤14)
  • Diana Aug → Days_Off=11 Gap=0 Extended=NO (≤14)
  • Charles Dec → Days_Off=18 Gap≈0.9863 Extended=YES (>14)
""",
        "detalhe_demo_tips",
    )

    rep(
        """  (= not on a blocking leave). ANY blocking leave day → no vacation accrual
  that day — even if the absence is shorter than 14 calendar days.
""",
        """  Vacation accrual pauses ONLY on days belonging to a leave whose full
  length is MORE THAN 14 consecutive calendar days.
""",
        "eleg_resumo_rule_line",
    )
    rep(
        """  The >14 flag is EXTRA process info. It does NOT gate the gap.
""",
        """  The >14 flag IS the pause gate. Short leaves do not create gap C.
""",
        "eleg_resumo_flag_line",
    )

    return text, notes


def main() -> int:
    for name in SIJ_JAMAICA_SQL_FILENAMES:
        path = SIJ_JAMAICA_SQL_DIR / name
        old = path.read_text(encoding="utf-8")
        new, notes = patch(old)
        ok = sum(1 for n in notes if n.startswith("ok:"))
        miss = [n for n in notes if n.startswith("miss:")]
        if new != old:
            path.write_text(new, encoding="utf-8")
        print(f"{name}: changed={new != old} ok={ok} miss={len(miss)}")
        for m in miss:
            # only show misses that matter for that file family
            if name.startswith("sqlexemplo_elegibilidade_detalhe") and m.split(":", 1)[1] in {
                "detalhe_gap",
                "detalhe_conclusion",
                "detalhe_purpose",
                "detalhe_demo_tips",
            }:
                print(" ", m)
            elif name.startswith("sqlexemplo_elegibilidade_resumo") and "eleg" in m:
                print(" ", m)
            elif name in {"sqlexemplo.txt", "sqlexemplo_power.txt"} and m.split(":", 1)[1] in {
                "rule_header_0",
                "final_gap",
                "jamaica_b_raw",
                "threshold_cols",
                "action_when_pause",
            }:
                print(" ", m)
            elif name == "sqlexemplo_resumo.txt" and m.split(":", 1)[1] in {
                "rule_header_1",
                "resumo_gap",
            }:
                print(" ", m)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
