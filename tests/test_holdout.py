import base64
from array import array
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from runner import holdout as h, holdout_audio as clips, holdout_pro as pro
from runner.mixer import encode


class BlindTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.wav = encode(array('h',[300]*18000))
        for i,(name,_,_) in enumerate(clips.lines()):
            (self.path/(name+'.wav')).write_bytes(encode(array('h',[300+50*i]*18000)))

    def test_sealed_inputs_and_fresh_sessions(self):
        clips.seal(self.path,self.path,'test voices')
        key = h.read(self.path/'key.json')
        self.assertEqual(len(h.trials(self.path)),12)
        for action in ('KEEP','CHANGE','ASK'):
            for timing in ('Clean','Overlap'):
                self.assertEqual(sum(x['target']==action and x['timing']==timing for x in key['rows']),2)
        sessions = []
        voice = base64.b64encode(self.wav).decode()
        class Desk:
            def __init__(self):
                self.calls = []
                sessions.append(self.calls)
            def listen(self,wav):
                self.calls.append(wav)
                return dict(sha=h.ev.digest(wav),action='KEEP',voice=voice)
        h.replay(Desk,self.path,'v2')
        with self.assertRaisesRegex(ValueError,'Incomplete'):
            h.score(self.path)
        h.replay(Desk,self.path,'v3')
        self.assertEqual(len(sessions),24)
        self.assertEqual(sessions[:12],sessions[12:])
        self.assertTrue(all(len(s)==2 for s in sessions))
        self.assertEqual(len(h.score(self.path)),12)
        path=self.path/'key.json'
        path.write_text(path.read_text()+' ')
        with self.assertRaisesRegex(ValueError,'Answer key'):
            h.score(self.path)

    @patch('runner.bulbul.api_key',return_value='fake')
    @patch('runner.bulbul.request_audio')
    def test_no_retry_after_timeout(self,request,key):
        request.side_effect=TimeoutError
        with self.assertRaises(TimeoutError):
            pro.render(self.path/'clips')
        with self.assertRaises(FileExistsError):
            pro.render(self.path/'clips')
        request.assert_called_once()

    @patch('runner.bulbul.api_key',return_value='fake')
    @patch('runner.bulbul.request_audio')
    def test_eight_pro_clips_are_cached(self,request,key):
        request.return_value={'audios':[base64.b64encode(self.wav).decode()]}
        for _ in range(2):
            pro.render(self.path/'clips')
        self.assertEqual(request.call_count,8)
