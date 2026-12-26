"""Sample-aligned offline mixdown. Audio is always mono PCM16."""
import io
import sys
import wave
from array import array

RATE = 16000
POSITIONS = (None, -400, -200, 0, 200)


def ms(value):
    return round(value * RATE / 1000)


def read(path):
    with wave.open(str(path), 'rb') as src:
        if (src.getframerate(), src.getnchannels(), src.getsampwidth()) != (RATE, 1, 2):
            raise ValueError(f"{path}: expected 16 kHz mono PCM16")
        count = src.getnframes()
        samples = array('h', src.readframes(count))
        if len(samples) != count or not any(samples):
            raise ValueError(f"{path}: silent or incomplete")
        if sys.byteorder != 'little':
            samples.byteswap()
        return samples


def encode(samples):
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as dst:
        dst.setparams((1, 2, RATE, 0, 'NONE', ''))
        data = array('h', samples)
        if sys.byteorder != 'little':
            data.byteswap()
        dst.writeframes(data.tobytes())
    return buf.getvalue()


def silence(duration_ms):
    return array('h', [0]) * ms(duration_ms)


def mix(opener, middle, other, cue, offset=None, onset=0):
    """cue is relative to middle, onset to other, both in samples. Offset in ms."""
    if not 0 <= cue <= len(middle) or not 0 <= onset < len(other):
        raise ValueError("Anchor outside source")
    if offset not in POSITIONS:
        raise ValueError("Unknown timing stop")
    intro = opener + silence(600)
    caller = intro + middle
    anchor = len(intro) + cue
    start = (len(caller) + ms(350) if offset is None else anchor + ms(offset)) - onset
    if start < len(opener):
        raise ValueError("Second track overlaps opener")
    wide = list(caller) + [0] * max(0, start + len(other) - len(caller))
    for i, value in enumerate(other, start):
        wide[i] += value
    # Two full-scale sources sum below full scale after this fixed gain.
    result = array('h', (round(v * 0.45) for v in wide))
    return result, dict(anchor_sample=anchor, b_start_sample=start, b_onset_sample=onset,
                        offset_ms=offset, length=len(result), gain=0.45, rate_hz=RATE)
