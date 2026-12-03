import os
import json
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


def login(context, page):
    page.goto(f"{BASE}/dashboard?switchToCompanyId=202659", wait_until="domcontentloaded", timeout=90000)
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
    page.goto(f"{BASE}/dashboard?switchToCompanyId=202659", wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(2500)
    context.storage_state(path=str(STATE))


CREATE_DIRECT_UPLOAD = """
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
      directUpload {
        headers { name value }
        signedId
        url
      }
      errors {
        ... on SimpleError { message type }
        ... on StructuredError { field messages }
      }
    }
  }
}
"""

UPDATE_ACCESS = """
mutation UpdateApicoreAccess($id: Int!, $avatar: File, $firstName: String, $lastName: String, $removeAvatar: Boolean) {
  apiCoreMutations {
    updateApicoreAccess(
      id: $id
      avatar: $avatar
      firstName: $firstName
      lastName: $lastName
      removeAvatar: $removeAvatar
    ) {
      access {
        id
        avatar
        avatarFull
        email
        firstName
        fullName
        lastName
      }
      errors {
        ... on SimpleError { message type }
        ... on StructuredError { field messages }
      }
    }
  }
}
"""


def gql(page, op, query, variables):
    return page.evaluate(
        """async ({op, query, variables}) => {
          const r = await fetch('https://api.eu2.demo.factorial.dev/graphql?' + op, {
            method: 'POST',
            credentials: 'include',
            headers: {'content-type': 'application/json'},
            body: JSON.stringify({operationName: op, query, variables})
          });
          let json = null;
          try { json = await r.json(); } catch (e) { json = {parseError: String(e)}; }
          return {status: r.status, json};
        }""",
        {"op": op, "query": query, "variables": variables},
    )


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(
        viewport={"width": 1400, "height": 900},
        storage_state=str(STATE) if STATE.exists() else None,
    )
    page = context.new_page()
    login(context, page)
    page.goto(f"{BASE}/profile/work-details", wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(2000)

    # resourceType string literals in profile.js only
    rt = page.evaluate(
        """async () => {
          const u = performance.getEntriesByType('resource').map(r => r.name).find(n => /profile\\.[^/]+\\.js/.test(n));
          if (!u) return {err:'no profile js'};
          const t = await fetch(u).then(r => r.text());
          const lit = [...t.matchAll(/resourceType[\"']?\\s*[:=]\\s*[\"']([^\"']+)[\"']/g)].map(m => m[1]);
          const lit2 = [...t.matchAll(/resource_type[\"']?\\s*[:=]\\s*[\"']([^\"']+)[\"']/g)].map(m => m[1]);
          const near = [];
          let from=0;
          for (let n=0;n<20;n++){
            const i=t.indexOf('resourceType', from); if(i<0) break;
            near.push(t.slice(Math.max(0,i-60), i+100).replace(/\\s+/g,' '));
            from=i+1;
          }
          return {lit:[...new Set(lit+lit2)], near};
        }"""
    )
    print("PROFILE RT", json.dumps(rt, indent=2)[:4000])

    current = gql(
        page,
        "GetCurrentMini",
        """query GetCurrentMini {
          apiCore {
            currentsConnection {
              nodes {
                access { id avatar firstName lastName }
                employee { id }
                company { id }
              }
            }
          }
        }""",
        {},
    )
    print("CURRENT", json.dumps(current, indent=2)[:2000])
    access_id = None
    try:
        access_id = current["json"]["data"]["apiCore"]["currentsConnection"]["nodes"][0]["access"]["id"]
    except Exception as e:
        print("access parse fail", e)

    data = PHOTO.read_bytes()
    checksum = base64.b64encode(hashlib.md5(data).digest()).decode()
    print("access", access_id, "checksum", checksum, "size", len(data))

    candidates = ["Access"]

    for resource_type in candidates:
        vars_ = {
            "byteSize": len(data),
            "fileSize": str(len(data)),
            "checksum": checksum,
            "companyId": 202659,
            "contentType": "image/jpeg",
            "filename": PHOTO.name,
            "resourceId": str(access_id) if access_id else None,
            "resourceType": resource_type,
        }
        resp = gql(page, "CreateDirectUpload", CREATE_DIRECT_UPLOAD, vars_)
        print("RT", resource_type, "=>", json.dumps(resp, indent=2)[:900])
        try:
            direct = resp["json"]["data"]["directUploadsMutations"]["createDirectuploadsDirectUpload"][
                "directUpload"
            ]
        except Exception:
            direct = None
        if not direct or not direct.get("url"):
            continue

        put = page.evaluate(
            """async ({url, headers, b64}) => {
              const bin = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
              const hdrs = {};
              for (const h of headers || []) hdrs[h.name] = h.value;
              const r = await fetch(url, {method:'PUT', headers: hdrs, body: bin});
              return {status:r.status, text:(await r.text()).slice(0,300)};
            }""",
            {
                "url": direct["url"],
                "headers": direct.get("headers") or [],
                "b64": base64.b64encode(data).decode(),
            },
        )
        print("PUT", put)
        upd = gql(
            page,
            "UpdateApicoreAccess",
            UPDATE_ACCESS,
            {"id": int(access_id), "avatar": direct["signedId"]},
        )
        print("UPDATE", json.dumps(upd, indent=2)[:2000])
        Path(OUT / "avatar_gql_success.json").write_text(
            json.dumps(
                {"resource_type": resource_type, "direct": direct, "put": put, "update": upd},
                indent=2,
            ),
            encoding="utf-8",
        )
        break

    browser.close()
