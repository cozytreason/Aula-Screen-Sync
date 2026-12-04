"""
Tests that need no keyboard: packet formats, frame-size limits and the
screen-to-key mapping.

    pip install -r src/requirements.txt pytest
    pytest
"""

import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import aula_screen_sync as s  # noqa: E402

HERO = s.BOARDS["hero68"]
F75 = s.BOARDS["f75"]
RNG = np.random.default_rng(1234)


def random_frame(board, off_fraction=0.3):
    cols = RNG.integers(0, 256, (len(board.keys), 3))
    cols[RNG.random(len(board.keys)) < off_fraction] = 0
    return list(zip([k[0] for k in board.keys], cols))


def decode_groups(body):
    """[r, g, b, n, pos * n] ... -> {pos: (r, g, b)}"""
    out, i = {}, 0
    while i < len(body):
        r, g, b, n = body[i:i + 4]
        for pos in body[i + 4:i + 4 + n]:
            assert pos not in out, "a key was sent twice"
            out[pos] = (r, g, b)
        i += 4 + n
    return out


# --------------------------------------------------------------------------- #
# Keyboard layouts
# --------------------------------------------------------------------------- #
def test_layouts():
    assert len(HERO.keys) == 68 and HERO.n_rows == 5
    assert len(F75.keys) == 80 and F75.n_rows == 6
    for board in (HERO, F75):
        ids = [k[0] for k in board.keys]
        assert len(ids) == len(set(ids)), "duplicate light index"
        assert all(0 <= i < 256 for i in ids)


@pytest.mark.parametrize("board", [HERO, F75], ids=["hero68", "f75"])
def test_key_tiles_cover_screen_without_gaps(board):
    w, h = 320, 180
    cover = np.zeros((h, w), int)
    # cancel the board's built-in calibration shift (the HERO 68 HE's -1 key
    # deliberately leaves a one-key strip at the left edge unread)
    for _, x0, x1, y0, y1 in s.key_regions(w, h, shift_x=-board.base_shift, board=board):
        cover[y0:y1, x0:x1] += 1
    assert (cover == 0).sum() == 0, "some screen pixels aren't read by any key"


def test_rows_map_top_to_bottom():
    """A bar across the middle fifth of the screen lights only the middle row."""
    w, h = 320, 180
    shot = np.zeros((h, w, 3), np.float32)
    shot[72:108] = (255, 0, 0)
    regs = np.array([r[1:] for r in s.key_regions(w, h, board=HERO)])
    picker = s.DominantColour(len(HERO.keys), 40, 4)
    cols = picker(shot, s.tile_labels(h, w, regs))
    lit_rows = {HERO.rows[k[0]] for k, c in zip(HERO.keys, cols) if c.max() > 100}
    assert lit_rows == {2}


# --------------------------------------------------------------------------- #
# HERO 68 HE (USB cable, report id 9)
# --------------------------------------------------------------------------- #
def test_hero_packet_shape_and_checksum():
    for p in s.FrameEncoder().encode(random_frame(HERO)) + s.frame_whole_board(10, 20, 30):
        assert len(p) == 64 and p[0] == s.REPORT_ID
        assert sum(p) % 256 == 255, "checksum: all 64 bytes must add up to 255 (mod 256)"


def test_hero_frames_stay_under_one_byte_limit():
    for _ in range(200):
        frame = random_frame(HERO, off_fraction=0.0)
        pk = s.FrameEncoder().encode(frame)
        body = b"".join(p[7:7 + p[6]] for p in pk)
        assert len(body) <= 196, "frame too big: the keyboard counts its size in one byte"
        assert set(decode_groups(body)) == {k[0] for k in HERO.keys}


def test_hero_black_keys_are_left_out():
    frame = [(k[0], (0, 0, 0)) for k in HERO.keys]
    frame[0] = (HERO.keys[0][0], (255, 0, 0))
    pk = s.FrameEncoder().encode(frame)
    body = b"".join(p[7:7 + p[6]] for p in pk)
    assert decode_groups(body) == {HERO.keys[0][0]: (255, 0, 0)}


# --------------------------------------------------------------------------- #
# F75 / F75 Pro (2.4 GHz receiver, report id 0x13, command 0x88)
# --------------------------------------------------------------------------- #
def reference_pack(body):
    """Framing as implemented by RustamSheoran/aula-f75 (wireless-mode.ts)."""
    chunks = [body[i:i + 14] for i in range(0, len(body), 14)]
    out = []
    for seq, ch in enumerate(chunks):
        f = [0] * 20
        f[0], f[1], f[2], f[3] = 0x13, 0x88, len(chunks), seq
        f[4] = 0x10 + len(ch) if seq == len(chunks) - 1 else 0x10 + 14
        f[5:5 + len(ch)] = list(ch)
        f[19] = sum(f[:19]) & 0xFF
        out.append(bytes(f))
    return out


def test_f75_idle_frame():
    assert s.f75_idle() == bytes([0x13, 0x88, 0x01, 0x00, 0x23] + [0] * 14 + [0xBF])


def test_f75_framing_matches_reference():
    for _ in range(200):
        pk = s.F75Encoder().encode(random_frame(F75))
        body = b"".join(p[5:5 + p[4] - 0x10] for p in pk)
        assert pk == reference_pack(body)


def test_f75_frames_fit_radio_budget_and_send_every_lit_key():
    for _ in range(200):
        frame = random_frame(F75, off_fraction=0.0)
        enc = s.F75Encoder(reports=10)
        pk = enc.encode(frame)
        assert len(pk) <= 10
        body = b"".join(p[5:5 + p[4] - 0x10] for p in pk)
        assert len(body) <= 140
        assert set(decode_groups(body)) == {k[0] for k in F75.keys}


def test_f75_all_black_sends_idle():
    assert s.F75Encoder().encode([(k[0], (0, 0, 0)) for k in F75.keys]) == [s.f75_idle()]
