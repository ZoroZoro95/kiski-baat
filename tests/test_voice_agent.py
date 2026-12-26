import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from runner import voice_agent as agent
from runner.mixer import encode


class VoiceAgentTests(unittest.TestCase):
    def setUp(self):
        self.client = MagicMock()
        self.client.speech_to_text.transcribe.return_value.transcript = 'एक सेकंड'
        self.reply = self.client.chat.completions.return_value.choices[0].message
        self.audio = encode([100,-100]*8000)

    @patch.object(agent,'speak',return_value='cached-audio')
    def test_cart_and_blinded_input(self,speak):
        for operation,expected,count in [('retain','KEEP',3),('replace','CHANGE',5),('clarify','ASK',3)]:
            self.reply.content = json.dumps(dict(operation=operation))
            result = agent.turn(self.client,self.audio)
            self.assertEqual(result['action'],expected)
            self.assertEqual(result['cart'],dict(before=3,after=count,pending=expected=='ASK'))
            self.assertEqual(result['voice'],'cached-audio')
        stt=self.client.speech_to_text.transcribe.call_args.kwargs
        self.assertEqual(stt['file'],('call.wav',self.audio,'audio/wav'))
        chat=self.client.chat.completions.call_args.kwargs
        self.assertEqual(chat['messages'][1],dict(role='user',content='एक सेकंड'))
        for request in (stt,chat):
            self.assertEqual(request['request_options']['max_retries'],0)

    @patch.object(agent,'speak')
    def test_invalid_operation(self,speak):
        self.reply.content = '{"operation":"purchase"}'
        result = agent.turn(self.client,self.audio)
        self.assertEqual(result['effect'],'no_action')
        speak.assert_not_called()

    def test_allowlist(self):
        with patch.object(agent,'eligible',return_value=[]),self.assertRaises(ValueError):
            agent.invoke('x'*64)

    def test_no_charge_on_replay_or_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'fixture.wav'
            path.write_bytes(self.audio)
            sha=agent.ev.digest(self.audio)
            sdk=MagicMock()
            with patch.object(agent,'eligible',return_value=[(sha,path)]), \
                 patch.object(agent.agents,'OUTPUT',Path(tmp)), \
                 patch.object(agent.studio,'reserve') as reserve, \
                 patch.object(agent.bulbul,'api_key',return_value='fake'), \
                 patch.dict('sys.modules',sarvamai=sdk), \
                 patch.object(agent,'turn',return_value={'action':'ASK'}) as turn:
                self.assertFalse(agent.invoke(sha)['cached'])
                self.assertTrue(agent.invoke(sha)['cached'])
                path.write_bytes(b'incorrect')
                with self.assertRaises(ValueError):
                    agent.invoke(sha)
                turn.assert_called_once()
                reserve.assert_called_once()
