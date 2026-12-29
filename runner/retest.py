"""Local audio retest with a separate output tree. Never rewrite blind artifacts."""
import base64
import io
import shutil
import wave
from array import array

from .mixer import encode
from . import authority, bulbul, evaluate as ev, holdout, jaya

ROOT = jaya.LOCAL/'retest-v4-final'


def prepare(source, folder):
    folder.mkdir(exist_ok=True,parents=True)
    policy = ev.digest(holdout.ROOT.joinpath('runner/authority.py').read_bytes())
    marker = folder/'policy'
    if marker.exists() and marker.read_text()!=policy:
        raise ValueError('Use a new output directory after changing policy')
    marker.write_text(policy)
    for p in [source/'seal',source/'opening.wav',*(source/'inputs').glob('*.wav')]:
        dest = folder/p.relative_to(source)
        dest.parent.mkdir(exist_ok=True)
        if dest.exists() and dest.read_bytes()!=p.read_bytes():
            raise ValueError('Retest input changed')
        if not dest.exists():
            shutil.copyfile(p,dest)


def score(source, folder):
    report = holdout.read(source/'report.json')
    if report['seal']!=ev.digest((source/'key.json').read_bytes()):
        raise ValueError('Original seal mismatch')
    rows = report['rows']
    if sorted(r['sha'] for r in rows)!=holdout.trials(folder):
        raise ValueError('Unpaired recordings')
    summary = []
    for row in rows:
        turns = holdout.read(folder/'v4'/(row['sha']+'.json'))
        for v in ('v2','v3'):
            if [t['sha'] for t in row[v]] != [t['sha'] for t in turns]:
                raise ValueError('Caller audio mismatch')
        for turn in turns:
            if turn.get('voice'):
                voice = base64.b64decode(turn['voice'],validate=True)
                bulbul.inspect_wav(voice)
                with wave.open(io.BytesIO(voice)) as src:
                    pcm = array('h',src.readframes(src.getnframes()))
                turn['voice'] = base64.b64encode(encode(pcm)).decode()
        row['v4'] = turns
        summary.append(dict(title=row['title'],timing=row['timing'],sha=row['sha'],
                            target=row['target'],reason=turns[1]['reason'],
                            **{v:row[v][1]['action'] for v in ('v2','v3','v4')}))
    report['retest'] = (folder/'policy').read_text()
    ev.save(folder/'report.json',report)
    ev.save(folder/'summary.json',dict(policy=report['retest'],original=report['seal'],
                                      source=report['source'],rows=summary))
    print(source.name, [sum(r[v]==r['target'] for r in summary) for v in ('v2','v3','v4')])


if __name__=='__main__':
    holdout.verify()
    factory = jaya.load_agent(guard=authority)
    for name in ['blind-pro','blind']:
        source,folder = jaya.LOCAL/name,ROOT/name
        prepare(source,folder)
        holdout.replay(factory,folder,'v4')
        score(source,folder)
