import os
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(
    r"c:\Users\victo\Documents\Projetos Random\Ultimate_Collector_Limpo\clients\sng-grant-thornton\run_log"
)
STATE = OUT / "ui_storage_state.json"
EMAIL = os.environ["SNG_UI_EMAIL"]
PASSWORD = os.environ["SNG_UI_PASSWORD"]
BASE = "https://app.eu2.demo.factorial.dev"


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


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(
        viewport={"width": 1400, "height": 900},
        storage_state=str(STATE) if STATE.exists() else None,
    )
    page = context.new_page()
    login(context, page)
    page.goto(f"{BASE}/profile/work-details", wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(2500)

    extracted = page.evaluate(
        """async () => {
          const urls = performance.getEntriesByType('resource').map(r => r.name).filter(u => /app\\.[^/]+\\.js/.test(u) || /vendor\\.[^/]+\\.js/.test(u));
          const out = [];
          for (const u of urls) {
            const t = await fetch(u).then(r => r.text());
            if (!t.includes('CreateDirectUpload') && !t.includes('updateApicoreAccess')) continue;
            function sliceAround(key, before=300, after=5000) {
              const i = t.indexOf(key);
              if (i < 0) return null;
              return t.slice(Math.max(0, i-before), i+after);
            }
            out.push({
              file: u,
              CreateDirectUpload: sliceAround('CreateDirectUpload'),
              updateApicoreAccess: sliceAround('updateApicoreAccess'),
              removeAvatar: sliceAround('removeAvatar'),
              DirectUploadBlob: sliceAround('directUpload'),
            });
          }
          return out;
        }"""
    )
    out = OUT / "avatar_mutations_raw.json"
    # keep smaller printable summary + full
    out.write_text(json.dumps(extracted, indent=2), encoding="utf-8")
    print("wrote", out, "entries", len(extracted))
    for e in extracted:
        print("FILE", e["file"])
        for k in ("CreateDirectUpload", "updateApicoreAccess", "removeAvatar", "DirectUploadBlob"):
            v = e.get(k)
            print(" ", k, "len", 0 if not v else len(v))
            if v:
                print(v[:2000])
                print("---")
    browser.close()
