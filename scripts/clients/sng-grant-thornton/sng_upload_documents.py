#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Upload de documentos demo SNG Grant Thornton (company 202659).

Uso:
  python scripts/clients/sng-grant-thornton/sng_upload_documents.py --list
  python scripts/clients/sng-grant-thornton/sng_upload_documents.py --apply
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from ultimate_collector.core.client_config import activate_client  # noqa: E402

activate_client("sng-grant-thornton")

CLIENT_DIR = ROOT / "clients" / "sng-grant-thornton"
sys.path.insert(0, str(CLIENT_DIR))
from api_helpers import ASSET_DIR, RUN_LOG_DIR, SngApi, normalize_name, save_json  # noqa: E402

COMPANY_ID = "202659"

DEFAULT_UPLOADS = [
    {
        "path": ASSET_DIR / "SNG_People_Culture_Welcome_Demo.pdf",
        "filename": "SNG_People_Culture_Welcome_Demo.pdf",
        "space": "company_internal",
    },
    {
        "path": ASSET_DIR / "SNG_Discover_Your_Purple_OnePager.pdf",
        "filename": "SNG_Discover_Your_Purple_OnePager.pdf",
        "space": "company_internal",
    },
    {
        "path": ASSET_DIR / "SNG_SAICA_Trainee_Onboarding_Checklist.pdf",
        "filename": "SNG_SAICA_Trainee_Onboarding_Checklist.pdf",
        "space": "company_internal",
    },
]


def author_access_id(api: SngApi) -> str:
    for name in ("Neridha Moodley", "Agnes Dire", "Fatima Hendricks"):
        for emp in api.list_all("employees/employees"):
            full = emp.get("full_name") or f"{emp.get('first_name')} {emp.get('last_name')}"
            if normalize_name(full) == normalize_name(name) and emp.get("access_id"):
                return str(emp["access_id"])
    for emp in api.list_all("employees/employees"):
        if emp.get("access_id"):
            return str(emp["access_id"])
    raise RuntimeError("No employee access_id found for document author")


def upload_file(
    api: SngApi,
    file_path: Path,
    *,
    filename: Optional[str] = None,
    space: str = "company_internal",
) -> Tuple[int, Any]:
    if not file_path.exists():
        return 404, {"error": f"File not found: {file_path}"}

    url = api.client._build_url(api.resource("documents/documents"))
    headers = api.client._get_headers()
    headers.pop("Content-Type", None)

    author = author_access_id(api)
    data: Dict[str, str] = {
        "public": "true",
        "space": space,
        "is_pending_assignment": "false",
        "author_id": author,
        "company_id": COMPANY_ID,
        "request_esignature": "false",
        "file_filename": filename or file_path.name,
        "signee_ids[]": author,
    }

    with file_path.open("rb") as handle:
        files = {"file": (data["file_filename"], handle, "application/pdf")}
        response = api.client.session.post(
            url, headers=headers, data=data, files=files, timeout=120
        )
    try:
        body = response.json() if response.content else None
    except Exception:
        body = {"raw": response.text[:1000]}
    return response.status_code, body


def list_documents(api: SngApi) -> None:
    print("=== SNG Documents ===")
    docs = api.list_all("documents/documents")
    sng_docs = [d for d in docs if "SNG" in str(d.get("filename", ""))]
    print("\nDocuments (SNG):")
    if sng_docs:
        for doc in sng_docs:
            print(
                f"  id={doc.get('id')} file={doc.get('filename')} space={doc.get('space')}"
            )
    else:
        print("  (none matched)")


def main() -> int:
    parser = argparse.ArgumentParser(description="Upload SNG Grant Thornton demo PDFs")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--list", action="store_true")
    group.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    api = SngApi()
    if args.list:
        list_documents(api)
        return 0

    results: List[Dict[str, Any]] = []
    for item in DEFAULT_UPLOADS:
        path: Path = item["path"]
        print(f"Uploading {path.name} ...")
        status, body = upload_file(api, path, filename=item["filename"], space=item["space"])
        ok = status in (200, 201)
        print(f"  -> {status} {'OK' if ok else body}")
        results.append(
            {
                "file": path.name,
                "status": status,
                "ok": ok,
                "id": body.get("id") if isinstance(body, dict) else None,
                "body": body if not ok else {"id": body.get("id") if isinstance(body, dict) else None},
            }
        )

    out = RUN_LOG_DIR / "documents_upload_latest.json"
    save_json(out, {"uploads": results})
    print(f"Wrote {out}")
    return 0 if all(r["ok"] for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
