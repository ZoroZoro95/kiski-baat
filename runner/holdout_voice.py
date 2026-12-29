"""Offline Hindi speech. Vary delivery and gaps at sentence boundaries."""
from array import array
import re
from .mixer import encode, silence
from .holdout import STORE
from .holdout_audio import lines


def render(folder):
    import numpy as np
    from piper_tts import PiperVoice, SynthesisConfig
    from scipy.signal import resample_poly

    folder.mkdir(exist_ok=True,parents=True)
    voices = [PiperVoice.load(STORE/'models'/('hi_IN-'+name+'-medium.onnx'))
              for name in ('priyamvada','rohan')]
    for name,mood,text in lines():
        path = folder/(name+'.wav')
        if path.exists():
            continue
        voice = voices[int(name=='other')]
        speed = {'shout':.88,'happy':.92,'confused':.98,'neutral':.96,'whisper':1.03}[mood]
        audio = silence(0)
        for i,phrase in enumerate(re.split(r'(?<=[।?!]) +', text)):
            config = SynthesisConfig(length_scale=speed*(1,.95,1.04)[i%3])
            for chunk in voice.synthesize(phrase,config):
                x = resample_poly(chunk.audio_float_array,320,441)
                y = np.flatnonzero(abs(x)>.006)
                if not len(y):
                    raise ValueError('Empty speech')
                x = x[max(0,y[0]-500):y[-1]+950]
                gain = .67 if mood=='whisper' else .88
                samples = np.clip(x*gain*32767,-32768,32767).astype('<i2')
                if audio:
                    audio.extend(silence(205 if mood=='confused' else 95))
                audio.extend(array('h',samples.tobytes()))
        path.write_bytes(encode(audio))
        print(name,round(len(audio)/16000,2),flush=True)


if __name__=='__main__':
    render(STORE/'piper')
