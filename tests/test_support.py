import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('sfxr_support', Path(__file__).resolve().parents[1] / 'scripts/test_support.py')
support = importlib.util.module_from_spec(spec)
spec.loader.exec_module(support)


class SupportTests(unittest.TestCase):
    def test_export_waits_for_complete_header_and_stable_size(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'sound.wav'
            complete = b'RIFF' + struct.pack('<I', 56) + b'WAVE' + bytes(52)
            path.write_bytes(complete[:48])  # Header declares data still unwritten.
            clock = [0.0]

            def sleep(seconds):
                clock[0] += seconds
                if 0.19 < clock[0] < 0.21:
                    path.write_bytes(complete)

            with patch.object(support.time, 'monotonic', side_effect=lambda: clock[0]), patch.object(support.time, 'sleep', side_effect=sleep):
                support.wait_for_export(path, timeout=1, stable_for=0.3)
            self.assertGreaterEqual(clock[0], 0.5)

    def test_missing_or_unfinished_export_fails_explicitly(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'missing.wav'
            for content in [None, b'RIFF' + struct.pack('<I', 1000) + b'WAVE' + bytes(52)]:
                if content is not None:
                    path.write_bytes(content)
                clock = [0.0]
                def sleep(seconds): clock[0] += seconds
                with patch.object(support.time, 'monotonic', side_effect=lambda: clock[0]), patch.object(support.time, 'sleep', side_effect=sleep):
                    with self.assertRaisesRegex(RuntimeError, 'finish writing'):
                        support.wait_for_export(path, timeout=0.5)

    def test_cleanup_failure_keeps_receipt_and_original_exception(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'result.json'
            result = {'passed': False, 'error': 'original test failure'}
            def unload(*args, **kwargs):
                self.assertEqual(json.loads(path.read_text()), result)
                raise subprocess.CalledProcessError(1, args[0])
            with patch.object(support.subprocess, 'run', side_effect=unload):
                with self.assertRaisesRegex(RuntimeError, 'original test failure'):
                    try:
                        raise RuntimeError('original test failure')
                    finally:
                        support.save_result_and_unload(path, result, '123', active_error=True)
            receipt = json.loads(path.read_text())
            self.assertFalse(receipt['passed'])
            self.assertEqual(receipt['error'], 'original test failure')
            self.assertIn('cleanup_error', receipt)

    def test_cleanup_failure_fails_an_otherwise_passing_test(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'result.json'
            with patch.object(support.subprocess, 'run', side_effect=OSError('no pactl')):
                with self.assertRaises(OSError):
                    support.save_result_and_unload(path, {'passed': True}, '123')
            self.assertFalse(json.loads(path.read_text())['passed'])


if __name__ == '__main__':
    unittest.main()
