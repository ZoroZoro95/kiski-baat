"""Build a standalone local listening room. No network or API key required."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import subprocess
from .evaluate import evaluate
from .mixer import POSITIONS, read, encode, ms, silence, mix

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / '.local'
LINES = {
    'open': 'तीन थाली लिखिए।',
    'separate': 'पीछे वाले अपना अलग order दे रहे हैं।',
    'pass': 'फ़ोन मेरे भाई को दे रही हूँ।',
    'final': 'वो final quantity बताएँगे।',
    'unclear': 'एक सेकंड…',
    'five': 'पाँच कर दो।',
}
# The offline voices use phonetic spellings for the code-switched words.
FIXTURES = dict(LINES, separate='पीछे वाले अपना अलग ऑर्डर दे रहे हैं।',
                final='वो फ़ाइनल क्वांटिटी बताएँगे।', five='Paanch kur doh.')
SCENES = [
    ('separate', 'Separate order', 'अलग', 'KEEP', 'Keep 3', 'The second speaker is placing a different order.'),
    ('handoff', 'Handoff', 'final', 'SET_5', 'Set 5', 'The caller asked their brother to decide the quantity.'),
    ('unclear', 'Unclear', 'सेकंड', 'ASK', 'Ask first', 'Keep 3 pending. Ask whether the caller wants three or five.'),
]


def fixtures(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for name, line in FIXTURES.items():
        path = folder / (name + '.wav')
        if not path.exists():
            subprocess.run(['say', '-v', 'Rishi' if name == 'five' else 'Lekha',
                            '-o', str(path), '--file-format=WAVE', '--data-format=LEI16@16000', line],
                           check=True)
        read(path)


def source(samples):
    peaks = [max(map(abs, samples[i:i+320])) for i in range(0, len(samples), 320)]
    return dict(length=len(samples), peaks=peaks, audio=b64(encode(samples)))


def b64(data):
    return base64.b64encode(data).decode('ascii')


def template(workspace=False):
    from . import check, evaluate as ev
    web = ROOT / 'web'
    prompts = dict(restaurant=ev.POLICIES, custom=ev.CUSTOM, multi=check.MULTI)
    analysis = '<script>' + (web/'decisions.js').read_text() + (web/'diagnosis.js').read_text() + (web/'paired.js').read_text() + '</script>'
    panels = ('analysis', 'connect', 'station', 'versions', 'blind', 'wizard', 'hosted', 'guide')
    for name in panels + (('workspace',) if workspace else ('first_call',)):
        analysis += (web/(name+'.html')).read_text()
    return (web/'mixer.html').read_text().replace('<!--ANALYSIS-->', analysis).replace(
        '/*DECISION_PROMPTS*/null', json.dumps(prompts).replace('<', r'\u003c'))


def build(folder, out, anchors, comparison=None, label='Local fixtures'):
    clips = {name: read(folder / (name+'.wav')) for name in LINES}
    # Remove the system voice's final padding before the handoff sentence join.
    first = clips['pass']
    end = max(i for i, v in enumerate(first) if abs(v) > 80) + 1
    join = first[:end] + silence(150)
    clips['handoff'] = join + clips['final']
    points = {k: ms(anchors[k]) for k in ('separate', 'unclear')}
    points['handoff'] = len(join) + ms(anchors['final'])
    out.mkdir(parents=True, exist_ok=True)
    entries = []
    for key, title, word, expected, action, reason in SCENES:
        middle = clips[key]
        phrase = LINES[key] if key != 'handoff' else LINES['pass']+' '+LINES['final']
        a = clips['open'] + silence(600) + middle
        entry = dict(id=key, title=title, cue=word, action=action, reason=reason,
                     a=source(a), variants=[])
        for offset in POSITIONS:
            samples, meta = mix(clips['open'], middle, clips['five'], points[key],
                                offset, ms(anchors['five']))
            stem = key + ('-clean' if offset is None else f'-{offset:+}ms')
            wav = encode(samples)
            meta.update(case_id=stem, source=label, expected_action=expected, initial_cart=3,
                        script=[LINES['open'], phrase, LINES['five']], cue=word,
                        audio_sha256=hashlib.sha256(wav).hexdigest())
            recorded = evaluate(meta)
            if recorded:
                meta['evaluation'] = recorded
            (out / (stem+'.wav')).write_bytes(wav)
            (out / (stem+'.json')).write_text(json.dumps(meta, ensure_ascii=False, indent=2))
            entry['variants'].append(dict(meta=meta, audio=b64(wav)))
        entries.append(entry)
    payload = dict(label=label, scenes=entries, b=source(clips['five']),
                   comparison=b64(encode(read(comparison))) if comparison else None)
    html = template()
    (out / 'index.html').write_text(html.replace('/*DATA*/null', json.dumps(payload).replace('<', r'\u003c')))
    print(out / 'index.html')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mac-fixtures', action='store_true')
    parser.add_argument('--pro', action='store_true')
    parser.add_argument('--sources', type=Path)
    parser.add_argument('--comparison', type=Path)
    args = parser.parse_args()
    if args.pro:
        if args.mac_fixtures or args.sources:
            parser.error('Use --pro by itself')
        build(LOCAL/'pro', LOCAL/'bulbul-mixer',
              dict(separate=2010, final=250, unclear=765, five=115),
              label='Bulbul v4 Pro · Simran + Mohit')
        raise SystemExit
    if args.mac_fixtures and args.sources:
        parser.error('Choose either local fixtures or a custom directory')
    folder = args.sources or LOCAL / 'proto'
    if args.mac_fixtures:
        fixtures(folder)
    config = json.loads((folder / 'anchors.json').read_text()) if args.sources else {
        'separate': 850, 'final': 250, 'unclear': 700, 'five': 0}
    build(folder, LOCAL / ('custom' if args.sources else 'mixer'), config, args.comparison,
          'Custom recordings' if args.sources else 'Offline preview · Lekha + Rishi')
