import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from runner import agents
from runner.mixer import encode


class AgentReplay(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.wav = encode([1000,-1000]*160)
        self.sha = agents.ev.digest(self.wav)
        for obj,name,value in [(agents,'OUTPUT',self.folder/'reports'),
                               (agents,'LOCAL',self.folder),(agents.ev,'CACHE',self.folder/'cache')]:
            override=patch.object(obj,name,value)
            override.start()
            self.addCleanup(override.stop)
        self.source = self.folder/'bulbul-mixer'/'sensitive-case.json'
        agents.ev.save(self.source,dict(audio_sha256=self.sha,evaluation={'reference':'SECRET'},
                                        expected_action='CHANGE'))
        self.source.with_suffix('.wav').write_bytes(self.wav)

    def test_blind_pack(self):
        with zipfile.ZipFile(agents.export_pack()) as pack:
            self.assertEqual(pack.read(self.sha+'.wav'),self.wav)
            template=json.loads(pack.read('results-template.json'))
            self.assertEqual(template['results'],[{'sha':self.sha,'action':''}])
            self.assertFalse(any('sensitive' in name for name in pack.namelist()))

    def test_bad_pair_fails_closed(self):
        self.source.with_suffix('.wav').write_bytes(b'bad')
        with self.assertRaises(ValueError):
            agents.export_pack()

    def test_adapter_audio_only(self):
        adapter=self.folder/'fake'
        adapter.write_text("""#!/usr/bin/env python3
import sys,hashlib,json
data=sys.stdin.buffer.read()
print(json.dumps({'action':'ASK' if hashlib.sha256(data).hexdigest()==%r else 'INVALID'}))
""" % self.sha)
        adapter.chmod(0o700)
        result=agents.replay(adapter,'offline-test',1)
        self.assertEqual(result['results'][0]['action'],'ASK')
        self.assertEqual(agents.reports(),[result])

    def test_errors_never_change_state(self):
        with patch.object(agents.subprocess,'run') as run:
            run.return_value.stdout=b'not JSON'
            result=agents.replay(self.source,'malformed',1)
        self.assertEqual(result['results'][0]['effect'],'no_action')

    def test_sandbox_uses_only_cached_words(self):
        agents.ev.save(agents.ev.transcript_path(self.sha),[dict(text='एक सेकंड')])
        self.assertEqual(agents.replay()['results'][0]['action'],'ASK')
