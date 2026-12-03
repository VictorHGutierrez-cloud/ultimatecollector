import os
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(
    r"c:\Users\victo\Documents\Projetos Random\Ultimate_Collector_Limpo\clients\sng-grant-thornton\run_log"
)
EMAIL = os.environ["SNG_UI_EMAIL"]
PASSWORD = os.environ["SNG_UI_PASSWORD"]
BASE = "https://app.eu2.demo.factorial.dev"
PHOTO = Path(
    r"c:\Users\victo\Documents\Projetos Random\Ultimate_Collector_Limpo\clients\sng-grant-thornton\sng-grant-thorntonasset\photos\female 1.jpg"
)


def login(page):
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


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1600, "height": 1000})
    login(page)
    page.goto(f"{BASE}/employees/list", wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(4000)

    # Use table search to materialize Agnes row
    search = page.locator('input[type="search"], input[placeholder*="Search" i]').first
    if search.count():
        search.fill("Agnes Dire")
        page.wait_for_timeout(2000)
    page.screenshot(path=str(OUT / "ui_search_agnes2.png"))

    # Find employee overlay links
    hrefs = page.evaluate(
        """() => Array.from(document.querySelectorAll('a[href*="/employees/"]'))
          .map(a => ({href:a.getAttribute('href'), text:(a.innerText||'').trim().slice(0,40), cls:(a.className||'').toString().slice(0,80)}))
          .slice(0,40)"""
    )
    print("EMP LINKS", json.dumps(hrefs, indent=2)[:3000])

    # Click via JS on the span's intercepting sibling/parent link
    result = page.evaluate(
        """() => {
      const span = Array.from(document.querySelectorAll('span')).find(s => s.textContent === 'Agnes Dire');
      if (!span) return {ok:false, reason:'no span'};
      const row = span.closest('tr, [role=row], div');
      const a = (row && row.querySelector('a[href*="/employees/"]')) || span.closest('a') || document.querySelector('a[href*="/employees/6981605"]');
      if (!a) return {ok:false, reason:'no link', parent: span.parentElement && span.parentElement.outerHTML.slice(0,300)};
      a.click();
      return {ok:true, href:a.getAttribute('href')};
    }"""
    )
    print("JS click", result)
    page.wait_for_timeout(4000)
    print("url", page.url)
    page.screenshot(path=str(OUT / "ui_agnes_profile.png"), full_page=True)

    # If still on list, try force navigate with commit
    if "/employees/list" in page.url:
        try:
            page.goto(f"{BASE}/employees/6981605", wait_until="commit", timeout=30000)
            page.wait_for_timeout(4000)
            print("goto commit", page.url)
            page.screenshot(path=str(OUT / "ui_agnes_goto.png"), full_page=True)
        except Exception as e:
            print("goto fail", e)

    info = page.evaluate(
        """() => {
      const out = [];
      document.querySelectorAll('a,button,[role=button],input[type=file],img,[role=menuitem]').forEach(el => {
        const t = (el.innerText || el.getAttribute('aria-label') || el.getAttribute('alt') || el.getAttribute('title') || '').trim().slice(0,100);
        const href = el.getAttribute('href') || '';
        const tag = el.tagName;
        const type = el.getAttribute('type') || '';
        const src = (el.getAttribute('src') || '').slice(0,100);
        if (/photo|avatar|picture|foto|upload|edit|change|camera|remove/i.test(t+href+src) || type==='file') {
          out.push({tag, t, href, type, src});
        }
      });
      document.querySelectorAll('img').forEach((el,i) => {
        const r = el.getBoundingClientRect();
        if (r.width >= 64 && r.height >= 64) {
          out.push({tag:'IMG_BIG', i, w:r.width, h:r.height, alt:el.alt||'', src:(el.src||'').slice(0,100)});
        }
      });
      return {url: location.href, title: document.title, body: document.body.innerText.slice(0,1500), cands: out.slice(0,80)};
    }"""
    )
    print("PAGE TEXT", info.get("body", "")[:1500])
    print("CANDS", json.dumps(info.get("cands"), indent=2)[:4000])

    # Try avatar upload interactions
    for item in info.get("cands") or []:
        if item.get("tag") == "IMG_BIG":
            idx = item["i"]
            img = page.locator("img").nth(idx)
            try:
                with page.expect_file_chooser(timeout=2000) as fc:
                    img.click(force=True)
                fc.value.set_files(str(PHOTO))
                print("uploaded via img", idx)
                page.wait_for_timeout(2500)
                page.screenshot(path=str(OUT / "ui_upload_try.png"))
                break
            except Exception as e:
                print("img fail", idx, type(e).__name__)
                texts = page.get_by_text("photo", exact=False)
                print(" photo texts", texts.count())

    browser.close()
