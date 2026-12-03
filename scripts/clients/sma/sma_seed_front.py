#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Simulação / seed da frente SMA (company 209664).

Nesta volta: escritório de Kingston, 5 divisões, 2 anúncios, tentativa de legal entity.
Não muda nomes de pessoas. Não apaga as lojas e equipas genéricas do sandbox.

Uso:
  python scripts/clients/sma/sma_seed_front.py --dry-run
  python scripts/clients/sma/sma_seed_front.py --apply
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from ultimate_collector.core.client_config import activate_client  # noqa: E402

activate_client("sma")

CLIENT_DIR = ROOT / "clients" / "sma"
sys.path.insert(0, str(CLIENT_DIR))
from api_helpers import (  # noqa: E402
    RUN_LOG_DIR,
    DemoApi,
    load_catalog,
    normalize_name,
    save_json,
)


def _short(body: Any, limit: int = 240) -> Any:
    text = str(body)
    return text if len(text) <= limit else text[:limit] + "..."


class SmaFrontSeeder:
    def __init__(self, apply: bool) -> None:
        self.apply = apply
        self.api = DemoApi()
        self.catalog = load_catalog()
        self.log: Dict[str, Any] = {
            "started_at": datetime.now(timezone.utc).isoformat(),
            "mode": "apply" if apply else "dry-run",
            "company_id": self.catalog.get("company_id"),
            "scope": "kingston + divisions + announcements; no cast rename",
            "actions": [],
            "errors": [],
            "ids": {},
            "left_unchanged": {},
        }

    def action(self, name: str, detail: Any = None) -> None:
        self.log["actions"].append({"action": name, "detail": detail})
        print(f"- {name}: {detail}")

    def error(self, name: str, detail: Any = None) -> None:
        self.log["errors"].append({"action": name, "detail": detail})
        print(f"! ERROR {name}: {detail}")

    def ensure_locations(self) -> None:
        locations = self.api.list_all("locations/locations")
        by_name = {normalize_name(loc.get("name")): loc for loc in locations}
        main = next((loc for loc in locations if loc.get("main")), None)
        touched_ids = set()

        for loc_def in self.catalog.get("locations") or []:
            key = loc_def.get("key") or "hq"
            existing = by_name.get(normalize_name(loc_def["name"]))
            reuse = existing or (main if loc_def.get("reuse_main") else None)
            payload = {
                "name": loc_def["name"],
                "country": loc_def["country"],
                "timezone": loc_def["timezone"],
                "company_id": str(self.catalog["company_id"]),
                "city": loc_def.get("city"),
                "state": loc_def.get("state"),
                "postal_code": loc_def.get("postal_code") or None,
                "address_line_one": loc_def.get("address_line_one"),
                "phone_number": loc_def.get("phone_number"),
                "main": bool(loc_def.get("main", False)),
            }
            if existing:
                self.action("location_exists", {"key": key, "id": existing["id"], "name": existing.get("name")})
                touched_ids.add(str(existing["id"]))
                self.log["ids"]["location_id"] = str(existing["id"])
                continue
            if not self.apply:
                self.action(
                    "dry_update_location",
                    {
                        "key": key,
                        "reuse_id": None if not reuse else reuse.get("id"),
                        "reuse_current_name": None if not reuse else reuse.get("name"),
                        **payload,
                    },
                )
                if reuse:
                    touched_ids.add(str(reuse["id"]))
                    self.log["ids"]["location_id"] = str(reuse["id"])
                continue

            if not reuse:
                self.error("location_reuse_missing", loc_def["name"])
                continue
            attempts = [
                payload,
                {
                    **payload,
                    "country": loc_def.get("country_fallback", "us"),
                    "timezone": loc_def.get("timezone_fallback", "America/New_York"),
                },
            ]
            updated = False
            for attempt in attempts:
                body_in = {"id": str(reuse["id"]), **attempt}
                status, body = self.api.put(f"locations/locations/{reuse['id']}", body_in)
                if status in (200, 201):
                    self.action(
                        "updated_location",
                        {"id": reuse["id"], "from": reuse.get("name"), "to": loc_def["name"], "country": attempt["country"]},
                    )
                    touched_ids.add(str(reuse["id"]))
                    self.log["ids"]["location_id"] = str(reuse["id"])
                    updated = True
                    break
                self.action("update_location_attempt_failed", {"status": status, "body": _short(body)})
            if not updated:
                self.error("update_location_failed", loc_def["name"])

        self.log["left_unchanged"]["locations"] = [
            {"id": loc.get("id"), "name": loc.get("name"), "city": loc.get("city"), "country": loc.get("country")}
            for loc in locations
            if str(loc.get("id")) not in touched_ids
        ]
        for loc in self.log["left_unchanged"]["locations"]:
            self.action("location_left_unchanged", loc)

    def ensure_legal_entity(self) -> None:
        entities = self.api.list_all("companies/legal_entities")
        by_name = {normalize_name(le.get("legal_name")): le for le in entities}
        for le_def in self.catalog.get("legal_entities") or []:
            existing = by_name.get(normalize_name(le_def["legal_name"]))
            payload = {
                "company_id": str(self.catalog["company_id"]),
                "country": le_def["country"],
                "legal_name": le_def["legal_name"],
                "currency": le_def["currency"],
                "city": le_def.get("city"),
                "state": le_def.get("state"),
                "address_line_1": le_def.get("address_line_1"),
            }
            if existing:
                self.action("legal_entity_exists", {"id": existing["id"], "name": existing.get("legal_name")})
                self.log["ids"]["legal_entity_id"] = str(existing["id"])
                continue
            note = (
                "A API muitas vezes recusa mudar a legal entity de um contrato. "
                "Na gravação tentamos criar; se falhar, France / Barcelona / Valencia ficam como estão."
            )
            if not self.apply:
                self.action("dry_create_legal_entity", {**payload, "note": note, "existing_now": [
                    le.get("legal_name") for le in entities
                ]})
                continue
            created = False
            for attempt in (
                payload,
                {
                    **payload,
                    "country": le_def.get("country_fallback", "us"),
                    "currency": le_def.get("currency_fallback", "USD"),
                },
            ):
                status, body = self.api.post("companies/legal_entities", attempt)
                if status in (200, 201) and isinstance(body, dict) and body.get("id"):
                    self.action("created_legal_entity", {"id": body["id"], "country": attempt["country"]})
                    self.log["ids"]["legal_entity_id"] = str(body["id"])
                    created = True
                    break
                self.action("create_legal_entity_attempt_failed", {"status": status, "body": _short(body)})
            if not created:
                self.error("create_legal_entity_failed", le_def["legal_name"])

    def ensure_teams(self) -> None:
        teams = self.api.list_all("teams/teams")
        by_name = {normalize_name(team.get("name")): team for team in teams}
        wanted_ids = set()
        for team in self.catalog.get("teams") or []:
            existing = by_name.get(normalize_name(team["name"]))
            payload = {"name": team["name"], "description": team.get("description")}
            if existing:
                wanted_ids.add(str(existing["id"]))
                self.action("team_exists", {"key": team["key"], "id": existing["id"], "name": team["name"]})
                continue
            if not self.apply:
                self.action("dry_create_team", {"key": team["key"], **payload})
                continue
            status, body = self.api.post("teams/teams", payload)
            if status in (200, 201) and isinstance(body, dict) and body.get("id"):
                wanted_ids.add(str(body["id"]))
                self.action("created_team", {"id": body["id"], "name": team["name"]})
            else:
                self.error("create_team_failed", {"status": status, "body": _short(body), "name": team["name"]})

        self.log["left_unchanged"]["teams"] = [
            {"id": team.get("id"), "name": team.get("name")}
            for team in teams
            if str(team.get("id")) not in wanted_ids
        ]
        self.action(
            "teams_left_unchanged",
            {
                "count": len(self.log["left_unchanged"]["teams"]),
                "names": [team["name"] for team in self.log["left_unchanged"]["teams"]],
                "why": "As equipas de loja ficam. Ainda não há elenco para mover as 49 pessoas.",
            },
        )

    def ensure_posts(self) -> None:
        group_def = self.catalog.get("posts_group") or {}
        posts_def = self.catalog.get("posts") or []
        groups = self.api.list_all("posts/groups")
        group = None
        for title in [group_def.get("title")] + list(group_def.get("fallback_titles") or []):
            group = next((g for g in groups if normalize_name(g.get("title")) == normalize_name(title)), None)
            if group:
                break
        if not group:
            self.error("post_group_missing", group_def.get("title"))
            return
        group_id = str(group["id"])
        self.action("post_group_exists", {"id": group_id, "title": group.get("title")})
        self.log["ids"]["post_group_id"] = group_id

        existing_posts: List[dict] = []
        status, body = self.api.get("posts/posts", params={"limit": 100})
        if status == 200 and isinstance(body, dict):
            data = body.get("data") or []
            existing_posts = data if isinstance(data, list) else []
        by_title = {normalize_name(post.get("title")): post for post in existing_posts}

        for post in posts_def:
            found = by_title.get(normalize_name(post["title"]))
            payload = {
                "title": post["title"],
                "description": post["description"],
                "post_group_id": group_id,
                "allow_comments_and_reactions": bool(post.get("allow_comments_and_reactions", True)),
                "cover_image": None,
                "note": "Sem imagem de capa nesta volta. A capa pede um JPG em smaasset/announcements/.",
            }
            if found:
                self.action("post_exists", {"id": found.get("id"), "title": post["title"]})
                continue
            if not self.apply:
                self.action("dry_create_post", payload)
                continue
            send = {k: v for k, v in payload.items() if k not in ("cover_image", "note") and v is not None}
            status, body = self.api.post("posts/posts", send)
            if status in (200, 201) and isinstance(body, dict) and body.get("id"):
                self.action("created_post", {"id": body["id"], "title": post["title"]})
            else:
                self.error("create_post_failed", {"status": status, "body": _short(body), "title": post["title"]})

    def note_cast_skipped(self) -> None:
        self.action(
            "cast_not_in_this_simulation",
            self.catalog.get("cast_note") or "Sem elenco no catalog.",
        )

    def run(self) -> int:
        mode = "APPLY" if self.apply else "DRY-RUN"
        print(f"=== SMA Front Seed ({mode}) ===")
        print(f"BASE_URL={self.api.config.BASE_URL} VERSION={self.api.version}")
        print(f"COMPANY={self.catalog.get('company_id')}")
        self.ensure_locations()
        self.ensure_legal_entity()
        self.ensure_teams()
        self.ensure_posts()
        self.note_cast_skipped()
        self.log["finished_at"] = datetime.now(timezone.utc).isoformat()
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        label = "apply" if self.apply else "dryrun"
        path = RUN_LOG_DIR / f"seed_{label}_{stamp}.json"
        save_json(path, self.log)
        save_json(RUN_LOG_DIR / "seed_latest.json", self.log)
        print(f"Actions: {len(self.log['actions'])} | Errors: {len(self.log['errors'])}")
        print(f"Wrote {path}")
        return 1 if self.log["errors"] else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed SMA front-facing demo data")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--dry-run", action="store_true", help="Show planned actions only")
    group.add_argument("--apply", action="store_true", help="Write data to Factorial")
    args = parser.parse_args()
    return SmaFrontSeeder(apply=args.apply).run()


if __name__ == "__main__":
    raise SystemExit(main())
