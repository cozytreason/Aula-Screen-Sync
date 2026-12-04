# Adding a keyboard

AULA Screen Sync drives each keyboard model through a `Board` entry in
`src/aula_screen_sync.py`. Supporting a new model means answering four
questions, then filling in a `Board`.

## 1. Is there a *live* lighting command?

This is the important one. Many keyboards only have a per-key command that
**saves** colours to the keyboard's flash memory (often called "custom",
"self-define" or "per-key profile"). Flash wears out after a limited number of
writes, so streaming 20+ frames a second through such a command can damage
the keyboard. **Don't use a saving command for live sync.**

Look for a command the vendor's software uses for live effects, such as
"music mode", "audio visualiser", "screen sync" or "game lighting". It
usually:
- sends small packets continuously,
- doesn't need a separate "save" or "apply" step, and
- stops having an effect a few seconds after the packets stop (the keyboard returns to its own lighting).

Good sources are other open-source projects for the same keyboard, OpenRGB or
SignalRGB device code, and USB captures of the vendor software (Wireshark +
USBPcap on Windows) while its music mode runs.

## 2. How do you reach it?

You need:
- the USB **vendor and product IDs** for the connection that supports live lighting (cable, receiver or Bluetooth can differ),
- the HID **usage page** of the vendor interface, and
- the **report id** and **packet size**.

`hid.enumerate()` lists all of these:

```python
import hid
for d in hid.enumerate():
    print(hex(d["vendor_id"]), hex(d["product_id"]), hex(d["usage_page"]), d["product_string"])
```

## 3. What's the packet format?

You need to know:
- how a frame is split into packets (header, sequence numbers, totals),
- the checksum, if any,
- how colours are given: a full RGB array or one record per key (like the F75 Max), or colour groups (like the HERO 68 HE and F75); see [PROTOCOLS.md](PROTOCOLS.md), and
- any limit on frame size or packets per frame.

## 4. What's the key layout?

For every key, you need its **light index** (the number the protocol uses) and
its **position and size** (any units). Vendor software often ships these in a
config or layout file, such as AULA's `KB.ini`.

## Adding the Board

```python
NEWKB_KEYS = [
    # (light index, name, x, y, w, h)
    (0, "Esc", 30, 30, 25, 27),
    ...
]

class NewKbEncoder(FrameEncoder):
    def encode(self, colours):                 # list of (light index, (r, g, b))
        groups = self.groups(colours)          # merged colour groups; black keys left out
        ...                                    # build this keyboard's packets
        return [packet1, packet2, ...]         # bytes, report id first

    def whole(self, r, g, b):                  # whole keyboard one colour
        return self.encode([(k[0], (r, g, b)) for k in NEWKB_KEYS])

    def idle(self):                            # packets that hand the lights back (or [])
        return []

def open_newkb():
    # find the vendor interface, open it, return the hid.device()
    # raise KeyboardError("friendly message") if it isn't there
    ...

BOARDS["newkb"] = Board("newkb", "AULA New Keyboard", "New Keyboard", NEWKB_KEYS,
                        open_newkb, lambda colours=MAX_COLOURS: NewKbEncoder(colours),
                        max_fps=30)
```

Rows, proportions and key spacing are worked out from the key positions
automatically. If a frame needs more than plain writes (for example a command
and reply handshake), `open_newkb()` can return a small wrapper object with
`write(frame)` and `close()`, like `F75MaxDevice`. Then:

1. **Auto-detect:** add the board's id to the `order` list in `detect_board()`.
2. **App:** add it to `KEYBOARD_CHOICES` in `AULA Screen Sync.pyw`.
3. **Command line:** add it to `--keyboard` choices in `main()`.
4. **Tests:** add packet tests to `tests/test_protocols.py`, comparing against a reference implementation if one exists.
5. **First hardware test:** run `--test` first. The rows should light top to bottom in red, orange, yellow, green, blue (and purple for a 6th row).
6. **Calibration:** if things look shifted on real hardware, set `base_shift` (in keys).

Please open an issue or pull request with what you find. Byte-level notes are
useful even without code.
