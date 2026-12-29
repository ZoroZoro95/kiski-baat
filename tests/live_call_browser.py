"""Drive a microphone recording through Live Call and an intercepted agent endpoint."""
import sys

from playwright.sync_api import sync_playwright


def check_live_call(browser, base):
    page = browser.new_page(viewport={"width": 375, "height": 760}, permissions=["microphone"])
    page.set_default_timeout(12000)
    errors, requests, paid = [], [], []
    page.on("pageerror", lambda error: errors.append(str(error)))

    def agent_endpoint(route):
        requests.append(route.request.post_data_buffer)
        action = "CHANGE" if len(requests) == 1 else "ASK"
        route.fulfill(json={"action": action, "reply": "Could you confirm?"})

    def block_live(route):
        paid.append(route.request.url)
        route.abort()

    page.route("https://agent.invalid/**", agent_endpoint)
    page.route("**/api/live", block_live)
    page.goto(base + "/#tour", timeout=45000)
    page.click("#tourNext")
    page.click("#tourLiveCall")
    page.wait_for_selector("#liveCallPage")
    page.click("#tourNext")
    page.click("#tourNext")
    page.click("#micRecord")
    page.wait_for_selector('#micRecord:text-is("Stop recording")')
    page.wait_for_timeout(700)
    page.click("#micRecord")
    page.wait_for_selector("#micPreview")
    page.fill("#uploadName", "Mic test")
    page.select_option("#uploadTarget", "ASK")
    page.fill("#uploadReason", "Confirm the replacement first.")
    page.click("#addFile")
    page.wait_for_selector("#liveCallAudio")

    page.click("#tourNext")
    page.wait_for_selector('#tourProgress:text-is("Run the first test")')
    assert page.is_visible("#liveCallPage")
    page.click("#tourNext")
    page.click('[data-route="external"]')
    page.click("#connectNext")
    page.click("#runAgent")
    page.click("#liveEnable")
    page.fill("#endpointName", "Mic v1")
    page.fill("#endpoint", "https://agent.invalid/test")
    page.check("#isSandbox")
    page.click("#runAgent")
    page.wait_for_selector('#tourProgress:text-is("Review the result")')

    page.click("#tourNext")
    page.wait_for_selector('#tourProgress:text-is("Fix the agent")')
    page.click("#tourNext")
    page.click("#tourNext")
    page.wait_for_selector('#tourTitle:text-is("Test your revised version")')
    page.click("#tourNext")
    page.check("#isSandbox")
    page.click("#runAgent")
    page.wait_for_selector('#tourProgress:text-is("Compare the results")')
    assert len(requests) == 2 and requests[0] == requests[1] and requests[0][:4] == b"RIFF"
    page.click("#tourNext")
    assert page.is_visible("#repairComparison")
    assert not errors and not paid, (errors, paid)
    page.close()
    print("Passed microphone capture, guided live agent test, and byte-identical retest")


if __name__ == "__main__":
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"]
        )
        check_live_call(browser, sys.argv[1].rstrip("/"))
        browser.close()
