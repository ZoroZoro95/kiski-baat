import base64
import json
import unittest
from array import array
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

from runner import live, mixer, trios


class Hosted(unittest.TestCase):
    def setUp(self):
        self.key='dummy-key'
        self.wav=mixer.encode(array('h',[400]*3200))
        self.data=dict(audio=base64.b64encode(self.wav).decode(),sha=live.ev.digest(self.wav))
        self.draft=next(trios.cases())

    @patch('runner.live.client_for')
    def test_no_default_credentials(self,client):
        for op in ('agent','render','draft','check'):
            with self.assertRaises(ValueError):
                live.run(op,{},'')
        client.assert_not_called()

    @patch('runner.live.client_for')
    def test_bad_audio_never_dispatched(self,client):
        for op in ('check','agent'):
            with self.assertRaises(ValueError):
                live.run(op,dict(self.data,sha='bad'),self.key)
        client.assert_not_called()

    @patch('runner.live.bulbul.request_audio')
    def test_three_stems(self,request):
        request.return_value={'audios':[self.data['audio']]}
        result=live.run('render',self.draft,self.key)
        self.assertEqual(request.call_count,3)
        self.assertEqual(result['c']['length'],3200)
        self.assertTrue(all(c.args[1]==self.key for c in request.call_args_list))

    @patch('runner.live.client_for')
    def test_draft(self,client):
        client.return_value.chat.completions.return_value=NS(choices=[NS(message=NS(content=json.dumps(self.draft)))])
        d=live.run('draft',dict(prompt='delivery',three=True),self.key)
        self.assertEqual(len(d['voices']),3)
        client.assert_called_once_with(self.key)

    @patch('runner.live.ev.transcribe')
    @patch('runner.live.client_for')
    def test_check_isolated(self,client,transcribe):
        def fake(c,inputs,settings,cache):
            live.ev.save(live.ev.transcript_path(inputs[0][1],settings,cache),[dict(speaker='A',text='sample')])
        transcribe.side_effect=fake
        client.return_value.chat.completions.return_value=NS(choices=[NS(message=NS(content='{"action":"ASK"}'))],usage=None)
        result=live.run('check',dict(self.data,at=10,c_at=3,draft=self.draft),self.key)
        self.assertEqual(result['evaluation']['observed']['baseline']['action'],'ASK')
        self.assertEqual(result['evaluation']['settings']['num_speakers'],3)
        self.assertEqual(client.return_value.chat.completions.call_count,4)
        self.assertFalse(Path(transcribe.call_args.kwargs['cache']).exists())

    @patch('runner.live.ev.transcribe')
    @patch('runner.live.client_for')
    def test_retimed_restaurant_uses_only_three_audio_decisions(self,client,transcribe):
        def fake(c,inputs,settings,cache):
            wav,sha=inputs[0]
            self.assertEqual(wav.read_bytes(),self.wav)
            live.ev.save(live.ev.transcript_path(sha,settings,cache),[dict(speaker='A',text='sample')])
        transcribe.side_effect=fake
        chat=client.return_value.chat.completions
        chat.return_value=NS(choices=[NS(message=NS(content='{"action":"SET_5"}'))],usage=None)
        result=live.run('check',dict(self.data,at=73,restaurant=True,scene='handoff'),self.key)
        self.assertEqual((result['scene'],result['at'],result['sha']),('handoff',73,self.data['sha']))
        self.assertEqual(result['evaluation']['observed']['context']['action'],'SET_5')
        self.assertEqual(result['evaluation']['reference'],{})
        self.assertEqual(chat.call_count,3)
        transcribe.assert_called_once()

    @patch('runner.live.client_for')
    def test_unknown_restaurant_rejected_before_billing(self,client):
        with self.assertRaises(ValueError):
            live.run('check',dict(self.data,at=73,restaurant=True,scene='other'),self.key)
        client.assert_not_called()

    @patch('runner.live.voice_agent.speak',return_value=None)
    @patch('runner.live.client_for')
    def test_sandbox(self,client,speak):
        client.return_value.speech_to_text.transcribe.return_value=NS(transcript='sample')
        client.return_value.chat.completions.return_value=NS(choices=[NS(message=NS(content='{"operation":"clarify"}'))])
        result=live.run('agent',self.data,self.key)
        self.assertTrue(result['report']['results'][0]['cart']['pending'])
