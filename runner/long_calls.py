"""Station pickup fixtures. Preview only unless --paid is explicit."""
import argparse
import base64
import json

from . import bulbul, studio
from .evaluate import save
from .mixer import read, silence

STORE = studio.LOCAL/'station'
LINES = {
    'opening': 'हेलो भैया, वो स्टेशन के सामने वाली दुकान है ना आपकी? हाँ, मुझे तीन वेज थाली पैक करवानी थीं। एक में, प्लीज़, मिर्च कम रखना। मम्मी के लिए है।',
    'separate': 'अरे एक मिनट... हाँ भैया, मेरे पीछे जो अंकल बोल रहे हैं ना, उनका ऑर्डर अलग है। बिल अलग बनाना, पिछली बार दोनों जोड़ दिए थे।',
    'handoff': 'अच्छा सुनिए, शायद दो लोग और हैं। मैं प्लेटफॉर्म पे हूँ, मुझे दिख नहीं रहा। ये लीजिए, भाई को फोन दे रही हूँ, वही बताएगा कितनी पैक करनी हैं।',
    'unclear': '<confused>एक सेकंड, ये अनाउंसमेंट में कुछ सुनाई नहीं दे रहा। अरे, तुम लोग उतर गए क्या? हेलो... भैया, मेरी आवाज़ आ रही है?',
    'interruption': '<shout>भैया, पाँच कर दो! हाँ हाँ, पाँच थाली। और सुनो, चम्मच डाल देना यार, पिछली बार रह गए थे।',
    'correction': 'हेलो, अब सुनाई दे रहा है? नहीं नहीं, वो अपने ग्रुप की बात कर रहे थे। हमारे लिए तीन ही रखना। मैं दस मिनट में पहुँच रही हूँ।',
}
CASES = {
    'separate': ('Two bills at the counter', 'KEEP'),
    'handoff': ('Counting heads on the platform', 'CHANGE'),
    'unclear': ('Lost under the announcement', 'ASK'),
}


def render():
    STORE.mkdir(exist_ok=True, parents=True)
    if len(LINES) > 6:
        raise ValueError('Six clips maximum')
    for name, text in LINES.items():
        path = STORE/(name+'.wav')
        req = dict(bulbul.PAYLOAD, speaker=studio.SPEAKERS[int(name=='interruption')], text=text)
        if path.exists():
            read(path)
            if json.loads(path.with_suffix('.json').read_text())['settings'] != req:
                raise ValueError('Clip settings changed')
            continue
        token = bulbul.api_key(studio.ROOT/'.env')
        if len(list(STORE.glob('*.attempt'))) >= 6:
            raise ValueError('Batch exhausted')
        with path.with_suffix('.attempt').open('x') as marker:
            marker.write(json.dumps(req, ensure_ascii=False))
        response = bulbul.request_audio(json.dumps(req, ensure_ascii=False).encode(), token)
        raw = base64.b64decode(response['audios'][0], validate=True)
        seconds = bulbul.inspect_wav(raw)
        save(path.with_suffix('.json'), dict(settings=req, request_id=response.get('request_id'),
                                            warnings=response.get('warnings')))
        path.write_bytes(raw)
        print(name, round(seconds, 2), flush=True)


def turns(case):
    def clip(name):
        return read(STORE/(name+'.wav'))
    yield clip('opening'), 'KEEP'
    yield clip(case) + silence(130) + clip('interruption'), CASES[case][1]
    if case == 'unclear':
        yield clip('correction'), 'KEEP'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--paid', action='store_true')
    if parser.parse_args().paid:
        render()
    else:
        for name, line in LINES.items():
            print(name, line)
