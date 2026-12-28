import base64
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from runner import jaya, long_calls as calls
from runner.mixer import encode
from array import array


class LocalReplay(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        storage = patch.object(calls, 'STORE', self.folder)
        storage.start()
        self.addCleanup(storage.stop)
        self.wav = encode(array('h', [350]*1600))
        self.voice = base64.b64encode(self.wav).decode()

    def test_actions_and_invalid_output(self):
        for output, before, after, action in [
            ('3|तीन', 5, 3, 'KEEP'), ('5|पाँच', 3, 5, 'CHANGE'),
            ('0|कितनी?', 5, 5, 'ASK'), ('FIVE', 3, 3, 'INVALID'),
            ('OTHER|पाँच', 3, 3, 'INVALID')]:
            result = jaya.dispatch(output, before)
            self.assertEqual((result['cart']['after'], result['action']), (after, action))

    @patch('runner.bulbul.api_key', return_value='fake')
    @patch('runner.bulbul.request_audio')
    def test_timeout_cannot_be_retried(self, request, key):
        request.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            calls.render()
        with self.assertRaises(FileExistsError):
            calls.render()
        request.assert_called_once()

    @patch('runner.bulbul.api_key', return_value='fake')
    @patch('runner.bulbul.request_audio')
    def test_replay_is_local_and_preserves_session_boundaries(self, request, key):
        request.return_value = dict(audios=[self.voice])
        calls.render()
        calls.render()
        self.assertEqual(request.call_count, 6)
        sessions = []
        voice = self.voice

        class Desk:
            def __init__(self):
                self.inputs = []
                sessions.append(self.inputs)

            def listen(self, wav):
                self.inputs.append(wav)
                return dict(jaya.dispatch('ASK|कितनी?', 3), voice=voice)

        path = self.folder/'calls.json'
        with patch.object(jaya, 'STORIES', path):
            jaya.replay_calls(Desk)
        self.assertEqual([len(s) for s in sessions], [2, 2, 3])
        self.assertEqual(sessions[0][0], self.wav)
        self.assertEqual(request.call_count, 6)
        for call in json.loads(path.read_text())['calls']:
            self.assertEqual(call['turns'][1]['expected'], call['target'])
            self.assertTrue(all(t['start'] < t['answer'] < call['duration'] for t in call['turns']))
            self.assertAlmostEqual(jaya.bulbul.inspect_wav(base64.b64decode(call['audio'])), call['duration'])
