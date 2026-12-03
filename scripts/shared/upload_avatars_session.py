#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Upload de fotos de perfil via sessao Factorial (Playwright) + GraphQL multipart.

Funciona para qualquer cliente Wave 1 com:
  - clients/{id}/catalog.json (cast)
  - clients/{id}/{id}asset/photos/  (female*.jpg / male*.jpg)

Credenciais (env — nunca commit):
  UC_UI_EMAIL / UC_UI_PASSWORD
  ou DEMO_UI_EMAIL / DEMO_UI_PASSWORD
  ou SNG_UI_EMAIL / SNG_UI_PASSWORD  (fallback)

Uso:
  set UC_UI_EMAIL=...
  set UC_UI_PASSWORD=...
  python scripts/shared/upload_avatars_session.py --client sng-grant-thornton --apply
  python scripts/shared/upload_avatars_session.py --client sng-grant-thornton --apply --all-employees
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ultimate_collector.core.api_client import APIClient  # noqa: E402
from ultimate_collector.core.client_config import activate_client, load_profile  # noqa: E402
from ultimate_collector.core.config import Config  # noqa: E402

UPDATE_ACCESS = """
mutation UpdateApicoreAccess($id: Int!, $avatar: File) {
  apiCoreMutations {
    updateApicoreAccess(id: $id, avatar: $avatar) {
      access { id avatar avatarFull firstName lastName fullName }
      errors {
        ... on SimpleError { message type }
        ... on StructuredError { field messages }
      }
    }
  }
}
"""


def _normalize(value: Optional[str]) -> str:
    return " ".join((value or "").strip().lower().split())


def _emp_name(e: dict) -> str:
    return e.get("full_name") or f"{e.get('first_name', '')} {e.get('last_name', '')}".strip()


def _list_employees() -> List[dict]:
    config = Config()
    api = APIClient()
    version = config.API_VERSION or "2026-07-01"
    items: List[dict] = []
    page = 1
    while page <= 50:
        url = api._build_url(f"api/{version}/resources/employees/employees")
        r = api.session.get(
            url, headers=api._get_headers(), params={"limit": 100, "page": page}, timeout=60
        )
        if r.status_code != 200:
            break
        data = (r.json() or {}).get("data") or []
        if isinstance(data, dict):
            data = [data]
        items.extend(data)
        if len(data) < 100:
            break
        page += 1
    return items


def _resolve_creds() -> Tuple[str, str]:
    pairs = (
        ("UC_UI_EMAIL", "UC_UI_PASSWORD"),
        ("DEMO_UI_EMAIL", "DEMO_UI_PASSWORD"),
        ("SNG_UI_EMAIL", "SNG_UI_PASSWORD"),
    )
    for ek, pk in pairs:
        email = os.environ.get(ek, "").strip()
        password = os.environ.get(pk, "").strip()
        if email and password:
            return email, password
    return "", ""


def _photo_pools(photos_dir: Path) -> Dict[str, List[Path]]:
    females = sorted(photos_dir.glob("female*.jpg")) + sorted(photos_dir.glob("female *.jpg"))
    males = sorted(photos_dir.glob("male*.jpg")) + sorted(photos_dir.glob("male *.jpg"))
    females = list(dict.fromkeys(females))
    males = list(dict.fromkeys(males))
    return {"female": females, "male": males}


def _api_base(profile) -> Tuple[str, str, int]:
    api = profile.api or {}
    api_base = (api.get("base_url") or "https://api.eu2.demo.factorial.dev").rstrip("/")
    # app URL: api.eu2.demo -> app.eu2.demo
    app_base = api_base.replace("://api.", "://app.")
    if "://app." not in app_base:
        app_base = "https://app.eu2.demo.factorial.dev"
    company_id = int(profile.company_id)
    return app_base, api_base, company_id


def _login(page, context, *, app_base: str, company_id: int, email: str, password: str, state: Path) -> None:
    id_host = app_base.replace("://app.", "://id.")
    page.goto(f"{app_base}/dashboard?switchToCompanyId={company_id}", wait_until="domcontentloaded", timeout=90000)
    page.wait_for_timeout(1500)
    if "login" not in page.url:
        context.storage_state(path=str(state))
        return
    page.goto(f"{id_host}/login", wait_until="networkidle", timeout=90000)
    page.get_by_label("E-mail").fill(email)
    page.get_by_role("button", name="Iniciar").click()
    page.wait_for_timeout(2500)
    page.locator('input[type="password"]').first.fill(password)
    for name in ("Continuar", "Entrar", "Log in", "Login", "Iniciar", "Continue"):
        btn = page.get_by_role("button", name=name)
        if btn.count():
            btn.first.click()
            break
    page.wait_for_timeout(5000)
    page.goto(f"{app_base}/dashboard?switchToCompanyId={company_id}", wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(2500)
    if "login" in page.url:
        raise RuntimeError(f"Login failed, still at {page.url}")
    context.storage_state(path=str(state))


def _upload_avatar(context, gql_url: str, access_id: int, photo: Path) -> Tuple[bool, str, Dict[str, Any]]:
    data = photo.read_bytes()
    operations = {
        "operationName": "UpdateApicoreAccess",
        "query": UPDATE_ACCESS,
        "variables": {"id": int(access_id), "avatar": None},
    }
    try:
        resp = context.request.post(
            gql_url,
            multipart={
                "operations": json.dumps(operations),
                "map": json.dumps({"0": ["variables.avatar"]}),
                "0": {"name": photo.name, "mimeType": "image/jpeg", "buffer": data},
            },
            timeout=90000,
        )
    except Exception as exc:
        return False, f"request_error:{exc}", {}

    text = resp.text()
    try:
        body = resp.json()
    except Exception:
        return False, f"bad_json:{resp.status}:{text[:300]}", {"status": resp.status, "text": text[:1000]}

    access = (
        ((body.get("data") or {}).get("apiCoreMutations") or {})
        .get("updateApicoreAccess", {})
        .get("access")
    )
    errors = (
        ((body.get("data") or {}).get("apiCoreMutations") or {})
        .get("updateApicoreAccess", {})
        .get("errors")
        or []
    )
    if access and not errors and not body.get("errors"):
        return True, "multipart_ok", {"status": resp.status, "avatar": access.get("avatar")}
    return False, f"update_failed:{json.dumps(body)[:500]}", body


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Upload avatars via Factorial UI session")
    parser.add_argument("--client", "-c", required=True, help="Client id (ex: sng-grant-thornton)")
    parser.add_argument("--apply", action="store_true", required=True)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--only", type=str, default="")
    parser.add_argument("--all-employees", action="store_true")
    args = parser.parse_args(argv)

    email, password = _resolve_creds()
    if not email or not password:
        print("Set UC_UI_EMAIL and UC_UI_PASSWORD (or DEMO_UI_* / SNG_UI_*).")
        return 2

    profile = activate_client(args.client)
    client_dir = ROOT / "clients" / args.client
    catalog_path = client_dir / "catalog.json"
    run_log = client_dir / "run_log"
    run_log.mkdir(parents=True, exist_ok=True)
    asset_dir = client_dir / f"{args.client}asset"
    photos_dir = asset_dir / "photos"
    if not photos_dir.is_dir():
        print(f"Missing photos folder: {photos_dir}")
        return 2

    pools = _photo_pools(photos_dir)
    if not pools["female"] or not pools["male"]:
        print(f"Need female*.jpg and male*.jpg in {photos_dir}")
        return 2
    print("Female photos:", [p.name for p in pools["female"]])
    print("Male photos:", [p.name for p in pools["male"]])

    catalog: Dict[str, Any] = {}
    if catalog_path.exists():
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))

    emps_list = _list_employees()
    emps = {_normalize(_emp_name(e)): e for e in emps_list}

    people: List[Dict[str, Any]] = []
    if args.all_employees:
        for e in emps_list:
            if not e.get("access_id"):
                continue
            people.append(
                {
                    "full_name": _emp_name(e),
                    "first_name": e.get("first_name"),
                    "gender": e.get("gender"),
                    "access_id": e.get("access_id"),
                }
            )
    else:
        cast = catalog.get("cast") or []
        if not cast:
            print("catalog.json sem cast — usa --all-employees ou preenche o cast.")
            return 2
        for p in cast:
            emp = emps.get(_normalize(p.get("full_name") or "")) or {}
            people.append(
                {
                    "full_name": p.get("full_name"),
                    "first_name": p.get("first_name"),
                    "gender": p.get("gender") or emp.get("gender"),
                    "access_id": emp.get("access_id"),
                }
            )

    if args.only:
        people = [p for p in people if _normalize(p.get("full_name")) == _normalize(args.only)]
    if args.limit:
        people = people[: args.limit]

    app_base, api_base, company_id = _api_base(profile)
    gql_url = f"{api_base}/graphql?UpdateApicoreAccess"
    state = run_log / "ui_storage_state.json"

    log: Dict[str, Any] = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "client_id": args.client,
        "company_id": company_id,
        "uploads": [],
        "errors": [],
    }

    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1400, "height": 900},
            storage_state=str(state) if state.exists() else None,
        )
        page = context.new_page()
        _login(
            page,
            context,
            app_base=app_base,
            company_id=company_id,
            email=email,
            password=password,
            state=state,
        )
        print("Login OK:", page.url)

        fi = mi = 0
        for person in people:
            name = person["full_name"]
            gender = (person.get("gender") or "male").lower()
            if gender == "female":
                photo = pools["female"][fi % len(pools["female"])]
                fi += 1
            else:
                photo = pools["male"][mi % len(pools["male"])]
                mi += 1

            if not person.get("access_id"):
                print(f"! no access_id for {name}")
                log["errors"].append({"name": name, "error": "no_access_id"})
                continue

            access_id = int(person["access_id"])
            print(f"Uploading {name} (access {access_id}) <- {photo.name}")
            ok, how, detail = _upload_avatar(context, gql_url, access_id, photo)
            print(f"  -> {ok} ({how[:180]})")
            log["uploads"].append(
                {
                    "name": name,
                    "access_id": access_id,
                    "photo": photo.name,
                    "ok": ok,
                    "how": how,
                    "avatar": (detail or {}).get("avatar"),
                }
            )
            if not ok:
                log["errors"].append({"name": name, "error": how})
                fail = run_log / f"photo_fail_{person.get('first_name') or 'x'}.json"
                fail.write_text(json.dumps(detail, ensure_ascii=False, indent=2), encoding="utf-8")
            time.sleep(0.35)

        browser.close()

    log["finished_at"] = datetime.now(timezone.utc).isoformat()
    out = run_log / "photo_upload_ui_latest.json"
    out.write_text(json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out}")
    print(f"OK: {sum(1 for u in log['uploads'] if u['ok'])} / {len(log['uploads'])}")
    return 1 if log["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
