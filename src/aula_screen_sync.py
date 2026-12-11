"""
AULA Screen Sync
================
Mirrors your screen onto an AULA keyboard's per-key RGB, live.
Each key copies the colour of the matching part of the screen
(Esc = top-left of the screen, arrow keys = bottom-right, and so on).

Supported keyboards:
  * AULA HERO 68 HE    - USB-C cable
  * AULA F75 / F75 Pro - 2.4 GHz receiver or Bluetooth
  * AULA F75 Max       - USB-C cable

Talks to the keyboard directly with its live-colour command, so no OpenRGB
or AULA software is needed. Nothing is written to the keyboard's memory:
stop the script and it returns to your saved lighting after a few seconds.

Protocol credits (open-source reverse-engineering):
  HERO 68 HE: hero68-config (github.com/MeWeGo/hero68-config, MIT licence)
  F75 Max:    aula75 (github.com/serpentcarcass/aula75, MIT licence)
  F75:        aula-f75 (github.com/RustamSheoran/aula-f75),
              omarchy-aula-f75 (github.com/Crucialjun/omarchy-aula-f75),
              open-aula (github.com/hachoangde13/open-aula)

Run:  python aula_screen_sync.py          (Ctrl+C to stop)
      python aula_screen_sync.py --help   (all options)
"""

import argparse
import signal
import subprocess
import sys
import gc
import os
import threading
import time
import traceback


def _pause():
    """Keep the window open when the script was started by double-clicking."""
    try:
        input("\nPress Enter to close this window...")
    except Exception:
        pass


def _ensure_packages():
    """Install the packages this script needs the first time it runs."""
    try:
        import numpy, hid, mss  # noqa: F401
        return
    except ImportError:
        pass
    print("First run: installing the packages this needs (hidapi, mss, numpy)...")
    print("This takes about a minute and only happens once.\n")
    cmd = [sys.executable, "-m", "pip", "install", "--user", "hidapi", "mss", "numpy"]
    if subprocess.call(cmd) != 0:
        print("\nCouldn't install the packages automatically.")
        print("Open Command Prompt and run:  py -m pip install hidapi mss numpy")
        _pause()
        sys.exit(1)
    import site, importlib
    try:
        sys.path.append(site.getusersitepackages())
    except Exception:
        pass
    importlib.invalidate_caches()
    print("\nInstalled.\n")


_ensure_packages()


def _make_dpi_aware():
    """
    Windows laptops usually run at 125-150% display scaling. Without this, the
    screen capture can see a scaled/cropped picture and put things on the
    wrong keys (e.g. an object in the lower-middle lighting the bottom row).
    """
    if sys.platform != "win32":
        return
    import ctypes
    for call in (lambda: ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)),
                 lambda: ctypes.windll.shcore.SetProcessDpiAwareness(2),
                 lambda: ctypes.windll.user32.SetProcessDPIAware()):
        try:
            if call():
                return
        except Exception:
            pass


_make_dpi_aware()

import numpy as np  # noqa: E402
import hid          # noqa: E402  (pip package "hidapi")
import mss          # noqa: E402
import mss.tools    # noqa: E402
import os           # noqa: E402


# --------------------------------------------------------------------------- #
# Keyboard protocol
# --------------------------------------------------------------------------- #
VENDOR_ID = 0x372E
PRODUCT_ID = 0x103E
REPORT_ID = 9
PACKET_LEN = 63          # payload bytes after the report id
MAX_DATA = 56            # data bytes per packet (bytes 6..61)

# (pos, name, x, y, w, h) - key ids and physical positions from AULA's configurator
KEYS = [
    (1, "Esc", 11, 11, 34, 33),
    (98, "Insert", 650, 12, 34, 33),
    (15, "1", 54, 12, 34, 33),
    (16, "2", 96, 12, 34, 33),
    (17, "3", 140, 12, 34, 33),
    (18, "4", 183, 12, 34, 33),
    (19, "5", 225, 12, 34, 33),
    (20, "6", 268, 12, 34, 33),
    (21, "7", 310, 12, 34, 33),
    (22, "8", 353, 12, 34, 33),
    (23, "9", 396, 12, 34, 33),
    (24, "0", 439, 12, 34, 33),
    (25, "-_", 481, 12, 34, 33),
    (26, "=+", 526, 12, 34, 33),
    (27, "Backspace", 566, 12, 77, 33),
    (28, "Tab", 11, 52, 56, 33),
    (29, "Q", 76, 52, 34, 33),
    (30, "W", 119, 52, 34, 33),
    (31, "E", 161, 52, 34, 33),
    (32, "R", 204, 52, 34, 33),
    (33, "T", 246, 52, 34, 33),
    (34, "Y", 289, 52, 34, 33),
    (35, "U", 331, 52, 34, 33),
    (36, "I", 374, 52, 34, 33),
    (37, "O", 417, 52, 34, 33),
    (38, "P", 459, 52, 34, 33),
    (39, "[{", 503, 52, 34, 33),
    (40, "]}", 545, 52, 34, 33),
    (41, "\\ |", 587, 52, 56, 34),
    (99, "Delete", 650, 51, 34, 33),
    (42, "Caps", 10, 91, 68, 33),
    (43, "A", 85, 91, 34, 33),
    (44, "S", 129, 91, 34, 33),
    (45, "D", 171, 91, 34, 33),
    (46, "F", 215, 91, 34, 33),
    (47, "G", 256, 91, 34, 33),
    (48, "H", 300, 91, 34, 33),
    (49, "J", 341, 91, 34, 33),
    (50, "K", 384, 91, 34, 33),
    (51, "L", 428, 91, 34, 33),
    (52, ";:", 471, 91, 34, 33),
    (53, "' \"", 513, 91, 34, 33),
    (54, "Enter", 555, 91, 87, 33),
    (102, "PgUp", 650, 91, 34, 33),
    (55, "L_Shift", 10, 131, 88, 33),
    (56, "Z", 108, 131, 34, 33),
    (57, "X", 150, 131, 34, 33),
    (58, "C", 194, 131, 34, 33),
    (59, "V", 235, 131, 34, 33),
    (60, "B", 278, 131, 34, 33),
    (61, "N", 320, 131, 34, 33),
    (62, "M", 363, 131, 34, 33),
    (63, ",<", 407, 131, 34, 33),
    (64, ".>", 449, 131, 34, 33),
    (65, "/?", 492, 131, 34, 33),
    (66, "R_Shift", 531, 131, 69, 32),
    (74, "Up", 606, 131, 34, 33),
    (103, "PgDn", 650, 131, 34, 33),
    (67, "L_Ctrl", 11, 171, 45, 33),
    (68, "L_WIN", 64, 171, 44, 33),
    (69, "L_Alt", 119, 171, 42, 33),
    (70, "Space", 173, 171, 257, 33),
    (71, "R_Alt", 436, 171, 34, 33),
    (72, "Fn1", 478, 171, 34, 33),
    (76, "Left", 563, 171, 34, 33),
    (75, "Down", 606, 171, 34, 33),
    (77, "Right", 650, 171, 34, 33),
    (73, "R_Ctrl", 522, 171, 34, 33),
]


def build_packet(header, data=b""):
    p = bytearray(PACKET_LEN)
    p[:len(header)] = bytes(header)
    if p[3] == 0:
        p[3] = 1
    if data:
        p[5] = len(data)
        p[6:6 + len(data)] = data
    p[-1] = 255 - (REPORT_ID + sum(p[:-1])) % 256
    return bytes([REPORT_ID]) + bytes(p)


def frame_whole_board(r, g, b):
    """One colour for the whole board (command 08 02)."""
    return [build_packet([0x08, 0x02, 0, 1, 0], bytes([r, g, b]))]


MAX_COLOURS = 32   # the keyboard counts a frame's total size in ONE byte:
                   # 68 key ids + 32 colours * 4 bytes = 196 bytes, safely under 255.
                   # Sending more than that overflows it and the lighting glitches.


class FrameEncoder:
    """
    Turns per-key colours into keyboard packets (command 08 01).
    Format: groups of [r, g, b, n, pos * n], all groups concatenated, then cut
    into 56-byte packets. If there are more than MAX_COLOURS different colours,
    the most similar ones are merged (weighted by how many keys use them).
    Merges prefer keys that were grouped together last frame, so the
    palette doesn't jump around between frames.
    """

    def __init__(self, max_colours=MAX_COLOURS):
        self.max_colours = max(1, min(int(max_colours), MAX_COLOURS))
        self.prev_group = {}      # pos -> group id used last frame

    def groups(self, colours, max_colours=None):
        """
        colours: list of (pos, (r, g, b)). Black keys are left out (= off).
        Returns [((r, g, b), [pos, ...]), ...] with at most max_colours groups.
        """
        limit = self.max_colours if max_colours is None else max(1, int(max_colours))
        uniq = {}
        for pos, c in colours:
            uniq.setdefault(tuple(int(v) for v in c), []).append(pos)
        uniq.pop((0, 0, 0), None)
        if not uniq:
            self.prev_group = {}
            return []

        cols = np.array(list(uniq.keys()), dtype=np.float64)
        members = [list(m) for m in uniq.values()]
        sizes = np.array([len(m) for m in members], dtype=np.float64)
        prior = np.array([self._prior(m) for m in members])
        alive = np.ones(len(cols), dtype=bool)

        while alive.sum() > limit:
            idx = np.flatnonzero(alive)
            c, s, pr = cols[idx], sizes[idx], prior[idx]
            d = ((c[:, None, :] - c[None, :, :]) ** 2).sum(-1)
            cost = d * (s[:, None] * s[None, :]) / (s[:, None] + s[None, :])
            same = (pr[:, None] == pr[None, :]) & (pr[:, None] >= 0)
            cost[same] *= 0.6
            np.fill_diagonal(cost, np.inf)
            i, j = np.unravel_index(np.argmin(cost), cost.shape)
            a, b = idx[i], idx[j]
            tot = sizes[a] + sizes[b]
            cols[a] = (cols[a] * sizes[a] + cols[b] * sizes[b]) / tot
            if prior[a] != prior[b] and sizes[b] > sizes[a]:
                prior[a] = prior[b]
            sizes[a] = tot
            members[a].extend(members[b])
            alive[b] = False

        out, new_prev = [], {}
        for gid, k in enumerate(np.flatnonzero(alive)):
            r, g, b = (int(round(v)) for v in cols[k])
            if (r, g, b) == (0, 0, 0):
                r = 1          # keep it lit-but-dark rather than an empty group
            out.append(((r, g, b), list(members[k])))
            for pos in members[k]:
                new_prev[pos] = gid
        self.prev_group = new_prev
        return out

    def encode(self, colours):
        """HERO 68 HE packets (command 08 01). Black keys are switched off."""
        grp = self.groups(colours)
        if not grp:
            return frame_whole_board(0, 0, 0)
        body = bytearray()
        for (r, g, b), members in grp:
            body += bytes([r, g, b, len(members), *members])
        chunks = [body[i:i + MAX_DATA] for i in range(0, len(body), MAX_DATA)]
        n = len(chunks)
        return [build_packet([0x08, 0x01, 0, n, i], bytes(ch)) for i, ch in enumerate(chunks)]

    def whole(self, r, g, b):
        return frame_whole_board(r, g, b)

    def idle(self):
        return []                  # the HERO 68 returns to normal by itself after ~3 s

    def _prior(self, positions):
        ids = {self.prev_group.get(p, -1) for p in positions}
        return ids.pop() if len(ids) == 1 else -1


class KeyboardError(Exception):
    """The keyboard couldn't be found/opened, or was unplugged."""


def open_keyboard():
    candidates = [d for d in hid.enumerate(VENDOR_ID, PRODUCT_ID)
                  if d.get("usage_page", 0) >= 0xFF00]
    if not candidates:
        found = hid.enumerate(VENDOR_ID, PRODUCT_ID)
        if found:
            # Some systems (Linux) don't report usage pages: fall back to interface 2
            candidates = [d for d in found if d.get("interface_number") == 2] or found
    if not candidates:
        raise KeyboardError("AULA HERO 68 HE not found. Is it plugged in with the cable?\n"
                 "(Wireless/2.4 GHz is not supported - use the USB-C cable.)")
    # Prefer usage page 0xFF60 if present
    candidates.sort(key=lambda d: d.get("usage_page", 0) != 0xFF60)
    dev = hid.device()
    last_err = None
    for c in candidates:
        try:
            dev.open_path(c["path"])
            return dev
        except (OSError, IOError) as e:
            last_err = e
    raise KeyboardError(f"Found the keyboard but couldn't open it ({last_err}).\n"
             "Close the AULA web driver / any other keyboard configurator and try again.\n"
             "On Linux, see the udev rule in the README.")


# --------------------------------------------------------------------------- #
# AULA F75 / F75 Pro (same hardware)
# --------------------------------------------------------------------------- #
# Live colours go through the 2.4 GHz receiver (or Bluetooth) using the
# real-time "music mode" command 0x88: 20-byte output reports, report id 0x13.
#   [0x13, 0x88, total, seq, len, 14 data bytes, checksum]
#   len = 0x1E for full fragments, 0x10 + n for the last; checksum = sum(bytes 0..18)
#   data = colour groups [r, g, b, n, light_index * n], like the HERO 68.
# Over the USB cable the only per-key command writes the keyboard's FLASH
# memory, which would wear it out at 20+ frames a second - so the cable isn't
# used for live sync.
# Protocol: community reverse-engineering (RustamSheoran/aula-f75,
# Crucialjun/omarchy-aula-f75); key layout and light indices from the vendor's
# KB.ini via hachoangde13/open-aula.
F75_VID = 0x3554
F75_PIDS = {0xFA09: "2.4 GHz receiver", 0xFA07: "Bluetooth"}
F75_WIRED = (0x258A, 0x010C)
F75_REPORT_ID = 0x13
F75_CMD_LIVE = 0x88
F75_DATA_PER_REPORT = 14
F75_MAX_REPORTS = 14

# (light index, name, x, y, w, h) - from the vendor's KB.ini
F75_KEYS = [
    (0, "Esc", 30, 30, 25, 27),
    (12, "F1", 107, 30, 25, 27),
    (18, "F2", 144, 30, 25, 27),
    (24, "F3", 183, 30, 25, 27),
    (30, "F4", 222, 30, 25, 27),
    (36, "F5", 269, 30, 25, 27),
    (42, "F6", 305, 30, 25, 27),
    (48, "F7", 343, 30, 25, 27),
    (54, "F8", 388, 30, 25, 27),
    (60, "F9", 439, 30, 25, 27),
    (66, "F10", 477, 30, 25, 27),
    (72, "F11", 516, 30, 25, 27),
    (78, "F12", 555, 30, 25, 27),
    (43, "7", 300, 80, 25, 27),
    (1, "`", 31, 81, 25, 27),
    (7, "1", 70, 81, 25, 27),
    (13, "2", 108, 81, 25, 27),
    (19, "3", 147, 81, 25, 27),
    (25, "4", 184, 81, 25, 27),
    (31, "5", 223, 81, 25, 27),
    (37, "6", 262, 81, 25, 27),
    (49, "8", 338, 81, 25, 27),
    (55, "9", 377, 81, 25, 27),
    (61, "0", 416, 81, 25, 27),
    (67, "-", 453, 81, 25, 27),
    (73, "=", 491, 81, 25, 27),
    (79, "Backspace", 531, 81, 60, 27),
    (85, "Delete", 604, 81, 25, 27),
    (8, "Q", 89, 119, 25, 27),
    (14, "W", 127, 119, 25, 27),
    (20, "E", 165, 119, 25, 27),
    (26, "R", 204, 119, 25, 27),
    (32, "T", 242, 119, 25, 27),
    (38, "Y", 280, 119, 25, 27),
    (44, "U", 318, 119, 25, 27),
    (50, "I", 356, 119, 25, 27),
    (56, "O", 395, 119, 25, 27),
    (62, "P", 433, 119, 25, 27),
    (74, "]", 509, 119, 25, 27),
    (80, "\\", 549, 119, 44, 27),
    (2, "Tab", 34, 120, 44, 27),
    (68, "[", 471, 120, 25, 27),
    (86, "PgUp", 605, 120, 25, 27),
    (3, "CapsLock", 33, 158, 52, 27),
    (9, "A", 98, 158, 25, 27),
    (15, "S", 136, 158, 25, 27),
    (21, "D", 174, 158, 25, 27),
    (27, "F", 213, 158, 25, 27),
    (33, "G", 252, 158, 25, 27),
    (39, "H", 290, 158, 25, 27),
    (45, "J", 327, 158, 25, 27),
    (51, "K", 366, 158, 25, 27),
    (57, "L", 405, 158, 25, 27),
    (63, ";", 443, 158, 25, 27),
    (69, "'", 481, 158, 25, 27),
    (81, "Enter", 521, 158, 70, 27),
    (87, "PgDn", 604, 159, 25, 27),
    (4, "LShift", 33, 195, 72, 27),
    (10, "Z", 116, 195, 25, 27),
    (16, "X", 155, 195, 25, 27),
    (22, "C", 193, 195, 25, 27),
    (28, "V", 232, 195, 25, 27),
    (40, "N", 309, 195, 25, 27),
    (46, "M", 347, 195, 25, 27),
    (52, ",", 384, 195, 25, 27),
    (58, ".", 424, 195, 25, 27),
    (64, "/", 463, 195, 25, 27),
    (70, "RShift", 502, 195, 56, 27),
    (82, "Up", 567, 195, 25, 27),
    (88, "End", 605, 195, 25, 27),
    (34, "B", 270, 196, 25, 27),
    (5, "LCtrl", 34, 234, 35, 27),
    (11, "LWin", 79, 234, 35, 27),
    (77, "Left", 529, 234, 25, 27),
    (83, "Down", 568, 234, 25, 27),
    (89, "Right", 605, 234, 25, 27),
    (17, "LAlt", 122, 235, 35, 27),
    (35, "Space", 174, 235, 226, 27),
    (53, "FN", 414, 235, 35, 27),
    (59, "RCtrl", 463, 236, 34, 27),
]


def f75_report(total, seq, chunk):
    f = bytearray(20)
    f[0], f[1], f[2], f[3] = F75_REPORT_ID, F75_CMD_LIVE, total, seq
    f[4] = 0x10 + len(chunk) if seq == total - 1 else 0x10 + F75_DATA_PER_REPORT
    f[5:5 + len(chunk)] = chunk
    f[19] = sum(f[:19]) & 0xFF
    return bytes(f)


def f75_idle():
    """Ends live mode: the keyboard goes back to its own lighting."""
    f = bytearray(20)
    f[0], f[1], f[2], f[3], f[4] = F75_REPORT_ID, F75_CMD_LIVE, 0x01, 0x00, 0x23
    f[19] = sum(f[:19]) & 0xFF
    return bytes(f)


class F75Encoder(FrameEncoder):
    """
    Same colour-group idea as the HERO 68, but the radio link carries at most
    `reports` x 14 bytes per frame. Each lit key costs 1 byte and each colour
    4 bytes, so the number of colours is fitted to what's left; if there are
    more lit keys than fit (very busy screens), the dimmest ones are dropped.
    """

    def __init__(self, reports=10):
        super().__init__(MAX_COLOURS)
        self.reports = max(1, min(int(reports), F75_MAX_REPORTS))

    def encode(self, colours):
        budget = self.reports * F75_DATA_PER_REPORT
        lit = [(p, c) for p, c in colours if any(int(v) for v in c)]
        if not lit:
            self.prev_group = {}
            return [f75_idle()]
        if len(lit) > budget - 4:                     # keep the brightest keys
            lit.sort(key=lambda pc: -float(np.max(pc[1])))
            lit = lit[:budget - 4]
        max_colours = min(MAX_COLOURS, max(1, (budget - len(lit)) // 4))
        grp = self.groups(lit, max_colours)
        body = bytearray()
        for (r, g, b), members in grp:
            body += bytes([r, g, b, len(members), *members])
        body = body[:budget]
        chunks = [body[i:i + F75_DATA_PER_REPORT] for i in range(0, len(body), F75_DATA_PER_REPORT)]
        return [f75_report(len(chunks), i, ch) for i, ch in enumerate(chunks)]

    def whole(self, r, g, b):
        return self.encode([(k[0], (r, g, b)) for k in F75_KEYS])

    def idle(self):
        return [f75_idle()]


def open_f75():
    found = []
    for pid in F75_PIDS:
        found += hid.enumerate(F75_VID, pid)
    candidates = [d for d in found if d.get("usage_page", 0) == 0xFF02]
    if not candidates:
        candidates = [d for d in found if d.get("usage_page", 0) >= 0xFF00] or found
    if not candidates:
        if hid.enumerate(*F75_WIRED):
            raise KeyboardError(
                "Your AULA F75 is connected with the USB cable.\n\n"
                "Live sync on the F75 / F75 Pro works through the 2.4 GHz receiver "
                "(or Bluetooth): plug the receiver into your laptop and move the "
                "keyboard's mode switch to 2.4G. You can leave the cable in for charging.\n\n"
                "(Over the cable the keyboard would have to save every frame to its "
                "memory chip, which would wear it out.)")
        raise KeyboardError("AULA F75 / F75 Pro not found.\n"
                            "Plug in its 2.4 GHz receiver and move the keyboard's mode "
                            "switch to 2.4G (or pair it over Bluetooth).")
    dev = hid.device()
    last_err = None
    for c in candidates:
        try:
            dev.open_path(c["path"])
            return dev
        except (OSError, IOError) as e:
            last_err = e
    raise KeyboardError(f"Found the F75 receiver but couldn't open it ({last_err}).\n"
                        "Close any AULA software or web configurator and try again.")


# --------------------------------------------------------------------------- #
# AULA F75 Max (different chip from the F75 / F75 Pro)
# --------------------------------------------------------------------------- #
# USB cable only. Commands are 64-byte feature reports (report id 0) on the
# vendor interface with usage page 0xFF13:  [0x04, cmd, 0, 0, 0, 0, 0, 0, arg, 0...]
# Each command is "set feature, wait 5 ms, get feature"; the reply echoes
# 0x04 cmd and byte 3 is a status (0x01 OK, 0xFF busy -> resend once).
#
# Live frame = the real-time command the vendor's own "Real-time Lighting" /
# "Music Rhythm" pages stream (nothing is stored):
#   1. 04 20, arg 08          - must answer status 01, otherwise skip the frame
#   2. 8 x 64 bytes (512)     - [led, r, g, b] records packed back to back, 2 ms apart
#   3. 04 02                  - show it
# Protocol and key layout: serpentcarcass/aula75 (MIT), reverse-engineered
# from AULA's F75 Max driver.
F75MAX_VID, F75MAX_PID = 0x0C45, 0x800A
F75MAX_CMD_PAGE = 0xFF13
F75MAX_VERIFIED_FIRMWARE = {0x0110}   # firmware the protocol was checked against

# (light index, name, x, y, w, h) - from the vendor driver's layouts/rgb-keyboard.xml
F75MAX_KEYS = [
    (1, "Esc", 90, 28, 32, 30),
    (2, "F1", 137, 28, 32, 30),
    (3, "F2", 176, 28, 32, 30),
    (4, "F3", 215, 28, 32, 30),
    (5, "F4", 254, 28, 32, 30),
    (6, "F5", 301, 28, 32, 30),
    (7, "F6", 340, 28, 32, 30),
    (8, "F7", 379, 28, 32, 30),
    (9, "F8", 418, 28, 32, 30),
    (10, "F9", 465, 28, 32, 30),
    (11, "F10", 504, 28, 32, 30),
    (12, "F11", 543, 28, 32, 30),
    (13, "F12", 582, 28, 32, 30),
    (19, "`", 90, 81, 32, 30),
    (20, "1", 129, 81, 32, 30),
    (21, "2", 168, 81, 32, 30),
    (22, "3", 207, 81, 32, 30),
    (23, "4", 246, 81, 32, 30),
    (24, "5", 285, 81, 32, 30),
    (25, "6", 324, 81, 32, 30),
    (26, "7", 364, 81, 32, 30),
    (27, "8", 403, 81, 32, 30),
    (28, "9", 442, 81, 32, 30),
    (29, "0", 481, 81, 32, 30),
    (30, "-", 520, 81, 32, 30),
    (31, "=", 559, 81, 32, 30),
    (103, "Bksp", 598, 81, 71, 30),
    (119, "Del", 675, 81, 32, 30),
    (37, "Tab", 90, 119, 51, 30),
    (38, "Q", 148, 119, 32, 30),
    (39, "W", 187, 119, 32, 30),
    (40, "E", 226, 119, 32, 30),
    (41, "R", 265, 119, 32, 30),
    (42, "T", 304, 119, 32, 30),
    (43, "Y", 344, 119, 32, 30),
    (44, "U", 383, 119, 32, 30),
    (45, "I", 422, 119, 32, 30),
    (46, "O", 461, 119, 32, 30),
    (47, "P", 500, 119, 32, 30),
    (48, "[", 539, 119, 32, 30),
    (49, "]", 578, 119, 32, 30),
    (67, "\\", 618, 119, 51, 30),
    (118, "PgUp", 675, 119, 32, 30),
    (55, "Caps", 90, 159, 60, 30),
    (56, "A", 158, 159, 32, 30),
    (57, "S", 197, 159, 32, 30),
    (58, "D", 236, 159, 32, 30),
    (59, "F", 275, 159, 32, 30),
    (60, "G", 315, 159, 32, 30),
    (61, "H", 354, 159, 32, 30),
    (62, "J", 393, 159, 32, 30),
    (63, "K", 432, 159, 32, 30),
    (64, "L", 471, 159, 32, 30),
    (65, ";", 510, 159, 32, 30),
    (66, "'", 549, 159, 32, 30),
    (85, "Enter", 588, 159, 81, 30),
    (121, "PgDn", 675, 159, 32, 30),
    (73, "LShift", 90, 197, 80, 30),
    (74, "Z", 177, 197, 32, 30),
    (75, "X", 216, 197, 32, 30),
    (76, "C", 255, 197, 32, 30),
    (77, "V", 295, 197, 32, 30),
    (78, "B", 334, 197, 32, 30),
    (79, "N", 373, 197, 32, 30),
    (80, "M", 412, 197, 32, 30),
    (81, ",", 451, 197, 32, 30),
    (82, ".", 490, 197, 32, 30),
    (83, "/", 530, 197, 32, 30),
    (84, "RShift", 569, 197, 60, 30),
    (101, "Up", 637, 197, 32, 30),
    (120, "End", 675, 197, 32, 30),
    (91, "Ctrl", 90, 237, 42, 30),
    (92, "Win", 138, 237, 42, 30),
    (93, "LAlt", 186, 237, 42, 30),
    (94, "Space", 236, 237, 238, 30),
    (95, "RAlt", 481, 237, 42, 30),
    (96, "Fn", 530, 237, 42, 30),
    (99, "Left", 598, 237, 32, 30),
    (100, "Down", 637, 237, 32, 30),
    (102, "Right", 675, 237, 32, 30),
]


class F75MaxEncoder(FrameEncoder):
    """Full-colour frames: every key gets its own [led, r, g, b] record (no merging needed)."""

    def __init__(self, colours=MAX_COLOURS):
        super().__init__(colours)

    def encode(self, colours):
        body = bytearray()
        for pos, c in colours:
            r, g, b = (int(max(0, min(255, v))) for v in c)
            body += bytes([pos, r, g, b])
        body = body[:512]
        return [bytes(body) + bytes(512 - len(body))]      # one 512-byte frame

    def whole(self, r, g, b):
        return self.encode([(k[0], (r, g, b)) for k in F75MAX_KEYS])

    def idle(self):
        return []


class F75MaxDevice:
    """
    Wraps the F75 Max's command interface so the engine can simply call
    write(frame): each 512-byte frame is sent as the header / data / show
    sequence described above.
    """

    def __init__(self, dev, firmware=None):
        self.dev = dev
        self.firmware = firmware
        self.busy = 0

    def _packet(self, cmd, arg=0):
        p = bytearray(65)                  # report id 0 + 64 bytes
        p[1], p[2], p[9] = 0x04, cmd, arg
        return bytes(p)

    def _step(self, cmd, arg=0):
        """set, 5 ms, get; resend once if the keyboard answers busy (0xFF)."""
        reply = None
        for _ in range(2):
            self.dev.send_feature_report(self._packet(cmd, arg))
            time.sleep(0.005)
            r = list(self.dev.get_feature_report(0, 65))
            reply = r[1:] if len(r) == 65 else r
            if len(reply) < 4 or reply[0] != 0x04 or reply[1] != cmd:
                raise KeyboardError(f"The F75 Max gave an unexpected reply ({bytes(reply[:4]).hex(' ')}).")
            if reply[3] != 0xFF:
                break
        return reply

    def write(self, frame):
        if len(frame) != 512:
            raise ValueError("F75 Max frames are 512 bytes")
        if self._step(0x20, 0x08)[3] != 0x01:          # keyboard declined this frame
            self._declined()
            return 0
        t0 = time.perf_counter()
        for i in range(8):
            self.dev.send_feature_report(b"\x00" + frame[i * 64:(i + 1) * 64])
            time.sleep(0.002)
        if time.perf_counter() - t0 > 0.1:
            raise KeyboardError("The F75 Max frame took too long to send. Was it unplugged?")
        if self._step(0x02)[3] == 0xFF:
            self._declined()
        else:
            self.busy = 0
        return len(frame)

    def _declined(self):
        self.busy += 1
        if self.busy >= 30:
            raise KeyboardError("The F75 Max kept declining live frames (nothing was stored).\n"
                                "Close AULA's own software and try again.")

    def close(self):
        self.dev.close()


def open_f75max():
    found = hid.enumerate(F75MAX_VID, F75MAX_PID)
    cmd = [d for d in found if d.get("usage_page", 0) == F75MAX_CMD_PAGE]
    if not cmd:
        raise KeyboardError("AULA F75 Max not found. Connect it with the USB-C cable "
                            "(live lighting on the F75 Max needs the cable).")
    names = " ".join(str(d.get("product_string") or "") for d in found)
    if names.strip() and "F75" not in names.upper():
        raise KeyboardError(f"Found an AULA keyboard with the F75 Max's USB IDs, but it reports "
                            f"itself as \"{names.strip()}\".\nThat model (e.g. the S75 Pro) "
                            "isn't supported yet.")
    info = cmd[0]
    dev = hid.device()
    try:
        dev.open_path(info["path"])
    except (OSError, IOError) as e:
        raise KeyboardError(f"Found the F75 Max but couldn't open it ({e}).\n"
                            "Close AULA's driver software and any web configurator, then try again.")
    return F75MaxDevice(dev, info.get("release_number"))


# --------------------------------------------------------------------------- #
# Keyboard models
# --------------------------------------------------------------------------- #
class Board:
    def __init__(self, id, name, short, keys, opener, make_encoder, max_fps, base_shift=0.0,
                 how_to_connect="", pitch=None):
        self.id, self.name, self.short = id, name, short
        self.keys = keys
        self.open = opener
        self.make_encoder = make_encoder
        self.max_fps = max_fps
        self.base_shift = base_shift          # built-in calibration, in keys
        self.how_to_connect = how_to_connect
        xs0 = min(k[2] for k in keys); xs1 = max(k[2] + k[4] for k in keys)
        ys0 = min(k[3] for k in keys); ys1 = max(k[3] + k[5] for k in keys)
        self.bounds = (xs0, ys0, xs1, ys1)
        self.aspect = (xs1 - xs0) / (ys1 - ys0)
        self.rows = key_rows(keys)
        self.n_rows = max(self.rows.values()) + 1
        self.pitch = pitch or key_pitch(keys, self.rows)


def key_rows(keys):
    """Row number (0 = top) for each key, from the key positions."""
    ys = sorted({k[3] for k in keys})
    row_of_y, row = {}, 0
    for i, y in enumerate(ys):
        if i and y - ys[i - 1] > 12:
            row += 1
        row_of_y[y] = row
    return {k[0]: row_of_y[k[3]] for k in keys}


def key_pitch(keys, rows):
    """Typical distance between neighbouring keys (one 'key' for shifting)."""
    gaps = []
    for r in set(rows.values()):
        xs = sorted(k[2] for k in keys if rows[k[0]] == r)
        gaps += [b - a for a, b in zip(xs, xs[1:])]
    return float(np.median(gaps)) if gaps else 40.0


BOARDS = {
    "hero68": Board("hero68", "AULA HERO 68 HE", "HERO 68 HE", KEYS, open_keyboard,
                    lambda colours=MAX_COLOURS: FrameEncoder(colours), max_fps=60, base_shift=-1.0,
                    how_to_connect="USB-C cable", pitch=42.6),
    "f75": Board("f75", "AULA F75 / F75 Pro", "F75 Pro", F75_KEYS, open_f75,
                 lambda colours=MAX_COLOURS: F75Encoder(), max_fps=20,
                 how_to_connect="2.4 GHz receiver or Bluetooth"),
    "f75max": Board("f75max", "AULA F75 Max", "F75 Max", F75MAX_KEYS, open_f75max,
                    lambda colours=MAX_COLOURS: F75MaxEncoder(colours), max_fps=25,
                    how_to_connect="USB-C cable"),
}


def detect_board(choice="auto"):
    """Open the chosen keyboard, or the first one found. Returns (board, device)."""
    order = [choice] if choice in BOARDS else ["hero68", "f75max", "f75"]
    errors = []
    for bid in order:
        try:
            return BOARDS[bid], BOARDS[bid].open()
        except KeyboardError as e:
            msg = str(e)
            if "couldn't open" in msg or "connected with the USB cable" in msg or "reports itself" in msg:
                raise                                   # found it, but something is wrong
            errors.append(msg)
    if len(order) == 1:
        raise KeyboardError(errors[0])
    raise KeyboardError("No supported keyboard found.\n\n"
                        "- AULA HERO 68 HE: connect it with the USB-C cable.\n"
                        "- AULA F75 Max: connect it with the USB-C cable.\n"
                        "- AULA F75 / F75 Pro: plug in its 2.4 GHz receiver and set the "
                        "keyboard's switch to 2.4G (or use Bluetooth).")


# --------------------------------------------------------------------------- #
# Screen -> key colours
# --------------------------------------------------------------------------- #
KEYBOARD_ASPECT = BOARDS["hero68"].aspect     # (default board; engines use board.aspect)


def key_regions(img_w, img_h, shrink=0.0, shift_x=0.0, shift_y=0.0, board=None):
    """
    Split the (downscaled) screen into one tile per key, with NO gaps:
      * each keyboard row gets an equal share of the screen height, top to bottom
      * within a row, each key gets the slice of width from halfway to its
        left neighbour to halfway to its right neighbour (wide keys get more)
    shrink (0-0.4) optionally samples only the middle of each tile.
    shift_x / shift_y move the picture on the keyboard by whole keys / rows
    (negative = left / up). Keys whose tile ends up off-screen stay dark.
    Returns a list of (pos, x0, x1, y0, y1) in pixels, in board.keys order.
    """
    board = board or BOARDS["hero68"]
    keys, rows, n_rows = board.keys, board.rows, board.n_rows
    by_row = {}
    for k in keys:
        by_row.setdefault(rows[k[0]], []).append(k)
    xs0, _, xs1, _ = board.bounds
    unit_x = board.pitch / (xs1 - xs0)                         # one key's width as a fraction
    off_x, off_y = -(shift_x + board.base_shift) * unit_x, -shift_y / n_rows
    tiles = {}
    for r_i in range(n_rows):
        row_keys = sorted(by_row.get(r_i, []), key=lambda k: k[2])
        centres = [(k[2] + k[4] / 2 - xs0) / (xs1 - xs0) for k in row_keys]
        edges = [0.0] + [(a + b) / 2 for a, b in zip(centres, centres[1:])] + [1.0]
        fy0, fy1 = r_i / n_rows, (r_i + 1) / n_rows
        for k, fx0, fx1 in zip(row_keys, edges, edges[1:]):
            dx, dy = (fx1 - fx0) * shrink, (fy1 - fy0) * shrink
            tiles[k[0]] = (fx0 + dx + off_x, fx1 - dx + off_x, fy0 + dy + off_y, fy1 - dy + off_y)
    regions = []
    for k in keys:
        fx0, fx1, fy0, fy1 = tiles[k[0]]
        if fx1 <= 0 or fx0 >= 1 or fy1 <= 0 or fy0 >= 1:       # shifted off the screen
            regions.append((k[0], 0, 0, 0, 0))
            continue
        fx0, fx1, fy0, fy1 = max(fx0, 0), min(fx1, 1), max(fy0, 0), min(fy1, 1)
        px0 = min(int(fx0 * img_w), img_w - 1); px1 = max(int(round(fx1 * img_w)), px0 + 1)
        py0 = min(int(fy0 * img_h), img_h - 1); py1 = max(int(round(fy1 * img_h)), py0 + 1)
        regions.append((k[0], px0, min(px1, img_w), py0, min(py1, img_h)))
    return regions


def save_snapshot(path, shot, regions, colours, board=None):
    """Picture of exactly what the script sees (with the key grid) and what it sends."""
    board = board or BOARDS["hero68"]
    scale = max(1, 720 // shot.shape[1])
    img = np.repeat(np.repeat(shot.clip(0, 255).astype(np.uint8), scale, 0), scale, 1).copy()
    for x0, x1, y0, y1 in regions:                       # draw the key grid
        img[y0 * scale, x0 * scale:x1 * scale] = (255, 0, 255)
        img[y0 * scale:y1 * scale, x0 * scale] = (255, 0, 255)
    bx0, by0, bx1, by1 = board.bounds
    kb_w, kb_h = int(bx1 - bx0) + 20, int(by1 - by0) + 20
    kb = np.full((kb_h, kb_w, 3), 25, np.uint8)
    for (pos, _, x, y, w, h), c in zip(board.keys, colours):
        x, y = int(x - bx0 + 10), int(y - by0 + 10)
        kb[y:y + int(h), x:x + int(w)] = np.clip(c, 0, 255).astype(np.uint8)
    W = max(img.shape[1], kb_w)
    canvas = np.full((img.shape[0] + 20 + kb_h, W, 3), 60, np.uint8)
    canvas[:img.shape[0], :img.shape[1]] = img
    canvas[img.shape[0] + 20:, :kb_w] = kb
    mss.tools.to_png(canvas.tobytes(), (W, canvas.shape[0]), output=path)


def enhance(c, saturation, brightness, black_level, lift, white_level, min_sat=0.8, depth=1.0):
    """
    Turn screen colours into colours that look right on LEDs.
      * black / near-black  -> key OFF
      * coloured areas      -> boosted to bright, vivid LED colour, even when
                               they're dark on screen (dark blue -> clear blue)
      * greys / white       -> kept dimmer, so white windows don't drown
                               out the colourful parts
    """
    c = np.asarray(c, dtype=np.float64) / 255.0
    v = c.max(axis=-1)                       # brightness of the colour
    mn = c.min(axis=-1)
    s = np.where(v > 0, (v - mn) / np.maximum(v, 1e-6), 0)   # how colourful
    hue = (c - mn[:, None]) / np.maximum(v - mn, 1e-6)[:, None]  # pure colour, 0..1

    chroma = v - mn                                     # absolute colour strength
    is_colour = np.clip((chroma - 0.09) / 0.05, 0, 1)   # 0 = grey/white/cream, 1 = a real colour
    s2 = np.clip(s * saturation, 0, 1)
    # light/pastel colours -> their vivid version, so light blue and light pink
    # look clearly different on the LEDs instead of both looking white
    s2 = s2 * (1 - is_colour) + np.maximum(s2, min_sat) * is_colour
    v_colour = lift + (1 - lift) * np.sqrt(v)          # lift dark colours up
    v_grey = (v ** 2.0) * white_level                   # greys stay subdued
    w = is_colour
    v2 = v_grey * (1 - w) + v_colour * w

    tint = (1 - s2)[:, None] + s2[:, None] * hue        # colour with its strongest channel = 1
    # deepen: push the weaker channels down (LEDs wash colours out towards white,
    # so a colour needs fewer "extra" channels than on a screen to look rich)
    tint = tint ** (1 + (depth - 1) * w[:, None])       # only real colours, greys stay neutral
    out = v2[:, None] * tint
    out = out * brightness * 255
    out[v * 255 < black_level] = 0                      # black -> off
    out[out.max(axis=-1) < 10] = 0                      # no faint glow
    return np.clip(out, 0, 255)


def region_means(shot, regions_arr, detail=0.0):
    """
    Colour of every key's screen tile at once (summed-area tables).
    detail > 0: colourful pixels count more than white/grey/black ones, so a
    small colourful object still wins its key instead of being washed out by
    the background. This only kicks in when the colourful part covers a fair
    share of the tile (about 1/5 or more), so a thin sliver of an object
    touching a key's edge doesn't light the whole key and blur the shape.
    detail = 0: plain average.
    """
    chroma = (shot.max(axis=-1) - shot.min(axis=-1)) / 255.0
    w = 1.0 + detail * chroma ** 2
    colourful = (chroma > 0.2).astype(np.float32)
    stack = np.concatenate([shot, shot * w[..., None], w[..., None], colourful[..., None]], axis=-1)
    sat = np.zeros((stack.shape[0] + 1, stack.shape[1] + 1, stack.shape[2]), dtype=np.float64)
    sat[1:, 1:] = stack.cumsum(0).cumsum(1)
    x0, x1, y0, y1 = regions_arr.T
    total = sat[y1, x1] - sat[y0, x1] - sat[y1, x0] + sat[y0, x0]
    area = np.maximum((x1 - x0) * (y1 - y0), 1).astype(np.float64)[:, None]
    plain = total[:, 0:3] / area
    if detail <= 0:
        return plain
    weighted = total[:, 3:6] / np.maximum(total[:, 6:7], 1e-6)
    share = total[:, 7:8] / area                       # share of the tile that is colourful
    a = np.clip((share - 0.08) / 0.15, 0, 1)           # <8%: ignore, >23%: full effect
    return plain * (1 - a) + weighted * a


N_HUES = 12                 # 30-degree hue slices
BIN_GREY = N_HUES          # white / grey / light neutral
BIN_DARK = N_HUES + 1      # black / very dark
N_BINS = N_HUES + 2


def tile_labels(h, w, regions_arr):
    """Which key's tile each screen pixel belongs to (-1 = none)."""
    lab = np.full((h, w), -1, dtype=np.int32)
    for i, (x0, x1, y0, y1) in enumerate(regions_arr):
        if x1 > x0 and y1 > y0:
            lab[y0:y1, x0:x1] = i
    return lab.ravel()


class DominantColour:
    """
    For each key: sort the pixels in its screen tile into colour families
    (12 hues + grey/white + dark), pick the family that covers the most of the
    tile, and use the average colour of ONLY that family. Different colours are
    never blended together, so busy screens don't turn into grey/white mush.
    Colours get priority over white/grey/black: with priority 4, a colour wins
    if it covers about 1/5 of the tile or more.
    """

    def __init__(self, n_tiles, black_level, priority):
        self.n = n_tiles
        self.black = black_level / 255.0
        self.priority = max(1.0, priority)
        self.prev = None
        self.coverage = None
        self.is_colour = None

    def __call__(self, shot, labels):
        px = shot.reshape(-1, 3) / 255.0
        keep = labels >= 0
        px, lab = px[keep], labels[keep]
        mx = px.max(1); mn = px.min(1); c = mx - mn
        r, g, b = px[:, 0], px[:, 1], px[:, 2]
        safe = np.maximum(c, 1e-6)
        hue = np.where(mx == r, ((g - b) / safe) % 6,
              np.where(mx == g, (b - r) / safe + 2, (r - g) / safe + 4))
        bins = (np.floor(hue * N_HUES / 6).astype(np.int32)) % N_HUES
        bins = np.where(c < 0.10, BIN_GREY, bins)
        bins = np.where(mx < self.black, BIN_DARK, bins)

        idx = lab * N_BINS + bins
        size = self.n * N_BINS
        count = np.bincount(idx, minlength=size).reshape(self.n, N_BINS).astype(np.float64)
        sums = np.stack([np.bincount(idx, weights=px[:, k], minlength=size) for k in range(3)], -1)
        sums = sums.reshape(self.n, N_BINS, 3)

        # neighbouring hue slices help each other (a colour on a slice edge isn't split in two)
        hc = count[:, :N_HUES]
        score = np.empty_like(count)
        score[:, :N_HUES] = hc + 0.5 * (np.roll(hc, 1, 1) + np.roll(hc, -1, 1))
        score[:, BIN_GREY] = count[:, BIN_GREY] / self.priority
        score[:, BIN_DARK] = count[:, BIN_DARK] / self.priority
        if self.prev is not None:                       # small bias to last frame's pick: less flicker
            score[np.arange(self.n), self.prev] *= 1.15
        win = score.argmax(1)
        self.prev = win

        rows = np.arange(self.n)
        col_sum = sums[rows, win].copy(); col_cnt = count[rows, win].copy()
        hue_win = win < N_HUES
        for d in (-1, 1):                               # include the neighbouring hue slices
            nb = (win + d) % N_HUES
            col_sum[hue_win] += 0.5 * sums[rows, nb][hue_win]
            col_cnt[hue_win] += 0.5 * count[rows, nb][hue_win]
        # how much of each key's tile the chosen colour covers (for soft edges)
        tile_px = np.maximum(count.sum(1), 1)
        self.coverage = np.clip(col_cnt / tile_px, 0, 1)
        self.is_colour = hue_win
        return col_sum / np.maximum(col_cnt, 1e-6)[:, None] * 255.0


class ObjectTracker:
    """
    "Follow objects" zoom: finds the thing that stands out on screen (a
    character, a sprite) and returns a box around it, so it fills the keyboard
    instead of a couple of keys.
      * It picks ONE object: the biggest one, with a strong bonus for things
        that move (characters move, backgrounds don't) and for the object it
        was already following (so it doesn't hop between objects).
      * Tall, thin objects like people are stretched sideways a little
        (up to `stretch` times), so arms, body and legs get separate keys.
      * The box glides smoothly. If nothing stands out, or the screen is busy,
        it shows the whole screen. Same when lots of separate things compete
        and none clearly stands out (e.g. a busy wallpaper).
    """

    CELL = 8            # analysis grid cell size, in sampled pixels

    def __init__(self, min_width=0.12, pad=0.06, stretch=2.5, aspect=None):
        self.aspect = aspect or KEYBOARD_ASPECT       # keyboard width / height
        self.min_width = min_width
        self.pad = pad
        self.stretch = stretch
        self.box = None
        self.target = None
        self.prev = None
        self.following = False

    def _components(self, cells):
        """Connected groups of 'on' grid cells (8-neighbour)."""
        gh, gw = cells.shape
        seen = np.zeros_like(cells, dtype=bool)
        comps = []
        for y, x in zip(*np.nonzero(cells)):
            if seen[y, x]:
                continue
            stack, comp = [(y, x)], []
            seen[y, x] = True
            while stack:
                cy, cx = stack.pop()
                comp.append((cy, cx))
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        ny, nx = cy + dy, cx + dx
                        if 0 <= ny < gh and 0 <= nx < gw and cells[ny, nx] and not seen[ny, nx]:
                            seen[ny, nx] = True
                            stack.append((ny, nx))
            comps.append(comp)
        return comps

    def __call__(self, img, fps):
        a = 1 - np.exp(-(1 / max(fps, 1)) / 0.15)                    # ~0.15 s glide
        self.n = getattr(self, "n", 0) + 1
        if self.box is not None and self.n % 2 == 0:               # analyse every other frame
            self.box = self.box + (self.target - self.box) * a
            return self.box
        h, w, _ = img.shape
        bg = np.median(img.reshape(-1, 3)[::11], axis=0)           # background colour
        mask = np.abs(img - bg).max(-1) > 60                         # what stands out
        # ignore full-width/height bars such as the taskbar, ground strips, borders
        mask &= (mask.mean(1) < 0.8)[:, None] & (mask.mean(0) < 0.8)[None, :]
        moving = np.zeros_like(mask)
        if self.prev is not None and self.prev.shape == img.shape:
            moving = np.abs(img - self.prev).max(-1) > 30
        self.prev = img

        target = np.array([0.0, 0.0, 1.0, 1.0])
        self.following = False
        frac = mask.mean()
        if 0.001 < frac < 0.5:
            C = self.CELL
            gh, gw = h // C, w // C
            m = mask[:gh * C, :gw * C].reshape(gh, C, gw, C)
            mv = moving[:gh * C, :gw * C].reshape(gh, C, gw, C)
            cell_px = m.sum((1, 3))
            cell_mv = (mv & m).sum((1, 3))
            best, best_score, total = None, 0.0, 0.0
            for comp in self._components(cell_px > C * C * 0.1):
                ys = np.array([c[0] for c in comp]); xs = np.array([c[1] for c in comp])
                px = cell_px[ys, xs].sum()
                motion = cell_mv[ys, xs].sum() / max(px, 1)
                score = px * (1 + 4 * motion)
                if self.target is not None:                         # stick with current object
                    tx0, ty0, tx1, ty1 = self.target
                    cxs, cys = (xs.mean() + 0.5) * C / w, (ys.mean() + 0.5) * C / h
                    if tx0 <= cxs <= tx1 and ty0 <= cys <= ty1:
                        score *= 1.6
                total += score
                if score > best_score:
                    best, best_score = (xs.min(), xs.max() + 1, ys.min(), ys.max() + 1), score
            # only zoom when one object clearly stands out (not on a busy wallpaper)
            if best is not None and best_score > w * h * 0.0008 and best_score >= 0.4 * total:
                gx0, gx1, gy0, gy1 = best
                x0, x1 = gx0 * C / w, gx1 * C / w
                y0, y1 = gy0 * C / h, gy1 * C / h
                bw, bh = x1 - x0, y1 - y0
                x0 -= bw * self.pad + 0.005; x1 += bw * self.pad + 0.005
                y0 -= bh * self.pad + 0.005; y1 += bh * self.pad + 0.005
                cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
                pw, ph = (x1 - x0) * w, (y1 - y0) * h                     # in pixels
                # keyboard-shaped, but allow stretching thin objects sideways
                pw = max(pw, ph * self.aspect / self.stretch, self.min_width * w)
                pw = min(pw, w)
                ph = min(max(ph, pw / self.aspect), h)
                fw, fh = pw / w, ph / h
                x0 = float(np.clip(cx - fw / 2, 0, 1 - fw)); y0 = float(np.clip(cy - fh / 2, 0, 1 - fh))
                target = np.array([x0, y0, x0 + fw, y0 + fh])
                self.following = fw < 0.95
        self.target = target
        self.box = target if self.box is None else self.box + (target - self.box) * a
        return self.box


def soft_edges(colours, coverage, is_colour, amount):
    """
    Keys only partly covered by a shape glow dimmer, like anti-aliasing on a
    screen: curves and diagonals read as curves instead of blocky steps.
    """
    if amount <= 0 or coverage is None:
        return colours
    full = np.clip((coverage - 0.08) / 0.45, 0, 1)        # >= ~half covered = full brightness
    scale = 1 - amount * (1 - full) * 0.85
    scale = np.where(is_colour, scale, 1.0)
    return colours * scale[:, None]


def process_memory_mb():
    """This process's memory use (working set / resident size) in MB, or None."""
    try:
        if sys.platform == "win32":
            import ctypes
            from ctypes import wintypes

            class PMC(ctypes.Structure):
                _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                            ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                            ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
            c = PMC(); c.cb = ctypes.sizeof(PMC)
            k32 = ctypes.windll.kernel32
            k32.GetCurrentProcess.restype = wintypes.HANDLE
            ok = ctypes.windll.psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(c), c.cb)
            return c.WorkingSetSize / 2**20 if ok else None
        with open("/proc/self/statm") as f:
            return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 2**20
    except Exception:
        return None


def release_freed_memory():
    """Hand memory that was freed back to the operating system right away."""
    gc.collect()
    try:
        if sys.platform == "win32":
            import ctypes
            k32 = ctypes.windll.kernel32
            k32.GetProcessHeap.restype = ctypes.c_void_p
            k32.HeapCompact(ctypes.c_void_p(k32.GetProcessHeap()), 0)
        elif sys.platform.startswith("linux"):
            import ctypes
            ctypes.CDLL("libc.so.6").malloc_trim(0)
    except Exception:
        pass


def grab_banded(sct, rect, step, band_bytes=4 * 2**20):
    """
    Memory saver capture. Gives exactly the same result as
        np.asarray(sct.grab(rect))[::step, ::step, :3][:, :, ::-1]
    but grabs the screen in thin horizontal strips (about 4 MB each) and keeps
    only the downscaled pixels, so memory no longer grows with screen size
    (a 4K screen otherwise needs ~32 MB per frame).
    """
    L, T, W, H = rect["left"], rect["top"], rect["width"], rect["height"]
    out = np.empty((-(-H // step), -(-W // step), 3), np.float32)
    band = max(step, (band_bytes // (W * 4)) // step * step)    # rows per strip, a multiple of step
    row = 0
    for y in range(0, H, band):
        h = min(band, H - y)
        part = np.asarray(sct.grab({"left": L, "top": T + y, "width": W, "height": h}))
        sub = part[::step, ::step, :3][:, :, ::-1]
        out[row:row + sub.shape[0]] = sub
        row += sub.shape[0]
        del part, sub
    return out


DEFAULTS = dict(
    mode="keys", style="dominant", monitor=1, fps=60, smoothing=0.25,
    saturation=1.6, brightness=1.0, black_level=40, lift=0.45, white_level=0.25,
    depth=1.5, vivid=0.85, priority=4, detail=100, sharpness=0, shift=0,
    shift_rows=0, region=None, fit="stretch", colours=MAX_COLOURS, edges=0.6,
    keyboard="auto", memory_limit=100,
)
# settings that change which part of the screen each key reads
_LAYOUT_KEYS = {"monitor", "region", "fit", "sharpness", "shift", "shift_rows"}


def list_monitors():
    """[(number, width, height), ...] for every screen (1 = main)."""
    with (mss.MSS() if hasattr(mss, "MSS") else mss.mss()) as sct:
        return [(i, m["width"], m["height"]) for i, m in enumerate(sct.monitors) if i > 0]


def rainbow(t, board=None):
    """Per-key rainbow frame for the test, t = 0..1 scroll position."""
    keys = (board or BOARDS["hero68"]).keys
    xs = [k[2] for k in keys]; lo, hi = min(xs), max(xs)
    out = []
    for pos, _, x, *_ in keys:
        hue = ((x - lo) / (hi - lo) + t) % 1
        out.append((pos, np.clip(np.abs((hue * 6 + np.array([0, 4, 2])) % 6 - 3) - 1, 0, 1) * 255))
    return out


class SyncEngine:
    """
    The screen -> keyboard loop, usable from the command line or the app.
    Settings can be changed while it runs: engine.update(brightness=0.5).
    on_frame(colours, stats) is called ~15x a second with the key colours
    (in self.board.keys order) and {"fps", "sent_fps", "screen", "board", ...}.
    on_board(board) is called once the keyboard has been found.
    """

    def __init__(self, settings=None, on_frame=None, on_status=None, on_board=None):
        self.settings = dict(DEFAULTS)
        if settings:
            self.settings.update({k: v for k, v in settings.items() if k in DEFAULTS})
        self.on_frame = on_frame or (lambda colours, stats: None)
        self.on_status = on_status or (lambda msg: None)
        self._stop = threading.Event()
        self._layout_dirty = True
        self._thread = None
        self.snapshot_path = None          # set to a file path to save one snapshot
        self.error = None
        self.board = None                  # the keyboard model found by run()
        self._memory_saver = False         # set once the app has gone over memory_limit
        self.on_board = on_board or (lambda board: None)

    # ---- control -------------------------------------------------------
    def update(self, **kw):
        for k, v in kw.items():
            if k in DEFAULTS and self.settings.get(k) != v:
                self.settings[k] = v
                if k in _LAYOUT_KEYS:
                    self._layout_dirty = True

    def start(self, test=False):
        if self.running:
            return
        self._stop.clear()
        self.error = None
        self._thread = threading.Thread(target=self._safe_run, args=(test,), daemon=True)
        self._thread.start()

    def stop(self, wait=True):
        self._stop.set()
        if wait and self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout=3)

    @property
    def running(self):
        return self._thread is not None and self._thread.is_alive()

    def _safe_run(self, test):
        try:
            self.run(test)
        except KeyboardError as e:
            self.error = str(e)
            self.on_status(str(e))
        except Exception as e:                              # pragma: no cover
            self.error = f"Something went wrong: {e}"
            self.on_status(self.error)
            traceback.print_exc()

    # ---- the loop ----------------------------------------------------------
    def run(self, test=False):
        board, kb = detect_board(self.settings.get("keyboard", "auto"))
        self.board = board
        self.on_board(board)
        self.on_status(f"Connected: {board.name}")
        fw = getattr(kb, "firmware", None)
        if board.id == "f75max" and fw is not None and fw not in F75MAX_VERIFIED_FIRMWARE:
            print(f"Note: F75 Max firmware {fw:#06x} hasn't been checked with this app yet "
                  "(live frames are never stored, but please report how it works).")
        try:
            if test:
                self._run_test(kb, board)
            else:
                self._run_sync(kb, board)
        finally:
            try:
                for p in board.make_encoder().idle():      # hand the lights back
                    kb.write(p)
            except Exception:
                pass
            try:
                kb.close()
            except Exception:
                pass

    def _send(self, kb, packets):
        try:
            for p in packets:
                kb.write(p)
        except (OSError, IOError, ValueError) as e:
            raise KeyboardError(f"Lost the keyboard ({e}). Was it unplugged?")

    def _run_test(self, kb, board):
        enc = board.make_encoder()
        n = len(board.keys)
        tick = max(0.1, 1 / board.max_fps)
        steps = []
        for name, c in [("red", (255, 0, 0)), ("green", (0, 255, 0)), ("blue", (0, 0, 255))]:
            steps += [(f"Test: whole keyboard {name}", enc.whole(*c), [c] * n)] * 10
        row_cols = [(255, 0, 0), (255, 110, 0), (255, 230, 0), (0, 255, 0), (0, 60, 255),
                    (150, 0, 255)]
        names = ["red", "orange", "yellow", "green", "blue", "purple"][:board.n_rows]
        rows = [row_cols[min(board.rows[k[0]], 5)] for k in board.keys]
        rows_pk = enc.encode(zip([k[0] for k in board.keys], rows))
        steps += [("Test: rows top to bottom should be " + ", ".join(names), rows_pk, rows)] * 50
        for i, (msg, pk, cols) in enumerate(steps):
            if self._stop.is_set():
                return
            if i == 0 or steps[i - 1][0] != msg:
                self.on_status(msg)
            self._send(kb, pk)
            self.on_frame(np.array(cols, float), {"board": board.id})
            time.sleep(tick)
        self.on_status("Test: rainbow, every key a different colour")
        rate = min(60, board.max_fps)
        for t in range(4 * rate):
            if self._stop.is_set():
                return
            frame = rainbow(t / (2 * rate), board)
            self._send(kb, enc.encode(frame))
            if t % max(1, rate // 15) == 0:
                self.on_frame(np.array([c for _, c in frame]), {"board": board.id})
            time.sleep(1 / rate)
        self.on_status("Test finished. Normal lighting returns in a few seconds.")

    def _run_sync(self, kb, board):
        S = self.settings
        keys = board.keys
        positions = [k[0] for k in keys]
        encoder = board.make_encoder(S["colours"])
        current = last_sent = None
        last_send_time = last_ui = 0.0
        frames = sent = 0
        fps = sent_fps = 0.0
        fps_t0 = time.perf_counter()
        regions = labels = None
        picker = None
        layout_key = None
        tracker = ObjectTracker(aspect=board.aspect)
        self._layout_dirty = True          # always set up the screen capture on (re)start
        # Memory saver: switches on by itself if the app goes over memory_limit MB
        # (big screens, e.g. 4K). Same picture, captured in thin strips instead.
        low_memory = self._memory_saver          # stays on for the rest of the session
        ram = process_memory_mb()
        next_mem_check = time.perf_counter() + 0.5

        shot = None
        # Windows won't let normal apps see the screen while an admin prompt (UAC),
        # the lock screen or Ctrl+Alt+Del is showing: the capture fails. Then the
        # sync pauses (keyboard keeps its last colours) and carries on by itself.
        blocked = 0                       # capture failures in a row
        last_packets = None

        new_capture = lambda: mss.MSS() if hasattr(mss, "MSS") else mss.mss()
        sct = new_capture()
        try:
            self.on_status("Syncing")
            while not self._stop.is_set():
                t0 = time.perf_counter()
                if self._layout_dirty:
                    self._layout_dirty = False
                    n = int(S["monitor"])
                    if n < 1 or n >= len(sct.monitors):
                        n = 1
                    mon = sct.monitors[n]
                    if S["region"]:
                        rl, rt, rw, rh = [float(v) / 100 for v in str(S["region"]).split(",")]
                        mon = {"left": mon["left"] + int(rl * mon["width"]),
                               "top": mon["top"] + int(rt * mon["height"]),
                               "width": max(16, int(rw * mon["width"])),
                               "height": max(16, int(rh * mon["height"]))}
                    step = max(1, mon["width"] // 320)      # sample about 320 px wide
                    regions = labels = None
                    screen_txt = f"{mon['width']}x{mon['height']}"

                mode = "average" if S["mode"] == "average" else "keys"
                try:
                    if low_memory:
                        raw = None
                        shot = grab_banded(sct, mon, step)
                    else:
                        raw = np.asarray(sct.grab(mon))
                        shot = raw[::step, ::step, :3][:, :, ::-1].astype(np.float32)
                    if S["fit"] == "follow" and mode != "average":
                        bx0, by0, bx1, by1 = tracker(shot, min(float(S["fps"]), board.max_fps))
                        H, W = (raw.shape[:2] if raw is not None else (mon["height"], mon["width"]))
                        X0, X1 = int(bx0 * W), max(int(bx1 * W), int(bx0 * W) + 16)
                        Y0, Y1 = int(by0 * H), max(int(by1 * H), int(by0 * H) + 8)
                        X1, Y1 = min(X1, W), min(Y1, H)
                        s2 = max(1, -(-(X1 - X0) // 320))            # ~320 px wide, from full-res pixels
                        if low_memory:
                            shot = grab_banded(sct, {"left": mon["left"] + X0, "top": mon["top"] + Y0,
                                                     "width": X1 - X0, "height": Y1 - Y0}, s2)
                        else:
                            shot = raw[Y0:Y1:s2, X0:X1:s2, :3][:, :, ::-1].astype(np.float32)
                    elif S["fit"] == "middle":
                        band = int(shot.shape[1] / board.aspect)
                        top = max(0, (shot.shape[0] - band) // 2)
                        shot = shot[top:top + band]

                except Exception as e:      # screen not readable right now
                    blocked += 1
                    if blocked == 1:
                        self.on_status("Paused: admin prompt or lock screen (resumes by itself)")
                    if blocked % 8 == 0:        # ~every 2 s: start the capture afresh
                        try:
                            sct.close()
                        except Exception:
                            pass
                        try:
                            sct = new_capture()
                            self._layout_dirty = True
                        except Exception:
                            pass                        # try again next time
                    now = time.perf_counter()
                    if last_packets is not None and now - last_send_time > 1.0:
                        self._send(kb, last_packets)            # keep the last colours on
                        last_send_time = now
                    if blocked == 1 or blocked % 40 == 0:
                        print(f"Screen capture paused ({type(e).__name__}: {e})")
                    self._stop.wait(0.25)
                    continue
                if blocked:
                    blocked = 0
                    self.on_status("Syncing")

                if (S["black_level"], S["priority"]) != layout_key:
                    picker = DominantColour(len(keys), S["black_level"], S["priority"])
                    layout_key = (S["black_level"], S["priority"])

                if mode == "average":
                    target = np.repeat(shot.reshape(-1, 3).mean(axis=0)[None, :], len(keys), 0)
                else:
                    if regions is None or labels is None or labels.size != shot.shape[0] * shot.shape[1]:
                        regions = np.array([r[1:] for r in key_regions(
                            shot.shape[1], shot.shape[0], np.clip(S["sharpness"], 0, 40) / 100,
                            S["shift"], S["shift_rows"], board)])
                        labels = tile_labels(shot.shape[0], shot.shape[1], regions)
                    if S["style"] == "dominant":
                        target = picker(shot, labels)
                    else:
                        target = region_means(shot, regions, S["detail"])

                target = enhance(target, S["saturation"], S["brightness"], S["black_level"],
                                 S["lift"], S["white_level"], S["vivid"], S["depth"])
                if mode != "average" and S["style"] == "dominant":
                    target = soft_edges(target, picker.coverage, picker.is_colour, float(S["edges"]))

                f = max(min(float(S["fps"]), board.max_fps), 1)   # the F75's radio is slower
                # smoothing is defined per 1/30 s, so fades feel the same at any FPS
                keep = float(np.clip(S["smoothing"], 0, 0.98)) ** (30 / f)
                current = target if current is None else current * keep + target * (1 - keep)
                out = current.round().clip(0, 255).astype(int)

                now = time.perf_counter()
                if now >= next_mem_check:
                    next_mem_check = now + 2.0
                    ram = process_memory_mb()
                    limit = float(S.get("memory_limit") or 0)
                    if not low_memory and limit > 0 and ram is not None and ram > limit:
                        low_memory = self._memory_saver = True
                        raw = None
                        # the capture library keeps a buffer as big as the largest grab so
                        # far (a whole 4K frame); restart it so that buffer is freed too
                        sct.close()
                        sct = new_capture()
                        release_freed_memory()
                        self.on_status(f"Syncing (memory saver on: was using {ram:.0f} MB)")
                if self.snapshot_path and regions is not None and shot is not None:
                    save_snapshot(self.snapshot_path, shot, regions, out, board)
                    self.on_status(f"Saved snapshot: {self.snapshot_path}")
                    self.snapshot_path = None
                # resend at least every second so the keyboard doesn't fall back (~3 s timeout)
                if last_sent is None or np.abs(out - last_sent).max() > 2 or now - last_send_time > 1.0:
                    if mode == "average":
                        last_packets = list(encoder.whole(*map(int, out[0])))
                    else:
                        last_packets = list(encoder.encode(zip(positions, out)))
                    self._send(kb, last_packets)
                    last_sent, last_send_time = out, now
                    sent += 1

                frames += 1
                if now - fps_t0 >= 1:
                    fps, sent_fps = frames / (now - fps_t0), sent / (now - fps_t0)
                    frames = sent = 0
                    fps_t0 = now
                if now - last_ui >= 1 / 15:
                    last_ui = now
                    self.on_frame(out, {"fps": fps, "sent_fps": sent_fps, "screen": screen_txt,
                                        "following": S["fit"] == "follow" and tracker.following,
                                        "board": board.id, "ram": ram, "memory_saver": low_memory})

                self._stop.wait(max(0.0, 1 / f - (time.perf_counter() - t0)))
        finally:
            sct.close()
        self.on_status("Stopped")


def main():
    ap = argparse.ArgumentParser(description="AULA Screen Sync: sync an AULA keyboard's RGB to your screen "
                                              "(HERO 68 HE, F75 / F75 Pro, F75 Max).")
    ap.add_argument("--keyboard", choices=["auto", "hero68", "f75", "f75max"], default="auto",
                    help="Which keyboard (default: auto-detect). hero68 = AULA HERO 68 HE "
                         "(USB cable); f75 = AULA F75 / F75 Pro (2.4 GHz receiver or Bluetooth); "
                         "f75max = AULA F75 Max (USB cable)")
    ap.add_argument("--mode", choices=["keys", "average"], default="keys",
                    help="keys = each key mirrors its part of the screen (default); "
                         "average = whole keyboard one colour")
    ap.add_argument("--monitor", type=int, default=1, help="Monitor number (1 = main)")
    ap.add_argument("--fps", type=float, default=60, help="Updates per second (default 60)")
    ap.add_argument("--smoothing", type=float, default=0.25,
                    help="0 = instant, 0.9 = very slow fades (default 0.25)")
    ap.add_argument("--saturation", type=float, default=1.6, help="Colour vividness (default 1.6)")
    ap.add_argument("--brightness", type=float, default=1.0, help="0.1 - 1.0")
    ap.add_argument("--black-level", type=float, default=40,
                    help="Screen areas darker than this (0-255) switch the key OFF (default 40)")
    ap.add_argument("--lift", type=float, default=0.45,
                    help="How much dark colours are brightened, 0-1 (default 0.45)")
    ap.add_argument("--style", choices=["dominant", "average"], default="dominant",
                    help="dominant = each key shows the main colour in its part of the screen, "
                         "never a blend (default); average = blended average (softer)")
    ap.add_argument("--priority", type=float, default=4,
                    help="How easily colours beat white/grey/black backgrounds (default 4: a colour "
                         "wins a key if it covers about 1/5 of it; higher = smaller objects win)")
    ap.add_argument("--depth", type=float, default=1.5,
                    help="How deep/rich colours look on the keys: 1 = like the screen, "
                         "higher = richer, less washed out (default 1.5)")
    ap.add_argument("--vivid", type=float, default=0.85,
                    help="Minimum colour strength for light/pastel colours, 0-1 (default 0.85; "
                         "higher = light colours shown more vividly)")
    ap.add_argument("--detail", type=float, default=100,
                    help="(average style only) how strongly colourful pixels count (default 100)")
    ap.add_argument("--white-level", type=float, default=0.25,
                    help="Brightness of white/grey areas, 0-1 (default 0.25; lower = colours stand out more)")
    ap.add_argument("--sharpness", type=float, default=0,
                    help="0-40: each key only looks at the middle N%% of its screen tile "
                         "(default 0 = whole tile, so nothing on screen is missed)")
    ap.add_argument("--shift", type=float, default=0,
                    help="Move the picture left/right on the keyboard by this many keys "
                         "(negative = left, positive = right; default 0 - the HERO 68 HE's "
                         "one-key correction is built in)")
    ap.add_argument("--shift-rows", type=float, default=0,
                    help="Move the picture up/down by this many rows (negative = up; default 0)")
    ap.add_argument("--region", default=None,
                    help="Only mirror part of the screen, as left,top,width,height in %% "
                         "(e.g. 25,25,50,50 = the middle quarter). Zooming in shows sprites "
                         "and small things in much more detail")
    ap.add_argument("--snapshot", action="store_true",
                    help="Save snapshot.png (what the script sees + what it sends) next to "
                         "this script, then keep running")
    ap.add_argument("--edges", type=float, default=0.6,
                    help="0-1: keys only partly covered by a shape glow dimmer, so curves and "
                         "angles look smoother (default 0.6; 0 = off)")
    ap.add_argument("--fit", choices=["stretch", "middle", "follow"], default="stretch",
                    help="stretch = whole screen squeezed onto the keyboard (default); "
                         "middle = a keyboard-shaped strip from the middle of the screen, "
                         "so shapes like circles keep their proportions; "
                         "follow = zoom in on whatever stands out (characters, sprites)")
    ap.add_argument("--colours", type=int, default=MAX_COLOURS,
                    help=f"Max different colours per frame, 1-{MAX_COLOURS} (default {MAX_COLOURS})")
    ap.add_argument("--memory-limit", type=float, default=100,
                    help="If the app uses more than this many MB, it switches on memory saver "
                         "(same picture, captured in thin strips). Default 100; 0 = never")
    ap.add_argument("--quiet", action="store_true", help="Don't print the live FPS counter")
    ap.add_argument("--test", action="store_true",
                    help="Light the keyboard: whole board red/green/blue, each row a different "
                         "colour, then a rainbow; then exit")
    args = ap.parse_args()
    if args.region:
        try:
            assert len([float(v) for v in args.region.split(",")]) == 4
        except Exception:
            sys.exit("--region needs four numbers: left,top,width,height in %, e.g. 25,25,50,50")
    settings = {k: getattr(args, k) for k in DEFAULTS if hasattr(args, k)}

    def on_frame(colours, stats):
        if not args.quiet and stats.get("fps"):
            print(f"\r  {stats['fps']:5.1f} FPS captured, {stats['sent_fps']:5.1f} FPS sent "
                  f"to keyboard   ", end="", flush=True)

    engine = SyncEngine(settings, on_frame=on_frame, on_status=lambda m: print(f"\n{m}"))
    if args.snapshot:
        engine.snapshot_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "snapshot.png")
    signal.signal(signal.SIGINT, lambda *_: engine.stop(wait=False))
    if not args.test:
        print(f"Syncing monitor {args.monitor}, mode={args.mode}, up to {args.fps:g} FPS. "
              "Close this window or press Ctrl+C to stop.")
    try:
        engine.run(test=args.test)
    except KeyboardError as e:
        sys.exit(str(e))
    print("\nStopped. Your normal lighting comes back in about 3 seconds.")


if __name__ == "__main__":
    try:
        main()
    except SystemExit as e:
        if e.code not in (None, 0):
            print(f"\n{e.code}")
            _pause()
    except Exception:
        print("\nSomething went wrong:\n")
        traceback.print_exc()
        print("\nSend this message to whoever is helping you fix it.")
        _pause()
    else:
        _pause()
