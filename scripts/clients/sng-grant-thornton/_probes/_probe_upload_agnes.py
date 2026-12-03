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
PHOTO = Path(
    r"c:\Users\victo\Documents\Projetos Random\Ultimate_Collector_Limpo\clients\sng-grant-thornton\sng-grant-thorntonasset\photos\female 1.jpg"
)


def login(context, page):
    page.goto(f"{BASE}/dashboard?switchToCompanyId=202659", wait_until="domcontentloaded", timeout=90000)
    page.wait_for_timeout(2000)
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
    page.wait_for_timeout(3000)
    context.storage_state(path=str(STATE))


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(
        viewport={"width": 1600, "height": 1000},
        storage_state=str(STATE) if STATE.exists() else None,
    )
    page = context.new_page()
    login(context, page)

    interesting = []
    choosers = []

    def on_req(req):
        if req.method not in ("POST", "PUT", "PATCH"):
            return
        u = req.url
        body = req.post_data or ""
        if any(
            k in (u + body).lower()
            for k in (
                "avatar",
                "direct_upload",
                "active_storage",
                "updateapicoreaccess",
                "blobs",
            )
        ):
            interesting.append({"url": u[:220], "body": (body or "")[:4000]})

    def on_chooser(fc):
        print("FILECHOOSER EVENT", fc)
        choosers.append(fc)
        fc.set_files(str(PHOTO))

    page.on("request", on_req)
    page.on("filechooser", on_chooser)

    page.goto(f"{BASE}/profile/work-details", wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(2500)
    page.keyboard.press("Escape")
    page.wait_for_timeout(400)

    # Extract upload plumbing from profile.js
    plumbing = page.evaluate(
        """async () => {
          const u = performance.getEntriesByType('resource').map(r => r.name).find(n => /profile\\..*\\.js/.test(n));
          const t = await fetch(u).then(r => r.text());
          const keys = ['directUpload', 'direct_upload', 'createDirectUpload', 'ActiveStorage', 'signedId', 'signed_id', 'updateApicoreAccess', 'UpdateApicoreAccess', 'avatar:'];
          const out = {};
          for (const k of keys) {
            const i = t.indexOf(k);
            out[k] = i < 0 ? null : t.slice(Math.max(0,i-180), i+350).replace(/\\s+/g,' ');
          }
          // find graphql docs containing avatar
          const re = /mutation [^{]+\\{[^}]{0,200}avatar[^}]{0,200}/gi;
          const muts = [];
          let m; while ((m = re.exec(t)) && muts.length < 10) muts.push(m[0]);
          out.muts = muts;
          return out;
        }"""
    )
    print("PLUMBING", json.dumps(plumbing, indent=2)[:8000])

    page.locator('button[aria-haspopup="menu"]').nth(1).click()
    page.wait_for_timeout(800)

    files_before = page.locator("input[type=file]").count()
    print("files before upload click", files_before)

    # Click menuitem Upload photo
    page.locator('[role="menuitem"]').filter(has_text="Upload photo").click()
    page.wait_for_timeout(1500)
    print("choosers", len(choosers))
    print("files after", page.locator("input[type=file]").count())
    page.screenshot(path=str(OUT / "ui_after_upload_click.png"), full_page=True)

    # If a new input appeared, set files
    files = page.locator("input[type=file]")
    for i in range(files.count()):
        el = files.nth(i)
        print("input", i, "accept", el.get_attribute("accept"), "visible", el.is_visible())
        try:
            el.set_input_files(str(PHOTO))
            print("set on", i)
        except Exception as e:
            print("set fail", i, e)

    page.wait_for_timeout(5000)
    page.screenshot(path=str(OUT / "ui_after_set.png"), full_page=True)

    for s in ("Submit", "Save", "Confirm", "Done"):
        b = page.get_by_role("button", name=s)
        if b.count():
            print("btn", s)
            try:
                b.first.click(timeout=2000)
                page.wait_for_timeout(2000)
            except Exception as e:
                print(e)

    print("INTERESTING", json.dumps(interesting, indent=2)[:8000])
    browser.close()
