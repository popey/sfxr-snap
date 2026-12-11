#!/usr/bin/env python3
"""Exercise Sfxr presets, PulseAudio output, WAV export and reopen on isolated X11."""
import argparse
import array
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from PIL import ImageGrab, ImageStat
from test_support import require, save_result_and_unload, wait_for_export


def call(*args):
    return subprocess.check_output(args, text=True).strip()


def xdo(*args):
    return call('xdotool', *args)


def click(window, x, y):
    xdo('mousemove', '--window', window, str(x), str(y))
    xdo('mousedown', '1')
    time.sleep(0.12)
    xdo('mouseup', '1')
    time.sleep(0.4)


def capture(window, path):
    g = dict(re.findall(r'(X|Y|WIDTH|HEIGHT)=(-?\d+)', xdo('getwindowgeometry', '--shell', window)))
    x, y, w, h = (int(g[k]) for k in ('X', 'Y', 'WIDTH', 'HEIGHT'))
    require((w, h) == (640, 480), g)
    shot = ImageGrab.grab(bbox=(x, y, x+w, y+h), xdisplay=os.environ['DISPLAY'])
    shot.save(path)
    require(max(ImageStat.Stat(shot.convert('RGB')).stddev) > 10, 'blank editor')


def export(window, path, rate, width):
    click(window, 540, 389)
    xdo('type', '--clearmodifiers', '--delay', '15', str(path.with_suffix('')))
    xdo('key', 'Return')
    wait_for_export(path)
    shutil.copy2(path, Path('test-results').resolve()/path.name)
    with wave.open(str(path), 'rb') as w:
        require(w.getparams()[:3] == (1, width, rate), w.getparams())
        frames = w.getnframes()
        pcm = w.readframes(frames)
        require(len(pcm) == frames * width, 'WAV data ended before its declared sample count')
    data = path.read_bytes()
    require(int.from_bytes(data[4:8], 'little') == len(data)-8, 'RIFF size differs from file size')
    require(len(data) == 44 + frames*width + (frames*width)%2, 'WAV data size or RIFF padding is incorrect')
    samples = array.array('h', pcm) if width == 2 else [x-128 for x in pcm]
    peak = max(abs(x) for x in samples)
    rms = (sum(x*x for x in samples) / len(samples)) ** 0.5
    require(0.01 < frames/rate < 10 and peak > (100 if width == 2 else 3) and rms > (20 if width == 2 else 1), 'WAV duration or signal level is invalid')
    return {'rate': rate, 'width': width, 'frames': frames, 'peak': peak, 'rms': rms,
            'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, help='native-only images directory')
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    require(command, 'Application command required')
    evidence = Path('test-results').resolve()
    evidence.mkdir(exist_ok=True)
    result = {'command': command, 'passed': False, 'checks': [], 'wav': {}}
    # Sfxr opens quickly; wait until Openbox advertises activation support.
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        wm = subprocess.run(['xprop', '-root', '_NET_SUPPORTED'], text=True, capture_output=True)
        if wm.returncode == 0 and '_NET_ACTIVE_WINDOW' in wm.stdout:
            break
        time.sleep(0.1)
    else:
        raise AssertionError('X11 window manager did not become ready')
    sink = 'sfxr_test_' + str(os.getpid())
    module = call('pactl', 'load-module', 'module-null-sink', 'sink_name='+sink, 'rate=44100', 'channels=1')
    try:
        with tempfile.TemporaryDirectory(prefix='sfxr-test-', dir=Path.home()) as tmp:
            root = Path(tmp)
            if args.assets:
                shutil.copytree(args.assets, root/'images')
            env = dict(os.environ, PULSE_SINK=sink, SDL_AUDIODRIVER='pulseaudio')
            for attempt in (1, 2):
                with (evidence/f'launch-{attempt}.log').open('w') as log:
                    process = subprocess.Popen(command, cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT)
                    recorder = None
                    try:
                        deadline = time.monotonic()+60
                        window = ''
                        while time.monotonic() < deadline:
                            require(process.poll() is None, f'application exited {process.returncode}')
                            found = subprocess.run(['xdotool', 'search', '--onlyvisible', '--name', '^sfxr$'], text=True, capture_output=True)
                            if found.returncode == 0:
                                window = found.stdout.splitlines()[-1]
                                break
                            time.sleep(0.25)
                        require(window, 'editor not visible')
                        xdo('windowactivate', '--sync', window)
                        time.sleep(2)
                        capture(window, evidence/f'editor-{attempt}.png')
                        if attempt == 1:
                            raw = evidence/'playback.s16le'
                            with raw.open('wb') as audio:
                                recorder = subprocess.Popen(['parec', '--device='+sink+'.monitor', '--format=s16le', '--rate=44100', '--channels=1'], stdout=audio)
                                time.sleep(1)
                                # Several presets use different synthesis paths.
                                for y in (44, 74, 104):
                                    click(window, 50, y)
                                    time.sleep(1)
                                recorder.terminate()
                                recorder.wait(timeout=5)
                            samples = array.array('h', raw.read_bytes())
                            require(len(samples) > 44100 and max(abs(x) for x in samples) > 100, 'silent PulseAudio playback')
                            result['checks'].append('coin/laser/explosion presets produce captured PulseAudio output')
                            click(window, 50, 44)
                            click(window, 420, 39)  # Sine makes repeated exports deterministic.
                            time.sleep(1)
                            a = export(window, root/'sound-44.wav', 44100, 2)
                            b = export(window, root/'repeat-44.wav', 44100, 2)
                            require(a['sha256'] == b['sha256'], 'same sound exported different PCM')
                            click(window, 540, 419)
                            click(window, 540, 449)
                            c = export(window, root/'sound-22.wav', 22050, 1)
                            require(abs(a['frames']/44100-c['frames']/22050) < 0.001, 'Export durations differ across sample rates')
                            for path in root.glob('*.wav'):
                                shutil.copy2(path, evidence/path.name)
                            result['wav'] = {'44khz16bit': a, 'repeat': b, '22khz8bit': c}
                            result['checks'].append('non-silent deterministic WAV export, 44100Hz/16bit and 22050Hz/8bit')
                            capture(window, evidence/'after-export.png')
                        time.sleep(3)
                        require(process.poll() is None, 'Application exited before the quit check')
                        xdo('key', '--clearmodifiers', 'alt+F4')
                        require(process.wait(timeout=15) == 0, 'unclean quit')
                        result['checks'].append(f'launch {attempt}: render, survive and clean quit')
                    finally:
                        for child in (recorder, process):
                            if child is not None and child.poll() is None:
                                child.terminate()
                                try:
                                    child.wait(timeout=5)
                                except subprocess.TimeoutExpired:
                                    child.kill()
                                    child.wait()
            result['passed'] = True
    except Exception as error:
        result['error'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        save_result_and_unload(evidence/'result.json', result, module,
                               active_error=sys.exc_info()[0] is not None)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
