# Settings reference

Every setting can be changed in the app, where it applies instantly and is
saved automatically, or passed on the command line to
`src/aula_screen_sync.py`. App settings are saved in
`%APPDATA%\AULA Screen Sync\settings.json` (Windows) or
`~/AULA Screen Sync/settings.json` (Linux and macOS).

How each setting works internally is explained in [HOW-IT-WORKS.md](HOW-IT-WORKS.md).

## Colours

| In the app | Command line | Default | Range | What it does |
|---|---|---|---|---|
| Brightness | `--brightness` | 1.0 (100%) | 0.1–1 | Overall brightness. Slightly lower often looks *richer*, because very bright LEDs look whiter. |
| Colour depth | `--depth` | 1.5 | 1–3 | How rich colours look. Higher pushes the weaker colour channels down. Too high merges similar colours (pink becomes red). |
| Light colours | `--vivid` | 0.85 | 0–1 | Minimum strength for pastel colours. Higher shows light blue as a clear blue rather than near-white. |
| White areas | `--white-level` | 0.25 | 0–1 | Brightness of white and grey parts of the screen. 0 switches those keys off. |
| Black cut-off | `--black-level` | 40 | 0–255 | Screen areas darker than this switch keys **off**. Raise it if dark backgrounds still glow. |
| Dark colour boost | `--lift` | 0.45 | 0–1 | Brightens dark colours so they stay visible. 0 is true to screen. |
| Soft edges | `--edges` | 0.6 | 0–1 | Dims keys only partly covered by a shape, so curves and angles look smoother. |
| – | `--saturation` | 1.6 | 0–3 | General colour vividness, applied before the steps above. |

## Picture and motion

| In the app | Command line | Default | Options / range | What it does |
|---|---|---|---|---|
| Keyboard | `--keyboard` | auto | `auto`, `hero68`, `f75`, `f75max` | Which keyboard to drive. Auto-detect tries the HERO 68 HE, then the F75 Max, then the F75 / F75 Pro. |
| Screen | `--monitor` | 1 | 1, 2, … | Which screen to mirror (1 = main). The app only shows this choice when there's more than one screen. |
| Lighting | `--mode` | keys | `keys`, `average` | *Per key* mirrors the screen; *Whole keyboard* shows one average colour. |
| Colour picking | `--style` | dominant | `dominant`, `average` | *Main colour*: each key shows the biggest colour family in its area (sharp). *Blend*: a weighted average (soft). |
| Screen area | `--fit` | stretch | `stretch`, `follow`, `middle` | *Whole screen*, *Follow objects* (zooms in on the character or object that stands out), or *Middle strip* (keeps shapes in proportion). |
| Smoothing | `--smoothing` | 0.25 | 0–0.9 | 0 reacts instantly. Higher means slower, smoother fades. |
| Updates / second | `--fps` | 60 | 10–60 | Frame rate. The F75's radio caps it at about 20, and the F75 Max at about 25. |
| Small objects | `--priority` | 4 | 1–12 | How easily colours beat white, grey or black backgrounds. At 4, a colour wins a key once it covers about ⅕ of it. |
| Move left / right | `--shift` | 0 | −3–3 keys | Slides the picture across the keyboard (negative = left). The HERO 68 HE's −1 calibration is built in on top. |
| Move up / down | `--shift-rows` | 0 | −2–2 rows | Slides the picture up or down (negative = up). |

## Command line only

| Option | Default | What it does |
|---|---|---|
| `--region L,T,W,H` | – | Mirror only part of the screen, in % (e.g. `25,25,50,50` = the middle quarter). |
| `--sharpness N` | 0 | Each key reads only the middle N% (0–40) of its tile. |
| `--detail N` | 100 | *Blend* style only: how much more colourful pixels count. |
| `--colours N` | 32 | Maximum colours per frame on the HERO 68 HE (1–32). |
| `--snapshot` | – | Save `snapshot.png` (what's captured, with the key grid, and what's sent) next to the script. The app has a **Save snapshot** button for this. |
| `--test` | – | Test pattern: whole keyboard red, green, blue, then each row a different colour, then a rainbow. |
| `--memory-limit MB` | 100 | If the app uses more memory than this, memory saver switches on (same picture, captured in thin strips). `0` = never. |
| `--quiet` | – | Don't print the frame-rate counter. |

Examples:

```bash
python src/aula_screen_sync.py --fit follow --edges 0.7 --smoothing 0.1   # characters & sprites
python src/aula_screen_sync.py --smoothing 0.55 --white-level 0.15        # films, calmer
python src/aula_screen_sync.py --keyboard f75 --test                      # test an F75
```

## Presets (app)

Presets change only the settings listed. **Reset** restores every default, except
*Keyboard* and *Screen*.

| Preset | Changes |
|---|---|
| Balanced | the defaults |
| Games & moving wallpapers | smoothing 0.1, 60 fps, small objects 6 |
| Films (calm) | smoothing 0.55, 40 fps, white areas 0.15 |
| Extra vivid | depth 2.0, light colours 1.0, white areas 0.1, brightness 0.85 |
| Characters & sprites | Follow objects, soft edges 0.7, smoothing 0.1, small objects 6, white areas 0.2 |


## App options

| Option | What it does |
|---|---|
| Close to tray | The window's ✕ hides the app in the system tray and keeps syncing. Right-click the tray icon → **Quit** to exit. |
| Start with Windows | Starts the app when you log in, syncing (in the tray if *Close to tray* is on). |
| Sync when app opens | Starts mirroring as soon as the app opens. |

## Running on Linux

The app and engine also run on Linux; the installer is Windows-only.

1. `pip install -r src/requirements.txt` (the tray icon may need extra system packages, depending on your desktop).
2. Allow your user to access the keyboards without `sudo`. Create `/etc/udev/rules.d/99-aula-screen-sync.rules`:
   ```
   SUBSYSTEM=="hidraw", ATTRS{idVendor}=="372e", ATTRS{idProduct}=="103e", MODE="0666"
   SUBSYSTEM=="hidraw", ATTRS{idVendor}=="3554", ATTRS{idProduct}=="fa09", MODE="0666"
   SUBSYSTEM=="hidraw", ATTRS{idVendor}=="0c45", ATTRS{idProduct}=="800a", MODE="0666"
   ```
3. Run `sudo udevadm control --reload-rules`, then unplug the keyboard (or receiver) and plug it back in.

Screen capture needs an X11 session. Under Wayland, `mss` may only capture
XWayland windows.
