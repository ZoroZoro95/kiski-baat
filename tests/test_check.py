import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from runner import check, experiments, studio
from runner.evaluate import digest, save, transcript_path
from runner.mixer import encode


class CheckTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for obj, name in [(studio,'STORE'), (check.ev,'CACHE')]:
            override = patch.object(obj, name, Path(folder.name))
            override.start()
            self.addCleanup(override.stop)
        self.item = dict(draft=next(experiments.cases()),a=studio.source([10,-10,10]),
                         b=studio.source([10,-10]))

    def test_mix_and_bounds(self):
        self.assertEqual(check.mix(self.item, 2), encode([5,-4,9,-4]))
        for at in [-1,0.5,32004]:
            with self.assertRaises(ValueError):
                check.mix(self.item,at)
        with self.assertRaisesRegex(ValueError, 'Audio changed'):
            check.inspect(self.item,0,'invalid')

    def test_cached_check_and_blinding(self):
        sdk = MagicMock()
        client = sdk.SarvamAI.return_value
        chat = client.chat.completions
        chat.return_value.usage = None
        chat.return_value.choices[0].message.content = json.dumps(dict(action='CHANGE'))
        d = self.item['draft']
        d['reason'] = 'PRIVATE_TARGET_REASON'
        sha = digest(check.mix(self.item,1))
        save(transcript_path(sha), [dict(speaker='?',text='hello')])
        save(studio.STORE/'library'/'test.json',self.item)
        body = dict(sha=sha, at=1, scene=studio.key(d))
        with patch.dict('sys.modules',sarvamai=sdk), patch.object(studio.bulbul,'api_key',return_value='fake'):
            result = check.check_request(body)
            self.assertEqual(result,check.check_request(body))
        self.assertEqual(result['evaluation']['observed']['ownership']['action'],'CHANGE')
        self.assertEqual(chat.call_count,4)
        self.assertNotIn('PRIVATE_TARGET_REASON',str(chat.call_args_list))
        self.assertNotIn(d['context'],str(chat.call_args_list[:2]))
        self.assertEqual(check.records(),[result])
        client.speech_to_text_job.create_job.assert_not_called()

    def test_controlled_pair(self):
        cases = list(experiments.cases())
        self.assertEqual(len({studio.key(r) for d in cases for r in studio.requests(d)}),6)
        a,b = cases[-2:]
        self.assertEqual(list(studio.requests(a))[:2],list(studio.requests(b))[:2])
        self.assertEqual(a['interrupt'],b['interrupt'])
        self.assertNotEqual(a['moods'][2],b['moods'][2])
