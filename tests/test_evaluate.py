import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from runner import evaluate as ev


class TestPipeline(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        cache = patch.object(ev, 'CACHE', Path(tmp.name))
        cache.start()
        self.addCleanup(cache.stop)

    def test_speaker_order(self):
        entries = [dict(speaker_id=s, start_time_seconds=i, end_time_seconds=i+1,
                        transcript='speech') for s,i in [('0',1), ('1',0), ('0',2)]]
        result = ev.turns({'diarized_transcript': {'entries': entries}})
        self.assertEqual([t['speaker'] for t in result], ['A','B','B'])

    def test_missing_labels(self):
        self.assertEqual(ev.turns({'transcript':'hello'})[0]['speaker'], '?')
        with self.assertRaises(ValueError):
            ev.turns({'transcript':''})

    def test_cache_and_no_target_leak(self):
        rows = [dict(speaker='A', text='तीन थाली')]
        ev.save(ev.transcript_path('123'), rows)
        mock = Mock()
        chat = mock.chat.completions
        chat.return_value.choices = [Mock(message=Mock(content='{"action":"ASK"}'))]
        chat.return_value.usage = None
        meta = dict(script=['ref1','ref2','ref3'], audio_sha256='123', expected_action='SENTINEL')
        recorded = ev.evaluate(meta, mock)
        self.assertEqual(recorded, ev.evaluate(meta))
        self.assertEqual(recorded, ev.evaluate(meta, mock))
        self.assertEqual(chat.call_count, 6)
        self.assertNotIn('SENTINEL', str(chat.call_args_list))
        self.assertNotIn('ref1', str(chat.call_args_list[:3]))
        self.assertIsNone(ev.evaluate(dict(meta, audio_sha256='456')))

    def test_malformed_decision(self):
        client = Mock()
        client.chat.completions.return_value.usage = None
        client.chat.completions.return_value.choices = [Mock(message=Mock(content='oops'))]
        self.assertEqual(ev.decide(client, [], 'baseline')['action'], 'INVALID')

    def test_completed_job_recovery(self):
        files = [(Path('clean.wav'), 'abc')]
        folder = ev.CACHE/'jobs'/ev.key([ev.STT, {'clean.wav':'abc'}])
        ev.save(folder/'clean.wav.json', dict(transcript='एक सेकंड'))
        client = Mock()
        ev.transcribe(client, files)
        client.speech_to_text_job.create_job.assert_not_called()
        self.assertEqual(json.loads(ev.transcript_path('abc').read_text())[0]['text'],'एक सेकंड')
