import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from runner import guarded, jaya


class GuardTests(unittest.TestCase):
    def check_action(self, text, expected, tail='', proposal='5', before=3):
        raw = jaya.dispatch(proposal+'|प्रस्ताव', before)
        result = guarded.apply(raw, text, tail, before)
        self.assertEqual(result['action'], expected)
        self.assertEqual(result['proposed'], raw['action'])
        if expected == 'ASK':
            self.assertTrue(result['cart']['pending'])
            self.assertEqual(result['cart']['after'], before)
            self.assertIn('कितनी', result['reply'])

    def test_cannot_invent_quantity_from_handoff(self):
        handoff = 'बहन को फोन दे रही हूँ, वही बताएगी।'
        self.assertTrue(guarded.needs_tail(handoff))
        self.check_action(handoff, 'ASK', 'कर दो')
        self.check_action(handoff, 'CHANGE', 'पाँच, कर दो।', proposal='0')
        self.check_action(handoff+' पाँच मत करना', 'ASK')

    def test_conflict_and_separate_bill(self):
        self.check_action('उनका बिल अलग है, पाँच कर दो', 'KEEP')
        self.check_action('उनका बिल अलग है, पाँच कर दो', 'ASK', before=5)
        self.check_action('बिल अलग, भाई को दे रही हूँ, वो बताएंगे, पाँच कर दो', 'ASK')

    def test_ambiguity_and_correction(self):
        self.check_action('एक सेकंड, पाँच कर दो', 'ASK')
        self.check_action('पाँच कर दो', 'ASK', proposal='0')
        self.check_action('मेरे लिए पाँच थाली', 'CHANGE')
        self.check_action('अब आवाज आ रही है? हमारे लिए तीन ही रखना', 'KEEP', before=5)

    def test_changed_input_stops_replay(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(jaya, 'LOCAL', Path(folder)):
            path=Path(folder)/'bulbul-mixer'/'a.wav'
            path.parent.mkdir()
            path.write_bytes(b'original')
            baseline={'results':[{'sha':jaya.ev.digest(b'original')}]}
            self.assertEqual(list(guarded.inputs(baseline)), [b'original'])
            path.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                list(guarded.inputs(baseline))
