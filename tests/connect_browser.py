"""Smoke-test importing a call and comparing two user-entered agent versions."""
import io
import sys
import wave

from playwright.sync_api import sync_playwright


def test_audio():
    recording = io.BytesIO()
    with wave.open(recording, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        wav.writeframes(bytes(3200))
    return recording.getvalue()


def check_workspace(browser, base, width, guided=False):
    page = browser.new_page(viewport={"width": width, "height": 800})
    page.set_default_timeout(12000)
    errors, paid_requests = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))

    def block_live(route):
        paid_requests.append(route.request.url)
        route.abort()

    page.route("**/api/live", block_live)
    def continue_tour(step, selector="#tourNext"):
        page.wait_for_selector(f'#tourProgress:text-is("Step {step} of 9")')
        page.click(selector)

    page.goto(base + ("/" if guided else "/#studio"), timeout=45000)
    page.wait_for_selector("#workspaceStart")
    assert page.evaluate("data.scenes.length === 0 && agentRuns.length === 0")
    assert not page.is_visible("#rail")
    assert not page.is_visible("#connectEntry")

    if guided:
        continue_tour(1, "#tourSpot")
        continue_tour(2)
    else:
        page.click("#emptyImport")
    page.set_input_files("#sourceAudio", {
        "name": "own.wav", "mimeType": "audio/wav", "buffer": test_audio()
    })
    page.fill("#uploadName", "Pickup request")
    page.select_option("#uploadTarget", "ASK")
    page.fill("#uploadReason", "The caller did not approve the pickup change.")
    page.click("#addFile")
    page.wait_for_selector("#uploadedAudio")
    assert page.locator("#scenes button").count() == 1
    assert not page.is_visible("#rail")
    assert not page.is_visible("#testMix")
    prepared_wav = page.get_attribute("#uploadedAudio", "src")

    if guided:
        continue_tour(3)
    else:
        page.click("#agentMix")
    assert not page.is_visible('[data-route="jaya3"]')
    assert not page.is_visible('[data-route="demo"]')
    if guided:
        continue_tour(4, "#tourSpot")
    else:
        page.click('[data-route="manual"]')
    sha = page.input_value("#testAudio")
    page.click("#connectNext")
    assert page.get_attribute("#manualWav", "href") == prepared_wav
    page.fill("#manualName", "Pickup agent v1")
    page.select_option("#manualChoice", "CHANGE")
    page.click("#runAgent")
    page.wait_for_selector("#receipt")
    if guided:
        continue_tour(5)
    else:
        page.click("#viewScore")
    assert "Needs review" in page.inner_text("#decision")
    assert "ask the caller" in page.inner_text("#fixRule").lower()

    if guided:
        continue_tour(6)
        continue_tour(7)
    else:
        page.click("#retestCase")
    assert page.input_value("#testAudio") == sha
    assert page.locator("#testAudio option").count() == 1
    if guided:
        continue_tour(8)
    else:
        page.click("#connectNext")
    assert page.get_attribute("#manualWav", "href") == prepared_wav
    assert "revised" in page.input_value("#manualName")
    page.fill("#manualName", "Pickup agent v2")
    page.select_option("#manualChoice", "ASK")
    page.click("#runAgent")
    page.wait_for_selector("#repairComparison")
    comparison = page.inner_text("#repairComparison")
    assert "Pickup agent v1" in comparison and "Pickup agent v2" in comparison
    assert "Ask the caller to confirm" in comparison
    if guided:
        continue_tour(9)
        assert not page.is_visible("#tour")
    page.click("#viewScore")
    assert "Passed" in page.inner_text("#decision")
    assert not errors and not paid_requests, (errors, paid_requests)
    page.close()
    print(f"Passed upload, manual test, and same-recording retest at {width}px")


if __name__ == "__main__":
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for width in (375, 1280):
            check_workspace(browser, sys.argv[1].rstrip("/"), width)
        check_workspace(browser, sys.argv[1].rstrip("/"), 320, guided=True)
        browser.close()
