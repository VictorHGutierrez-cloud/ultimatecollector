#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Corrige a frente visual SNG:
1) Tira o cast SNG dos times genéricos antigos
2) Renomeia times antigos com prefixo (Archive)
3) Republica os 5 announcements no Company announcements (garante grupo + capa)

Uso:
  python scripts/clients/sng-grant-thornton/sng_fix_front.py --apply
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from ultimate_collector.core.client_config import activate_client  # noqa: E402

activate_client("sng-grant-thornton")

CLIENT_DIR = ROOT / "clients" / "sng-grant-thornton"
sys.path.insert(0, str(CLIENT_DIR))
from api_helpers import (  # noqa: E402
    ASSET_DIR,
    RUN_LOG_DIR,
    SngApi,
    emp_name,
    load_catalog,
    normalize_name,
    save_json,
)

GROUP_ID = "443850"
POST_TITLES = [
    "Welcome — Ubuntu Bethu on Factorial",
    "Discover Your Purple — graduate intake 2026",
    "CARE values in action",
    "Agnes Dire — CEO from 1 July 2026",
    "Level 1 B-BBEE — People & Culture pulse",
]


def _short(body: Any, limit: int = 240) -> Any:
    text = str(body)
    return text if len(text) <= limit else text[:limit] + "..."


def delete_membership(api: SngApi, membership_id: str) -> tuple[int, Any]:
    url = api.client._build_url(api.resource(f"teams/memberships/{membership_id}"))
    headers = api.client._get_headers()
    response = api.client.session.delete(url, headers=headers, timeout=60)
    try:
        body = response.json() if response.content else None
    except Exception:
        body = {"raw": response.text[:1000]}
    return response.status_code, body


def delete_post(api: SngApi, post_id: str) -> None:
    url = api.client._build_url(api.resource(f"posts/posts/{post_id}"))
    headers = api.client._get_headers()
    api.client.session.delete(url, headers=headers, timeout=60)


def create_post_with_cover(
    api: SngApi, post: dict, group_id: str, cover_path: Optional[Path]
) -> tuple[int, Any]:
    url = api.client._build_url(api.resource("posts/posts"))
    headers = api.client._get_headers()
    headers.pop("Content-Type", None)
    data = {
        "title": post["title"],
        "description": post["description"],
        "post_group_id": str(group_id),
        "allow_comments_and_reactions": (
            "true" if post.get("allow_comments_and_reactions", True) else "false"
        ),
    }
    if not cover_path or not cover_path.exists():
        return api.post(
            "posts/posts",
            {
                "title": post["title"],
                "description": post["description"],
                "post_group_id": str(group_id),
                "allow_comments_and_reactions": bool(
                    post.get("allow_comments_and_reactions", True)
                ),
            },
        )
    content_type = "image/jpeg" if cover_path.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
    with cover_path.open("rb") as handle:
        files = {"cover_image": (cover_path.name, handle, content_type)}
        response = api.client.session.post(
            url, headers=headers, data=data, files=files, timeout=120
        )
    try:
        body = response.json() if response.content else None
    except Exception:
        body = {"raw": response.text[:1000]}
    return response.status_code, body


def publish_post(api: SngApi, post_id: str, post: dict, group_id: str) -> tuple[int, Any]:
    published_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    return api.put(
        f"posts/posts/{post_id}",
        {
            "id": post_id,
            "title": post["title"],
            "description": post["description"],
            "post_group_id": str(group_id),
            "allow_comments_and_reactions": bool(post.get("allow_comments_and_reactions", True)),
            "published_at": published_at,
        },
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", required=True)
    args = parser.parse_args()
    assert args.apply

    api = SngApi()
    catalog = load_catalog()
    log: Dict[str, Any] = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "actions": [],
        "errors": [],
    }

    employees = api.list_all("employees/employees")
    cast_ids: Set[str] = set()
    by_name = {normalize_name(emp_name(e)): e for e in employees}
    for person in catalog["cast"]:
        emp = by_name.get(normalize_name(person["full_name"]))
        if emp:
            cast_ids.add(str(emp["id"]))

    teams = api.list_all("teams/teams")
    sng_team_ids = {str(t["id"]) for t in teams if str(t.get("name", "")).startswith("SNG")}
    old_teams = [t for t in teams if str(t["id"]) not in sng_team_ids]

    # 1) Remove cast from old teams
    memberships = api.list_all("teams/memberships")
    removed = 0
    for m in memberships:
        if str(m.get("team_id")) in sng_team_ids:
            continue
        if str(m.get("employee_id")) not in cast_ids:
            continue
        st, body = delete_membership(api, str(m["id"]))
        ok = st in (200, 204)
        log["actions"].append(
            {
                "action": "deleted_old_membership",
                "membership_id": m.get("id"),
                "employee_id": m.get("employee_id"),
                "team_id": m.get("team_id"),
                "status": st,
            }
        )
        print(f"- remove membership emp={m.get('employee_id')} team={m.get('team_id')} -> {st}")
        if ok:
            removed += 1
        else:
            log["errors"].append({"delete_membership": _short(body)})

    # 2) Rename old teams so they don't dominate the demo view
    for t in old_teams:
        name = str(t.get("name") or "")
        if name.startswith("(Archive)"):
            continue
        new_name = f"(Archive) {name}"[:80]
        st, body = api.put(
            f"teams/teams/{t['id']}",
            {"id": str(t["id"]), "name": new_name, "description": t.get("description")},
        )
        print(f"- rename team {name!r} -> {new_name!r} ({st})")
        log["actions"].append(
            {"action": "renamed_old_team", "id": t.get("id"), "from": name, "to": new_name, "status": st}
        )
        if st not in (200, 201):
            log["errors"].append({"rename_team": _short(body), "id": t.get("id")})

    # 3) Recreate SNG posts with cover in Company announcements
    st, body = api.get("posts/posts", params={"groups[]": [GROUP_ID], "limit": 100})
    existing = (body or {}).get("data") or [] if st == 200 else []
    by_title = {normalize_name(p.get("title")): p for p in existing}

    posts_def = catalog.get("posts") or []
    for post in posts_def:
        title_key = normalize_name(post["title"])
        old = by_title.get(title_key)
        if old:
            delete_post(api, str(old["id"]))
            print(f"- deleted old post {old.get('id')} {post['title']}")
            log["actions"].append({"action": "deleted_post", "id": old.get("id"), "title": post["title"]})

        cover_rel = post.get("cover_image")
        cover_path = ASSET_DIR / cover_rel if cover_rel else None
        stc, created = create_post_with_cover(api, post, GROUP_ID, cover_path)
        if stc not in (200, 201) or not isinstance(created, dict) or not created.get("id"):
            print(f"! create failed {post['title']}: {stc} {_short(created)}")
            log["errors"].append({"create_post": post["title"], "status": stc, "body": _short(created)})
            continue
        pid = str(created["id"])
        stp, pub = publish_post(api, pid, post, GROUP_ID)
        has_cover = bool(created.get("cover_image_url") or (isinstance(pub, dict) and pub.get("cover_image_url")))
        group = None
        if isinstance(pub, dict):
            group = pub.get("posts_group_id") or pub.get("post_group_id")
        if isinstance(created, dict) and not group:
            group = created.get("posts_group_id") or created.get("post_group_id")
        print(
            f"- recreated post id={pid} cover={has_cover} group={group} publish={stp} title={post['title']}"
        )
        log["actions"].append(
            {
                "action": "recreated_post",
                "id": pid,
                "title": post["title"],
                "has_cover": has_cover,
                "group": group,
                "publish_status": stp,
            }
        )

    # Verify
    st, body = api.get("posts/posts", params={"groups[]": [GROUP_ID], "limit": 100})
    verify = []
    for p in (body or {}).get("data") or []:
        if normalize_name(p.get("title")) in {normalize_name(t) for t in POST_TITLES}:
            verify.append(
                {
                    "id": p.get("id"),
                    "title": p.get("title"),
                    "posts_group_id": p.get("posts_group_id"),
                    "cover": bool(p.get("cover_image_url")),
                    "published_at": p.get("published_at"),
                }
            )
    log["verify_posts"] = verify
    log["removed_memberships"] = removed
    log["finished_at"] = datetime.now(timezone.utc).isoformat()
    out = RUN_LOG_DIR / "fix_front_latest.json"
    save_json(out, log)
    print(f"Wrote {out}")
    print(f"Verify SNG posts in Company announcements: {len(verify)}")
    for row in verify:
        print(f"  {row}")
    return 1 if log["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
