"""Failure-safe helpers for the installed Sfxr regression."""
import json
import subprocess
import time


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def wait_for_export(path, timeout=10, stable_for=0.3):
    deadline = time.monotonic() + timeout
    previous = None
    stable_since = None
    while time.monotonic() < deadline:
        try:
            stat = path.stat()
            with path.open('rb') as stream:
                header = stream.read(12)
            complete = (stat.st_size > 44 and header[:4] == b'RIFF' and
                        header[8:12] == b'WAVE' and
                        int.from_bytes(header[4:8], 'little') + 8 == stat.st_size)
            current = (stat.st_size, stat.st_mtime_ns) if complete else None
        except FileNotFoundError:
            current = None
        now = time.monotonic()
        if current is None or current != previous:
            stable_since = now if current is not None else None
        elif stable_since is not None and now - stable_since >= stable_for:
            return
        previous = current
        time.sleep(0.1)
    raise RuntimeError('WAV export did not appear and finish writing before timeout')


def save_result_and_unload(path, result, module, active_error=False):
    # Keep the primary test receipt even if PulseAudio cleanup fails.
    path.write_text(json.dumps(result, indent=2) + '\n')
    try:
        subprocess.run(['pactl', 'unload-module', module], check=True,
                       capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError) as error:
        result['passed'] = False
        result['cleanup_error'] = type(error).__name__ + ': null sink unload failed'
        path.write_text(json.dumps(result, indent=2) + '\n')
        if not active_error:
            raise
