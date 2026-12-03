#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Resto da frente SMA: pessoas em Kingston, só as 5 divisões, lojas antigas
arquivadas, PDFs do cliente em Documents.

Não muda nomes. Não mexe em legal entities France / Barcelona / Valencia
(a API costuma bloquear a mudança de contrato).

Uso:
  python scripts/clients/sma/sma_align_rest.py --apply
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from ultimate_collector.core.client_config import activate_client  # noqa: E402

activate_client("sma")

CLIENT_DIR = ROOT / "clients" / "sma"
sys.path.insert(0, str(CLIENT_DIR))
from api_helpers import RUN_LOG_DIR, DemoApi, emp_name, normalize_name, save_json  # noqa: E402

COMPANY_ID = "209664"
DOCS_DIR = CLIENT_DIR / "smaasset" / "fwdsmafactorialhrisreview"

# Equipa antiga do sandbox de loja -> divisão SMA
OLD_TEAM_TO_DIVISION = {
    "people": "hr",
    "trainees": "hr",
    "finance": "finance_admin",
    "warehouse operations": "finance_admin",
    "retail & sales": "finance_admin",
    "corporate": "legal",
    "sales edinburgh": "legal",
    "technology": "engineering",
    "development": "engineering",
    "sales bristol": "engineering",
    "sales representatives": "engineering",
    "managers": "policy",
    "marketing": "policy",
    "design": "policy",
    "marketing & design": "policy",
    "sales online": "policy",
}


def _short(body: Any, limit: int = 220) -> Any:
    text = str(body)
    return text if len(text) <= limit else text[:limit] + "..."


class SmaRest:
    def __init__(self) -> None:
        self.api = DemoApi()
        self.log: Dict[str, Any] = {
            "started_at": datetime.now(timezone.utc).isoformat(),
            "mode": "apply",
            "actions": [],
            "errors": [],
        }

    def action(self, name: str, detail: Any = None) -> None:
        self.log["actions"].append({"action": name, "detail": detail})
        print(f"- {name}: {detail}")

    def error(self, name: str, detail: Any = None) -> None:
        self.log["errors"].append({"action": name, "detail": detail})
        print(f"! ERROR {name}: {detail}")

    def delete(self, path: str) -> Tuple[int, Any]:
        url = self.api.client._build_url(self.api.resource(path))
        headers = self.api.client._get_headers()
        response = self.api.client.session.delete(url, headers=headers, timeout=60)
        try:
            body = response.json() if response.content else None
        except Exception:
            body = {"raw": response.text[:500]}
        return response.status_code, body

    def run(self) -> int:
        print("=== SMA align rest (APPLY) ===")
        employees = self.api.list_all("employees/employees")
        teams = self.api.list_all("teams/teams")
        locations = self.api.list_all("locations/locations")
        memberships = self.api.list_all("teams/memberships")

        kingston = next((loc for loc in locations if normalize_name(loc.get("name")) == "sma kingston"), None)
        if not kingston:
            self.error("kingston_missing", "SMA Kingston nao encontrada")
            self._save()
            return 1
        kingston_id = str(kingston["id"])

        division_ids: Dict[str, str] = {}
        for team in teams:
            name = normalize_name(team.get("name"))
            key = {
                "human resources": "hr",
                "legal affairs": "legal",
                "finance & administration": "finance_admin",
                "spectrum engineering": "engineering",
                "policy and strategic planning": "policy",
            }.get(name)
            if key:
                division_ids[key] = str(team["id"])
        if len(division_ids) < 5:
            self.error("divisions_missing", division_ids)
            self._save()
            return 1
        sma_team_ids = set(division_ids.values())
        team_by_id = {str(team["id"]): team for team in teams}

        active = [e for e in employees if e.get("active") and not e.get("terminated_on")]
        memberships_by_emp: Dict[str, List[dict]] = {}
        for membership in memberships:
            memberships_by_emp.setdefault(str(membership.get("employee_id")), []).append(membership)

        assigned: Dict[str, str] = {}
        robin = ["hr", "legal", "finance_admin", "engineering", "policy"]
        robin_i = 0
        for emp in active:
            eid = str(emp["id"])
            current = memberships_by_emp.get(eid, [])
            current_sma = [m for m in current if str(m.get("team_id")) in sma_team_ids]
            if current_sma:
                assigned[eid] = str(current_sma[0]["team_id"])
                continue
            chosen = None
            for membership in current:
                old = team_by_id.get(str(membership.get("team_id")))
                mapped = OLD_TEAM_TO_DIVISION.get(normalize_name((old or {}).get("name")))
                if mapped and mapped in division_ids:
                    chosen = division_ids[mapped]
                    break
            if not chosen:
                chosen = division_ids[robin[robin_i % 5]]
                robin_i += 1
            assigned[eid] = chosen

        moved_location = 0
        for emp in active:
            eid = str(emp["id"])
            if str(emp.get("location_id")) == kingston_id:
                continue
            status, body = self.api.put(
                f"employees/employees/{eid}",
                {"id": eid, "location_id": kingston_id},
            )
            if status in (200, 201):
                moved_location += 1
            else:
                self.error("move_location_failed", {"name": emp_name(emp), "status": status, "body": _short(body)})
        self.action("employees_moved_to_kingston", {"count": moved_location, "active": len(active)})

        created_membership = 0
        removed_membership = 0
        leads_set = set()
        for emp in active:
            eid = str(emp["id"])
            target = assigned[eid]
            current = memberships_by_emp.get(eid, [])
            has_target = any(str(m.get("team_id")) == target for m in current)
            is_lead = target not in leads_set
            if not has_target:
                status, body = self.api.post(
                    "teams/memberships",
                    {"team_id": target, "employee_id": eid, "lead": is_lead},
                )
                if status in (200, 201):
                    created_membership += 1
                    if is_lead:
                        leads_set.add(target)
                else:
                    self.error(
                        "membership_failed",
                        {"name": emp_name(emp), "team_id": target, "status": status, "body": _short(body)},
                    )
            elif is_lead:
                leads_set.add(target)
            for membership in current:
                if str(membership.get("team_id")) == target:
                    continue
                status, body = self.delete(f"teams/memberships/{membership['id']}")
                if status in (200, 204):
                    removed_membership += 1
                else:
                    self.error(
                        "remove_membership_failed",
                        {"id": membership.get("id"), "status": status, "body": _short(body)},
                    )
        self.action(
            "team_memberships",
            {"created": created_membership, "removed_from_old_teams": removed_membership, "leads": len(leads_set)},
        )

        archived_teams = 0
        for team in teams:
            tid = str(team["id"])
            name = str(team.get("name") or "")
            if tid in sma_team_ids or name.startswith("(Archive)"):
                continue
            new_name = f"(Archive) {name}"[:80]
            status, body = self.api.put(
                f"teams/teams/{tid}",
                {"id": tid, "name": new_name, "description": team.get("description")},
            )
            if status in (200, 201):
                archived_teams += 1
            else:
                self.error("archive_team_failed", {"name": name, "status": status, "body": _short(body)})
        self.action("teams_archived", archived_teams)

        archived_locations = 0
        for loc in locations:
            if str(loc.get("id")) == kingston_id:
                continue
            name = str(loc.get("name") or "")
            if name.startswith("(Archive)"):
                continue
            new_name = f"(Archive) {name}"[:80]
            payload = {
                "id": str(loc["id"]),
                "name": new_name,
                "country": loc.get("country"),
                "timezone": loc.get("timezone"),
                "company_id": COMPANY_ID,
                "city": loc.get("city"),
                "state": loc.get("state"),
                "postal_code": loc.get("postal_code"),
                "address_line_one": loc.get("address_line_1") or loc.get("address_line_one"),
                "phone_number": loc.get("phone_number"),
                "main": False,
            }
            status, body = self.api.put(f"locations/locations/{loc['id']}", payload)
            if status in (200, 201):
                archived_locations += 1
            else:
                self.error("archive_location_failed", {"name": name, "status": status, "body": _short(body)})
        self.action("locations_archived", archived_locations)

        self._upload_pdfs(active)
        self.action(
            "legal_entities_not_changed",
            "France, Barcelona e Valencia ficam. Mudar a legal entity do contrato costuma ser bloqueado pela API.",
        )
        self.action(
            "names_not_changed",
            "Os nomes de demonstracao ficam. Os PDFs nao trazem a lista de colaboradores.",
        )
        self._save()
        print(f"Actions: {len(self.log['actions'])} | Errors: {len(self.log['errors'])}")
        return 1 if self.log["errors"] else 0

    def _upload_pdfs(self, active: List[dict]) -> None:
        author = next((str(e["access_id"]) for e in active if e.get("access_id")), "")
        if not author:
            self.error("document_author_missing", "nenhum access_id")
            return
        existing = self.api.list_all("documents/documents")
        have = {str(doc.get("filename") or "") for doc in existing}
        uploaded = 0
        for path in sorted(DOCS_DIR.glob("*.pdf")):
            if path.name in have:
                self.action("document_exists", path.name)
                continue
            status, body = self._post_pdf(path, author)
            if status in (200, 201):
                uploaded += 1
                doc_id = body.get("id") if isinstance(body, dict) else None
                self.action("uploaded_document", {"file": path.name, "id": doc_id})
            else:
                self.error("upload_failed", {"file": path.name, "status": status, "body": _short(body)})
        self.action("documents_uploaded", uploaded)

    def _post_pdf(self, file_path: Path, author: str) -> Tuple[int, Any]:
        url = self.api.client._build_url(self.api.resource("documents/documents"))
        headers = self.api.client._get_headers()
        headers.pop("Content-Type", None)
        data = {
            "public": "true",
            "space": "company_internal",
            "is_pending_assignment": "false",
            "author_id": author,
            "company_id": COMPANY_ID,
            "request_esignature": "false",
            "file_filename": file_path.name,
            "signee_ids[]": author,
        }
        with file_path.open("rb") as handle:
            files = {"file": (file_path.name, handle, "application/pdf")}
            response = self.api.client.session.post(
                url, headers=headers, data=data, files=files, timeout=180
            )
        try:
            body = response.json() if response.content else None
        except Exception:
            body = {"raw": response.text[:800]}
        return response.status_code, body

    def _save(self) -> None:
        self.log["finished_at"] = datetime.now(timezone.utc).isoformat()
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        path = RUN_LOG_DIR / f"align_rest_{stamp}.json"
        save_json(path, self.log)
        save_json(RUN_LOG_DIR / "align_rest_latest.json", self.log)
        print(f"Wrote {path}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Align leftover SMA sandbox data")
    parser.add_argument("--apply", action="store_true", required=True)
    parser.parse_args()
    return SmaRest().run()


if __name__ == "__main__":
    raise SystemExit(main())
