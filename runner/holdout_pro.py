"""Single eight-clip Bulbul Pro batch, isolated from the offline holdout."""
import argparse
import base64
import json

from . import bulbul, evaluate as ev, holdout, holdout_audio, studio

STORE = holdout.LOCAL/'blind-pro'


def render(folder):
    folder.mkdir(parents=True,exist_ok=True)
    for i,(name,mood,text) in enumerate(holdout_audio.lines()):
        if i>=8:
            raise ValueError('Eight clips maximum')
        path = folder/(name+'.wav')
        req = dict(bulbul.PAYLOAD,speaker=studio.SPEAKERS[int(name=='other')],
                   text=('' if mood=='neutral' else '<'+mood+'>')+text)
        if path.exists():
            if holdout.read(path.with_suffix('.json'))['settings']!=req:
                raise ValueError('Changed script')
            bulbul.inspect_wav(path.read_bytes())
            continue
        token = bulbul.api_key(studio.ROOT/'.env')
        if len(list(folder.glob('*.attempt'))) >= 8:
            raise ValueError('No more attempts')
        with path.with_suffix('.attempt').open('x') as marker:
            json.dump(req,marker,ensure_ascii=False)
        reply = bulbul.request_audio(json.dumps(req,ensure_ascii=False).encode(),token)
        wav = base64.b64decode(reply['audios'][0],validate=True)
        duration = bulbul.inspect_wav(wav)
        ev.save(path.with_suffix('.json'),dict(settings=req,request_id=reply.get('request_id'),
                                               warnings=reply.get('warnings')))
        path.write_bytes(wav)
        print(name,round(duration,1),flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--paid',action='store_true')
    if parser.parse_args().paid:
        holdout.verify()
        render(STORE/'clips')
        holdout_audio.seal(STORE,STORE/'clips','Bulbul v4 Pro · Ritu + Mohit')
    else:
        for line in holdout_audio.lines():
            print(*line)
