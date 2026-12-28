import unittest
from runner.controls import compare


class ScriptControls(unittest.TestCase):
    def test_history_fixed_only_labels_change(self):
        calls = []
        class Desk:
            def respond(self, text):
                calls.append((self.history.copy(), text))
                self.history.append(text)
                self.chunks.append('5|ठीक' if text.startswith('A:') else '0|कितनी?')

        history = ['system', 'caller', 'agent']
        result = compare(Desk, history, ['पहला', 'दूसरा'], 'AB')
        self.assertEqual(calls, [(history, 'पहला\nदूसरा'), (history, 'A: पहला\nB: दूसरा')])
        self.assertEqual(result, dict(plain='ASK', labeled='CHANGE'))

    def test_reject_missing_label(self):
        with self.assertRaises(ValueError):
            compare(None, [], ['one', 'two'], 'A')
