import os
import json
import re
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


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(
        viewport={"width": 1600, "height": 1000},
        storage_state=str(STATE) if STATE.exists() else None,
    )
    page = context.new_page()
    login(context, page)
    page.goto(f"{BASE}/profile/work-details", wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(2000)

    result = page.evaluate(
        """async () => {
          const urls = performance.getEntriesByType('resource').map(r => r.name).filter(u => /\\.js(\\?|$)/.test(u));
          const hits = [];
          for (const u of urls) {
            let t;
            try { t = await fetch(u).then(r => r.text()); } catch { continue; }
            if (!/updateApicoreAccess|direct_uploads|removeAvatar/.test(t)) continue;
            const found = {};
            for (const key of ['updateApicoreAccess', 'direct_uploads', 'createDirectUpload', 'DirectUpload', 'removeAvatar', 'signedId', 'byte_size', 'checksum']) {
              const i = t.indexOf(key);
              if (i >= 0) found[key] = t.slice(Math.max(0,i-100), i+400).replace(/\\s+/g,' ');
            }
            // extract possible mutation strings
            const muts = [...t.matchAll(/mutation\\s+(\\w+)\\s*\\([^)]*\\)\\s*\\{[^`]{0,500}/g)].map(m => m[0].slice(0,400));
            const avatarMuts = muts.filter(m => /avatar|Access|access/i.test(m)).slice(0,10);
            // also template literals with avatar
            const tl = [...t.matchAll(/`[^`]{0,80}avatar[^`]{0,200}`/gi)].map(m => m[0]).slice(0,10);
            hits.push({file:u.split('/').pop(), found, avatarMuts, tl});
          }
          return hits;
        }"""
    )
    Path(OUT / "gql_avatar_hits.json").write_text(json.dumps(result, indent=2)[:200000], encoding="utf-8")
    print("files with hits", len(result))
    for h in result:
        print("==", h["file"], "keys", list(h["found"].keys()), "muts", len(h["avatarMuts"]), "tl", len(h["tl"]))
        for k,v in h["found"].items():
            print(" ", k, ":", (v or "")[:220])
        for m in h["avatarMuts"][:3]:
            print(" MUT", m[:300])
        for m in h["tl"][:3]:
            print(" TL", m[:300])

    # Now try upload with filechooser listener using locator role menuitem
    interesting = []

    def on_req(req):
        if req.method in ("POST", "PUT", "PATCH"):
            u = req.url
            b = req.post_data or ""
            if any(k in (u+b).lower() for k in ("avatar", "direct_upload", "active_storage", "blob")):
                interesting.append({"url": u[:200], "body": b[:2500]})

    page.on("request", on_req)

    # Ensure avatar button exists
    page.wait_for_selector('button[aria-haspopup="menu"]', timeout=15000)
    btns = page.locator('button[aria-haspopup="menu"]')
    print("menu btn count", btns.count())
    # click by coordinates of 120x120
    box = page.evaluate(
        """() => {
          const b = Array.from(document.querySelectorAll('button[aria-haspopup="menu"]')).find(el => {
            const r = el.getBoundingClientRect();
            return r.width >= 100 && r.height >= 100;
          });
          if (!b) return null;
          const r = b.getBoundingClientRect();
          return {x:r.x+r.width/2, y:r.y+r.height/2};
        }"""
    )
    print("box", box)
    page.mouse.click(box["x"], box["y"])
    page.wait_for_timeout(800)
    # click Upload photo menuitem via mouse on its box
    up = page.evaluate(
        """() => {
          const el = Array.from(document.querySelectorAll('[role=menuitem]')).find(e => (e.innerText||'').trim() === 'Upload photo');
          if (!el) return null;
          const r = el.getBoundingClientRect();
          return {x:r.x+r.width/2, y:r.y+r.height/2};
        }"""
    )
    print("upload box", up)

    # Prepare chooser promise via page.expect_file_chooser around mouse click
    if up:
        try:
            with page.expect_file_chooser(timeout=8000) as fc_info:
                page.mouse.click(up["x"], up["y"])
            fc_info.value.set_files(str(PHOTO))
            print("chooser OK")
        except Exception as e:
            print("chooser fail", e)
            # try set all file inputs
            page.mouse.click(up["x"], up["y"])
            page.wait_for_timeout(500)
            n = page.locator("input[type=file]").count()
            print("inputs", n)
            if n:
                page.locator("input[type=file]").last.set_input_files(str(PHOTO))
                print("set last input")

    page.wait_for_timeout(6000)
    page.screenshot(path=str(OUT / "ui_upload_attempt.png"), full_page=True)
    print("INTERESTING", json.dumps(interesting, indent=2)[:6000])
    browser.close()
