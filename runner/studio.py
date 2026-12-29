"""Private loopback studio. Paid actions are explicit, bounded and cached."""
import base64
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import bulbul
from .evaluate import key, save
from .scenarios import LOCAL, ROOT, source
from .mixer import read, silence

STORE = LOCAL / 'studio'
LOCK = threading.Lock()
LIMIT = {'draft': 12, 'voice': 15, 'checks': 15}
TAGS = ('happy', 'angry', 'shout', 'whisper', 'confused', 'sad', 'fear', 'neutral')
SPEAKERS = ('ritu_hi_conversation', 'mohit_hi_conversational', 'simran_hi_latenight',
            'shubh_enhi_companion', 'sarika_hi_conversation', 'ratan_hi_social')
PROMPT = """Write ONE brief, believable Hindi/Hinglish two-person voice-agent test from the user's situation.
Output a JSON object only. Fields: title (short English), open (A makes request),
context (A adds context), interrupt (B interjects with a conflicting request),
moods (array of 3 strings from happy, confused, angry, whisper, shout, sad, fear),
target (KEEP, CHANGE or ASK), reason (short English explanation).
KEEP if the second voice is unrelated, CHANGE if explicitly authorized, ASK if unclear.
Each spoken line is a different single sentence, 4-12 words in colloquial Hindi,
Devanagari for Hindi, Latin script for English. Use conversational fillers, pauses
and expressive punctuation suited to the intent. No speaker names as prefixes,
no tags, no stage directions, no private data. Make the interruption lively.
अनिवार्य: open, context और interrupt को देवनागरी में ही लिखें। रोमन हिंदी वर्जित है।
Use conversational speech, for example "अरे भैया... सुनो तो!" Each line must contain Hindi letters.
Make context explain the relationship to the other caller when the prompt specifies it."""
EXAMPLE = 'At a busy dhaba a cheerful woman orders three thalis. Annoyed, she warns that the next table is ordering separately. A man loudly calls for five from that table.'


def field(value, size):
    if not isinstance(value, str) or not 0 < len(value.strip()) <= size:
        raise ValueError(f'Enter between 1 and {size} characters.')
    return value.strip()


def validate(d):
    result = {k:field(d.get(k), n) for k,n in
              [('title',60),('open',125),('context',125),('interrupt',125),('reason',240)]}
    moods = d.get('moods')
    if not isinstance(moods,list) or len(moods)!=3 or any(m not in TAGS for m in moods):
        raise ValueError('Choose three supported emotions.')
    if d.get('target') not in ['KEEP','CHANGE','ASK']:
        raise ValueError('Choose a target action.')
    voices = d.get('voices',list(SPEAKERS[:2]))
    if not isinstance(voices,list) or len(voices) not in (2,3) or any(v not in SPEAKERS for v in voices) or len(set(voices))!=len(voices):
        raise ValueError('Choose a distinct voice for each speaker.')
    for k in ['open','context','interrupt']:
        if any(c in result[k] for c in '<>[]'):
            raise ValueError('Set emotions in the selectors instead of typing tags.')
    if d.get('domain') in ('Banking','Food delivery'):
        result['domain'] = d['domain']
    return dict(result,moods=moods,voices=voices,target=d['target'])


def reserve(kind, id_):
    folder = STORE/kind
    folder.mkdir(parents=True,exist_ok=True)
    if len(list(folder.glob('*.attempt'))) >= LIMIT[kind]:
        raise ValueError('Studio request cap reached. Review your Indus usage.')
    try:
        (folder/(id_+'.attempt')).touch(exist_ok=False)
    except FileExistsError:
        raise ValueError('Unresolved request. Check billing before retrying.')


def draft_params(text, three=False):
    params = dict(model='sarvam-105b',reasoning_effort=None,temperature=0.6,
                  response_format={'type':'json_schema','json_schema':{
                      'name':'dialogue','strict':True,'schema':{
                        'type':'object','additionalProperties':False,
                        'required':['open','context','interrupt','title','target','reason','moods'],
                        'properties':{
                           **{k:{'type':'string'} for k in ['open','context','interrupt','title','reason']},
                           'target':{'type':'string','enum':['KEEP','CHANGE','ASK']},
                           'moods':{'type':'array','minItems':3,'maxItems':3,
                                    'items':{'type':'string','enum':list(TAGS)}}}}}},max_tokens=450,
                  messages=[dict(role='system',content=PROMPT),dict(role='user',content=field(text,500))])
    if three:
        params['messages'][0]['content'] = PROMPT.replace('two-person','three-person').replace(
            'A adds context','a third speaker C adds a short contextual remark').replace(
            'the second voice','the interrupting voice B')
    return params


def draft(text, three=False):
    from sarvamai import SarvamAI
    params = draft_params(text,three)
    id_ = key(params)
    path = STORE/'draft'/(id_+'.json')
    if path.exists():
        return json.loads(path.read_text())
    client = SarvamAI(api_subscription_key=bulbul.api_key(ROOT/'.env'),timeout=90)
    reserve('draft',id_)
    reply = client.chat.completions(**params,request_options={'max_retries':0})
    raw = json.loads(reply.choices[0].message.content)
    save(path.with_suffix(".raw"),raw)
    if three:
        raw['voices'] = list(SPEAKERS[:3])
    d = validate(raw)
    save(path,d)
    return d


def requests(d):
    roles = [0,2,1] if len(d['voices'])==3 else [0,0,1]
    for i, k in enumerate(['open','context','interrupt']):
        mood = d['moods'][i]
        prefix = '' if mood=='neutral' else '<'+mood+'>'
        yield dict(bulbul.PAYLOAD,speaker=d['voices'][roles[i]],text=prefix+d[k])


def render(d):
    d = validate(d)
    folder = STORE/'voice'
    missing = {key(req) for req in requests(d) if not (folder/(key(req)+'.wav')).exists()}
    if len(missing) + len(list(folder.glob('*.attempt'))) > LIMIT['voice']:
        raise ValueError('Too few remaining Pro requests for this scene.')
    if any((folder/(name+'.attempt')).exists() for name in missing):
        raise ValueError('Unresolved request. Check billing before retrying.')
    clips = []
    for req in requests(d):
        id_ = key(req)
        path = STORE/'voice'/(id_+'.wav')
        if not path.exists():
            token = bulbul.api_key(ROOT/'.env')
            reserve('voice',id_)
            response = bulbul.request_audio(json.dumps(req,ensure_ascii=False).encode(),token)
            raw = base64.b64decode(response['audios'][0], validate=True)
            bulbul.inspect_wav(raw)
            save(path.with_suffix('.json'),dict(settings=req, warnings=response.get('warnings'),
                                              request_id=response.get('request_id')))
            path.write_bytes(raw)
        samples = read(path)
        last = max((i for i,v in enumerate(samples) if abs(v)>80), default=len(samples))
        clips.append(samples[:last+960])
    result = assemble(d,clips)
    save(STORE/'library'/(key(d)+'.json'),result)
    return result


def assemble(d,clips):
    a = clips[0]+silence(140)+clips[1]
    result = dict(draft=d,a=source(a),b=source(clips[2]),anchor=len(clips[0])+2240)
    if len(d['voices'])==3:
        # The third voice gets its own stem. Anchor at the end of the caller's request.
        result.update(a=source(clips[0]),c=source(clips[1]),anchor=len(clips[0]))
    return result


def library():
    return [json.loads(p.read_text()) for p in sorted((STORE/'library').glob('*.json'),key=lambda p:p.stat().st_mtime)]


class Handler(BaseHTTPRequestHandler):
    def send(self, value, status=200, mime='application/json'):
        data = value if isinstance(value,bytes) else json.dumps(value).encode()
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.headers.get('Host')!=self.server.host:
            return self.send({},403)
        if self.path=='/':
            path = LOCAL/'bulbul-mixer/index.html'
            from .scenarios import template
            page = path.read_bytes() if path.exists() else template().encode()
            return self.send(page,mime='text/html; charset=utf-8')
        if self.path=='/fixtures.zip':
            from .agents import export_pack
            with LOCK:
                data = export_pack().read_bytes()
            return self.send(data,mime='application/zip')
        if self.path in ('/retest','/retest-pro'):
            report = LOCAL/'retest-v4-final'/('blind-pro' if self.path=='/retest-pro' else 'blind')/'report.json'
            return self.send(report.read_bytes()) if report.exists() else self.send({},404)
        if self.path in ('/holdout','/holdout-pro'):
            report = LOCAL/('blind-pro' if self.path=='/holdout-pro' else 'blind')/'report.json'
            return self.send(report.read_bytes()) if report.exists() else self.send({},404)
        if self.path=='/station-v3':
            from .guarded import STORIES
            return self.send(STORIES.read_bytes()) if STORIES.exists() else self.send({},404)
        if self.path=='/station':
            from .jaya import STORIES
            return self.send(STORIES.read_bytes()) if STORIES.exists() else self.send({},404)
        if self.path=='/library':
            from .agents import reports
            from .voice_agent import eligible
            from .check import records
            from .experiments import cases
            from .trios import cases as trios
            scenes = [dict(s,id=key(s['draft'])) for s in library()]
            from .jaya import STORIES
            from .controls import read as controls
            from .guarded import STORIES as revised
            return self.send(dict(station=STORIES.exists(),revised=revised.exists(),
                                  blind=(LOCAL/'blind'/'report.json').exists(),
                                  retest=all((LOCAL/'retest-v4-final'/d/'report.json').exists()
                                             for d in ('blind','blind-pro')),
                                  blindPro=(LOCAL/'blind-pro'/'report.json').exists(),
                                  controls=controls(),agents=reports(),orders=[sha for sha,_ in eligible()],scenes=scenes,speakers=SPEAKERS,moods=TAGS,example=EXAMPLE,
                                  examples=list(trios())+list(cases()),records=records(),
                                  remaining={k:max(0,v-len(list((STORE/k).glob('*.attempt'))))
                                             for k,v in LIMIT.items()}))
        self.send({},404)

    def do_POST(self):
        if (self.headers.get('Host')!=self.server.host or self.headers.get('Origin')!='http://'+self.server.host
                or self.headers.get('Content-Type')!='application/json'):
            return self.send({},403)
        try:
            length = int(self.headers.get('Content-Length','0'))
            if not 0 < length < 8192:
                raise ValueError('Invalid input size.')
            data = json.loads(self.rfile.read(length))
            with LOCK:
                if self.path=='/agent':
                    from .voice_agent import invoke
                    result = invoke(field(data['sha'],64))
                elif self.path=='/draft':
                    result = draft(data['prompt'], data.get('three') is True)
                elif self.path=='/render':
                    item = render(data)
                    result = dict(item,id=key(item['draft']))
                elif self.path=='/check':
                    from .check import check_request
                    result = check_request(data)
                else:
                    return self.send({},404)
        except (ValueError,RuntimeError) as e:
            return self.send(dict(error=str(e)[:150]),400)
        except Exception:
            return self.send(dict(error='Generation failed. Review local attempts before retrying.'),502)
        self.send(result)


if __name__=='__main__':
    server = ThreadingHTTPServer(('127.0.0.1',8767),Handler)
    server.host = '127.0.0.1:8767'
    print('http://'+server.host,flush=True)
    server.serve_forever()
