# sfxr-snap

[![sfxr](https://snapcraft.io/sfxr/badge.svg)](https://snapcraft.io/sfxr)
[![sfxr](https://snapcraft.io/sfxr/trending.svg?name=0)](https://snapcraft.io/sfxr)

![Alt](https://repobeats.axiom.co/api/embed/ddcc1f2110886cee8d5afff72ac39fd3d4cd6438.svg "Repobeats analytics image")

[![Get it from the Snap Store](https://snapcraft.io/static/images/badges/en/snap-store-black.svg)](https://snapcraft.io/sfxr)

The core24 recipe pins the same upstream fork commit as legacy edge revision 46.
It builds with CMake, the current GNOME extension and Ubuntu's SDL 1.2 compatibility
library. The small source patch clears the full audio buffer after a sound ends
and writes correct WAV sample counts at every export rate, with RIFF padding
for odd-sized 8-bit data.

CI builds, runs the audio-tail regression, reviews and strictly installs the snap.
On isolated X11, `scripts/installed-test.py -- snap run sfxr` captures preset
playback through a dedicated PulseAudio null sink, validates deterministic WAV
exports at 44100 Hz/16 bit and 22050 Hz/8 bit, and checks clean quit/reopen. It
retains screenshots, PCM, WAV files and results in `test-results/`. This exercises
software playback/export; physical audio hardware is outside its scope.

There is no automatic Store publication in this workflow. Stable promotion stays
manual.
