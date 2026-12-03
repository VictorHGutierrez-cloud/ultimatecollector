import os
from pathlib import Path
from playwright.sync_api import sync_playwright

EMAIL = os.environ["SNG_UI_EMAIL"]
PASSWORD = os.environ["SNG_UI_PASSWORD"]
OUT = Path(r"c:\Users\victo\Documents\Projetos Random\Ultimate_Collector_Limpo\clients\sng-grant-thornton\run_log")

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1400, "height": 900})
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
    page.goto(
        "https://app.eu2.demo.factorial.dev/dashboard?switchToCompanyId=202659",
        wait_until="networkidle",
        timeout=90000,
    )
    page.wait_for_timeout(3000)
    page.screenshot(path=str(OUT / "ui_dashboard.png"), full_page=True)
    print("dashboard", page.url)

    for path in [
        "/employees",
        "/employees/list",
        "/organization/employees",
        "/people",
        "/employees?view=list",
    ]:
        page.goto(
            f"https://app.eu2.demo.factorial.dev{path}",
            wait_until="domcontentloaded",
            timeout=60000,
        )
        page.wait_for_timeout(2500)
        print("try", path, "->", page.url, "text Agnes?", page.locator("text=Agnes").count())
        page.screenshot(path=str(OUT / f"ui_path_{path.strip('/').replace('/','_') or 'root'}.png"))

    # click sidebar People / Employees if present
    for label in ("People", "Employees", "Colaboradores", "Pessoas", "Directory"):
        loc = page.get_by_role("link", name=label)
        if loc.count():
            print("clicking link", label)
            loc.first.click()
            page.wait_for_timeout(3000)
            print("after click", page.url, "Agnes?", page.locator("text=Agnes").count())
            page.screenshot(path=str(OUT / f"ui_nav_{label}.png"), full_page=True)
            break
        loc = page.get_by_text(label, exact=True)
        if loc.count():
            print("clicking text", label)
            loc.first.click()
            page.wait_for_timeout(3000)
            print("after click", page.url, "Agnes?", page.locator("text=Agnes").count())
            page.screenshot(path=str(OUT / f"ui_nav_{label}.png"), full_page=True)
            break

    browser.close()
