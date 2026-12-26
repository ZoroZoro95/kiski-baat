"""Evaluate only locally rendered scenes, without sending the target to the judge."""
import base64
import json
import math
import struct

from . import evaluate as ev, studio
from .mixer import encode


def mix(item, at):
    def stem(s):
        return struct.unpack('<%dh' % s['length'], base64.b64decode(s['audio'])[44:])
    a, b = stem(item['a']), stem(item['b'])
    if type(at) is not int or not 0 <= at <= len(a)+32000:
        raise ValueError('Start outside the timeline.')
    n = max(len(a), at+len(b))
    if n > 20*16000:
        raise ValueError('Evaluation is limited to 20 seconds per mix.')
    pcm = list(a)+[0]*(n-len(a))
    for i, sample in enumerate(b, at):
        pcm[i] += sample
    # Match Math.round, including negative half samples.
    return encode([math.floor(x*.45+.5) for x in pcm])


def record_id(item, at):
    return ev.key([ev.CUSTOM, ev.STT, item['draft'], at,
                   item['a']['audio'],item['b']['audio']])


def inspect(item, at, expected_sha=None):
    raw = mix(item, at)
    sha = ev.digest(raw)
    if expected_sha is not None and expected_sha != sha:
        raise ValueError('Audio changed. Reload the studio before evaluating.')
    folder = studio.STORE/'checks'
    path = folder/(record_id(item, at)+'.json')
    if path.exists():
        return json.loads(path.read_text())
    from sarvamai import SarvamAI
    client = SarvamAI(api_subscription_key=studio.bulbul.api_key(studio.ROOT/'.env'),timeout=90)
    studio.reserve('checks',path.stem)
    wav = folder/(sha+'.wav')
    wav.write_bytes(raw)
    ev.transcribe(client, [(wav,sha)])
    rows = json.loads(ev.transcript_path(sha).read_text())
    d = item['draft']
    original = [dict(speaker=s,text=d[k]) for s,k in zip('AAB',('open','context','interrupt'))]
    def judge(lines):
        return {p:ev.decide(client,lines,p,ev.CUSTOM) for p in ev.CUSTOM}
    result = dict(stt=ev.STT['model'], model='sarvam-105b', turns=rows,
                  observed=judge(rows), reference=judge(original))
    record = dict(scene=ev.key(d), at=at, sha=sha, evaluation=result,
                  version=ev.key([ev.CUSTOM,ev.STT]))
    ev.save(path,record)
    return record


def records():
    return [r for p in (studio.STORE/'checks').glob('*.json')
            if (r:=json.loads(p.read_text()))['version']==ev.key([ev.CUSTOM,ev.STT])]


def check_request(data):
    item = next((s for s in studio.library() if ev.key(s['draft'])==data['scene']),None)
    if not item:
        raise ValueError('Select a saved custom scene.')
    return inspect(item,data['at'],studio.field(data['sha'],64))
