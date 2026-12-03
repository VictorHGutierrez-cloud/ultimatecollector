#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cria AVD 180º retrospectiva FY2025 (scorecard HCD / Nqabile) na sandbox CDH.

Uso:
  python scripts/clients/cdh-investment-bank/cdh_seed_avd_2025.py --dry-run
  python scripts/clients/cdh-investment-bank/cdh_seed_avd_2025.py --apply
"""

from __future__ import annotations

import argparse
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from ultimate_collector.core.client_config import activate_client  # noqa: E402

activate_client("cdh-investment-bank")

CLIENT_DIR = ROOT / "clients" / "cdh-investment-bank"
sys.path.insert(0, str(CLIENT_DIR))
from api_helpers import CdhApi, load_catalog, normalize_name, save_json  # noqa: E402


def new_uuid() -> str:
    return str(uuid.uuid4())


def emp_name(e: dict) -> str:
    return (e.get("full_name") or f"{e.get('first_name', '')} {e.get('last_name', '')}").strip()


def _short(body: Any, limit: int = 400) -> Any:
    text = str(body)
    return text if len(text) <= limit else text[:limit] + "..."


def find_employee(employees: List[dict], wanted: str) -> Optional[dict]:
    target = normalize_name(wanted)
    for e in employees:
        if normalize_name(emp_name(e)) == target:
            return e
    return None


def build_indicator_section(ind: dict, rating_scale: List[dict], include_api_weight: bool) -> dict:
    """One Factorial section = one scorecard indicator (weight in title; optional API weight)."""
    w = ind["weight_pct"]
    kind = ind.get("kind", "kpi")
    perspective = ind.get("perspective", "")
    title = ind["title"]
    section_title = f"[{perspective}] {title} ({w:g}%)"
    scale_hint = ", ".join(f"{r['code']}={r['label']}" for r in rating_scale)

    questions: List[dict] = []
    if kind == "kpi":
        questions.append(
            {
                "uuid": new_uuid(),
                "mandatory": True,
                "with_comment": False,
                "title": (
                    f"FY2025 result vs target ({ind.get('target_hint') or title}). "
                    "Enter the best numeric summary for the year (use the unit implied by the measure)."
                ),
                "answer_type": "number",
            }
        )
        questions.append(
            {
                "uuid": new_uuid(),
                "mandatory": True,
                "with_comment": True,
                "title": (
                    f"Evidence / commentary for this indicator (weight {w:g}% of final scorecard). "
                    "Note Q1–Q4 where relevant."
                ),
                "answer_type": "text",
            }
        )
    else:
        questions.append(
            {
                "uuid": new_uuid(),
                "mandatory": True,
                "with_comment": True,
                "title": (
                    f"Examples of living the CDH value «{title}» in FY2025 "
                    f"(weight {w:g}% of final scorecard)."
                ),
                "answer_type": "text",
            }
        )

    questions.append(
        {
            "uuid": new_uuid(),
            "mandatory": True,
            "with_comment": True,
            "title": (
                f"Rate achievement for «{title}» (section weight {w:g}%). "
                f"Scale: {scale_hint}."
            ),
            "answer_type": "rating",
        }
    )

    section: Dict[str, Any] = {
        "uuid": new_uuid(),
        "type": "section",
        "section_title": section_title,
        "questions": questions,
    }
    if include_api_weight:
        # OAS lists invalid_section_weights_sum but omits the field name; try common keys.
        section["weight"] = w
    return section


def build_questionnaire(catalog: dict, include_api_weight: bool) -> List[dict]:
    avd = catalog["avd_fy2025"]
    rating_scale = catalog["rating_scale"]
    content = [
        build_indicator_section(ind, rating_scale, include_api_weight)
        for ind in avd["indicators"]
    ]
    content.append(
        {
            "uuid": new_uuid(),
            "type": "section",
            "section_title": "Closing — overall narrative & development",
            "questions": [
                {
                    "uuid": new_uuid(),
                    "mandatory": True,
                    "with_comment": True,
                    "title": (
                        "Overall FY2025 closeout narrative (indexed performance vs Full BSC). "
                        "Highlight top wins and gaps for HCD / Administration Manager role."
                    ),
                    "answer_type": "text",
                },
                {
                    "uuid": new_uuid(),
                    "mandatory": True,
                    "with_comment": True,
                    "title": (
                        "Development focus for the next cycle (not Goal Setting itself — "
                        "agree themes for FY2026 coaching)."
                    ),
                    "answer_type": "text",
                },
            ],
        }
    )
    if include_api_weight:
        # Closing section with 0 weight so KPI+values still sum to 100 if API enforces sum.
        content[-1]["weight"] = 0
    return content


class AvdSeeder:
    def __init__(self, apply: bool) -> None:
        self.apply = apply
        self.api = CdhApi()
        self.catalog = load_catalog()
        self.log: Dict[str, Any] = {
            "started_at": datetime.now(timezone.utc).isoformat(),
            "apply": apply,
            "actions": [],
            "errors": [],
            "ids": {},
        }

    def action(self, name: str, detail: Any = None) -> None:
        self.log["actions"].append({"action": name, "detail": detail})
        print(f"OK  {name}: {_short(detail)}")

    def error(self, name: str, detail: Any = None) -> None:
        self.log["errors"].append({"error": name, "detail": detail})
        print(f"ERR {name}: {_short(detail)}")

    def find_process_by_name(self, name: str) -> Optional[dict]:
        for process in self.api.list_all("performance/review_processes"):
            if process.get("name") == name and not process.get("archived"):
                return process
        return None

    def _post_questionnaire(
        self, process_id: str, strategies: List[str], content: List[dict]
    ) -> Tuple[bool, Any]:
        last_body: Any = None
        ok_all = True
        for strategy in strategies:
            st, body = self.api.post(
                "performance/review_questionnaire_by_strategies/update_questionnaire_for_strategy",
                {
                    "performance_review_process_id": process_id,
                    "strategy": strategy,
                    "questionnaire_content": content,
                },
            )
            last_body = body
            if st in (200, 201):
                self.action("questionnaire_updated", {"strategy": strategy, "status": st})
            else:
                ok_all = False
                self.error(
                    "questionnaire_failed",
                    {"strategy": strategy, "status": st, "body": body},
                )
        return ok_all, last_body

    def run(self) -> int:
        avd = self.catalog["avd_fy2025"]
        indicators = avd["indicators"]
        weight_sum = round(sum(float(i["weight_pct"]) for i in indicators), 2)
        self.action(
            "weight_check",
            {"sections": len(indicators), "sum_pct": weight_sum, "expected": 100.0},
        )
        if abs(weight_sum - 100.0) > 0.01:
            self.error("weights_do_not_sum_100", {"sum": weight_sum})
            return 1

        employees = self.api.list_all("employees/employees")
        author = find_employee(employees, avd["author_employee"])
        target = find_employee(employees, avd["target_employee"])
        if not author or not target:
            self.error(
                "cast_missing",
                {
                    "author": avd["author_employee"],
                    "author_found": bool(author),
                    "target": avd["target_employee"],
                    "target_found": bool(target),
                },
            )
            return 1

        author_access = author.get("access_id")
        target_emp_id = target.get("id")
        target_access = target.get("access_id")
        self.action(
            "resolved_people",
            {
                "author": emp_name(author),
                "author_access_id": author_access,
                "target": emp_name(target),
                "target_employee_id": target_emp_id,
                "target_access_id": target_access,
            },
        )

        rating_scale = [
            {
                "value": idx + 1,
                "text": f"{item['code']} — {item['label']}: {item['definition']}",
            }
            for idx, item in enumerate(self.catalog["rating_scale"])
        ]

        existing = self.find_process_by_name(avd["name"])
        process: Optional[dict] = existing
        if existing:
            self.action(
                "process_exists",
                {"id": existing.get("id"), "status": existing.get("status")},
            )
        else:
            # Demo API rejects rich create payloads — create minimal, then update.
            payload = {
                "author_access_id": str(author_access),
                "name": avd["name"],
                "reviewer_strategies": avd["reviewer_strategies"],
            }
            if not self.apply:
                self.action("dry_create_process", payload)
                process = {"id": "dry-fy2025", "status": "draft", **payload}
            else:
                status, body = self.api.post("performance/review_processes", payload)
                if status in (200, 201) and isinstance(body, dict) and body.get("id"):
                    process = body
                    self.action("created_process", {"id": body["id"], "status": body.get("status")})
                else:
                    # Fallback: author + name only
                    minimal = {
                        "author_access_id": str(author_access),
                        "name": avd["name"],
                    }
                    status, body = self.api.post("performance/review_processes", minimal)
                    if status in (200, 201) and isinstance(body, dict) and body.get("id"):
                        process = body
                        self.action(
                            "created_process_minimal",
                            {"id": body["id"], "status": body.get("status")},
                        )
                    else:
                        self.error(
                            "create_process_failed",
                            {"status": status, "body": body, "payload": payload},
                        )
                        return 1

        assert process is not None
        process_id = str(process.get("id"))
        self.log["ids"]["review_process_id"] = process_id

        if self.apply and not process_id.startswith("dry-"):
            st, body = self.api.post(
                "performance/review_processes/update_basic_info",
                {
                    "id": process_id,
                    "name": avd["name"],
                    "description": avd["description"],
                },
            )
            self.action("update_basic_info", {"status": st, "body": _short(body)})

            st, body = self.api.post(
                "performance/review_processes/update_reviewer_strategies",
                {
                    "id": process_id,
                    "reviewer_strategies": avd["reviewer_strategies"],
                },
            )
            self.action("update_reviewer_strategies", {"status": st, "body": _short(body)})

            # Prefer by_employees; fall back to manual_selection (access_ids) used by sandbox templates
            st, body = self.api.post(
                "performance/review_processes/update_target_strategy",
                {
                    "id": process_id,
                    "target_strategy": "by_employees",
                    "arguments": [str(target_emp_id)],
                },
            )
            if st not in (200, 201):
                st, body = self.api.post(
                    "performance/review_processes/update_target_strategy",
                    {
                        "id": process_id,
                        "target_strategy": "manual_selection",
                        "arguments": [str(target_access)],
                    },
                )
            self.action("update_target_strategy", {"status": st, "body": _short(body)})

            # Demo API rejects past deadlines; normalize to midnight UTC.
            ends_at = avd["ends_at"]
            if "T" not in ends_at:
                ends_at = f"{ends_at}T00:00:00Z"
            st, body = self.api.post(
                "performance/review_processes/update_deadline",
                {"id": process_id, "ends_at": ends_at},
            )
            if st not in (200, 201):
                # Retry common OAS example format
                ends_alt = ends_at.replace("Z", ".000+00:00")
                st, body = self.api.post(
                    "performance/review_processes/update_deadline",
                    {"id": process_id, "ends_at": ends_alt},
                )
            self.action("update_deadline", {"status": st, "ends_at": ends_at, "body": _short(body)})

            for flag_name, enabled in [
                ("update_agreements_configuration", avd["agreements_enabled"]),
                (
                    "update_competencies_assessments_configuration",
                    avd["competencies_assessments_enabled"],
                ),
                ("update_employee_score_configuration", avd["employee_score_enabled"]),
            ]:
                st, body = self.api.post(
                    f"performance/review_processes/{flag_name}",
                    {"id": process_id, "enabled": bool(enabled)},
                )
                self.action(flag_name, {"status": st, "enabled": enabled})

            # Prefer API weight field; fall back if rejected.
            content_weighted = build_questionnaire(self.catalog, include_api_weight=True)
            ok, body = self._post_questionnaire(
                process_id, avd["reviewer_strategies"], content_weighted
            )
            if not ok:
                self.action("retry_questionnaire_without_api_weight", {})
                content_plain = build_questionnaire(self.catalog, include_api_weight=False)
                ok, body = self._post_questionnaire(
                    process_id, avd["reviewer_strategies"], content_plain
                )
                self.log["ids"]["questionnaire_weight_mode"] = "title_only"
            else:
                self.log["ids"]["questionnaire_weight_mode"] = "api_weight_plus_title"

            st, body = self.api.post(
                "performance/review_questionnaire_by_strategies/update_default_rating_scale",
                {
                    "performance_review_process_id": process_id,
                    "default_rating_scale": rating_scale,
                },
            )
            self.action("rating_scale_updated", {"status": st, "body": _short(body)})

            st, body = self.api.get(f"performance/review_processes/{process_id}")
            self.log["ids"]["process_snapshot"] = body if isinstance(body, dict) else {"raw": body}
            self.action(
                "process_status",
                {
                    "status": (body or {}).get("status") if isinstance(body, dict) else None,
                    "start_validation_errors": (body or {}).get("start_validation_errors")
                    if isinstance(body, dict)
                    else None,
                },
            )
        else:
            content = build_questionnaire(self.catalog, include_api_weight=False)
            self.action(
                "dry_questionnaire",
                {
                    "sections": len(content),
                    "first_title": content[0].get("section_title"),
                    "last_title": content[-1].get("section_title"),
                },
            )

        self.log["finished_at"] = datetime.now(timezone.utc).isoformat()
        out = CLIENT_DIR / "run_log" / "avd_fy2025_latest.json"
        save_json(out, self.log)
        print(f"Wrote {out}")
        return 0 if not self.log["errors"] else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed CDH FY2025 AVD 180º draft")
    parser.add_argument("--apply", action="store_true", help="Create/update in Factorial")
    parser.add_argument("--dry-run", action="store_true", help="Plan only (default)")
    args = parser.parse_args()
    apply = bool(args.apply)
    return AvdSeeder(apply=apply).run()


if __name__ == "__main__":
    raise SystemExit(main())
