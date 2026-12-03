#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Wave 1 demo briefing — questionnaire before personalization."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from ultimate_collector.core.paths import CLIENTS_DIR

# Form fields (order = API + UI). English labels for the React frontend.
FIELDS: List[Dict[str, Any]] = [
    {
        "key": "client_display_name",
        "label": "Company / demo name",
        "kind": "entry",
        "required": True,
        "placeholder": "e.g. SNG Grant Thornton",
        "help": "The name the story uses in the demo.",
        "step": "story",
    },
    {
        "key": "country_language",
        "label": "Country & language",
        "kind": "entry",
        "required": True,
        "placeholder": "e.g. South Africa / English",
        "help": "Sandbox country plus language for names, posts, and PDFs.",
        "step": "story",
    },
    {
        "key": "industry_story",
        "label": "Industry & story (1–2 sentences)",
        "kind": "textbox",
        "required": True,
        "placeholder": "e.g. SAICA audit firm; people & culture + trainees angle.",
        "help": "What the company does and the demo angle.",
        "step": "story",
    },
    {
        "key": "hero_employee",
        "label": "Hero employee (name + role)",
        "kind": "entry",
        "required": True,
        "placeholder": "e.g. Agnes Dire — CEO",
        "help": "Person you open on the call (profile, photo, docs).",
        "step": "org",
    },
    {
        "key": "locations",
        "label": "Offices / locations",
        "kind": "textbox",
        "required": True,
        "placeholder": "e.g. Johannesburg HQ, Cape Town, Durban",
        "help": "Real or coherent fictional office names.",
        "step": "org",
    },
    {
        "key": "teams",
        "label": "Teams / departments",
        "kind": "textbox",
        "required": True,
        "placeholder": "e.g. Audit, Tax, Advisory, People & Culture",
        "help": "Teams that should show in Organisation.",
        "step": "org",
    },
    {
        "key": "announcement_tone",
        "label": "Announcement tone",
        "kind": "entry",
        "required": True,
        "placeholder": "e.g. professional + warm; Ubuntu / CARE values",
        "help": "Feed post style (formal, warm, corporate).",
        "step": "assets",
    },
    {
        "key": "has_photos",
        "label": "Do you have avatar photos?",
        "kind": "choice",
        "required": True,
        "choices": ["yes", "no", "partial"],
        "choice_labels": {
            "yes": "Yes — photo folder ready",
            "no": "No — skip photos",
            "partial": "Partial — hero only",
        },
        "help": "Yes = folder ready; partial = hero only; no = skip.",
        "step": "assets",
    },
    {
        "key": "has_documents",
        "label": "Do you have PDFs / docs?",
        "kind": "choice",
        "required": True,
        "choices": ["yes", "no", "generate"],
        "choice_labels": {
            "yes": "Yes — ready to upload",
            "no": "No — skip docs",
            "generate": "Generate sample PDFs",
        },
        "help": "Generate = Collector creates sample demo PDFs.",
        "step": "assets",
    },
    {
        "key": "ui_login_ready",
        "label": "Demo UI login ready (for photos)?",
        "kind": "choice",
        "required": True,
        "choices": ["yes", "no", "later"],
        "choice_labels": {
            "yes": "Yes — I have email/password",
            "no": "No",
            "later": "Later",
        },
        "help": "Use UC_UI_EMAIL / UC_UI_PASSWORD. Never store the password here.",
        "step": "scope",
    },
    {
        "key": "depth",
        "label": "Depth for this round",
        "kind": "choice",
        "required": True,
        "choices": ["wave1", "wave1+docs", "deep"],
        "choice_labels": {
            "wave1": "Wave 1 — names / locations / teams / posts",
            "wave1+docs": "Wave 1 + documents",
            "deep": "Deep — time off / attendance / SQL",
        },
        "help": "How far this personalization pass should go.",
        "step": "scope",
    },
    {
        "key": "special_notes",
        "label": "Special notes (optional)",
        "kind": "textbox",
        "required": False,
        "placeholder": "e.g. don’t touch payroll; CEO already exists; call tomorrow 10:00",
        "help": "Constraints, call timing, things not to change.",
        "step": "scope",
    },
]

STEPS: List[Dict[str, str]] = [
    {"id": "client", "title": "Client", "blurb": "Pick the sandbox folder."},
    {"id": "story", "title": "Story", "blurb": "Who this demo is for."},
    {"id": "org", "title": "Organisation", "blurb": "Hero, offices, teams."},
    {"id": "assets", "title": "Assets", "blurb": "Tone, photos, docs."},
    {"id": "scope", "title": "Scope", "blurb": "Login readiness & depth."},
    {"id": "review", "title": "Review", "blurb": "Save & copy Cursor prompt."},
]

# Older Portuguese choice values → English
_CHOICE_ALIASES = {
    "sim": "yes",
    "nao": "no",
    "parcial": "partial",
    "gerar": "generate",
    "depois": "later",
    "profundo": "deep",
}


def client_dir(client_id: str) -> Path:
    return CLIENTS_DIR / client_id


def briefing_json_path(client_id: str) -> Path:
    return client_dir(client_id) / "run_log" / "briefing_latest.json"


def briefing_md_path(client_id: str) -> Path:
    return client_dir(client_id) / "BRIEFING.md"


def empty_answers() -> Dict[str, str]:
    out: Dict[str, str] = {}
    for field in FIELDS:
        if field["kind"] == "choice":
            out[field["key"]] = field["choices"][0]
        else:
            out[field["key"]] = ""
    return out


def normalize_answers(answers: Dict[str, str]) -> Dict[str, str]:
    cleaned: Dict[str, str] = {}
    for field in FIELDS:
        key = field["key"]
        raw = (answers.get(key) or "").strip()
        if field["kind"] == "choice":
            raw = _CHOICE_ALIASES.get(raw.lower(), raw)
            if raw not in field["choices"]:
                raw = field["choices"][0]
        cleaned[key] = raw
    return cleaned


def validate_answers(answers: Dict[str, str]) -> List[str]:
    missing: List[str] = []
    for field in FIELDS:
        if not field.get("required"):
            continue
        val = (answers.get(field["key"]) or "").strip()
        if not val:
            missing.append(field["label"])
    return missing


def answers_to_markdown(client_id: str, answers: Dict[str, str], saved_at: str) -> str:
    lines = [
        f"# Wave 1 briefing — `{client_id}`",
        "",
        f"Saved at: {saved_at}",
        "",
        "Filled in the **Briefing UI**. Cursor/agent must read this **before** inventory or seed.",
        "",
        "## Answers",
        "",
    ]
    for field in FIELDS:
        key = field["key"]
        val = (answers.get(key) or "").strip() or "_(empty)_"
        lines.append(f"### {field['label']}")
        lines.append("")
        lines.append(val)
        lines.append("")
    lines.extend(
        [
            "## Next steps (after briefing)",
            "",
            "1. Verify token in the desktop app",
            f"2. Inventory: `python uc.py --client {client_id} demo inventory`",
            f"3. Front seed (dry-run): `python uc.py --client {client_id} demo front --dry-run`",
            f"4. Front seed (apply): `python uc.py --client {client_id} demo front --apply`",
            f"5. Sanity check: `python uc.py --client {client_id} demo check`",
            f"6. (Optional) Photos: `python uc.py --client {client_id} demo photos --apply`",
            "",
            "Playbook: `docs/guides/DEMO_PERSONALIZATION_PLAYBOOK.md`",
            "",
        ]
    )
    return "\n".join(lines)


def cursor_prompt(client_id: str, answers: Dict[str, str]) -> str:
    bits = [
        f"Personalize the Factorial demo for client `{client_id}` (Wave 1).",
        "I already filled the briefing in BRIEFING.md / run_log/briefing_latest.json.",
        "Follow docs/guides/DEMO_PERSONALIZATION_PLAYBOOK.md and the demo-personalization rule.",
        "Start by reading the briefing, then inventory → dry-run → apply → check.",
        "",
        "Answer summary:",
    ]
    for field in FIELDS:
        val = (answers.get(field["key"]) or "").strip()
        if val:
            bits.append(f"- {field['label']}: {val}")
    return "\n".join(bits)


def load_briefing(client_id: str) -> Optional[Dict[str, Any]]:
    path = briefing_json_path(client_id)
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return None
    answers = data.get("answers") or {}
    if isinstance(answers, dict):
        data = dict(data)
        data["answers"] = normalize_answers({str(k): str(v) for k, v in answers.items()})
    return data


def save_briefing(client_id: str, answers: Dict[str, str]) -> Dict[str, Any]:
    """Write JSON + Markdown. Creates run_log/ if needed. Never stores passwords."""
    cid = (client_id or "").strip()
    if not cid:
        raise ValueError("client_id is empty")
    if cid.startswith("_"):
        raise ValueError(f"invalid template client: {cid}")

    root = client_dir(cid)
    if not root.is_dir():
        raise FileNotFoundError(
            f"Client folder does not exist: {root}\n"
            "Create it first with 'New client (from token)' in the desktop app."
        )

    cleaned = normalize_answers(answers)
    missing = validate_answers(cleaned)
    if missing:
        raise ValueError("Missing required fields:\n- " + "\n- ".join(missing))

    saved_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = {
        "client_id": cid,
        "saved_at": saved_at,
        "version": 2,
        "locale": "en",
        "answers": cleaned,
    }

    run_log = root / "run_log"
    run_log.mkdir(parents=True, exist_ok=True)
    json_path = briefing_json_path(cid)
    md_path = briefing_md_path(cid)
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(answers_to_markdown(cid, cleaned, saved_at), encoding="utf-8")

    return {
        "client_id": cid,
        "saved_at": saved_at,
        "json_path": str(json_path),
        "md_path": str(md_path),
        "answers": cleaned,
        "cursor_prompt": cursor_prompt(cid, cleaned),
    }


def list_briefing_clients() -> List[Dict[str, Any]]:
    """Clients that look like real folders (skip templates)."""
    rows: List[Dict[str, Any]] = []
    if not CLIENTS_DIR.is_dir():
        return rows
    for path in sorted(CLIENTS_DIR.iterdir()):
        if not path.is_dir() or path.name.startswith("_") or path.name.startswith("."):
            continue
        profile_name = path.name
        profile_path = path / "profile.json"
        if profile_path.is_file():
            try:
                prof = json.loads(profile_path.read_text(encoding="utf-8"))
                profile_name = prof.get("name") or path.name
            except Exception:
                pass
        has_briefing = briefing_json_path(path.name).is_file()
        rows.append(
            {
                "id": path.name,
                "name": profile_name,
                "has_briefing": has_briefing,
            }
        )
    return rows


def schema_payload() -> Dict[str, Any]:
    return {
        "fields": FIELDS,
        "steps": STEPS,
        "empty_answers": empty_answers(),
    }
