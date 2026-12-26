import base64
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
import wave

from runner import bulbul


def sample():
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setparams((1, 2, 16000, 0, "NONE", ""))
        out.writeframes(b"\x01\x00" * 1600)
    return buffer.getvalue()


class BulbulTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = io.StringIO()
        for ctx in (patch.dict("os.environ", {}, clear=True), redirect_stdout(self.out)):
            ctx.__enter__()
            self.addCleanup(ctx.__exit__, None, None, None)
        mock = patch.object(bulbul, "request_audio")
        self.request = mock.start()
        self.addCleanup(mock.stop)

    def test_preview_needs_no_key(self):
        bulbul.run(root=self.root)
        self.request.assert_not_called()
        self.assertFalse((self.root / ".local").exists())

    def test_missing_key(self):
        with self.assertRaises(ValueError):
            bulbul.run(True, self.root)
        self.request.assert_not_called()

    def test_cache_and_private_key(self):
        (self.root / ".env").write_text('SARVAM_API_KEY="fake-test-secret"')
        self.request.return_value = {"audios": [base64.b64encode(sample()).decode()]}
        bulbul.run(True, self.root)
        bulbul.run(True, self.root)
        self.request.assert_called_once()
        self.assertEqual(self.request.call_args.args[1], "fake-test-secret")
        self.assertNotIn("fake-test-secret", self.out.getvalue())
        self.assertNotIn("fake-test-secret", next(self.root.rglob("run.json")).read_text())
        self.assertEqual(next(self.root.rglob("*.wav")).read_bytes(), sample())

    def test_unresolved_attempt_blocks_new_charge(self):
        (self.root / ".env").write_text("SARVAM_API_KEY=test-only")
        self.request.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            bulbul.run(True, self.root)
        with self.assertRaisesRegex(RuntimeError, "unresolved"):
            bulbul.run(True, self.root)
        self.request.assert_called_once()

    def test_rejects_truncation(self):
        with self.assertRaises(ValueError):
            bulbul.inspect_wav(sample()[:-2])
