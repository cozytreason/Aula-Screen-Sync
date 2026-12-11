<p align="center">
  <img src="docs/images/icon.png" width="96" alt="">
</p>

<h1 align="center">AULA Screen Sync</h1>

<p align="center">
  Make your AULA keyboard's RGB mirror your screen, live.<br>
  Ambient lighting for your keys: games, videos and moving wallpapers spill onto your keyboard.
</p>

<p align="center">
  <img src="docs/images/app-hero68.png" width="620" alt="The AULA Screen Sync app while syncing">
</p>

---

## Supported keyboards

| Keyboard | Connect it with | Status |
|---|---|---|
| **AULA HERO 68 HE** | USB-C cable | ✅ Tested on real hardware |
| **AULA F75 / F75 Pro** | 2.4 GHz receiver (switch on **2.4G**) or Bluetooth | 🧪 Experimental: built from published protocol research, not yet tested on real hardware |
| **AULA F75 Max** | USB-C cable | 🧪 Experimental: built from published protocol research, not yet tested on real hardware |

The app finds whichever one is connected and shows its layout in the live preview. This is the F75 / F75 Pro:

<p align="center">
  <img src="docs/images/app-f75.png" width="520" alt="App with the F75 / F75 Pro layout">
</p>

Want another AULA model? See [Adding a keyboard](docs/ADDING-A-KEYBOARD.md).

## Features

- **Per-key screen mirroring**: each key copies the part of the screen in the same position.
- **Sharp, distinct colours**: each key shows the *main* colour in its area rather than a muddy blend. Colours are boosted to look right on LEDs, and black areas switch keys off.
- **Follow objects**: zooms the keyboard in on the character or sprite that stands out, so its shape fills the keys instead of one or two of them.
- **Soft edges**: keys only partly covered by a shape glow dimmer, so curves and diagonals look smoother.
- **App with live preview**: sliders that apply instantly, presets, a test pattern, and snapshots.
- **Tray mode, Start with Windows, single instance.**
- **Never writes to the keyboard's memory**: stop syncing and your normal lighting comes back by itself.
- **Light on RAM**: about 60 MB at 1080p and 80 MB at 1440p. On bigger screens an automatic memory saver keeps it under 100 MB (about 50 MB at 4K).
- **Windows installer and uninstaller**: installs Python for you if needed.

<p align="center">
  <img src="docs/images/preview-shapes.png" width="820" alt="Before and after: a small character on screen shown on the keyboard">
  <br><sub>Simulation: a small character on screen. Left: whole-screen mode. Right: the "Characters &amp; sprites" preset.</sub>
</p>

## Download and install (Windows 10/11)

1. Go to **[Releases](../../releases)** and download **`AULA Screen Sync.zip`**.
2. Unzip it and run **`AULA Screen Sync Setup.exe`**.
   Windows will probably say *"Windows protected your PC"*, because the installer isn't code-signed. Click **More info → Run anyway**.
3. Follow the steps. Setup installs Python if you don't have it, and adds shortcuts to your Desktop and Start menu.
4. Connect your keyboard (see the table above), close AULA's own software, then open the app and click **Test keyboard**.

The full illustrated guide is [`docs/user-guide.html`](docs/user-guide.html). It's also in the download as `Instructions/Start here.html`.
To remove the app, run **`AULA Screen Sync Uninstaller.exe`**, or use Windows Settings → Apps.

## Run from source

```bash
pip install -r src/requirements.txt
python "src/AULA Screen Sync.pyw"        # the app
python src/aula_screen_sync.py --test    # command line: test pattern
python src/aula_screen_sync.py --help    # all command-line options
```

Needs Python 3.9+. The app also runs on Linux (see [Running on Linux](docs/SETTINGS.md#running-on-linux)). The installer is Windows-only.

## Documentation

| Document | What's in it |
|---|---|
| [User guide](docs/user-guide.html) | Step-by-step setup, every setting, troubleshooting (for end users) |
| [How it works](docs/HOW-IT-WORKS.md) | The pipeline from screen capture to key colours, and the design decisions behind it |
| [Keyboard protocols](docs/PROTOCOLS.md) | Byte-level description of what's sent to each keyboard |
| [Settings reference](docs/SETTINGS.md) | Every app setting and command-line option, with defaults |
| [Adding a keyboard](docs/ADDING-A-KEYBOARD.md) | How to support another AULA model |
| [Building the installer](installer/README.md) | Turning the source into `Setup.exe` |
| [Changelog](CHANGELOG.md) | What changed in each version |

## Project layout

```
src/                     the app
  aula_screen_sync.py    engine: capture, colour processing, keyboard protocols, CLI
  AULA Screen Sync.pyw   app window (tkinter), tray, settings
  *.bat                  double-click launchers
installer/               NSIS scripts + build.py for Setup.exe / Uninstaller.exe
docs/                    documentation, user guide, images
tests/                   protocol and mapping tests (no keyboard needed)
```

## Tests

```bash
pip install pytest
pytest
```

The tests check packet formats, checksums, frame-size limits and the screen-to-key mapping for every supported keyboard, without needing a keyboard.

## Credits

This builds on other people's reverse-engineering work. Thank you to
[hero68-config](https://github.com/MeWeGo/hero68-config) (HERO 68 HE),
[aula-f75](https://github.com/RustamSheoran/aula-f75),
[omarchy-aula-f75](https://github.com/Crucialjun/omarchy-aula-f75) and
[open-aula](https://github.com/hachoangde13/open-aula) (F75), and
[aula75](https://github.com/serpentcarcass/aula75) (F75 Max). Details are in
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

## Licence and disclaimer

[MIT](LICENSE). This is an unofficial tool, not affiliated with or endorsed by AULA. It's provided as is: it only sends the keyboards' live (non-saving) lighting commands, but use it at your own risk.
