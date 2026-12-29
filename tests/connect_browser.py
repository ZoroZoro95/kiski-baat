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


def check_workspace(browser, base, width):
    page = browser.new_page(viewport={"width": width, "height": 800})
    page.set_default_timeout(12000)
    errors, paid_requests = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))

    def block_live(route):
        paid_requests.append(route.request.url)
        route.abort()

    page.route("**/api/live", block_live)
    page.goto(base + "/", timeout=45000)
    page.wait_for_selector("#workspaceStart")
    assert page.evaluate("data.scenes.length === 0 && agentRuns.length === 0")
    assert not page.is_visible("#rail")
    assert not page.is_visible("#connectEntry")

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

    page.click("#agentMix")
    assert not page.is_visible('[data-route="jaya3"]')
    assert not page.is_visible('[data-route="demo"]')
    page.click('[data-route="manual"]')
    sha = page.input_value("#testAudio")
    page.click("#connectNext")
    assert page.get_attribute("#manualWav", "href") == prepared_wav
    page.fill("#manualName", "Pickup agent v1")
    page.select_option("#manualChoice", "CHANGE")
    page.click("#runAgent")
    page.wait_for_selector("#receipt")
    page.click("#viewScore")
    assert "Needs review" in page.inner_text("#decision")
    assert "ask the caller" in page.inner_text("#fixRule").lower()

    page.click("#retestCase")
    assert page.input_value("#testAudio") == sha
    assert page.locator("#testAudio option").count() == 1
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
        browser.close()
