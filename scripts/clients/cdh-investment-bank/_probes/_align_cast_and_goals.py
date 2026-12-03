#!/usr/bin/env python3
"""Rename cast on 202659 + reassign created CDH goals to correct audiences."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(CLIENT_DIR := ROOT / "clients" / "cdh-investment-bank"))
sys.path.insert(0, str(ROOT))
from playwright.sync_api import sync_playwright

EMAIL = os.environ["UC_UI_EMAIL"]
PASSWORD = os.environ["UC_UI_PASSWORD"]
COMPANY = 202659
API = "https://api.eu2.demo.factorial.dev"
OUT = ROOT / "clients" / "cdh-investment-bank" / "run_log"

# email from demo seed → CDH names
CAST_BY_EMAIL = {
    "hellen@demo8ff4d231.com": ("Thandiwe", "Phiri"),
    "charles.carter@demo8ff4d231.com": ("Chisomo", "Banda"),
    "daisy.dawson@demo8ff4d231.com": ("Kondwani", "Chirwa"),
    "laura.lewis@demo8ff4d231.com": ("Nqabile", "Medi"),
    "james.jones@demo8ff4d231.com": ("Yamikani", "Phiri"),
}

TEAMS = [
    ("executive", "CDH Executive Leadership", "Thandiwe Phiri"),
    ("hcd", "CDH Human Capital Development", "Chisomo Banda"),
    ("finance", "CDH Finance & Treasury", "Kondwani Chirwa"),
]

# goal id from previous apply log — will also resolve by title
GOAL_ASSIGN = {
    "bank_financial": ("company", None),
    "bank_deposits": ("company", None),
    "bank_stakeholder": ("company", None),
    "bank_ops": ("company", None),
    "bank_culture": ("company", None),
    "hcd_stakeholder": ("team", "CDH Human Capital Development"),
    "hcd_retention": ("team", "CDH Human Capital Development"),
    "hcd_welfare": ("team", "CDH Human Capital Development"),
    "hcd_cascade_bsc": ("team", "CDH Human Capital Development"),
    "nqabile_cost": ("employee", "Nqabile Medi"),
    "nqabile_facilities": ("employee", "Nqabile Medi"),
    "nqabile_compliance": ("employee", "Nqabile Medi"),
    "nqabile_suppliers": ("employee", "Nqabile Medi"),
    "nqabile_appraisals": ("employee", "Nqabile Medi"),
    "nqabile_leadership": ("employee", "Nqabile Medi"),
    "kondwani_deposits": ("employee", "Kondwani Chirwa"),
    "yamikani_welfare": ("employee", "Yamikani Phiri"),
    "yamikani_appraisal_admin": ("employee", "Yamikani Phiri"),
    "yamikani_compliance": ("employee", "Yamikani Phiri"),
}


def login(page):
    app = "https://app.eu2.demo.factorial.dev"
    idh = "https://id.eu2.demo.factorial.dev"
    page.goto(f"{idh}/login", wait_until="networkidle", timeout=90000)
    page.locator("input").first.fill(EMAIL)
    page.get_by_role("button", name="Iniciar").click()
    page.wait_for_timeout(2500)
    page.locator('input[type="password"]').first.fill(PASSWORD)
    page.get_by_role("button", name="Iniciar").click()
    page.wait_for_timeout(5000)
    page.goto(f"{app}/dashboard?switchToCompanyId={COMPANY}", wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(2000)


def gql(context, query, variables=None):
    return context.request.post(
        f"{API}/graphql",
        data=json.dumps({"query": query, "variables": variables or {}}),
        headers={"Content-Type": "application/json"},
    ).json()


def rest_get(context, path):
    items = []
    page = 1
    while page <= 50:
        r = context.request.get(f"{API}/api/2026-07-01/resources/{path}?limit=100&page={page}")
        if r.status != 200:
            break
        data = (r.json() or {}).get("data") or []
        items.extend(data)
        if len(data) < 100:
            break
        page += 1
    return items


def rest_put(context, path, payload):
    return context.request.put(
        f"{API}/api/2026-07-01/resources/{path}",
        data=json.dumps(payload),
        headers={"Content-Type": "application/json"},
    )


def rest_post(context, path, payload):
    return context.request.post(
        f"{API}/api/2026-07-01/resources/{path}",
        data=json.dumps(payload),
        headers={"Content-Type": "application/json"},
    )


def main() -> int:
    log = {"renames": [], "teams": [], "updates": [], "errors": []}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        login(page)

        employees = rest_get(context, "employees/employees")
        by_email = {(e.get("email") or e.get("login_email") or "").lower(): e for e in employees}
        people = {}
        for email, (first, last) in CAST_BY_EMAIL.items():
            emp = by_email.get(email.lower())
            if not emp:
                log["errors"].append({"missing_email": email})
                print("missing", email)
                continue
            full = f"{first} {last}"
            if emp.get("first_name") != first or emp.get("last_name") != last:
                resp = rest_put(
                    context,
                    f"employees/employees/{emp['id']}",
                    {"id": str(emp["id"]), "first_name": first, "last_name": last},
                )
                print("rename", email, "->", full, resp.status)
                log["renames"].append({"email": email, "to": full, "status": resp.status, "id": emp["id"]})
            else:
                print("already", full, emp["id"])
            people[full.lower()] = str(emp["id"])

        # teams
        teams_raw = rest_get(context, "teams/teams")
        teams_by_name = {(t.get("name") or "").lower(): t for t in teams_raw if t.get("name")}
        team_ids = {}
        for key, name, lead in TEAMS:
            existing = teams_by_name.get(name.lower())
            if existing:
                team_ids[name.lower()] = str(existing["id"])
                print("team exists", name, existing["id"])
            else:
                resp = rest_post(
                    context,
                    "teams/teams",
                    {"name": name, "description": f"CDH cascading goals ({key})"},
                )
                body = resp.json() if resp.status in (200, 201) else {}
                tid = str((body or {}).get("id") or "")
                print("create team", name, resp.status, tid)
                log["teams"].append({"name": name, "status": resp.status, "id": tid, "body": body})
                if tid:
                    team_ids[name.lower()] = tid
                    # memberships
                    for person, eid in people.items():
                        is_lead = person == lead.lower()
                        # add all HCD people to hcd team etc — simplified: lead + relevant
                        should = False
                        if key == "executive" and "thandiwe" in person:
                            should = True
                        if key == "hcd" and any(x in person for x in ("chisomo", "nqabile", "yamikani")):
                            should = True
                        if key == "finance" and "kondwani" in person:
                            should = True
                        if should:
                            m = rest_post(
                                context,
                                "teams/memberships",
                                {
                                    "team_id": tid,
                                    "employee_id": eid,
                                    "lead": is_lead,
                                },
                            )
                            print(" membership", person, m.status)

        # map titles → ids from latest seed
        latest = json.loads((OUT / "seed_goals_session_latest.json").read_text(encoding="utf-8"))
        created = {c["key"]: c["id"] for c in latest.get("created", []) if c.get("id")}

        # discover updateGoalsMetric args
        sample_id = created.get("nqabile_cost")
        nqabile_id = people.get("nqabile medi")
        if sample_id and nqabile_id:
            for extra in [
                f'peopleGroupDefinition: {{ employeeIds: ["{nqabile_id}"] }}',
                f'assigneeId: {nqabile_id}',
            ]:
                q = f"""
                mutation {{
                  goalsMutations {{
                    updateGoalsMetric(
                      id: "{sample_id}"
                      {extra}
                    ) {{
                      metric {{
                        id
                        title
                        peopleGroupDefinition {{ companyId employeeIds teamIds }}
                      }}
                      errors {{
                        __typename
                        ... on SimpleError {{ message type }}
                        ... on StructuredError {{ field messages }}
                      }}
                    }}
                  }}
                }}
                """
                body = gql(context, q)
                print("update try", extra[:60], json.dumps(body, ensure_ascii=False)[:400])

        # If update works, apply to all employee/team goals
        catalog = json.loads((CLIENT_DIR / "catalog.json").read_text(encoding="utf-8"))
        title_by_key = {g["key"]: g["title"] for g in catalog["cascading_goals"]}

        for key, (kind, who) in GOAL_ASSIGN.items():
            gid = created.get(key)
            if not gid:
                continue
            if kind == "company":
                pgd = {"companyId": str(COMPANY)}
            elif kind == "team":
                tid = team_ids.get((who or "").lower())
                if not tid:
                    log["errors"].append({"key": key, "error": f"team missing {who}"})
                    continue
                pgd = {"teamIds": [tid]}
            else:
                eid = people.get((who or "").lower())
                if not eid:
                    log["errors"].append({"key": key, "error": f"person missing {who}"})
                    continue
                pgd = {"employeeIds": [eid]}

            body = gql(
                context,
                """
                mutation($id: String!, $peopleGroupDefinition: GoalsPeopleGroupDefinitionInput) {
                  goalsMutations {
                    updateGoalsMetric(id: $id, peopleGroupDefinition: $peopleGroupDefinition) {
                      metric {
                        id
                        title
                        peopleGroupDefinition { companyId employeeIds teamIds }
                      }
                      errors {
                        __typename
                        ... on SimpleError { message type }
                        ... on StructuredError { field messages }
                      }
                    }
                  }
                }
                """,
                {"id": str(gid), "peopleGroupDefinition": pgd},
            )
            payload = (
                ((body.get("data") or {}).get("goalsMutations") or {}).get("updateGoalsMetric") or {}
            )
            if payload.get("metric"):
                print("UPDATED", key, pgd)
                log["updates"].append({"key": key, "id": gid, "pgd": pgd})
            else:
                print("FAIL", key, json.dumps(body, ensure_ascii=False)[:300])
                log["errors"].append({"key": key, "body": body})

        (OUT / "align_cast_goals_202659.json").write_text(
            json.dumps(log, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        browser.close()
    print("done", "updates", len(log["updates"]), "errors", len(log["errors"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
