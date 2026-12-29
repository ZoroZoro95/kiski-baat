import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from runner import authority as policy, jaya, retest


class Authority(unittest.TestCase):
    def act(self, words, tail='', before=3):
        proposal = jaya.dispatch('5|प्रस्ताव', before)
        return policy.apply(proposal,words,tail,before)['action']

    def test_quantity_requires_permission(self):
        for quantity in ['5 plates','पाँच थालियाँ','पांच थालिया','५ डिब्बे','पाच प्लेटें']:
            self.assertEqual(self.act(quantity),'ASK')
            self.assertEqual(self.act('नर्स से बात करो, वही तय करेंगी। '+quantity),'CHANGE')

    def test_conflicts_and_negation(self):
        for words in ['फोन दे रहा हूं, वो बताएंगे, पाँच प्लेट मत भेजना',
                      'इनसे बात कर लो, वही तय करेंगी, छह थाली',
                      'इनसे बात कर लो, वही तय करेंगी, तीन प्लेट या पाँच प्लेट',
                      'उससे बात करो, पाँच पैकेट','पाँच पैकेट, उससे बात कर लो वो बताएगा']:
            self.assertEqual(self.act(words),'ASK',words)

    def test_keep_original(self):
        for words in ['दूसरों का खाना मत मिलाना, पांच प्लेट', 'हमारे लिए केवल ३ पैकेट हैं, पांच प्लेट',
                      'उनका बिल अलग है, पांच थाली']:
            self.assertEqual(self.act(words),'KEEP',words)

    def test_unresolved_later_edit(self):
        words = 'तीन पैकेट रखिए। जरा ठहरिए। आज कर दो।'
        self.assertTrue(policy.needs_tail(words))
        self.assertEqual(self.act(words,'पाँच कर दो'),'ASK')
        self.assertEqual(self.act('हमारे लिए पांच कर दो'),'CHANGE')

    def test_tail_alone_is_not_permission(self):
        self.assertEqual(self.act('कितने चाहिए?', 'पांच प्लेट'),'ASK')
        self.assertEqual(self.act('फोन दे रही हूं, वही तय करेगा','पांच प्लेट'),'CHANGE')
        self.assertEqual(self.act('तीन थाली',before=5),'ASK')

    def test_replay_preserves_inputs(self):
        with TemporaryDirectory() as directory:
            root=Path(directory)
            source=root/'original'
            dest=root/'retest'
            (source/'inputs').mkdir(parents=True)
            (source/'opening.wav').write_bytes(b'intro')
            (source/'seal').write_text('frozen')
            (source/'inputs'/'case.wav').write_bytes(b'input')
            retest.prepare(source,dest)
            (dest/'opening.wav').write_bytes(b'different')
            with self.assertRaises(ValueError):
                retest.prepare(source,dest)
            self.assertEqual((source/'opening.wav').read_bytes(),b'intro')
