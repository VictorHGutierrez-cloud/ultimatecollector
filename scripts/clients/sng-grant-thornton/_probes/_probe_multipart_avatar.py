"""Probe UpdateApicoreAccess via multipart GraphQL upload and JSON signedId via request context."""
from __future__ import annotations

import json
import os
import base64
import hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(
    r"c:\Users\victo\Documents\Projetos Random\Ultimate_Collector_Limpo\clients\sng-grant-thornton\run_log"
)
STATE = OUT / "ui_storage_state.json"
EMAIL = os.environ["SNG_UI_EMAIL"]
PASSWORD = os.environ["SNG_UI_PASSWORD"]
BASE = "https://app.eu2.demo.factorial.dev"
PHOTO = Path(
    r"c:\Users\victo\Documents\Projetos Random\Ultimate_Collector_Limpo\clients\sng-grant-thornton\sng-grant-thorntonasset\photos\female 1.jpg"
)
ACCESS_ID = 7453522
COMPANY_ID = 202659

CREATE = """
mutation CreateDirectUpload($byteSize: Int, $fileSize: BigInt, $checksum: String!, $companyId: Int!, $contentType: String!, $filename: String!, $resourceId: String, $resourceType: String!) {
  directUploadsMutations {
    createDirectuploadsDirectUpload(
      byteSize: $byteSize
      fileSize: $fileSize
      checksum: $checksum
      companyId: $companyId
      contentType: $contentType
      filename: $filename
      resourceId: $resourceId
      resourceType: $resourceType
    ) {
      directUpload { headers { name value } signedId url }
      errors { ... on SimpleError { message type } ... on StructuredError { field messages } }
    }
  }
}
"""

UPDATE = """
mutation UpdateApicoreAccess($id: Int!, $avatar: File) {
  apiCoreMutations {
    updateApicoreAccess(id: $id, avatar: $avatar) {
      access { id avatar avatarFull firstName lastName }
      errors { ... on SimpleError { message type } ... on StructuredError { field messages } }
    }
  }
}
"""


def login(context, page):
    page.goto(f"{BASE}/dashboard?switchToCompanyId={COMPANY_ID}", wait_until="domcontentloaded", timeout=90000)
    page.wait_for_timeout(1500)
    if "login" not in page.url:
        return
    page.goto("https://id.eu2.demo.factorial.dev/login", wait_until="networkidle", timeout=90000)
    page.get_by_label("E-mail").fill(EMAIL)
    page.get_by_role("button", name="Iniciar").click()
    page.wait_for_timeout(2500)
    page.locator('input[type="password"]').first.fill(PASSWORD)
    for name in ("Continuar", "Entrar", "Log in", "Login", "Iniciar", "Continue"):
        btn = page.get_by_role("button", name=name)
        if btn.count():
            btn.first.click()
            break
    page.wait_for_timeout(5000)
    page.goto(f"{BASE}/dashboard?switchToCompanyId={COMPANY_ID}", wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(2500)
    context.storage_state(path=str(STATE))


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(
        viewport={"width": 1200, "height": 800},
        storage_state=str(STATE) if STATE.exists() else None,
    )
    page = context.new_page()
    login(context, page)
    page.goto(f"{BASE}/profile/work-details", wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(1500)

    data = PHOTO.read_bytes()
    checksum = base64.b64encode(hashlib.md5(data).digest()).decode()

    # 1) Multipart direct file to UpdateApicoreAccess
    operations = {
        "operationName": "UpdateApicoreAccess",
        "query": UPDATE,
        "variables": {"id": ACCESS_ID, "avatar": None},
    }
    multipart = {
        "operations": json.dumps(operations),
        "map": json.dumps({"0": ["variables.avatar"]}),
    }
    print("Trying multipart file upload...")
    resp = context.request.post(
        "https://api.eu2.demo.factorial.dev/graphql?UpdateApicoreAccess",
        multipart={
            **multipart,
            "0": {
                "name": PHOTO.name,
                "mimeType": "image/jpeg",
                "buffer": data,
            },
        },
        timeout=60000,
    )
    print("multipart status", resp.status, resp.text()[:1500])

    # 2) Direct upload + JSON signedId via request context
    print("Trying CreateDirectUpload + signedId JSON...")
    create = context.request.post(
        "https://api.eu2.demo.factorial.dev/graphql?CreateDirectUpload",
        data=json.dumps(
            {
                "operationName": "CreateDirectUpload",
                "query": CREATE,
                "variables": {
                    "byteSize": len(data),
                    "fileSize": str(len(data)),
                    "checksum": checksum,
                    "companyId": COMPANY_ID,
                    "contentType": "image/jpeg",
                    "filename": PHOTO.name,
                    "resourceId": str(ACCESS_ID),
                    "resourceType": "Access",
                },
            }
        ),
        headers={"content-type": "application/json"},
        timeout=45000,
    )
    create_json = create.json()
    print("create", create.status, json.dumps(create_json)[:800])
    direct = (
        create_json.get("data", {})
        .get("directUploadsMutations", {})
        .get("createDirectuploadsDirectUpload", {})
        .get("directUpload")
    )
    if direct and direct.get("url"):
        headers = {h["name"]: h["value"] for h in (direct.get("headers") or [])}
        put = context.request.fetch(
            direct["url"],
            method="PUT",
            headers=headers,
            data=data,
            timeout=45000,
        )
        print("put", put.status)
        for avatar_val in (direct["signedId"], {"signedId": direct["signedId"]}):
            upd = context.request.post(
                "https://api.eu2.demo.factorial.dev/graphql?UpdateApicoreAccess",
                data=json.dumps(
                    {
                        "operationName": "UpdateApicoreAccess",
                        "query": UPDATE,
                        "variables": {"id": ACCESS_ID, "avatar": avatar_val},
                    }
                ),
                headers={"content-type": "application/json"},
                timeout=60000,
            )
            print("update with", type(avatar_val).__name__, upd.status, upd.text()[:1500])

    # 3) UI path: inject file into avatar FileButton via set_input_files after forcing input into DOM
    print("Trying UI set_input_files after Upload photo click with filechooser intercept via CDP...")
    client = context.new_cdp_session(page)
    client.send("Page.setInterceptFileChooserDialog", {"enabled": True})

    def on_file(params):
        print("CDP filechooser", params)

    client.on("Page.fileChooserOpened", on_file)

    page.locator('button[aria-haspopup="menu"]').nth(1).click()
    page.wait_for_timeout(500)
    # Click upload photo
    page.locator('[role="menuitem"]').filter(has_text="Upload photo").click()
    page.wait_for_timeout(1000)
    # Any file input?
    print("file inputs", page.locator("input[type=file]").count())
    # Try creating chooser by evaluating click on any file input created
    # Also try DataTransfer on the form field through React - skip

    # Use page.expect_file_chooser with a synthetic input click if present
    if page.locator("input[type=file]").count():
        page.locator("input[type=file]").last.set_input_files(str(PHOTO))
        page.wait_for_timeout(4000)
        page.screenshot(path=str(OUT / "ui_multipart_after_set.png"), full_page=True)
        for s in ("Submit", "Save"):
            b = page.get_by_role("button", name=s)
            if b.count():
                try:
                    b.first.click(timeout=2000)
                except Exception:
                    pass
        page.wait_for_timeout(3000)

    page.screenshot(path=str(OUT / "ui_after_multipart_probe.png"), full_page=True)
    browser.close()
