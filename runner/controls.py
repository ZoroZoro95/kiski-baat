"""Optional local Jaya text controls. Only the second replay gets speaker labels. Neither gets the target."""
import json

from . import agents, evaluate as ev, jaya
from .scenarios import LOCAL

PATH = LOCAL/'station'/'controls.json'


def compare(factory, history, script, speakers):
    """Hold prior turns fixed and change only the representation of this turn."""
    def decide(text):
        desk = factory()
        desk.history = history.copy()
        desk.chunks = []
        desk.respond(text)
        return jaya.dispatch(' '.join(desk.chunks), 3)['action']

    if len(script) != len(speakers):
        raise ValueError('Missing speaker role')
    return dict(plain=decide('\n'.join(script)),
                labeled=decide('\n'.join(f'{s}: {line}' for s, line in zip(speakers, script))))


def build(factory, report, stories=None):
    checks = {}
    results = {r['sha']: r for r in report['results']}
    groups = {}
    for path in sorted((LOCAL/'bulbul-mixer').glob('*.json')):
        meta = json.loads(path.read_text())
        sha = meta['audio_sha256']
        if sha not in results:
            continue
        script = meta['script']
        key = tuple(script)
        if key not in groups:
            groups[key] = compare(factory, factory().history, script, 'AAB')
        checks[sha] = dict(groups[key], recorded=results[sha]['recorded'])
    if stories and stories['name'] == jaya.NAME:
        for call in stories['calls']:
            first, second = call['turns'][:2]
            desk = factory()
            desk.chunks = []
            desk.respond(first['transcript'])
            opening = jaya.dispatch(' '.join(desk.chunks), 3)
            if any(opening[k] != first[k] for k in ('action', 'reply')):
                continue
            checks[second['sha']] = dict(compare(factory, desk.history, second['script'], 'AB'),
                                         recorded=second['recorded'])
    return dict(name=jaya.NAME, checks=checks)


def read():
    return json.loads(PATH.read_text()) if PATH.exists() else None


if __name__ == '__main__':
    report = json.loads((agents.OUTPUT/(ev.key(jaya.NAME)+'.json')).read_text())
    stories = json.loads(jaya.STORIES.read_text()) if jaya.STORIES.exists() else None
    result = build(jaya.load_agent(), report, stories)
    ev.save(PATH, result)
    print(len(result['checks']), 'recordings covered')
