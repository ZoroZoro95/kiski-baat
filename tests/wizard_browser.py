"""Optional Playwright smoke test. Pass the hosted studio URL as an argument."""
import sys
from playwright.sync_api import sync_playwright


def check_wizard(browser, url, width):
    page = browser.new_page(viewport={"width": width, "height": 810})
    page.set_default_timeout(45000)
    errors, requests = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))

    def block_live(route):
        requests.append(route.request.url)
        route.abort()

    page.route("**/api/live", block_live)
    page.goto(url.rstrip("/") + "/#create")
    page.wait_for_selector("#creator")
    examples = page.locator("#examples option").count()
    assert examples > 0
    for index in range(examples):
        page.select_option("#examples", index=index)
        page.click("#useExample")
        for _ in range(3):
            page.click("#wizardNext")
        assert "Free" in page.inner_text("#cost")
        assert page.get_attribute("#saveDraft", "href").startswith("data:application/json")
        if index < examples - 1:
            for _ in range(4):
                page.click("#wizardBack")
    page.click("#render")
    page.wait_for_selector("#creator", state="hidden")
    if width < 960:
        page.click("#browse")
    page.click("#create")
    page.click("#writeOwn")
    page.click("#wizardNext")
    assert page.inner_text("#msg")
    for key in ["titleField", "open", "context", "interrupt"]:
        page.fill("#" + key, "Test " + key)
    page.select_option("#cast", "3")
    page.click("#wizardNext")
    page.select_option("#voiceB", page.input_value("#voiceA"))
    page.click("#wizardNext")
    assert "different" in page.inner_text("#msg")
    page.click("#close")
    if width < 960:
        page.click("#browse")
    page.click("#create")
    page.click("#resumeScript")
    assert page.input_value("#titleField") == "Test titleField"
    assert not requests and not errors, (requests, errors)
    page.close()
    print(f"Passed at {width}px with {examples} free examples")


if __name__ == "__main__":
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for size in (375, 1280):
            check_wizard(browser, sys.argv[1], size)
        browser.close()
