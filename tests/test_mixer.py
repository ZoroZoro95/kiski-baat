import hashlib
import json
from array import array
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from runner.mixer import encode, mix, ms, read, silence
from runner.scenarios import build, LINES


class MixerTests(unittest.TestCase):
    def test_alignment_and_gain(self):
        for offset in (-400, -200, 0, 200):
            result, meta = mix(silence(500), silence(1200), array('h', [0, 10000]),
                               ms(500), offset, onset=1)
            expected = ms(500 + 600 + 500 + offset)
            self.assertEqual(result.index(4500), expected)
            self.assertEqual(meta['b_start_sample'], expected - 1)

    def test_clean_gap_and_tail(self):
        result, meta = mix(silence(500), silence(800), array('h', [1000]), 0)
        self.assertEqual(meta['b_start_sample'], ms(2250))
        self.assertEqual(result[-1], 450)

    def test_no_clip(self):
        pcm = array('h', [32767, -32768])
        result, _ = mix(silence(100), pcm, pcm, 0, 0)
        self.assertEqual(list(result[-2:]), [29490, -29491])

    def test_invalid_offsets(self):
        for cue, delay in ((-1, 0), (100, 0), (0, 123)):
            with self.assertRaises(ValueError):
                mix(silence(5), silence(1), silence(10), cue, delay)

    def test_all_cases_and_rebuild(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)
            out = path / 'mix'
            for key in LINES:
                (path / (key+'.wav')).write_bytes(encode([500] * 1600))
            config = dict(separate=10, final=30, unclear=90, five=0)
            build(path, out, config)
            self.assertEqual(len(list(out.glob('*.json'))), 15)
            actions = {'separate': 'KEEP', 'handoff': 'SET_5', 'unclear': 'ASK'}
            for p in out.glob('*.json'):
                case = json.loads(p.read_text())
                wav = p.with_suffix('.wav')
                self.assertEqual(case['expected_action'], actions[p.stem.split('-')[0]])
                self.assertEqual(case['length'], len(read(wav)))
                self.assertEqual(case['audio_sha256'], hashlib.sha256(wav.read_bytes()).hexdigest())
            html = (out / 'index.html').read_bytes()
            build(path, out, config)
            self.assertEqual(html, (out / 'index.html').read_bytes())
