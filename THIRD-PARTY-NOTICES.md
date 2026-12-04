# Third-party notices and acknowledgements

AULA Screen Sync is an independent, unofficial project. It isn't affiliated
with or endorsed by AULA. It talks to keyboards using protocols that other
people reverse-engineered and published. Thank you to them.

## Material included in this repository

### hero68-config (AULA HERO 68 HE)
- Project: https://github.com/MeWeGo/hero68-config
- Used for: the HERO 68 HE USB protocol (live-colour command, packet format,
  checksum), and the key layout table (key ids and positions) in
  `src/aula_screen_sync.py` (`KEYS`).
- Licence: MIT

```
MIT License

Copyright (c) 2026 Ali Efe

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### aula75 (AULA F75 Max)
- Project: https://github.com/serpentcarcass/aula75
- Used for: the F75 Max real-time lighting protocol (`04 20` frame sequence,
  status handling) and the key layout table (`F75MAX_KEYS`: light indices and
  positions, from the vendor driver's `layouts/rgb-keyboard.xml`) in
  `src/aula_screen_sync.py`.
- Licence: MIT

```
MIT License

Copyright (c) 2026 Ruslan Pohorilyi

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### AULA F75 key layout
- The F75 / F75 Pro key list in `src/aula_screen_sync.py` (`F75_KEYS`: key
  names, light indices and positions) is factual data from AULA's own driver
  configuration file (`KB.ini`), as published by
  [open-aula](https://github.com/hachoangde13/open-aula).

## Projects whose published research this is based on (no code copied)

| Project | What it documented |
|---|---|
| [hachoangde13/open-aula](https://github.com/hachoangde13/open-aula) | AULA F75 (SinoWealth `CDevG5KB`) USB protocol and key layout |
| [RustamSheoran/aula-f75](https://github.com/RustamSheoran/aula-f75) | F75 2.4 GHz live-colour stream (report `0x13`, command `0x88`), its framing and checksum |
| [Crucialjun/omarchy-aula-f75](https://github.com/Crucialjun/omarchy-aula-f75) (MIT) | F75 USB and dongle protocol, with evidence for each claim, including that per-key colours over USB are a stored ("Self-define") write |
| [ggottes/AulaBridge](https://github.com/ggottes/AulaBridge) | Confirms the F75 Pro uses the same USB IDs as the F75 |

## Python packages used at run time
Installed from PyPI on first run, not bundled here:

| Package | Licence | Used for |
|---|---|---|
| [hidapi](https://pypi.org/project/hidapi/) | BSD / GPL-3 / HIDAPI licence (your choice) | talking to the keyboard |
| [mss](https://pypi.org/project/mss/) | MIT | screen capture |
| [numpy](https://pypi.org/project/numpy/) | BSD-3-Clause | image maths |
| [pystray](https://pypi.org/project/pystray/) | LGPL-3.0 | tray icon |
| [Pillow](https://pypi.org/project/pillow/) | MIT-CMU (HPND) | tray icon image |

The Windows installer is built with [NSIS](https://nsis.sourceforge.io) (zlib licence).
