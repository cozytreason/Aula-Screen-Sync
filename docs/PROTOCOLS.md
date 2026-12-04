# Keyboard protocols

What AULA Screen Sync sends to each keyboard, byte by byte. Both keyboards
are driven with their **live / real-time** lighting command. Nothing is
written to the keyboard's settings or memory, and each keyboard returns to
its own lighting a few seconds after the last frame.

The implementation is in `src/aula_screen_sync.py`, and `tests/test_protocols.py`
checks it. These protocols aren't official. They were reverse-engineered by the
projects credited in [THIRD-PARTY-NOTICES.md](../THIRD-PARTY-NOTICES.md).

| | HERO 68 HE | F75 / F75 Pro |
|---|---|---|
| Connection used | USB-C cable | 2.4 GHz receiver or Bluetooth |
| USB IDs | `372E:103E` | receiver `3554:FA09`, Bluetooth `3554:FA07` |
| HID interface | vendor page `0xFF60` (or any `≥ 0xFF00`) | vendor page `0xFF02` |
| Report | output report `0x09`, 64 bytes | output report `0x13`, 20 bytes |
| Data per packet | 56 bytes | 14 bytes |
| Frame limit | 255 bytes in total (one-byte counter); we stay ≤ 196 | we use ≤ 10 packets = 140 bytes (the protocol allows 14) |
| Frame rate | up to 60 / s | about 20 / s |
| Tested on hardware | ✅ yes | 🧪 not yet |

## Shared idea: colour groups

Both keyboards take a frame as a list of **colour groups**:

```
r  g  b  n  key₁ key₂ … keyₙ     ← one group: a colour + the n keys that get it
r  g  b  n  key₁ …               ← next group
```

- Each group costs `4 + n` bytes.
- Keys that aren't listed stay **off**, so black keys cost nothing.
- `key` is the keyboard's own **light index** (tables at the bottom of this page).

Both keyboards limit the frame size, so too many different colours make a frame
too big. The encoder (`FrameEncoder.groups`) **merges the most similar colours**
until the frame fits:
- **Which pair merges:** the one with the smallest `distance² × (size₁·size₂)/(size₁+size₂)`, so small, similar groups merge first.
- **Steady palette:** keys that were in the same group last frame are cheaper to merge again, which stops the palette flickering.

## AULA HERO 68 HE

Source: [hero68-config](https://github.com/MeWeGo/hero68-config) (MIT). Confirmed on a real keyboard.

### Packet (64 bytes)

| Byte | Value |
|---|---|
| 0 | `0x09`: report id |
| 1 | `0x08`: lighting command |
| 2 | `0x01` = per-key colour groups, `0x02` = whole keyboard one colour |
| 3 | `0x00` |
| 4 | total packets in this frame (at least 1) |
| 5 | this packet's number, from 0 |
| 6 | number of data bytes in this packet (≤ 56) |
| 7–62 | data: a slice of the colour-group list (groups may continue into the next packet) |
| 63 | checksum: chosen so **all 64 bytes add up to 255** (mod 256) |

**Whole keyboard:** command `08 02`, a single packet with data `r g b`.

### The one-byte limit

The keyboard counts the frame's total size in a single byte. Frames over 255
bytes overflow and the lighting glitches. That was the cause of the
"goes haywire on busy screens" bug in early versions. With 68 keys, at most
32 colours fit: `68 + 32 × 4 = 196` bytes, safely under 255.

### Timing

The keyboard returns to its own lighting about 3 seconds after the last
frame. The engine resends at least once a second while syncing.

## AULA F75 / F75 Pro

Sources: [aula-f75](https://github.com/RustamSheoran/aula-f75) (live stream framing),
[omarchy-aula-f75](https://github.com/Crucialjun/omarchy-aula-f75) and
[open-aula](https://github.com/hachoangde13/open-aula) (USB protocol, key layout).
The F75 Pro has the same hardware and USB IDs as the F75.
**Not yet tested on a real keyboard.**

### Why not the USB cable?

Over the cable (`258A:010C`), the F75 uses 520-byte feature reports (report id `0x06`).
Its per-key colour command (`0x06`, AULA's "Self-define") **stores the colours in
the keyboard's flash memory**. Sending that 20 times a second would wear the
flash out. If the F75 is found only on the cable, the app explains this
instead of syncing.

### Live packet (20 bytes, through the receiver or Bluetooth)

| Byte | Value |
|---|---|
| 0 | `0x13`: report id |
| 1 | `0x88`: real-time ("music mode") colour command |
| 2 | total packets in this frame |
| 3 | this packet's number, from 0 |
| 4 | `0x10 + data length`: `0x1E` for a full packet, less for the last one |
| 5–18 | data: 14 bytes of the colour-group list |
| 19 | checksum: `sum(bytes 0–18) & 0xFF` |

**Idle frame** (ends live mode, so the keyboard shows its own lighting again):

```
13 88 01 00 23 00 00 00 00 00 00 00 00 00 00 00 00 00 00 BF
```

### Fitting the radio budget

Each frame has at most 10 packets × 14 bytes = **140 bytes**:
- **Colours:** each lit key costs 1 byte and each colour 4, so the number of colours is fitted to what's left after the lit keys.
- **Very busy screens:** if more keys are lit than can fit (more than 136), the dimmest keys are left off.
- **Whole keyboard:** there's no whole-keyboard command, so all 80 keys are sent as one colour group.

## Light indices

<details><summary><b>AULA HERO 68 HE</b>: 68 keys, 5 rows</summary>

| Row | Keys (name = light index) |
|---|---|
| 1 | `Esc`=1, `1`=15, `2`=16, `3`=17, `4`=18, `5`=19, `6`=20, `7`=21, `8`=22, `9`=23, `0`=24, `-_`=25, `=+`=26, `Backspace`=27, `Insert`=98 |
| 2 | `Tab`=28, `Q`=29, `W`=30, `E`=31, `R`=32, `T`=33, `Y`=34, `U`=35, `I`=36, `O`=37, `P`=38, `[{`=39, `]}`=40, `\ \|`=41, `Delete`=99 |
| 3 | `Caps`=42, `A`=43, `S`=44, `D`=45, `F`=46, `G`=47, `H`=48, `J`=49, `K`=50, `L`=51, `;:`=52, `' "`=53, `Enter`=54, `PgUp`=102 |
| 4 | `L_Shift`=55, `Z`=56, `X`=57, `C`=58, `V`=59, `B`=60, `N`=61, `M`=62, `,<`=63, `.>`=64, `/?`=65, `R_Shift`=66, `Up`=74, `PgDn`=103 |
| 5 | `L_Ctrl`=67, `L_WIN`=68, `L_Alt`=69, `Space`=70, `R_Alt`=71, `Fn1`=72, `R_Ctrl`=73, `Left`=76, `Down`=75, `Right`=77 |

</details>

<details><summary><b>AULA F75 / F75 Pro</b>: 80 keys, 6 rows</summary>

| Row | Keys (name = light index) |
|---|---|
| 1 | `Esc`=0, `F1`=12, `F2`=18, `F3`=24, `F4`=30, `F5`=36, `F6`=42, `F7`=48, `F8`=54, `F9`=60, `F10`=66, `F11`=72, `F12`=78 |
| 2 | ```=1, `1`=7, `2`=13, `3`=19, `4`=25, `5`=31, `6`=37, `7`=43, `8`=49, `9`=55, `0`=61, `-`=67, `=`=73, `Backspace`=79, `Delete`=85 |
| 3 | `Tab`=2, `Q`=8, `W`=14, `E`=20, `R`=26, `T`=32, `Y`=38, `U`=44, `I`=50, `O`=56, `P`=62, `[`=68, `]`=74, `\`=80, `PgUp`=86 |
| 4 | `CapsLock`=3, `A`=9, `S`=15, `D`=21, `F`=27, `G`=33, `H`=39, `J`=45, `K`=51, `L`=57, `;`=63, `'`=69, `Enter`=81, `PgDn`=87 |
| 5 | `LShift`=4, `Z`=10, `X`=16, `C`=22, `V`=28, `B`=34, `N`=40, `M`=46, `,`=52, `.`=58, `/`=64, `RShift`=70, `Up`=82, `End`=88 |
| 6 | `LCtrl`=5, `LWin`=11, `LAlt`=17, `Space`=35, `FN`=53, `RCtrl`=59, `Left`=77, `Down`=83, `Right`=89 |

</details>

Positions (x, y, width, height) for every key are in `KEYS` and `F75_KEYS` in `src/aula_screen_sync.py`.
