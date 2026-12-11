# How AULA Screen Sync works

This explains what happens between your screen and your keys, and why it's
built the way it is. For the bytes sent to each keyboard, see
[PROTOCOLS.md](PROTOCOLS.md). For every setting, see [SETTINGS.md](SETTINGS.md).

All the logic lives in `src/aula_screen_sync.py` (the "engine"). The app
window, `src/AULA Screen Sync.pyw`, is a front end around it.

## The pipeline

Up to 60 times a second (about 20 on the F75 and 25 on the F75 Max), the engine runs one frame:

```mermaid
flowchart LR
    A[Capture screen] --> B{Screen area}
    B -->|Whole screen| D
    B -->|Middle strip| D
    B -->|Follow objects| C[Find the object<br>and zoom to it] --> D
    D[Split into one<br>tile per key] --> E[Pick each key's<br>main colour]
    E --> F[Make colours<br>look right on LEDs]
    F --> G[Soft edges]
    G --> H[Smooth over time]
    H --> I{Changed?}
    I -->|yes, or 1 s passed| J[Encode for the<br>keyboard model] --> K[Send over USB / radio]
    I -->|no| A
```

### 1. Capture

- The screen is grabbed with [`mss`](https://pypi.org/project/mss/), which is fast and has no extra dependencies.
- **Display scaling:** on Windows, the process first declares itself *DPI-aware*. Without that, Windows laptops running at 125–150% scaling hand back a scaled or cropped picture, and objects end up on the wrong rows.
- **Sampling:** the frame is sampled down to about 320 pixels wide by taking every Nth pixel. That's plenty of detail for at most 80 keys, and it keeps each frame to a few milliseconds.

### Memory saver

The normal capture grabs the whole screen at full resolution and keeps only every
Nth pixel. That's fast, but the full frame takes `width × height × 4` bytes:
about 8 MB at 1080p, 14 MB at 1440p and 32 MB at 4K, sometimes twice over.

Every few seconds the engine checks its own memory use (`process_memory_mb()`).
If it goes over **100 MB** (`memory_limit`), it switches on **memory saver** for
the rest of the session:

- **Strips:** the screen is grabbed in horizontal strips of about 4 MB (`grab_banded()`), keeping only the downscaled pixels. Strip heights are multiples of the sampling step, so the result is **pixel-for-pixel identical** to the normal capture (there's a test for this).
- **Fresh capture library:** the capture library is restarted, because it keeps an internal buffer as big as the largest grab so far.
- **Release memory:** freed memory is handed back to the operating system.

| Screen | Normal | With memory saver |
|---|---|---|
| 1920×1080 | ~61 MB | not needed |
| 2560×1440 | ~80 MB | not needed |
| 3840×2160 | ~103 MB (peaks ~135) | ~48 MB |

Measured on Linux with a simulated keyboard. Windows numbers are similar.

### 2. Screen area

| Mode | What it does |
|---|---|
| **Whole screen** | The entire screen is squeezed onto the keyboard. |
| **Middle strip** | A keyboard-shaped band across the middle of the screen, so circles stay round. The HERO 68 HE is about 3.5 times wider than it is tall; a 16:9 screen is about 1.8. |
| **Follow objects** | A tracker (`ObjectTracker`) finds the thing that stands out and zooms in on it. Details below. |

**How Follow objects finds its target**

1. **Separate the foreground.** It estimates the background colour (the median of the frame) and marks pixels that differ strongly from it. Full-width or full-height bars, such as the taskbar, the ground in a game, or window borders, are ignored.
2. **Group into objects.** The marked pixels are grouped into connected objects on a coarse grid.
3. **Pick one object.** Each object is scored by its size, multiplied by up to 5× if it's moving (characters move, scenery doesn't) and 1.6× if it's the object already being followed (so the zoom doesn't hop between objects).
4. **Make sure it's clear-cut.** If no object clearly wins (under 40% of the total score, as on a busy wallpaper), it falls back to the whole screen.
5. **Shape the zoom box.** The box around the winner is padded and given the keyboard's proportions. Tall, thin objects such as people may be stretched sideways up to 2.5×, so arms, body and legs land on separate keys.
6. **Glide.** The box moves smoothly towards its target (about a 0.15 s glide). The analysis runs every other frame.
7. **Re-sample in detail.** The zoomed area is taken again from the *full-resolution* capture, so zooming in adds real detail.

### 3. Screen → keys

`key_regions()` gives every key a rectangle (a "tile") of the screen:

- **Rows:** keyboard rows are found from the key positions (5 on the HERO 68 HE, 6 on the F75 and F75 Max), and each row gets an equal share of the screen height.
- **Columns:** within a row, a key's tile runs from halfway to its left neighbour to halfway to its right neighbour. Wide keys like Space get wide tiles.
- **No gaps:** every pixel belongs to exactly one key. An early version sampled only the middle of each key, which left unread bands between rows; objects in those bands vanished.
- **Shift:** *Move left/right* and *Move up/down* slide all tiles by whole keys or rows. Each keyboard model can also carry a built-in calibration. The HERO 68 HE has −1 key, measured on a real keyboard.

### 4. Picking each key's colour

The default style is **Main colour** (`DominantColour`):

1. **Sort into families.** Every pixel in a tile goes into one of 14 colour families: 12 hue slices of 30°, plus *grey/white* (low colourfulness) and *dark* (below the black cut-off).
2. **Pick the winner.** The family covering the most of the tile wins. Neighbouring hue slices count half towards each other, so a colour sitting on a slice boundary isn't split in two.
3. **Colours beat backgrounds.** Grey/white and dark are divided by the *Small objects* priority (default 4), so a colour wins a key once it covers about a fifth of the tile.
4. **Hold steady.** Last frame's winner gets a 15% bonus to stop keys flickering between two close candidates.
5. **Average the winner only.** The key's colour is the average of *only* the winning family's pixels.

**Why not just average the tile?** The first versions did. On a busy screen, red, blue and white in one tile average out to a pale grey, so the whole keyboard turned into "a big white block". Picking one family per key keeps neighbouring colours distinct.

![Simulation: a busy screen of light colours. The previous averaging version vs main colour per key](images/preview-light-colours.png)
*Simulation. Left: the earlier averaging version. Right: main colour per key, with vivid light colours.*

The *Blend* style (`region_means`) is still available. It's an average in which colourful pixels count more.

### 5. Making colours look right on LEDs

LEDs aren't monitors. Dim colours barely show, any mixed-in second or third channel washes a colour out towards white, and white keys bleed light through translucent keycaps. `enhance()` adjusts for this:

| Step | Effect |
|---|---|
| **Black cut-off** | Areas darker than this switch the key fully **off** (default 40/255, which also catches dark-mode window backgrounds). |
| **Colour vs grey** | Pixels with real colour (channel spread above about 0.09) are treated as colours. Greys, whites and creams aren't. |
| **Light colours** | Pastels are pushed to at least 85% saturation, so light blue becomes clear blue instead of near-white. |
| **Dark colour boost** | Dark colours are lifted (`0.45 + 0.55·√v`), so dark blue becomes a visible blue. |
| **White areas** | Greys and whites are dimmed (`v²·0.25`), so they don't drown out the colours. |
| **Colour depth** | The weaker channels are pushed down (`channel^1.5`), so colours look rich rather than pale. Values that are too high merge similar colours (pink becomes red). |
| **Brightness** | Overall scale. |

### 6. Soft edges

When a key's winning colour covers less than about half its tile, the key is dimmed: by up to about 50% at the default strength (60%), and up to 85% at 100%. That's anti-aliasing for a 5×15 "screen": curves and diagonals read as curves instead of staircases.

### 7. Smoothing and sending

- **Smoothing:** colours are blended with the previous frame (an exponential moving average). The *Smoothing* value is defined per 1/30 s, so fades look the same at any frame rate.
- **When to send:** a frame is sent only if some key changed by more than 2 levels, or if a second has passed. The keyboards drop back to their own lighting after a few seconds without data, so the 1 s resend keeps them in live mode.
- **On stop:** the F75 is sent an "idle" frame that hands the lights back. The HERO 68 HE times out by itself.

## Keyboard models

Each keyboard is a `Board` in the `BOARDS` table:

| Field | Meaning |
|---|---|
| `keys` | `(light index, name, x, y, w, h)` for every key, in the keyboard's own units |
| `open()` | finds and opens the right USB/HID interface, or raises a friendly `KeyboardError`. It returns anything with `write(packet)` and `close()`. The F75 Max returns a small wrapper (`F75MaxDevice`) that runs its command/reply handshake inside `write()` |
| `make_encoder()` | turns key colours into packets (see [PROTOCOLS.md](PROTOCOLS.md)) |
| `max_fps` | 60 on the HERO 68 HE (cable), 20 on the F75 (radio), 25 on the F75 Max (cable, command/reply handshake) |
| `base_shift` | built-in left/right calibration, in keys |

Rows, the keyboard's proportions and key spacing are all worked out from `keys`.

**Auto-detect** tries the HERO 68 HE, then the F75 Max, then the F75 / F75 Pro. If a keyboard is found but can't be used, the specific reason is shown instead of moving on, for example "in use by another program", or "F75 is on the cable, use the receiver".

**Adding a model** means adding a `Board`. See [ADDING-A-KEYBOARD.md](ADDING-A-KEYBOARD.md).

## The app

`AULA Screen Sync.pyw` is a tkinter window around the engine.

| Topic | How it works |
|---|---|
| **Threads** | The engine runs on its own thread. It hands the newest key colours and stats to the window, which redraws the preview about 15 times a second. Tkinter is only ever touched from its own thread. |
| **Live settings** | Moving a slider calls `engine.update(...)`, which takes effect on the next frame. Settings that change the key tiles (shift, screen area, monitor) trigger a rebuild of the tiles. |
| **Settings file** | `%APPDATA%\AULA Screen Sync\settings.json`, saved shortly after each change. Settings from the old "HERO68 Screen Sync" name are copied over on first run, and old saved shift values are converted when the built-in calibration was introduced. |
| **Single instance** | A Windows named mutex (`Local\AULAScreenSync`; a lock file on Linux). A second launch leaves a "show window" flag file and exits, and the running copy brings its window to the front. |
| **Tray** | [`pystray`](https://pypi.org/project/pystray/) runs on its own thread. Its clicks go into a queue that the window reads. The icon is colourful while syncing and white when stopped. |
| **Start with Windows** | A small `.bat` file in the user's Startup folder launches the app with `--autostart`. |
| **No console window** | `.pyw` files run with `pythonw`. Output and errors go to `%APPDATA%\AULA Screen Sync\log.txt`. |
| **First run** | If packages are missing, a small "setting up" window installs them with `pip --user`. |

## The installer

`installer/setup.nsi` (built with [NSIS](https://nsis.sourceforge.io)):

1. **No admin password:** installs per user, to `%LOCALAPPDATA%\Programs\AULA Screen Sync`.
2. **Python:** looks for Python 3.9+ in the usual folders, then via `py` and `python`. If none is found, installs Python 3.12 with `winget`. If that fails too, it offers the python.org download page.
3. **Packages:** runs `pip install --user hidapi mss numpy pystray pillow`.
4. **Shortcuts:** creates Desktop and Start menu shortcuts that run the app with `pythonw.exe`, plus an Apps & features entry with an uninstaller.
5. **Replaces the old version:** removes an older "HERO68 Screen Sync" install, keeping settings and Start with Windows.

`installer/uninstaller.nsi` builds a standalone uninstaller. It closes the app, removes it and its shortcuts, and optionally removes settings and the add-on packages. It only deletes a folder that actually contains the app's files.

## Lessons learned

| Problem | Cause | Fix |
|---|---|---|
| Keyboard went haywire with many colours on screen | The HERO 68 HE stores a frame's size in **one byte**. 68 keys with 68 different colours is 340 bytes, and it overflowed. | Merge similar colours down to at most 32 per frame (≤196 bytes). |
| Busy screens became a white block | Averaging different colours gives grey | Pick each key's main colour family instead of averaging |
| Colours looked washed out | LEDs plus translucent keycaps add white to everything | Boost saturation, push down secondary channels, dim whites |
| Small objects disappeared | Gaps between row samples; whites dominating averages | Gap-free tiles, colour priority, Follow objects |
| Objects showed a row too low | Windows display scaling skewed the capture | Make the process DPI-aware |
| F75 over the cable | Its per-key command **saves to flash memory** | Live sync uses the 2.4 GHz real-time command instead |
| F75 Max shares USB IDs with other models | AULA reuses `0C45:800A` (e.g. the S75 Pro) | Check the product string before sending anything |
| Two copies running at once | Nothing stopped a second launch | Single-instance mutex |
| Sync stopped for good after an admin (UAC) prompt or the lock screen | Windows switches to a "secure desktop" that normal apps can't capture, so the screenshot failed and the error ended the sync | Capture failures pause the sync instead: the keyboard keeps its last colours (resent every second), the capture is restarted every ~2 s, and syncing resumes by itself |
| Over 100 MB on 4K screens | Full-resolution frames (32 MB each), plus the capture library's cached buffer | Automatic memory saver: strip capture, then restart the capture library |
