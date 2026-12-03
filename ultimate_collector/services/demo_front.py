#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Wave 1 demo helpers: registry, script runner, sanity check."""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ultimate_collector.core.client_config import activate_client, load_profile
from ultimate_collector.core.paths import PROJECT_ROOT


@dataclass(frozen=True)
class Wave1Config:
    client_id: str
    seed_script: str
    inventory_script: str
    story: str
    upload_docs_script: str = ""
    photos_supported: bool = True


# Clientes com fluxo Wave 1 (scripts front). Expandir aqui quando houver novos.
WAVE1_REGISTRY: Dict[str, Wave1Config] = {
    "sng-grant-thornton": Wave1Config(
        client_id="sng-grant-thornton",
        seed_script="scripts/clients/sng-grant-thornton/sng_seed_front.py",
        inventory_script="scripts/clients/sng-grant-thornton/sng_inventory.py",
        upload_docs_script="scripts/clients/sng-grant-thornton/sng_upload_documents.py",
        story="SNG Grant Thornton South Africa",
        photos_supported=True,
    ),
    "glovo-sibasi": Wave1Config(
        client_id="glovo-sibasi",
        seed_script="scripts/clients/glovo-sibasi/kibanda_seed_front.py",
        inventory_script="scripts/clients/glovo-sibasi/kibanda_inventory.py",
        upload_docs_script="scripts/clients/glovo-sibasi/kibanda_upload_documents.py",
        story="Kibanda / Brenda (pasta glovo-sibasi)",
        photos_supported=True,
    ),
    "sma": Wave1Config(
        client_id="sma",
        seed_script="scripts/clients/sma/sma_seed_front.py",
        inventory_script="scripts/clients/sma/sma_inventory.py",
        story="Spectrum Management Authority (Jamaica)",
        photos_supported=False,
    ),
}


def get_wave1(client_id: str) -> Optional[Wave1Config]:
    return WAVE1_REGISTRY.get(client_id)


def list_wave1() -> List[Wave1Config]:
    return list(WAVE1_REGISTRY.values())


def _run_script(rel_path: str, extra_args: List[str]) -> int:
    script = PROJECT_ROOT / rel_path
    if not script.exists():
        print(f"ERRO: script nao encontrado: {script}")
        return 2
    cmd = [sys.executable, str(script), *extra_args]
    print(">>", " ".join(cmd))
    return subprocess.call(cmd, cwd=str(PROJECT_ROOT))


def run_inventory(client_id: str) -> int:
    cfg = get_wave1(client_id)
    if not cfg:
        print(f"ERRO: '{client_id}' nao tem Wave 1 registado. Ver: python uc.py demo list")
        return 2
    return _run_script(cfg.inventory_script, [])


def run_front_seed(client_id: str, apply: bool) -> int:
    cfg = get_wave1(client_id)
    if not cfg:
        print(f"ERRO: '{client_id}' nao tem Wave 1 registado. Ver: python uc.py demo list")
        return 2
    flag = "--apply" if apply else "--dry-run"
    return _run_script(cfg.seed_script, [flag])


def run_upload_docs(client_id: str, apply: bool) -> int:
    cfg = get_wave1(client_id)
    if not cfg or not cfg.upload_docs_script:
        print(f"ERRO: '{client_id}' sem script de upload de documentos Wave 1.")
        return 2
    # Scripts atuais so expoe --apply / --list (sem --dry-run)
    if not apply:
        print("Documento upload: modo lista (--list). Usa --apply para gravar.")
        return _run_script(cfg.upload_docs_script, ["--list"])
    return _run_script(cfg.upload_docs_script, ["--apply"])


def run_photos(
    client_id: str,
    *,
    apply: bool,
    all_employees: bool = False,
    limit: int = 0,
    only: str = "",
) -> int:
    cfg = get_wave1(client_id)
    if not cfg or not cfg.photos_supported:
        print(f"ERRO: fotos Wave 1 nao suportadas para '{client_id}'.")
        return 2
    if not apply:
        print("ERRO: fotos exigem --apply (escrevem na conta via sessao UI).")
        return 2
    script = PROJECT_ROOT / "scripts" / "shared" / "upload_avatars_session.py"
    args = ["--client", client_id, "--apply"]
    if all_employees:
        args.append("--all-employees")
    if limit:
        args.extend(["--limit", str(limit)])
    if only:
        args.extend(["--only", only])
    cmd = [sys.executable, str(script), *args]
    print(">>", " ".join(cmd))
    return subprocess.call(cmd, cwd=str(PROJECT_ROOT))


def _normalize(value: Optional[str]) -> str:
    return " ".join((value or "").strip().lower().split())


def _emp_name(e: dict) -> str:
    return e.get("full_name") or f"{e.get('first_name', '')} {e.get('last_name', '')}".strip()


def _list_all(api_client, version: str, path: str, max_pages: int = 30) -> List[dict]:
    items: List[dict] = []
    page = 1
    while page <= max_pages:
        url = api_client._build_url(f"api/{version}/resources/{path.lstrip('/')}")
        r = api_client.session.get(
            url,
            headers=api_client._get_headers(),
            params={"limit": 100, "page": page},
            timeout=60,
        )
        if r.status_code != 200:
            break
        body = r.json() if r.content else {}
        data = body.get("data") or []
        if isinstance(data, dict):
            data = [data]
        items.extend(data)
        meta = body.get("meta") or {}
        has_next = bool(meta.get("has_next_page") or meta.get("next_page"))
        if not data or (not has_next and len(data) < 100):
            break
        if len(data) < 100:
            break
        page += 1
    return items


def run_sanity_check(client_id: str) -> int:
    """Read-only check: token, cast, locations, teams, posts. Writes run_log/demo_check_latest.json."""
    from ultimate_collector.core.api_client import APIClient
    from ultimate_collector.core.config import Config

    profile = activate_client(client_id)
    client_dir = PROJECT_ROOT / "clients" / client_id
    catalog_path = client_dir / "catalog.json"
    run_log = client_dir / "run_log"
    run_log.mkdir(parents=True, exist_ok=True)

    checks: List[Dict[str, Any]] = []
    ok_count = 0

    def add(name: str, ok: bool, detail: str) -> None:
        nonlocal ok_count
        status = "OK" if ok else "FAIL"
        if ok:
            ok_count += 1
        checks.append({"name": name, "ok": ok, "detail": detail})
        print(f"[{status}] {name}: {detail}")

    catalog: Dict[str, Any] = {}
    if catalog_path.exists():
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        add("catalog.json", True, f"encontrado ({catalog.get('display_name') or client_id})")
    else:
        add("catalog.json", False, f"em falta: {catalog_path}")

    config = Config()
    api = APIClient()
    version = config.API_VERSION or "2026-07-01"

    try:
        emps = _list_all(api, version, "employees/employees")
        add("API employees", bool(emps), f"{len(emps)} employees")
    except Exception as exc:
        emps = []
        add("API employees", False, str(exc))

    emp_by_name = {_normalize(_emp_name(e)): e for e in emps}
    cast = catalog.get("cast") or []
    if cast:
        missing = []
        for person in cast:
            name = person.get("full_name") or f"{person.get('first_name','')} {person.get('last_name','')}"
            if _normalize(name) not in emp_by_name:
                missing.append(name)
        add(
            "Cast na API",
            not missing,
            "todos presentes" if not missing else f"em falta: {', '.join(missing[:8])}",
        )
    else:
        add("Cast na API", False, "catalog sem cast")

    with_access = sum(1 for e in emps if e.get("access_id"))
    add("access_id", with_access > 0, f"{with_access}/{len(emps)} com access_id (preciso para fotos)")

    # Locations
    try:
        locs = _list_all(api, version, "locations/locations")
    except Exception:
        locs = []
    loc_names = {_normalize(l.get("name")) for l in locs if l.get("name")}
    wanted_locs = catalog.get("locations") or []
    if wanted_locs:
        miss_l = [l.get("name") for l in wanted_locs if _normalize(l.get("name")) not in loc_names]
        add(
            "Locations",
            not miss_l,
            "todas no catalog encontradas" if not miss_l else f"em falta: {', '.join(miss_l[:6])}",
        )
    else:
        add("Locations", len(locs) > 0, f"{len(locs)} locations na API")

    # Teams
    try:
        teams = _list_all(api, version, "teams/teams")
    except Exception:
        teams = []
    team_names = {_normalize(t.get("name")) for t in teams if t.get("name")}
    wanted_teams = catalog.get("teams") or []
    if wanted_teams:
        miss_t = [t.get("name") for t in wanted_teams if _normalize(t.get("name")) not in team_names]
        add(
            "Teams",
            not miss_t,
            "todos no catalog encontrados" if not miss_t else f"em falta: {', '.join(miss_t[:6])}",
        )
    else:
        add("Teams", len(teams) > 0, f"{len(teams)} teams na API")

    # Posts / announcements (best effort)
    posts: List[dict] = []
    for path in ("posts/posts", "blog_posts/blog_posts", "posts/blog_posts"):
        try:
            posts = _list_all(api, version, path)
            if posts:
                break
        except Exception:
            continue
    wanted_posts = catalog.get("announcements") or catalog.get("posts") or []
    if posts:
        with_cover = sum(
            1
            for p in posts
            if p.get("cover_image")
            or p.get("cover_image_url")
            or p.get("cover")
            or p.get("image_url")
        )
        add("Announcements/posts", True, f"{len(posts)} posts; ~{with_cover} com campo de capa")
        if wanted_posts:
            titles = {_normalize(p.get("title") or p.get("name")) for p in posts}
            miss_p = [
                a.get("title")
                for a in wanted_posts
                if _normalize(a.get("title")) not in titles
            ]
            add(
                "Titles do catalog",
                not miss_p,
                "ok" if not miss_p else f"nao vistos na API: {', '.join((miss_p[:5]))}",
            )
    else:
        add("Announcements/posts", False, "nenhum post listado (path API pode variar)")

    # Avatar heuristic on REST
    avatar_fields = ("avatar", "avatar_url", "photo", "picture", "image_url")
    with_avatar = 0
    for e in emps:
        if any(e.get(f) for f in avatar_fields):
            with_avatar += 1
    if with_avatar:
        add("Avatars (REST)", True, f"{with_avatar}/{len(emps)} com campo de foto na API")
    else:
        add(
            "Avatars (REST)",
            True,
            "campo de foto nao exposto no REST — usa: python uc.py --client ... demo photos --apply",
        )

    wave = get_wave1(client_id)
    add(
        "Wave1 registry",
        wave is not None,
        wave.story if wave else "nao registado (so check parcial)",
    )

    report = {
        "client_id": client_id,
        "company_id": profile.company_id,
        "ok": ok_count,
        "total": len(checks),
        "checks": checks,
    }
    out = run_log / "demo_check_latest.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nResumo: {ok_count}/{len(checks)} checks OK")
    print(f"Wrote {out}")
    # Fail only on hard failures (not soft avatar note)
    hard_fail = any(
        (not c["ok"]) and c["name"] not in ("Announcements/posts", "Titles do catalog")
        for c in checks
    )
    # Still fail if catalog/cast/API fail
    critical = {"catalog.json", "API employees", "Cast na API"}
    if any((not c["ok"]) and c["name"] in critical for c in checks):
        return 1
    return 1 if hard_fail and ok_count < max(3, len(checks) // 2) else 0
