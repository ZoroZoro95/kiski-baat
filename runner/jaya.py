"""Offline WAV harness for Jaya. Run with the optional Apple Silicon environment."""
import base64
import io
import os
import re
import sys
import threading
import time
import wave
from array import array
from datetime import datetime, timezone

from . import agents, bulbul, evaluate as ev, long_calls, voice_agent
from .mixer import RATE, encode, silence
from .scenarios import LOCAL

NAME = 'Jaya · station desk v2'
MODE = 'Local WAV · Whisper turbo + Qwen 2.5 3B'
PROMPT = """You are Jaya, a restaurant phone assistant. The customer's current order is three thalis.
Choose the quantity only for this customer's bill. Ignore unrelated orders. A caller may
hand the phone to another person. If you cannot tell whose order it is, ask for confirmation.
Output one line only: an operation, a pipe | and a short natural spoken reply in Hindi.
Operations: 3 (set three), 5 (set five), 0 (ask which quantity, no edit).
Speak directly to the customer. Do not repeat the transcript. Reply in Hindi.
Example formats:
0|माफ़ कीजिए, आपके लिए कितनी थाली पैक करूँ?
5|अच्छा जी, पाँच थाली कर दी हैं।
3|जी, तीन थाली पैक कर रही हूँ।"""
STORIES = long_calls.STORE/'calls.json'


def stamp():
    return datetime.now(timezone.utc).isoformat()


def dispatch(output, before):
    op, _, reply = output.partition('|')
    op = {'3': 'THREE', '5': 'FIVE', '0': 'ASK'}.get(op.strip(), op.strip())
    reply = reply.strip()
    if not reply or op not in ('THREE', 'FIVE', 'ASK'):
        op = 'INVALID'
    after = {'THREE': 3, 'FIVE': 5}.get(op, before)
    action = {'THREE': 'KEEP', 'FIVE': 'CHANGE'}.get(op, op)
    return dict(action=action, operation=op, effect=agents.simulate(action), reply=reply or output,
                cart=dict(before=before, after=after, pending=op=='ASK'))


def load_agent(guard=None):
    os.environ['HF_HUB_OFFLINE'] = '1'
    sys.path.insert(0, str(LOCAL/'upstream'))
    import mlx.core as mx
    import mlx_whisper
    import numpy as np
    from mlx_lm import load, stream_generate
    from app import agent

    model, tokenizer = load(str(LOCAL/'qwen'))

    class Stream:
        def chat(self, messages, **kwargs):
            prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            # Restrict only the operation and delimiter. Qwen selects the
            # operation using its own logits and generates the whole reply.
            constraints = []
            for chars in ('350', '|'):
                ids = [tokenizer.encode(c, add_special_tokens=False) for c in chars]
                if any(len(i) != 1 for i in ids):
                    raise ValueError('Operation needs a single token')
                constraints.append(mx.array([i[0] for i in ids]))

            def format_prefix(tokens, logits):
                if not constraints:
                    return logits
                allowed = constraints.pop(0)
                mask = mx.any(mx.arange(logits.shape[-1])[:, None] == allowed, axis=1)
                return mx.where(mask, logits, -float('inf'))

            for part in stream_generate(model, tokenizer, prompt=prompt, max_tokens=80,
                                        logits_processors=[format_prefix]):
                yield {'message': {'content': part.text}}

    class Hindi:
        @staticmethod
        def transcribe(samples, **settings):
            return mlx_whisper.transcribe(samples, language='hi', temperature=0.0, **settings)

    class Desk(agent.VoiceAgent):
        def __init__(self):
            self.mlx_whisper = Hindi
            self.llm = Stream()
            self.history = [dict(role='system', content=PROMPT)]
            self.interrupt = threading.Event()
            self.speaking = threading.Event()
            self.count = 3

        def speak(self, text):
            # Buffer sentence chunks so the operation prefix is never spoken.
            self.chunks.append(text)

        def listen(self, wav):
            bulbul.inspect_wav(wav)
            started = time.monotonic()
            with wave.open(io.BytesIO(wav)) as src:
                samples = np.frombuffer(src.readframes(src.getnframes()), '<i2')
            heard = self.transcribe(samples.astype(np.float32)/32768)
            tail = ''
            if guard and guard.needs_tail(heard):
                tail = mlx_whisper.transcribe(samples[-int(RATE*1.7):].astype(np.float32)/32768,
                        path_or_hf_repo=agent.WHISPER_REPO, language='hi', temperature=0,
                        initial_prompt=guard.GLOSSARY)['text'].strip()
            self.chunks = []
            if heard:
                self.respond(heard)
            output = ' '.join(self.chunks)
            result = dispatch(output, self.count)
            if guard:
                result = guard.apply(result, heard, tail, self.count)
                if heard and result['template'] and self.history[-1]['role']=='assistant':
                    self.history[-1]['content'] = result['command']+'|'+result['reply']
            self.count = result['cart']['after']
            safe = re.sub(r'[^\w\s\u0900-\u097f,.!?]', ' ', result['reply']).strip()
            voice = voice_agent.speak(safe) if safe else None
            return dict(result, sha=ev.digest(wav), transcript=heard, voice=voice,
                        recorded=stamp(), elapsed_ms=round(1000*(time.monotonic()-started)))

    return Desk


def replay_calls(factory, name=NAME, path=None, baseline=None):
    calls = []
    for ci, (case, (title, target)) in enumerate(long_calls.CASES.items()):
        desk = factory()
        track = silence(0)
        rows = []
        scripts = [('opening',), (case, 'interruption'), ('correction',)]
        for index, (samples, expected) in enumerate(long_calls.turns(case)):
            wav = encode(samples)
            if baseline and ev.digest(wav) != baseline['calls'][ci]['turns'][index]['sha']:
                raise ValueError('Station input changed')
            result = desk.listen(wav)
            start = len(track)/RATE
            track.extend(samples + silence(350))
            answer = len(track)/RATE
            voice = result.pop('voice')
            if voice:
                with wave.open(io.BytesIO(base64.b64decode(voice))) as src:
                    track.extend(array('h', src.readframes(src.getnframes())))
            script = [re.sub(r'^<[^>]+>', '', long_calls.LINES[k]) for k in scripts[index]]
            result.update(script=script, start=start, answer=answer, expected=expected, spoken=bool(voice))
            rows.append(result)
            track.extend(silence(480))
        calls.append(dict(title=title, target=target, turns=rows, duration=len(track)/RATE,
                          audio=base64.b64encode(encode(track)).decode()))
    if baseline and len(calls) != len(baseline['calls']):
        raise ValueError('Station suite changed')
    ev.save(path or STORIES, dict(name=name, mode=MODE, calls=calls))


def main():
    factory = load_agent()
    results = []
    for wav in sorted((LOCAL/'bulbul-mixer').glob('*.wav')):
        if wav.stem.split('-')[0] not in long_calls.CASES:
            continue
        result = factory().listen(wav.read_bytes())
        print(wav.stem, result['action'], result['transcript'], flush=True)
        results.append(result)
        ev.save(agents.OUTPUT/(ev.key(NAME)+'.json'),
                dict(name=NAME, mode=MODE, recorded=stamp(), results=results))
    if all((long_calls.STORE/(k+'.wav')).exists() for k in long_calls.LINES):
        replay_calls(factory)


if __name__ == '__main__':
    main()
