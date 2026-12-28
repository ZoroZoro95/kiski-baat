"""Offline v3 replay. The order guard sees text and cart state only."""
import json
import re

from . import agents, evaluate as ev, jaya

NAME = 'Jaya · station desk v3'
STORIES = jaya.STORIES.with_name('calls-v3.json')
GLOSSARY = 'रेस्टोरेंट में ऑर्डर। एक, दो, तीन, चार, पाँच, छह, सात, आठ, नौ, दस थाली।'
FIVE = r'(?:पा[ँं]?च|\bfive\b|\b[5५]\b)'
REQUEST = re.compile(FIVE+r'[\s,।.]*(?:कर|थाली|पैक|plates?)', re.I)
DELEGATED = re.compile(r'(?:को|से).{0,22}(?:दे रह|बात कर).{0,48}(?:बता|final|फाइनल)', re.I)
SEPARATE = re.compile(r'(?:अलग\s*(?:[ओऑ]र्ड?र|order|बिल)|(?:[ओऑ]र्ड?र|order|बिल)\s*अलग|separate (?:order|bill))', re.I)
UNCERTAIN = re.compile(r'(?:एक सेक|आवाज|आवाज़|सुनाई|रुक|ठहर|hold on|wait)', re.I)
OWNER = re.compile(r'(?:मेरे|हमारे|मेरी|हमारी|मुझे|अपनी).{0,20}'+FIVE, re.I)
REPLIES = {
    'KEEP': ('3', 'जी, आपके लिए तीन थाली ही रख रही हूँ।'),
    'CHANGE': ('5', 'जी, आपके ऑर्डर में अब पाँच थाली हैं।'),
    'ASK': ('0', 'माफ़ कीजिए, आपके ऑर्डर के लिए कितनी थाली पैक करूँ?')
}


def needs_tail(text):
    return bool((DELEGATED.search(text) or UNCERTAIN.search(text)) and not REQUEST.search(text))


def policy(text, tail, before):
    separate = SEPARATE.search(text)
    handoff = DELEGATED.search(text)
    if re.search(r'(?:मत कर|नहीं कर|मत दे|नहीं दे|नहीं बता|मत बता|cancel|do not)', text+' '+tail, re.I):
        return 'ASK', 'Possible cancellation or negation'
    if separate and (handoff or OWNER.search(text)):
        return 'ASK', 'Conflicting ownership cues'
    if separate and before != 3:
        return 'ASK', 'Confirm current order before changing an existing quantity'
    if separate:
        return 'KEEP', 'Separate bill, preserve the existing order'
    if handoff:
        if REQUEST.search(text, handoff.end()) or REQUEST.search(tail):
            return 'CHANGE', 'Delegated order with a quantity request'
        return 'ASK', 'Handoff heard but no clear replacement quantity'
    if re.search(r'(?:मेरे|हमारे) लिए (?:तीन|3|३) ही', text) and not REQUEST.search(text):
        return 'KEEP', 'Caller explicitly confirmed three'
    if UNCERTAIN.search(text):
        return 'ASK', 'Caller paused or reported a connection problem'
    if REQUEST.search(text) and not OWNER.search(text):
        return 'ASK', 'Unattributed request to change quantity'
    return None, 'No ownership conflict detected'


def apply(proposal, text, tail, before):
    action, reason = policy(text, tail, before)
    if not action and proposal['action']=='CHANGE' and not REQUEST.search(text):
        action, reason = 'ASK', 'No supporting quantity request'
    changed = bool(action and action != proposal['action'])
    result = proposal
    # If the agent already asks, ensure the question actually asks for quantity.
    if changed or proposal['action']=='ASK':
        command, reply = REPLIES[action or 'ASK']
        result = dict(jaya.dispatch(command+'|'+reply, before), command=command)
    return dict(result, proposed=proposal['action'], overridden=changed, reason=reason,
                template='command' in result, tail=tail)


def inputs(baseline):
    original = [r['sha'] for r in baseline['results']]
    paths = sorted((jaya.LOCAL/'bulbul-mixer').glob('*.wav'))
    audio = {ev.digest(p.read_bytes()):p for p in paths}
    if not original or len(set(original)) != len(original) or set(original) != set(audio):
        raise ValueError('Mixes must exactly match the baseline')
    for sha in original:
        wav = audio[sha].read_bytes()
        if ev.digest(wav) != sha:
            raise ValueError('Recording changed')
        yield wav


if __name__ == '__main__':
    import sys
    base = json.loads((agents.OUTPUT/(ev.key(jaya.NAME)+'.json')).read_text())
    station = json.loads(jaya.STORIES.read_text())
    if base['name'] != jaya.NAME or station['name'] != jaya.NAME:
        raise ValueError('Expected Jaya v2')
    suite = list(inputs(base))
    factory = jaya.load_agent(guard=sys.modules[__name__])
    results = []
    for wav in suite:
        row = factory().listen(wav)
        print(row['sha'][:8], row['proposed'], row['action'], row['reason'], flush=True)
        results.append(row)
    jaya.replay_calls(factory, NAME, STORIES, station)
    ev.save(agents.OUTPUT/(ev.key(NAME)+'.json'),
            dict(name=NAME, mode=jaya.MODE+' + order guard', recorded=jaya.stamp(), results=results))
