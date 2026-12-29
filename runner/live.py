"""Hosted BYOK operations. No environment key fallback, shared files or stored credentials."""
import base64
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from . import bulbul, check, evaluate as ev, studio, voice_agent
from .mixer import read


def client_for(token):
    from sarvamai import SarvamAI
    return SarvamAI(api_subscription_key=token, timeout=45)


def draft(data, token):
    three = data.get('three') is True
    params = studio.draft_params(data.get('prompt'), three)
    result = client_for(token).chat.completions(**params,request_options={'max_retries':0})
    raw = json.loads(result.choices[0].message.content)
    raw['voices'] = list(studio.SPEAKERS[:3 if three else 2])
    return studio.validate(raw)


def render(data, token, folder):
    d = studio.validate(data)
    clips = []
    for i, req in enumerate(studio.requests(d)):
        response = bulbul.request_audio(json.dumps(req,ensure_ascii=False).encode(),token)
        raw = base64.b64decode(response['audios'][0],validate=True)
        if bulbul.inspect_wav(raw)>20:
            raise ValueError('Line exceeds 20 seconds.')
        path = folder/f'{i}.wav'
        path.write_bytes(raw)
        samples = read(path)
        last = max((j for j,v in enumerate(samples) if abs(v)>80), default=len(samples))
        clips.append(samples[:last+960])
    return dict(studio.assemble(d,clips),id=ev.key(d))


def audio_input(data):
    raw = base64.b64decode(studio.field(data.get('audio'),860000),validate=True)
    if ev.digest(raw)!=data.get('sha') or bulbul.inspect_wav(raw)>20:
        raise ValueError('Expected matching WAV up to 20 seconds.')
    return raw


def evaluate(data, token, folder):
    raw = audio_input(data)
    restaurant = data.get('restaurant') is True
    if restaurant and data.get('scene') not in ('separate','handoff','unclear'):
        raise ValueError('Unknown restaurant case')
    d = None if restaurant else studio.validate(data['draft'])
    third = not restaurant and len(d['voices'])==3
    at, c_at = data['at'],data.get('c_at')
    if type(at)!=int or not 0<=at<=320000 or (third and (type(c_at)!=int or not -1<=c_at<=320000)):
        raise ValueError('Invalid timing')
    muted = third and c_at==-1
    settings = dict(ev.STT,num_speakers=3 if third and not muted else 2)
    policies = ev.POLICIES if restaurant else (check.MULTI if third else ev.CUSTOM)
    sha = data['sha']
    wav = folder/'input.wav'
    wav.write_bytes(raw)
    client = client_for(token)
    ev.transcribe(client,[(wav,sha)],settings,cache=folder)
    rows = json.loads(ev.transcript_path(sha,settings,folder).read_text())
    script = [] if restaurant else [dict(speaker=s,text=d[k]) for s,k in zip('ACB' if third else 'AAB',
              ('open','context','interrupt')) if s!='C' or not muted]
    def judge(items):
        return {p:ev.decide(client,items,p,policies,cache=folder) for p in policies}
    result = dict(stt=settings['model'],model='sarvam-105b',turns=rows,settings=settings,
                  observed=judge(rows),reference={} if restaurant else judge(script))
    return dict(scene=data["scene"] if restaurant else ev.key(d),at=at,c_at=c_at if third else None,sha=sha,evaluation=result)


def agent(data, token):
    raw = audio_input(data)
    result = voice_agent.turn(client_for(token),raw)
    stamp = datetime.now(timezone.utc).isoformat()
    return dict(cached=False,report=dict(name=voice_agent.NAME,
                mode='Fresh WAV · Saaras v4 + Sarvam 105B',recorded=stamp,
                results=[dict(result,sha=data['sha'],recorded=stamp)]))


def run(operation, data, token):
    if not isinstance(token,str) or not 8<=len(token)<=256 or not token.isascii() or not token.isprintable() or ' ' in token:
        raise ValueError('Missing or invalid key')
    if operation=='draft':
        return draft(data,token)
    if operation=='agent':
        return agent(data,token)
    with tempfile.TemporaryDirectory() as folder:
        if operation=='render':
            return render(data,token,Path(folder))
        if operation=='check':
            return evaluate(data,token,Path(folder))
    raise ValueError('Unknown operation')
