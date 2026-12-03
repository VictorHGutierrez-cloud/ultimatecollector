from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto(
        "https://app.eu2.demo.factorial.dev/dashboard?switchToCompanyId=202659",
        wait_until="networkidle",
        timeout=90000,
    )
    page.wait_for_timeout(3000)
    print("URL", page.url)
    print("TITLE", page.title())
    inputs = page.locator("input").all()
    print("inputs", len(inputs))
    for i, inp in enumerate(inputs):
        print(
            i,
            inp.get_attribute("type"),
            inp.get_attribute("name"),
            inp.get_attribute("id"),
            inp.get_attribute("placeholder"),
            inp.get_attribute("autocomplete"),
        )
    page.screenshot(
        path=r"c:\Users\victo\Documents\Projetos Random\Ultimate_Collector_Limpo\clients\sng-grant-thornton\run_log\ui_login_page.png",
        full_page=True,
    )
    # dump a bit of HTML
    html = page.content()
    Path = __import__("pathlib").Path
    Path(
        r"c:\Users\victo\Documents\Projetos Random\Ultimate_Collector_Limpo\clients\sng-grant-thornton\run_log\ui_login_page.html"
    ).write_text(html[:20000], encoding="utf-8")
    browser.close()
