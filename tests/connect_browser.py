"""Playwright smoke test. All paid requests and external agent calls are intercepted."""
import base64
import hashlib
import sys

from playwright.sync_api import sync_playwright


def check(browser, url, width):
    page = browser.new_page(viewport={"width": width, "height": 810})
    page.set_default_timeout(18000)
    errors, sent, live = [], [], []
    page.on("pageerror", lambda error: errors.append(str(error)))

    def fake_agent(route):
        req = route.request
        sent.append((req.post_data_buffer, req.headers))
        route.fulfill(json={"action": "ASK", "transcript": "sample", "reply": "Please confirm."})

    def fake_sarvam(route):
        body = route.request.post_data_json
        live.append(body)
        result = dict(sha=body["data"]["sha"], action="KEEP", transcript="test",
                      reply="Three", stt_ms=20, decision_ms=100, recorded="2026-01-01")
        route.fulfill(json=dict(report=dict(name="Thali desk · v1",
                           mode="Fresh WAV · Saaras v4 + Sarvam 105B", results=[result])))

    page.route("**/api/live", fake_sarvam)
    page.route("https://agent.invalid/**", fake_agent)
    page.goto(url.rstrip("/") + "/#connect", timeout=65000)
    page.wait_for_selector("#routes", timeout=60000)
    click = page.click
    text = page.inner_text

    def choose(name):
        click('[data-route="' + name + '"]')
        click("#connectNext")
        assert page.locator("#connect").evaluate("(e)=>e.scrollWidth<=e.clientWidth")

    choose("jaya3")
    click("#runAgent")
    assert "Recorded" in text("#traceOrigin")
    assert page.is_visible("#answerAudio")
    page.locator("#answerAudio").evaluate("(audio)=>audio.play()")
    page.wait_for_timeout(400)
    assert page.locator("#answerAudio").evaluate("(audio)=>audio.currentTime>0")
    click("#connectBack")
    page.select_option("#destination", "jaya")
    click("#connectNext")
    click("#runAgent")
    assert "v2" in text("#traceOrigin")
    click("#exitConnect")
    assert page.is_visible("#mixer")
    page.locator("#slide").press("ArrowLeft")
    page.wait_for_timeout(250)
    audio = base64.b64decode(page.get_attribute("#wav", "href").split(",")[1])
    sha = hashlib.sha256(audio).hexdigest()
    click("#agentMix")
    assert page.is_disabled('[data-route="jaya3"]')
    choose("manual")
    assert page.input_value("#testAudio") == sha
    assert page.get_attribute("#manualWav", "href") == page.get_attribute("#wav", "href")
    page.fill("#manualName", "Offline v1")
    page.select_option("#manualChoice", "KEEP")
    click("#runAgent")
    assert "Entered by you" in text("#traceOrigin")
    assert not sent and not live
    click("#viewScore")
    assert page.locator("#policy option:checked").inner_text() == "Offline v1"
    click("#analysisBtn")
    click("#agentMix")
    choose("external")
    click("#runAgent")
    click("#liveEnable")
    page.fill("#endpointName", "Test v1")
    page.fill("#endpoint", "http://agent.invalid/voice")
    click("#runAgent")
    assert "HTTPS" in text("#endpointMessage")
    page.fill("#endpoint", "https://agent.invalid/voice")
    click("#runAgent")
    assert "Confirm" in text("#endpointMessage")
    assert not sent
    page.fill("#bearer", "temporary-test-token")
    page.check("#isSandbox")
    click("#runAgent")
    page.wait_for_selector("#receipt")
    assert len(sent) == 1 and sent[0][0] == audio
    assert "x-sarvam-key" not in sent[0][1]
    assert sent[0][1]["authorization"] == "Bearer temporary-test-token"
    assert not page.input_value("#bearer")
    assert "Reported by your endpoint" in text("#traceOrigin")
    click("#exitConnect")
    click("#agentMix")
    choose("demo")
    click("#runAgent")
    page.fill("#liveKey", "fake-local-key")
    click("#liveEnable")
    page.once("dialog", lambda d: d.dismiss())
    click("#runAgent")
    assert not live
    page.once("dialog", lambda d: d.accept())
    click("#runAgent")
    page.wait_for_selector("#receipt")
    assert len(live) == 1 and live[0]["data"]["sha"] == sha
    assert "Live Sarvam test" in text("#traceOrigin")
    click("#connectBack")
    click("#connectNext")
    click("#runAgent")
    assert "Recorded" in text("#traceOrigin") and len(live) == 1
    assert not errors, errors
    page.close()
    print(f"Passed all four paths at {width}px")


if __name__ == "__main__":
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for size in (375, 1280):
            check(browser, sys.argv[1], size)
        browser.close()
