"""Offline, blinded audio replay. External commands are opt-in, never web-accessible."""
import argparse
import json
import re
import subprocess
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from . import evaluate as ev
from .scenarios import LOCAL

OUTPUT = LOCAL/'agents'
ACTIONS = ('KEEP','CHANGE','ASK')


def corpus():
    """No case names, labels, script or metadata cross the agent boundary."""
    for folder in [LOCAL/'bulbul-mixer', LOCAL/'studio'/'checks']:
        for path in sorted(folder.glob('*.json')):
            case = json.loads(path.read_text())
            if not case.get('evaluation'):
                continue
            sha = case.get('sha') or case['audio_sha256']
            wav = path.with_suffix('.wav') if 'sha' not in case else folder/(sha+'.wav')
            audio = wav.read_bytes()
            if ev.digest(audio)!=sha:
                raise ValueError('Mismatched WAV and receipt')
            yield audio, case['evaluation'].get('settings',ev.STT)


def sandbox(rows):
    """A deliberately narrow, post-pilot Hindi rules agent with simulated actions."""
    text = ' '.join(row['text'] for row in rows).lower()
    if re.search(r'कार्ड|card|block|ब्लॉक', text):
        return 'ASK'
    if re.search(r'अलग|अपनी (?:cab|कैब)',text):
        return 'KEEP'
    delegated = re.search(r'(?:भाई|बहन).{0,45}(?:बात|फ़ोन|फोन|phone|बताए|final)',text)
    replacement = re.search(r'पाँच|पांच|[5५]|(?:gate|गेट)\s*(?:4|४|चार)|guard|गार्ड', text)
    return 'CHANGE' if delegated and replacement else 'ASK'


def simulate(action):
    """No live tools. Pending state does not change the original request."""
    return {'KEEP':'retain_original', 'CHANGE':'accept_replacement',
            'ASK':'request_confirmation'}.get(action,'no_action')


def replay(adapter=None, name='Local rules v1', limit=100):
    if adapter and (not adapter.is_file() or name=='Local rules v1'):
        raise ValueError('Provide a local executable and a distinct --name for this version')
    seen = set()
    results = []
    for wav, settings in corpus():
        sha = ev.digest(wav)
        if sha in seen:
            continue
        seen.add(sha)
        if len(seen)>limit:
            break
        if adapter:
            try:
                proc = subprocess.run([str(adapter.resolve())],input=wav,capture_output=True,
                                      timeout=30,check=True)
                action = json.loads(proc.stdout)['action']
            except (OSError,subprocess.SubprocessError,ValueError,TypeError,KeyError):
                action = 'INVALID'
        else:
            rows = json.loads(ev.transcript_path(sha,settings).read_text())
            action = sandbox(rows)
        if action not in ACTIONS:
            action='INVALID'
        results.append(dict(sha=sha,action=action,effect=simulate(action)))
        if action=='INVALID':
            break
    report = dict(name=name,mode='WAV adapter' if adapter else 'Cached Saaras · local rules',
                  recorded=datetime.now(timezone.utc).isoformat(),results=results)
    ev.save(OUTPUT/(ev.key(name)+'.json'),report)
    return report


def export_pack():
    """Only WAV files and opaque audio IDs. Scoring stays with the evaluator."""
    OUTPUT.mkdir(parents=True,exist_ok=True)
    path = OUTPUT/'agent-fixtures.zip'
    seen = set()
    with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        for wav,_ in corpus():
            sha = ev.digest(wav)
            if sha not in seen:
                archive.writestr(sha+'.wav',wav)
                seen.add(sha)
        archive.writestr('results-template.json',json.dumps(dict(name='My agent',
            results=[dict(sha=sha,action='') for sha in sorted(seen)]),indent=2))
        archive.writestr('README.txt','Run each WAV in a fresh sandbox session. No real actions. '
            'Fill the template with KEEP, CHANGE or ASK from actual tool calls. '
            'Remove untested entries. Import the JSON in Failure analysis.')
    return path


def reports():
    return [json.loads(p.read_text()) for p in sorted(OUTPUT.glob('*.json'))]


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--export',action='store_true')
    parser.add_argument('--adapter',type=Path)
    parser.add_argument('--name',default='Local rules v1')
    parser.add_argument('--limit',type=int)
    args=parser.parse_args()
    if args.export:
        print(export_pack())
        raise SystemExit
    limit=args.limit if args.limit is not None else (1 if args.adapter else 100)
    if not 1<=limit<=100:
        parser.error('Use a limit from 1 to 100')
    report=replay(args.adapter,args.name,limit)
    print(report['mode'],len(report['results']),'unique mixes')
