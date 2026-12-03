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

    gql_posts = []

    def on_req(req):
        if req.method == "POST" and ("graphql" in req.url or "direct_upload" in req.url or "active_storage" in req.url):
            body = req.post_data or ""
            if any(k in body.lower() for k in ("avatar", "remove_avatar", "direct_upload")) or "direct_upload" in req.url:
                gql_posts.append({"url": req.url[:160], "body": body[:2000]})

    page.on("request", on_req)

    page.goto(f"{BASE}/profile/work-details", wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(3000)
    page.keyboard.press("Escape")
    page.wait_for_timeout(500)
    page.screenshot(path=str(OUT / "ui_work_before.png"), full_page=True)

    # Extract mutation operation name from profile bundle more carefully
    mut = page.evaluate(
        """async () => {
          const u = performance.getEntriesByType('resource').map(r => r.name).find(n => /profile\\..*\\.js/.test(n));
          if (!u) return null;
          const t = await fetch(u).then(r => r.text());
          const idx = t.indexOf('removeAvatar');
          const chunks = [];
          for (const key of ['removeAvatar', 'avatar:', 'UpdateAccess', 'updateAccess', 'UpdateEmployee', 'updateEmployee', 'mutation ']) {
            let from = 0; let n=0;
            while (n < 5) {
              const i = t.indexOf(key, from);
              if (i < 0) break;
              chunks.push(t.slice(Math.max(0,i-120), i+250).replace(/\\s+/g,' '));
              from = i+1; n++;
            }
          }
          // find operation names near avatar
          const ops = new Set();
          const re = /operationName:\\s*[\"']([^\"']+)[\"']/g;
          let m; while ((m = re.exec(t))) if (/avatar|access|employee|profile|user/i.test(m[1])) ops.add(m[1]);
          const re2 = /mutation\\s+([A-Za-z0-9_]+)/g;
          while ((m = re2.exec(t))) if (/avatar|access|employee|profile|user|personal/i.test(m[1])) ops.add(m[1]);
          return {ops:[...ops].slice(0,50), chunks: chunks.slice(0,20)};
        }"""
    )
    print("MUT", json.dumps(mut, indent=2)[:8000])

    # Click the 120x120 button in work details (avatar)
    btn = page.locator("button").filter(has=page.locator("img, span[role=img]"))
    print("buttons with img", btn.count())
    # fallback: large empty buttons
    large = page.evaluate(
        """() => Array.from(document.querySelectorAll('button')).map((el,i) => {
          const r = el.getBoundingClientRect();
          return {i, w:Math.round(r.width), h:Math.round(r.height), x:Math.round(r.x), y:Math.round(r.y), html:el.outerHTML.slice(0,300)};
        }).filter(b => b.w >= 100 && b.h >= 100)"""
    )
    print("LARGE BTNS", json.dumps(large, indent=2)[:3000])

    if large:
        i = large[0]["i"]
        target = page.locator("button").nth(i)
        # Also list file inputs before
        print("file inputs before", page.locator("input[type=file]").count())
        for fi in range(page.locator("input[type=file]").count()):
            el = page.locator("input[type=file]").nth(fi)
            print(" fi", fi, "accept", el.get_attribute("accept"), "name", el.get_attribute("name"), "id", el.get_attribute("id"))

        try:
            with page.expect_file_chooser(timeout=5000) as fc:
                target.click(force=True)
            chooser = fc.value
            print("CHOOSER opened", chooser)
            chooser.set_files(str(PHOTO))
            page.wait_for_timeout(3000)
            page.screenshot(path=str(OUT / "ui_after_set_file.png"), full_page=True)
        except Exception as e:
            print("no chooser", type(e).__name__, e)
            page.screenshot(path=str(OUT / "ui_after_avatar_btn.png"), full_page=True)
            # maybe opens menu
            print("body snippet", page.inner_text("body")[-1500:])
            menu = page.evaluate(
                """() => Array.from(document.querySelectorAll('button,[role=menuitem],a,div'))
                  .map(el => (el.innerText||el.getAttribute('aria-label')||'').trim())
                  .filter(t => t && t.length < 40 && /photo|upload|remove|change|edit|avatar|camera/i.test(t))"""
            )
            print("menu", menu)
            # Try hidden file associated with avatar form - set on all file inputs except face recognition?
            inputs = page.locator("input[type=file]")
            for fi in range(inputs.count()):
                el = inputs.nth(fi)
                accept = (el.get_attribute("accept") or "").lower()
                print("setting file on", fi, accept)
                el.set_input_files(str(PHOTO))
                page.wait_for_timeout(2000)
                page.screenshot(path=str(OUT / f"ui_set_fi_{fi}.png"), full_page=True)
                # look for submit
                for s in ("Submit", "Save", "Confirm", "Done", "Upload"):
                    b = page.get_by_role("button", name=s)
                    if b.count():
                        print("click", s)
                        try:
                            b.first.click(timeout=2000)
                            page.wait_for_timeout(2000)
                        except Exception as e2:
                            print(" ", e2)

    # After potential upload, check gql
    print("GQL POSTS", json.dumps(gql_posts, indent=2)[:5000])

    # Also try employee work-details route
    for url in (
        f"{BASE}/employees/6981605/work",
        f"{BASE}/employees/6981605/work-details",
        f"{BASE}/employees/6981605/job",
    ):
        page.goto(url, wait_until="commit", timeout=30000)
        page.wait_for_timeout(2500)
        print(url, "->", page.url, "Edit Photo", page.get_by_text("Edit Photo", exact=False).count(), "large btn", page.evaluate("() => Array.from(document.querySelectorAll('button')).filter(b => {const r=b.getBoundingClientRect(); return r.width>=100 && r.height>=100}).length"))

    browser.close()
