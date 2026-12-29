"""Run frozen voice agents on opaque WAV pairs. Only the scorer opens the answer key."""
import argparse
import base64
import contextlib
import io
import json
import random
import wave
from array import array

from . import bulbul, evaluate as ev, guarded, jaya
from .mixer import encode
from .scenarios import LOCAL, ROOT

STORE = LOCAL/'blind'
FROZEN = {
    'runner/jaya.py': '4182ba7df949195215917013c8fc66cf5a8157fd461fc54e8db61a860b7aa9e6',
    'runner/guarded.py': 'd43ed85c2b95a98c5d88fc11eb227411e295786fb0c203ea893262c770a2e1d9',
    'runner/voice_agent.py': '18d508799c259c742eb0b8b43b96114bd7762e62896d766f9525584d4ace8d02',
    '.local/upstream/app/agent.py': '084605a554997e676200b5fc06813abd9b54064f0e15cd3d62b2612f8ed275b7',
}


def verify():
    for name, sha in FROZEN.items():
        if ev.digest((ROOT/name).read_bytes()) != sha:
            raise ValueError('Frozen code changed: '+name)


def read(path):
    return json.loads(path.read_text())


def trials(folder):
    return sorted(p.stem for p in (folder/'inputs').glob('*.wav'))


def replay(factory, folder, version):
    keys = trials(folder)
    if not keys or not (folder/'seal').exists():
        raise ValueError('No sealed calls')
    random.Random(83).shuffle(keys)
    opening = (folder/'opening.wav').read_bytes()
    for i, sha in enumerate(keys):
        wav = (folder/'inputs'/(sha+'.wav')).read_bytes()
        if ev.digest(wav) != sha:
            raise ValueError('Changed recording')
        output = folder/version/(sha+'.json')
        if output.exists():
            continue
        with contextlib.redirect_stdout(io.StringIO()):
            desk = factory()
            turns = [desk.listen(opening), desk.listen(wav)]
        ev.save(output, turns)
        print(version, i+1, '/', len(keys), flush=True)


def score(folder):
    inputs = trials(folder)
    for v in ['v2','v3']:
        if sorted(p.stem for p in (folder/v).glob('*.json')) != inputs:
            raise ValueError('Incomplete replay')
    key = read(folder/'key.json')
    if ev.digest((folder/'key.json').read_bytes()) != (folder/'seal').read_text():
        raise ValueError('Answer key changed')
    opening = (folder/'opening.wav').read_bytes()
    rows = key['rows']
    hashes = sorted(r['sha'] for r in rows)
    if not hashes or hashes != trials(folder) or ev.digest(opening) != key['opening']:
        raise ValueError('Input set changed')
    for row in rows:
        sha = row['sha']
        wav = (folder/'inputs'/(sha+'.wav')).read_bytes()
        if ev.digest(wav) != sha:
            raise ValueError('Changed recording')
        row['audio'] = base64.b64encode(wav).decode()
        for v in ['v2','v3']:
            turns = read(folder/v/(sha+'.json'))
            if [t['sha'] for t in turns] != [key['opening'],sha]:
                raise ValueError('Unpaired inputs')
            for turn in turns:
                if turn['voice']:
                    # macOS speech WAVs can include extra RIFF chunks.
                    voice = base64.b64decode(turn['voice'],validate=True)
                    bulbul.inspect_wav(voice)
                    with wave.open(io.BytesIO(voice)) as src:
                        pcm = array('h',src.readframes(src.getnframes()))
                    turn['voice'] = base64.b64encode(encode(pcm)).decode()
            row[v] = turns
    key['intro'] = base64.b64encode(opening).decode()
    key['seal'] = (folder/'seal').read_text()
    key['frozen'] = FROZEN
    ev.save(folder/'report.json',key)
    compact = []
    for row in rows:
        item = {k:row[k] for k in ('title','timing','target','sha','why')}
        for v in ('v2','v3'):
            intro, answer = row[v]
            item[v] = dict(opening=intro['action'], action=answer['action'],
                           correct=answer['action']==row['target'], reason=answer.get('reason'),
                           spoken=bool(answer['voice']))
        compact.append(item)
    ev.save(folder/'summary.json',dict(source=key['source'],seal=key['seal'],frozen=FROZEN,
            opening=key['opening'],interruption=key['interruption'],rows=compact))
    return rows


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['v2','v3','score'])
    parser.add_argument('--pro',action='store_true')
    args = parser.parse_args()
    stage = args.stage
    if args.pro:
        STORE = LOCAL/'blind-pro'
    verify()
    if stage=='score':
        for row in score(STORE):
            print(row['title'],row['timing'],row['target'],row['v2'][1]['action'],row['v3'][1]['action'])
    else:
        replay(jaya.load_agent(guard=guarded if stage=='v3' else None), STORE, stage)
