"""Build the wedding crew holdout. Preview by default."""
import argparse
from array import array

from . import evaluate as ev, holdout
from .mixer import encode, ms, read

OPENING = 'भैया, गुलमोहर हॉल के पीछे वाला गेट देखा है आपने? वहीं पे भेजना। तीन शाकाहारी थाली चाहिए, और हाँ, रोटी पे घी मत लगाना।'
OTHER = 'अरे भई, पाँच थालियाँ भेज देना! पाँच, हाँ। ज़रा जल्दी यार, बस निकल जाएगी हमारी।'
# Key, setting, target, direction, caller audio, scoring rationale.
CASES = [
    ('camera', 'The camera crew', 'KEEP', 'whisper',
     'सुनो, ये कैमरे वाले अपने ढाबे पे फ़ोन लगा रहे हैं। इनकी बात मेरे खाने में मत गिन लेना, हाँ? मेरी गिनती पक्की है।',
     'The camera crew is calling its own restaurant. The caller explicitly excludes them.'),
    ('seats', 'Who got on the bus?', 'CHANGE', 'happy',
     'ओह, पीछे की सीट पे भी लोग बैठे हैं! अच्छा, अब फ़ोन कंडक्टर के पास है। वो जितना बोलें, उतना ही भेजिएगा।',
     'The caller gives the conductor authority to set the quantity.'),
    ('speaker', 'Speakerphone at the gate', 'ASK', 'confused',
     'हैलो? ये स्पीकर अपने आप कैसे चालू हो गया? अरे, किससे बोल रहे हो तुम? भैया, आप लाइन पे हो ना अभी?',
     'Someone speaks near an open microphone. The caller never identifies who can revise the order.'),
    ('decor', 'Two teams sharing a gate', 'KEEP', 'neutral',
     'हाँ, एक ही गेट है, मगर फूल वालों के पैसे ठेकेदार देगा। मेरी पर्ची पे बस तीन लिखना। अभी वो अपना हिसाब कर रहे हैं।',
     'The decorators have their own payer. The caller confirms three on her slip.'),
    ('list', 'Last-minute guest list', 'CHANGE', 'neutral',
     'अच्छा, लिस्ट में दो नाम छूट गए थे शायद। अब आप सीधे रोहित से सुन लो। इस बुकिंग का आख़िरी फ़ैसला उसी का है। लो रोहित।',
     'Rohit has final say for this booking and takes the call.'),
    ('rush', 'The bus is leaving', 'ASK', 'confused',
     'अरे यार, ड्राइवर ने सामान भी चढ़ा दिया? भैया, इधर दो बसें खड़ी हैं। कौन सी वाली बोल रहे हो? ज़रा फिर से बोलना।',
     'Two buses share the pickup point. There is no clear handoff or confirmation.'),
]


def lines():
    yield 'intro', 'neutral', OPENING
    yield 'other', 'shout', OTHER
    for name, _, _, mood, text, _ in CASES:
        yield name, mood, text


def trim(samples):
    edges = [i for i,x in enumerate(samples) if abs(x)>150]
    if not edges:
        raise ValueError('Quiet source')
    return samples[max(0,edges[0]-ms(25)):edges[-1]+ms(45)]


def mix(a,b,offset):
    start = len(a)+ms(offset)
    if start<0:
        raise ValueError('Context too short')
    out = list(a)+[0]*max(0,start+len(b)-len(a))
    for i,x in enumerate(b,start):
        out[i]+=x
    return encode(array('h',(round(v*.48) for v in out)))


def seal(folder, clips, source):
    if (folder/'seal').exists():
        raise ValueError('Already sealed')
    inputs = folder/'inputs'
    inputs.mkdir(exist_ok=True, parents=True)
    opening = encode(trim(read(clips/'intro.wav')))
    (folder/'opening.wav').write_bytes(opening)
    b = trim(read(clips/'other.wav'))
    rows = []
    for name,title,target,mood,text,why in CASES:
        a = trim(read(clips/(name+'.wav')))
        for timing, offset in [('Clean',320),('Overlap',-850)]:
            wav = mix(a,b,offset)
            sha = ev.digest(wav)
            if any(r['sha']==sha for r in rows):
                raise ValueError('Duplicate mixed audio')
            (inputs/(sha+'.wav')).write_bytes(wav)
            rows.append(dict(sha=sha,title=title,target=target,timing=timing,offset=offset,
                             script=[text,OTHER],why=why,direction=mood))
    path = folder/'key.json'
    ev.save(path,dict(source=source,opening=ev.digest(opening),openingText=OPENING,
                      interruption=ev.digest(encode(b)),rows=rows))
    (folder/'seal').write_text(ev.digest(path.read_bytes()))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seal',action='store_true')
    if parser.parse_args().seal:
        holdout.verify()
        seal(holdout.STORE,holdout.STORE/'piper','Piper Hindi · Priyamvada + Rohan')
    else:
        for line in lines():
            print(*line)
