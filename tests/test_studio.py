import base64
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

from runner import studio
from runner.mixer import encode


class StudioTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        store = patch.object(studio, 'STORE', Path(temp.name))
        store.start()
        self.addCleanup(store.stop)
        self.scene = dict(title='Lunch', open='तीन थाली।', context='अलग है।',
                          interrupt='पाँच!', reason='Other table', target='KEEP',
                          moods=['happy', 'angry', 'shout'])
        token = patch.object(studio.bulbul, 'api_key', return_value='fake')
        token.start()
        self.addCleanup(token.stop)

    def test_draft_cache(self):
        sdk = MagicMock()
        completion = sdk.SarvamAI.return_value.chat.completions
        completion.return_value.choices[0].message.content = json.dumps(self.scene)
        with patch.dict('sys.modules', sarvamai=sdk):
            first = studio.draft('Order lunch')
            self.assertEqual(first, studio.draft('Order lunch'))
            completion.assert_called_once()
            self.assertEqual(completion.call_args.kwargs['request_options']['max_retries'], 0)

    @patch.object(studio.bulbul, 'request_audio')
    def test_reuse_unchanged_speech(self, api):
        api.return_value = {'audios': [base64.b64encode(encode([100]*8000)).decode()]}
        original = studio.render(self.scene)
        self.assertEqual(studio.render(dict(self.scene, target='ASK'))['a'], original['a'])
        self.assertEqual(api.call_count, 3)
        self.assertEqual(json.loads(api.call_args.args[0])['text'], '<shout>पाँच!')
        studio.render(dict(self.scene, interrupt='चार!'))
        self.assertEqual(api.call_count, 4)
        self.assertEqual(len(studio.library()), 3)

    @patch.object(studio.bulbul, 'request_audio', side_effect=RuntimeError)
    def test_failure_blocks_duplicate(self, api):
        with self.assertRaises(RuntimeError):
            studio.render(self.scene)
        with self.assertRaisesRegex(ValueError, 'Unresolved'):
            studio.render(self.scene)
        api.assert_called_once()

    @patch.object(studio.bulbul, 'request_audio')
    def test_preflight(self, api):
        with patch.dict(studio.LIMIT, voice=2):
            with self.assertRaisesRegex(ValueError, 'Too few'):
                studio.render(self.scene)
        for invalid in [dict(open='<sad>hello'), dict(context='x'*126),
                        dict(voices=[studio.SPEAKERS[0]]*2), dict(moods=[])]:
            with self.assertRaises(ValueError):
                studio.render(dict(self.scene, **invalid))
        api.assert_not_called()
