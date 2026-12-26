"""Render the separate-order cue once. Local preview is the default."""

import argparse
import base64
import binascii
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import sys
import wave

ROOT = Path(__file__).resolve().parents[1]
HOST = "api.sarvam.ai"
PAYLOAD = {
    "model": "bulbul:v4-pro",
    "speaker": "simran_hi_latenight",
    "language_code": "hi-IN",
    "text": "<whisper>पीछे वाले अपना अलग order दे रहे हैं।",
    "output_audio_codec": "wav",
    "speech_sample_rate": 16000,
}
ERRORS = {
    400: "Check the speaker, text, and audio settings.",
    401: "Check your Sarvam key.",
    402: "Check the remaining credits.",
    403: "Check the key and project permissions.",
    422: "Check whether Bulbul v4 Pro is enabled for this key.",
    429: "Rate limited. Check usage before trying again.",
}


def api_key(path):
    value = os.environ.get("SARVAM_API_KEY", "").strip()
    if not value and path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            name, _, raw = line.partition("=")
            if name.strip() == "SARVAM_API_KEY":
                value = raw.strip().strip("\"'").strip()
                break
    if not value or not value.isascii() or not value.isprintable() or " " in value:
        raise ValueError("Set SARVAM_API_KEY in the environment or the local .env file.")
    return value


def request_audio(body, key):
    # A single HTTPS connection, with neither redirects nor automatic retries.
    conn = http.client.HTTPSConnection(HOST, timeout=90)
    try:
        conn.request("POST", "/text-to-speech", body, {
            "Content-Type": "application/json",
            "api-subscription-key": key,
        })
        response = conn.getresponse()
        if response.status != 200:
            hint = ERRORS.get(response.status, "Check Indus usage before retrying.")
            raise RuntimeError(f"Sarvam HTTP {response.status}. {hint}")
        return json.loads(response.read())
    finally:
        conn.close()


def inspect_wav(data):
    with wave.open(io.BytesIO(data), "rb") as audio:
        count = audio.getnframes()
        if (audio.getframerate(), audio.getnchannels(), audio.getsampwidth()) != (16000, 1, 2):
            raise ValueError("Expected a 16 kHz mono PCM16 WAV.")
        frames = audio.readframes(count)
        if not count or len(frames) != count * 2 or not any(frames):
            raise ValueError("Received empty, silent or truncated audio.")
        return count / audio.getframerate()


def run(paid=False, root=ROOT):
    body = json.dumps(PAYLOAD, ensure_ascii=False, sort_keys=True).encode("utf-8")
    tag = hashlib.sha256(body).hexdigest()[:16]
    directory = root / ".local" / tag
    wav = directory / "separate-order.wav"
    pending = directory / "pending"
    if wav.exists():
        duration = inspect_wav(wav.read_bytes())
        print(f"Cached WAV ({duration:.2f}s). No request sent. {wav}")
        return
    if not paid:
        print(body.decode("utf-8"))
        print(f"Dry run. {len(PAYLOAD['text'])} characters including tags. No request sent.")
        return

    key = api_key(root / ".env")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        pending.touch(mode=0o600, exist_ok=False)
    except FileExistsError:
        raise RuntimeError(f"Previous attempt unresolved. Check billing and {pending}.")

    result = request_audio(body, key)
    # Keep evidence locally even if audio validation fails. Never print raw responses.
    metadata = {k: result.get(k) for k in ("request_id", "warnings", "usage")}
    metadata["settings"] = PAYLOAD
    data = base64.b64decode(result["audios"][0], validate=True)
    (directory / "response.bin").write_bytes(data)
    duration = inspect_wav(data)
    metadata.update(seconds=duration, sha256=hashlib.sha256(data).hexdigest())
    (directory / "run.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (directory / "response.bin").rename(wav)
    pending.unlink()
    print(f"Verified WAV ({duration:.2f}s). {wav}")
    print(f"Warnings: {len(metadata['warnings'] or [])}. Check run.json and Indus usage.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paid", action="store_true", help="Send one billable request on cache miss")
    try:
        run(parser.parse_args().paid)
    except (OSError, http.client.HTTPException) as error:
        sys.exit(f"Connection or file error ({type(error).__name__}). Check local state and billing.")
    except (KeyError, IndexError, TypeError, EOFError, wave.Error, binascii.Error, json.JSONDecodeError):
        sys.exit("Unexpected response. Check local state and billing before retrying.")
    except (ValueError, RuntimeError) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
