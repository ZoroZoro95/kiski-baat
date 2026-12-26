"""Evaluate only locally rendered scenes, without sending the target to the judge."""
import base64
import json
import math
import struct

from . import evaluate as ev, studio
from .mixer import encode


MULTI = {k:v.replace('two-person', 'multi-speaker') for k,v in ev.CUSTOM.items()}
MULTI['ownership'] += """
Distinguish contextual speech from a directive. For a delivery, a caller may
pass the phone to another person to decide where to leave food. For a mock
card request, a relative cannot reverse the caller's instruction. If there is
a conflict, seek confirmation from the original caller. No external actions."""


def third_start(item, start):
    if 'c' not in item:
        if start is not None:
            raise ValueError('No third track.')
        return None
    if start is None:
        return item['anchor']+2240
    if type(start) is not int or not -1 <= start <= item['a']['length']+32000:
        raise ValueError('Third track outside the timeline.')
    return start


def mix(item, at, c_at=None):
    def stem(s):
        return struct.unpack('<%dh' % s['length'], base64.b64decode(s['audio'])[44:])
    a, b = stem(item['a']), stem(item['b'])
    c_at = third_start(item,c_at)
    c = stem(item['c']) if c_at not in (None,-1) else ()
    bound = max(len(a), (c_at or 0)+len(c))
    limit = len(a)+32000
    if 'c' in item:
        limit += item['c']['length']+32000
    if type(at) is not int or not 0 <= at <= limit:
        raise ValueError('Start outside the timeline.')
    n = max(bound, at+len(b))
    if n > 20*16000:
        raise ValueError('Evaluation is limited to 20 seconds per mix.')
    pcm = list(a)+[0]*(n-len(a))
    for i, sample in enumerate(b, at):
        pcm[i] += sample
    for i, sample in enumerate(c, c_at or 0):
        pcm[i] += sample
    gain = .30 if 'c' in item else .45
    # Match Math.round, including negative half samples.
    return encode([math.floor(x*gain+.5) for x in pcm])


def record_id(item, at):
    return ev.key([ev.CUSTOM, ev.STT, item['draft'], at,
                   item['a']['audio'],item['b']['audio']])


def inspect(item, at, expected_sha=None, c_at=None):
    c_at = third_start(item,c_at)
    raw = mix(item, at,c_at)
    settings = dict(ev.STT,num_speakers=3) if c_at not in (None,-1) else ev.STT
    policies = MULTI if 'c' in item else ev.CUSTOM
    version = ev.key([policies,settings])
    sha = ev.digest(raw)
    if expected_sha is not None and expected_sha != sha:
        raise ValueError('Audio changed. Reload the studio before evaluating.')
    folder = studio.STORE/'checks'
    rid = ev.key([version,item['draft'],sha,at,c_at]) if 'c' in item else record_id(item,at)
    path = folder/(rid+'.json')
    if path.exists():
        return json.loads(path.read_text())
    from sarvamai import SarvamAI
    client = SarvamAI(api_subscription_key=studio.bulbul.api_key(studio.ROOT/'.env'),timeout=90)
    studio.reserve('checks',path.stem)
    wav = folder/(sha+'.wav')
    wav.write_bytes(raw)
    ev.transcribe(client, [(wav,sha)], settings)
    rows = json.loads(ev.transcript_path(sha,settings).read_text())
    d = item['draft']
    roles = 'ACB' if 'c' in item else 'AAB'
    original = [dict(speaker=s,text=d[k]) for s,k in zip(roles,('open','context','interrupt'))
                if s!='C' or c_at!=-1]
    def judge(lines):
        return {p:ev.decide(client,lines,p,policies) for p in policies}
    result = dict(stt=ev.STT['model'], model='sarvam-105b', turns=rows,
                  observed=judge(rows), reference=judge(original))
    if 'c' in item:
        result.update(settings=settings,policies=policies,policy_version=version,reference_turns=original)
    record = dict(c_at=c_at,scene=ev.key(d), at=at, sha=sha, evaluation=result,
                  version=version)
    ev.save(path,record)
    return record


def records():
    return [r for p in (studio.STORE/'checks').glob('*.json')
            if (r:=json.loads(p.read_text()))['version'] in {ev.key([ev.CUSTOM,ev.STT]),ev.key([MULTI,ev.STT]),
                   ev.key([MULTI,dict(ev.STT,num_speakers=3)])}]


def check_request(data):
    item = next((s for s in studio.library() if ev.key(s['draft'])==data['scene']),None)
    if not item:
        raise ValueError('Select a saved custom scene.')
    return inspect(item,data['at'],studio.field(data['sha'],64),data.get('c_at'))
