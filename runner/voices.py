"""Reuse the approved whisper. Generate the five other lines at most once."""
import argparse
import base64
import json
from . import bulbul
from .scenarios import LINES, LOCAL
from .evaluate import digest, save


def render(paid=False):
    directory = LOCAL / 'pro'
    directory.mkdir(parents=True, exist_ok=True)
    first = json.dumps(bulbul.PAYLOAD, ensure_ascii=False, sort_keys=True).encode()
    existing = LOCAL / digest(first)[:16] / 'separate-order.wav'
    if not existing.exists():
        raise SystemExit('Generate the first whisper with runner.bulbul first.')
    bulbul.inspect_wav(existing.read_bytes())
    (directory / 'separate.wav').write_bytes(existing.read_bytes())
    for name, text in LINES.items():
        if name == 'separate':
            continue
        speaker = 'mohit_hi_conversational' if name == 'five' else bulbul.PAYLOAD['speaker']
        settings = dict(bulbul.PAYLOAD, speaker=speaker, text=text)
        path = directory / (name+'.wav')
        if path.exists():
            bulbul.inspect_wav(path.read_bytes())
            continue
        print(name, text, flush=True)
        if not paid:
            continue
        token = bulbul.api_key(bulbul.ROOT/'.env')
        pending = path.with_suffix('.pending')
        pending.touch(exist_ok=False)
        result = bulbul.request_audio(json.dumps(settings, ensure_ascii=False).encode(), token)
        raw = base64.b64decode(result['audios'][0], validate=True)
        duration = bulbul.inspect_wav(raw)
        save(path.with_suffix('.json'), dict(settings=settings, seconds=duration,
             request_id=result.get('request_id'), warnings=result.get('warnings'), usage=result.get('usage')))
        path.write_bytes(raw)
        pending.unlink()
        print(f'{duration:.2f}s, {len(result.get("warnings") or [])} warnings',flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--paid', action='store_true')
    render(parser.parse_args().paid)
