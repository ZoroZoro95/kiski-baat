import unittest
from runner import check, evaluate, studio, trios
from runner.mixer import encode


class ThreeVoiceTests(unittest.TestCase):
    def setUp(self):
        self.item = dict(a=studio.source([1000]*3), b=studio.source([2000]*2),
                         c=studio.source([3000]*2),anchor=3)

    def test_isolated_timing_and_mute(self):
        self.assertEqual(check.mix(self.item,1,2),encode([300,900,1800,900]))
        self.assertEqual(check.mix(self.item,1,-1),encode([300,900,900]))
        self.assertEqual(check.mix(self.item,0,0),encode([1800,1800,300]))
        self.assertEqual(check.mix(self.item,0),check.mix(self.item,0,2243))
        for invalid in [-2, 32004, True, 1.1]:
            with self.assertRaises(ValueError):
                check.mix(self.item,0,invalid)

    def test_three_full_scale_voices(self):
        src=studio.source([32767,-32768])
        self.assertEqual(check.mix(dict(a=src,b=src,c=src,anchor=2),0,0),
                         encode([29490,-29491]))

    def test_speaker_count_and_cache(self):
        entries = [dict(start_time_seconds=i,end_time_seconds=i+1,
                        speaker_id=i,transcript='test') for i in range(3)]
        rows = evaluate.turns(dict(diarized_transcript=dict(entries=entries)))
        self.assertEqual([r['speaker'] for r in rows],list('ABC'))
        self.assertNotEqual(evaluate.transcript_path('a'),
                            evaluate.transcript_path('a',dict(evaluate.STT,num_speakers=3)))

    def test_roles_and_targets(self):
        for d in trios.cases():
            self.assertEqual(studio.validate(d),d)
            a,c,b = list(studio.requests(d))
            self.assertEqual([a['speaker'],b['speaker'],c['speaker']],d['voices'])
            self.assertEqual(len(set(d['voices'])),3)
            self.assertTrue(c['text'].endswith(d['context']))
            with self.assertRaises(ValueError):
                studio.validate(dict(d,voices=[d['voices'][0]]*3))
