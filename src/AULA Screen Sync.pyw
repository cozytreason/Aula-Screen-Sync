"""
AULA Screen Sync - app window
=============================
Double-click this file to open the app (it runs without a console window).
Needs aula_screen_sync.py in the same folder.
"""

import json
import os
import subprocess
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

APP_NAME = "AULA Screen Sync"
APP_VERSION = "1.8.1"
_APPDATA = os.environ.get("APPDATA") or os.path.expanduser("~")
DATA_DIR = os.path.join(_APPDATA, "AULA Screen Sync")
OLD_DATA_DIR = os.path.join(_APPDATA, "HERO68 Screen Sync")      # name before 1.4
os.makedirs(DATA_DIR, exist_ok=True)
# bring settings over from the old name the first time
if not os.path.exists(os.path.join(DATA_DIR, "settings.json")) and \
        os.path.exists(os.path.join(OLD_DATA_DIR, "settings.json")):
    try:
        import shutil
        shutil.copy2(os.path.join(OLD_DATA_DIR, "settings.json"), os.path.join(DATA_DIR, "settings.json"))
    except OSError:
        pass
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")
LOG_FILE = os.path.join(DATA_DIR, "log.txt")

# With pythonw there is no console: send output and errors to a log file instead
if sys.stdout is None or sys.stderr is None:
    _log = open(LOG_FILE, "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or _log
    sys.stderr = sys.stderr or _log
try:                                   # if the app ever crashes hard, leave a trace in log.txt
    import faulthandler
    faulthandler.enable(sys.stderr)
except Exception:
    pass

import tkinter as tk
from tkinter import ttk, messagebox


# --------------------------------------------------------------------------- #
# Only one copy of the app at a time
# --------------------------------------------------------------------------- #
SHOW_FLAG = os.path.join(DATA_DIR, "show-window.flag")
_instance_lock = None          # kept alive for as long as the app runs


def already_running():
    """
    True if another copy of the app is already running (from any folder).
    In that case we ask it to show its window and this copy quits.
    """
    global _instance_lock
    if sys.platform == "win32":
        import ctypes
        k32 = ctypes.windll.kernel32
        k32.CreateMutexW.restype = ctypes.c_void_p
        _instance_lock = k32.CreateMutexW(None, False, "Local\\AULAScreenSync")
        return k32.GetLastError() == 183                  # ERROR_ALREADY_EXISTS
    import fcntl
    _instance_lock = open(os.path.join(DATA_DIR, "instance.lock"), "w")
    try:
        fcntl.flock(_instance_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return False
    except OSError:
        return True


if already_running():
    try:
        open(SHOW_FLAG, "w").close()                       # "please show your window"
    except OSError:
        pass
    sys.exit(0)
try:
    os.remove(SHOW_FLAG)                                   # stale request from before
except OSError:
    pass


# --------------------------------------------------------------------------- #
# First run: install the packages, with a small "setting up" window
# --------------------------------------------------------------------------- #
PACKAGES = ["hidapi", "mss", "numpy", "pystray", "pillow"]


def ensure_packages():
    try:
        import numpy, hid, mss  # noqa: F401
        core_ok = True
    except ImportError:
        core_ok = False
    try:
        import pystray, PIL  # noqa: F401
        tray_ok = True
    except ImportError:
        tray_ok = False
    except Exception:
        tray_ok = True          # installed, but no tray on this system: nothing to install
    import importlib.util
    if core_ok and tray_ok:
        return True
    win = tk.Tk()
    win.title(APP_NAME)
    win.geometry("380x120")
    win.configure(bg="#16171b")
    tk.Label(win, text="First run: installing what the app needs...\nThis takes about a minute.",
             bg="#16171b", fg="#e8e8ec", font=("Segoe UI", 11), justify="center").pack(expand=True)
    bar = ttk.Progressbar(win, mode="indeterminate", length=300)
    bar.pack(pady=(0, 18)); bar.start(12)
    result = {}

    def work():
        exe = sys.executable
        if exe.lower().endswith("pythonw.exe"):
            exe = exe[:-5] + ".exe"                       # pip needs python.exe
        flags = 0x08000000 if sys.platform == "win32" else 0   # CREATE_NO_WINDOW
        result["code"] = subprocess.call(
            [exe, "-m", "pip", "install", "--user", *PACKAGES],
            stdout=sys.stdout, stderr=sys.stderr, creationflags=flags)
        win.after(0, win.destroy)

    threading.Thread(target=work, daemon=True).start()
    win.mainloop()
    if result.get("code") != 0 and core_ok:
        return True             # only optional packages failed: run without the tray
    if result.get("code") != 0:
        r = tk.Tk(); r.withdraw()
        messagebox.showerror(APP_NAME, "Couldn't install the packages automatically.\n\n"
                             "Open Command Prompt and run:\n   py -m pip install hidapi mss numpy pystray pillow\n\n"
                             f"Details are in:\n{LOG_FILE}")
        return False
    import site, importlib
    try:
        sys.path.append(site.getusersitepackages())
    except Exception:
        pass
    importlib.invalidate_caches()
    return True


if not ensure_packages():
    sys.exit(1)

try:
    import aula_screen_sync as core
except ImportError:
    r = tk.Tk(); r.withdraw()
    messagebox.showerror(APP_NAME, "aula_screen_sync.py is missing.\n\n"
                         "Put it in the same folder as this app:\n" + HERE)
    sys.exit(1)


try:
    import pystray
    from PIL import Image, ImageDraw
    TRAY_OK = True
except Exception:             # not installed, or no system tray on this computer
    TRAY_OK = False

import queue

# --------------------------------------------------------------------------- #
# Settings shown in the app
# --------------------------------------------------------------------------- #
# key, label, min, max, step, format, help text
COLOUR_SLIDERS = [
    ("brightness", "Brightness", 0.1, 1.0, 0.05, "{:.0%}",
     "Overall brightness of the keys. Very bright LEDs look whiter, so lower can look richer."),
    ("depth", "Colour depth", 1.0, 3.0, 0.1, "{:.1f}",
     "How rich colours look. Higher = deeper, less washed out. Too high and similar colours merge."),
    ("vivid", "Light colours", 0.0, 1.0, 0.05, "{:.0%}",
     "How strongly pastel/light colours are shown. Higher = light blue shows as clear blue, etc."),
    ("white_level", "White areas", 0.0, 1.0, 0.05, "{:.0%}",
     "Brightness of white and grey parts of the screen. 0% = white areas switch keys off."),
    ("black_level", "Black cut-off", 0, 120, 2, "{:.0f}",
     "Screen areas darker than this switch keys off. Raise it if dark backgrounds still glow."),
    ("lift", "Dark colour boost", 0.0, 1.0, 0.05, "{:.0%}",
     "How much dark colours are brightened (dark blue -> clear blue). 0% = true to screen."),
    ("edges", "Soft edges", 0.0, 1.0, 0.05, "{:.0%}",
     "Keys only partly covered by a shape glow dimmer, so curves and angles look smoother. 0% = off."),
]
PICTURE_SLIDERS = [
    ("smoothing", "Smoothing", 0.0, 0.9, 0.05, "{:.2f}",
     "0 = instant reaction (best for moving wallpapers/games). Higher = slower, smoother fades."),
    ("fps", "Updates / second", 10, 60, 5, "{:.0f}",
     "How often the keyboard updates. Lower uses less CPU."),
    ("priority", "Small objects", 1, 12, 0.5, "{:.1f}",
     "How easily colourful objects beat the white/grey/black background. Higher = smaller objects show."),
    ("shift", "Move left / right", -3, 3, 0.5, "{:+.1f}",
     "Moves the picture across the keyboard, in keys. Negative = left."),
    ("shift_rows", "Move up / down", -2, 2, 0.5, "{:+.1f}",
     "Moves the picture up or down, in rows. Negative = up."),
]
KEYBOARD_CHOICES = [("auto", "Auto-detect"),
                    ("hero68", "AULA HERO 68 HE"),
                    ("f75", "AULA F75 / F75 Pro"),
                    ("f75max", "AULA F75 Max")]
CHOICES = [
    ("mode", "Lighting", [("keys", "Per key"),
                          ("average", "Whole keyboard")],
     "Per key: each key copies its part of the screen. Whole keyboard: one average colour."),
    ("style", "Colour picking", [("dominant", "Main colour (sharp)"),
                                 ("average", "Blend (soft)")],
     "Main colour: each key shows the biggest colour in its area, never a mix (sharp, distinct). Blend: softer."),
    ("fit", "Screen area", [("stretch", "Whole screen"),
                            ("follow", "Follow objects (zoom)"),
                            ("middle", "Middle strip")],
     "Whole screen: everything squeezed onto the keyboard. Follow objects: zooms in on the character/object that stands out (best for sprites and people). Middle strip: a band across the middle, so circles stay round."),
]
PRESETS = {
    "Balanced": {},
    "Games & moving wallpapers": {"smoothing": 0.1, "fps": 60, "priority": 6},
    "Films (calm)": {"smoothing": 0.55, "fps": 40, "white_level": 0.15},
    "Extra vivid": {"depth": 2.0, "vivid": 1.0, "white_level": 0.1, "brightness": 0.85},
    "Characters & sprites": {"fit": "follow", "edges": 0.7, "smoothing": 0.1, "priority": 6,
                             "white_level": 0.2},
}

BG, PANEL, FG, MUTED, ACCENT, OK, BAD = ("#16171b", "#1f2026", "#e8e8ec", "#8b8d98",
                                         "#7c5cff", "#3ecf8e", "#ff5c6c")
FONT = "Segoe UI" if sys.platform == "win32" else "DejaVu Sans"


def load_settings():
    data = {"sync": dict(core.DEFAULTS), "autostart_sync": False, "close_to_tray": False,
            "tray_tip_shown": False, "last_board": "hero68", "settings_version": 2}
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            saved = json.load(f)
        sync = {k: v for k, v in saved.get("sync", {}).items() if k in core.DEFAULTS}
        if saved.get("settings_version", 1) < 2 and "shift" in sync:
            # 1.3: the HERO 68's one-key correction is now built in, so a saved
            # shift of -1 (the old default) becomes 0 - the picture stays put
            sync["shift"] = float(sync["shift"]) + 1
        data["sync"].update(sync)
        data["last_board"] = saved.get("last_board", "hero68")
        if data["last_board"] not in core.BOARDS:
            data["last_board"] = "hero68"
        data["autostart_sync"] = bool(saved.get("autostart_sync", False))
        data["close_to_tray"] = bool(saved.get("close_to_tray", False))
        data["tray_tip_shown"] = bool(saved.get("tray_tip_shown", False))
    except Exception:
        pass
    if data["sync"].get("mode") not in ("keys", "average"):
        data["sync"]["mode"] = "keys"            # (older versions had other modes)
    return data


def save_settings(data):
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print("Couldn't save settings:", e)


# --------------------------------------------------------------------------- #
# Start with Windows
# --------------------------------------------------------------------------- #
def startup_file():
    folder = os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup")
    return os.path.join(folder, "AULA Screen Sync.bat")


def old_startup_file():
    folder = os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup")
    return os.path.join(folder, "HERO68 Screen Sync.bat")             # name before 1.4


def set_start_with_windows(on):
    path = startup_file()
    try:
        os.remove(old_startup_file())                    # leftover from the old name
    except OSError:
        pass
    if on:
        exe = sys.executable
        if exe.lower().endswith("python.exe"):
            exe = exe[:-4] + "w.exe"                     # pythonw = no console window
        with open(path, "w", encoding="utf-8") as f:
            f.write(f'@echo off\r\nstart "" "{exe}" "{os.path.abspath(__file__)}" --autostart\r\n')
    elif os.path.exists(path):
        os.remove(path)


# --------------------------------------------------------------------------- #
# System tray icon
# --------------------------------------------------------------------------- #
def tray_image(active):
    """A small keyboard icon; the bottom bar is green while syncing."""
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([2, 12, 62, 52], 8, fill=(124, 92, 255))
    cols = [(255, 92, 108), (255, 180, 60), (62, 207, 142), (80, 170, 255)]
    for r in range(2):
        for c in range(4):
            x, y = 9 + c * 13, 18 + r * 11
            d.rectangle([x, y, x + 9, y + 7], fill=cols[(c + r) % 4] if active else (230, 230, 240))
    d.rectangle([14, 41, 50, 46], fill=(62, 207, 142) if active else (230, 230, 240))
    return img


class Tray:
    """
    The tray icon runs on its own thread. Clicks are put in a queue that the
    app window reads, because tkinter must only be touched from its own thread.
    """

    def __init__(self, events, is_running):
        self.events = events
        self.is_running = is_running
        self.icon = None

    def show(self):
        if self.icon is not None:
            return
        M = pystray.MenuItem
        menu = pystray.Menu(
            M("Open AULA Screen Sync", lambda *_: self.events.put("open"), default=True),
            M(lambda item: "Stop sync" if self.is_running() else "Start sync",
              lambda *_: self.events.put("toggle")),
            pystray.Menu.SEPARATOR,
            M("Quit", lambda *_: self.events.put("quit")),
        )
        self.icon = pystray.Icon("aulascreensync", tray_image(self.is_running()), self._title(), menu)
        self.icon.run_detached()

    def _title(self):
        state = "syncing" if self.is_running() else "stopped"
        return f"{APP_NAME} {APP_VERSION} - {state}"

    def refresh(self):
        if self.icon is not None:
            try:
                self.icon.icon = tray_image(self.is_running())
                self.icon.title = self._title()
                self.icon.update_menu()
            except Exception:
                pass

    def notify(self, text):
        if self.icon is not None:
            try:
                self.icon.notify(text, APP_NAME)
            except Exception:
                pass

    def hide(self):
        if self.icon is not None:
            try:
                self.icon.stop()
            except Exception:
                pass
            self.icon = None


# --------------------------------------------------------------------------- #
# The app
# --------------------------------------------------------------------------- #
class App:
    KB_SCALE = 0.66
    KB_PAD = 10

    def __init__(self, root, autostart=False):
        self.root = root
        self.data = load_settings()
        self.latest = None            # latest key colours from the engine thread
        self.latest_stats = {}
        self.status_msg = None
        self.engine = core.SyncEngine(self.data["sync"], on_frame=self._on_frame,
                                      on_status=self._on_status, on_board=self._on_board)
        self.found_board = None                       # set by the engine thread
        self.vars = {}
        self.tray_events = queue.Queue()
        self.tray = Tray(self.tray_events, lambda: self.engine.running) if TRAY_OK else None
        self._build()
        self._refresh_buttons()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.after(66, self._tick)
        if autostart or self.data["autostart_sync"]:
            self.root.after(400, self.start)
        if autostart:
            if self.tray and self.data["close_to_tray"]:
                self.root.after(500, self.hide_to_tray)
            else:
                self.root.after(500, self.root.iconify)

    # ---- layout ------------------------------------------------------------
    def _build(self):
        r = self.root
        r.title(f"{APP_NAME} {APP_VERSION}")
        r.configure(bg=BG)
        ico = os.path.join(HERE, "app.ico")
        if sys.platform == "win32" and os.path.exists(ico):
            try:
                r.iconbitmap(default=ico)
            except Exception:
                pass
        r.minsize(720, 560)
        st = ttk.Style(r)
        st.theme_use("clam")
        st.configure(".", background=BG, foreground=FG, font=(FONT, 10))
        st.configure("Panel.TFrame", background=PANEL)
        st.configure("Panel.TLabel", background=PANEL, foreground=FG)
        st.configure("Muted.TLabel", background=PANEL, foreground=MUTED, font=(FONT, 9))
        st.configure("Value.TLabel", background=PANEL, foreground=FG, font=(FONT, 9, "bold"))
        st.configure("Head.TLabel", background=PANEL, foreground=MUTED, font=(FONT, 9, "bold"))
        st.configure("Title.TLabel", background=BG, foreground=FG, font=(FONT, 16, "bold"))
        st.configure("Status.TLabel", background=BG, foreground=MUTED, font=(FONT, 10))
        st.configure("Hint.TLabel", background=BG, foreground=MUTED, font=(FONT, 9))
        st.configure("Horizontal.TScale", background="#c9c9d6", troughcolor="#2c2d35",
                     bordercolor="#2c2d35", lightcolor="#c9c9d6", darkcolor="#c9c9d6",
                     gripcount=0, sliderlength=16, sliderthickness=14)
        st.map("Horizontal.TScale", background=[("active", ACCENT)],
               lightcolor=[("active", ACCENT)], darkcolor=[("active", ACCENT)])
        st.configure("Accent.TButton", background=ACCENT, foreground="white", borderwidth=0,
                     font=(FONT, 11, "bold"), padding=(18, 9))
        st.map("Accent.TButton", background=[("active", "#6a48f0"), ("disabled", "#3a3a48")])
        st.configure("Stop.TButton", background=BAD, foreground="white", borderwidth=0,
                     font=(FONT, 11, "bold"), padding=(18, 9))
        st.map("Stop.TButton", background=[("active", "#e0485a")])
        st.configure("TButton", background="#2c2d35", foreground=FG, borderwidth=0, padding=(12, 8))
        st.map("TButton", background=[("active", "#383944"), ("disabled", "#24252c")],
               foreground=[("disabled", "#5a5c66")])
        st.configure("TCombobox", fieldbackground="#2c2d35", background="#2c2d35", foreground=FG,
                     arrowcolor=FG, bordercolor="#2c2d35", lightcolor="#2c2d35", darkcolor="#2c2d35")
        st.map("TCombobox", fieldbackground=[("readonly", "#2c2d35")], foreground=[("readonly", FG)],
               selectbackground=[("readonly", "#2c2d35")], selectforeground=[("readonly", FG)])
        r.option_add("*TCombobox*Listbox.background", "#2c2d35")
        r.option_add("*TCombobox*Listbox.foreground", FG)
        r.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        st.configure("TCheckbutton", background=PANEL, foreground=FG)
        st.map("TCheckbutton", background=[("active", PANEL)])

        outer = ttk.Frame(r, padding=(16, 12))
        outer.pack(fill="both", expand=True)

        # header
        head = ttk.Frame(outer)
        head.pack(fill="x")
        self.title_lbl = ttk.Label(head, text="AULA Screen Sync", style="Title.TLabel")
        self.title_lbl.pack(side="left")
        self.status_dot = tk.Canvas(head, width=12, height=12, bg=BG, highlightthickness=0)
        self.status_dot.pack(side="right", padx=(6, 0))
        self.dot = self.status_dot.create_oval(2, 2, 11, 11, fill=MUTED, outline="")
        self.status_lbl = ttk.Label(head, text="Stopped", style="Status.TLabel")
        self.status_lbl.pack(side="right")

        # keyboard preview
        self.kb_w = int(674 * self.KB_SCALE) + 2 * self.KB_PAD
        self.kb_h = int(193 * self.KB_SCALE) + 2 * self.KB_PAD
        self.kb = tk.Canvas(outer, width=self.kb_w, height=self.kb_h, bg="#0d0e11",
                            highlightthickness=0)
        self.kb.pack(pady=(8, 3))
        self.key_items = []
        self.preview_board = None
        self._draw_board(self._expected_board())
        self.stats_lbl = ttk.Label(outer, text=f"Live preview  |  {self.board_lbl_text}",
                                   style="Hint.TLabel")
        self.stats_lbl.pack()

        # buttons
        btns = ttk.Frame(outer)
        btns.pack(pady=(6, 8))
        self.start_btn = ttk.Button(btns, text="Start sync", style="Accent.TButton", command=self.toggle)
        self.start_btn.pack(side="left", padx=4)
        self.test_btn = ttk.Button(btns, text="Test keyboard", command=self.test)
        self.test_btn.pack(side="left", padx=4)
        self.snap_btn = ttk.Button(btns, text="Save snapshot", command=self.snapshot)
        self.snap_btn.pack(side="left", padx=4)

        # settings panels
        grid = ttk.Frame(outer)
        grid.pack(fill="both", expand=True)
        grid.columnconfigure(0, weight=1, uniform="c")
        grid.columnconfigure(1, weight=1, uniform="c")
        left = ttk.Frame(grid, style="Panel.TFrame", padding=(14, 10))
        right = ttk.Frame(grid, style="Panel.TFrame", padding=(14, 10))
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        ttk.Label(left, text="COLOURS", style="Head.TLabel").pack(anchor="w", pady=(0, 6))
        for spec in COLOUR_SLIDERS:
            self._slider(left, *spec)

        ttk.Label(right, text="PICTURE & MOTION", style="Head.TLabel").pack(anchor="w", pady=(0, 6))
        self._choice(right, "keyboard", "Keyboard", KEYBOARD_CHOICES,
                     "Which keyboard to light up. Auto-detect finds whichever is connected. "
                     "HERO 68 HE and F75 Max: USB-C cable. F75 / F75 Pro: 2.4 GHz receiver or Bluetooth.")
        self._monitor_choice(right)
        for spec in CHOICES:
            self._choice(right, *spec)
        for spec in PICTURE_SLIDERS:
            self._slider(right, *spec)

        # bottom row: presets + options
        bottom = ttk.Frame(outer, style="Panel.TFrame", padding=(14, 10))
        bottom.pack(fill="x", pady=(8, 0))
        ttk.Label(bottom, text="Preset", style="Panel.TLabel").pack(side="left")
        self.preset = ttk.Combobox(bottom, state="readonly", width=21, values=list(PRESETS))
        self.preset.set("Choose a preset...")
        self.preset.pack(side="left", padx=(8, 8))
        self.preset.bind("<<ComboboxSelected>>", lambda e: self.apply_preset(self.preset.get()))
        ttk.Button(bottom, text="Reset", width=6,
                   command=lambda: self.apply_preset("Balanced")).pack(side="left")

        self.auto_var = tk.BooleanVar(value=self.data["autostart_sync"])
        cb = ttk.Checkbutton(bottom, text="Sync when app opens", variable=self.auto_var,
                             command=self._save_options)
        cb.pack(side="right")
        self._hover(cb, "Sync when app opens: start mirroring straight away when the app opens.")
        if sys.platform == "win32":
            self.boot_var = tk.BooleanVar(value=os.path.exists(startup_file()))
            cb = ttk.Checkbutton(bottom, text="Start with Windows", variable=self.boot_var,
                                 command=self._toggle_boot)
            cb.pack(side="right", padx=(0, 12))
            self._hover(cb, "Start with Windows: open the app when you log in and start syncing "
                            "(in the tray if 'Close to tray' is on, otherwise minimised).")
        self.tray_var = tk.BooleanVar(value=self.data["close_to_tray"] and bool(self.tray))
        cb = ttk.Checkbutton(bottom, text="Close to tray", variable=self.tray_var,
                             command=self._save_options)
        cb.pack(side="right", padx=(0, 12))
        if self.tray:
            self._hover(cb, "Close to tray: closing the window hides it to the system tray (by the "
                            "clock) and keeps syncing. Right-click the tray icon to open or quit.")
        else:
            cb.state(["disabled"])
            self._hover(cb, "Close to tray isn't available: the tray packages couldn't be installed "
                            "(py -m pip install pystray pillow).")

        self.hint = ttk.Label(outer, text="Hover over a setting to see what it does. "
                              "Changes apply instantly and are saved automatically.",
                              style="Hint.TLabel", wraplength=700)
        self.hint.pack(fill="x", pady=(6, 0))

    def _hover(self, widget, text):
        default = ("Hover over a setting to see what it does. "
                   "Changes apply instantly and are saved automatically.")
        widget.bind("<Enter>", lambda e: self.hint.configure(text=text), add="+")
        widget.bind("<Leave>", lambda e: self.hint.configure(text=default), add="+")

    def _slider(self, parent, key, label, lo, hi, step, fmt, help_text):
        row = ttk.Frame(parent, style="Panel.TFrame")
        row.pack(fill="x", pady=1)
        row.columnconfigure(1, weight=1)
        name = ttk.Label(row, text=label, style="Panel.TLabel", width=17)
        name.grid(row=0, column=0, sticky="w")
        var = tk.DoubleVar(value=float(self.data["sync"][key]))
        val = ttk.Label(row, style="Value.TLabel", width=9, anchor="e")
        val.grid(row=0, column=2, sticky="e")

        def changed(*_):
            v = round(round(var.get() / step) * step, 4)
            if key in ("fps", "black_level"):
                v = int(v)
            val.configure(text=fmt.format(v))
            if self.data["sync"].get(key) != v:
                self.data["sync"][key] = v
                self.engine.update(**{key: v})
                self._save_later()

        scale = ttk.Scale(row, from_=lo, to=hi, variable=var)
        scale.grid(row=0, column=1, sticky="ew", padx=6)
        var.trace_add("write", changed)
        changed()
        self.vars[key] = var
        for w in (row, name, scale, val):
            self._hover(w, f"{label}: {help_text}")

    def _choice(self, parent, key, label, options, help_text):
        row = ttk.Frame(parent, style="Panel.TFrame")
        row.pack(fill="x", pady=1)
        row.columnconfigure(1, weight=1)
        ttk.Label(row, text=label, style="Panel.TLabel", width=17).grid(row=0, column=0, sticky="w")
        names = [n for _, n in options]
        cb = ttk.Combobox(row, state="readonly", values=names, width=10)
        cb.set(dict(options).get(self.data["sync"][key], names[0]))
        cb.grid(row=0, column=1, sticky="ew")

        def picked(_=None):
            v = options[names.index(cb.get())][0]
            changed = self.data["sync"].get(key) != v
            self.data["sync"][key] = v
            self.engine.update(**{key: v})
            self._save_later()
            if key == "keyboard" and changed:
                self._draw_board(self._expected_board())
                if not self.engine.running:
                    self.stats_lbl.configure(text=f"Live preview  |  {self.board_lbl_text}")
                if self.engine.running:                    # reconnect to the new keyboard
                    self._restart = True
                    self.engine.stop(wait=False)
        cb.bind("<<ComboboxSelected>>", picked)
        self.vars[key] = (cb, options)
        self._hover(cb, f"{label}: {help_text}")

    def _expected_board(self):
        choice = self.data["sync"].get("keyboard", "auto")
        return core.BOARDS.get(choice) or core.BOARDS[self.data.get("last_board", "hero68")]

    def _draw_board(self, board):
        """(Re)draw the keyboard preview in the layout of `board`."""
        if self.preview_board is board:
            return
        self.preview_board = board
        self.kb.delete("all")
        self.key_items = []
        bx0, by0, bx1, by1 = board.bounds
        k = min((self.kb_w - 2 * self.KB_PAD) / (bx1 - bx0), (self.kb_h - 2 * self.KB_PAD) / (by1 - by0))
        ox = (self.kb_w - (bx1 - bx0) * k) / 2
        oy = (self.kb_h - (by1 - by0) * k) / 2
        for pos, name, x, y, w, h in board.keys:
            x0, y0 = (x - bx0) * k + ox, (y - by0) * k + oy
            item = self.kb.create_rectangle(x0 + 1, y0 + 1, x0 + w * k - 1, y0 + h * k - 1,
                                            fill="#24252c", outline="")
            self.key_items.append(item)
        self.title_lbl.configure(text="AULA Screen Sync")
        self.board_lbl_text = board.name

    def _on_board(self, board):          # engine thread: keyboard found
        self.found_board = board

    def _monitor_choice(self, parent):
        try:
            mons = core.list_monitors()
        except Exception:
            mons = [(1, 0, 0)]
        if len(mons) < 2:
            return
        options = [(n, f"Screen {n} ({w}x{h})") for n, w, h in mons]
        self._choice(parent, "monitor", "Screen", options,
                     "Which screen the keyboard copies.")

    # ---- actions -----------------------------------------------------------
    def toggle(self):
        if self.engine.running:
            self.engine.stop(wait=False)
            self.status_msg = "Stopping..."
        else:
            self.start()
        self.root.after(200, self._refresh_buttons)

    def start(self):
        if not self.engine.running:
            self._mode = "sync"
            self.latest_stats = {}
            self.status_msg = "Starting..."
            self.engine.start()
            self.root.after(200, self._refresh_buttons)

    def test(self):
        if self.engine.running:
            return
        self._mode = "test"
        self.latest_stats = {}
        self.status_msg = "Testing..."
        self.engine.start(test=True)
        self.root.after(200, self._refresh_buttons)

    def snapshot(self):
        if not self.engine.running:
            self.status_msg = "Start the sync first, then save a snapshot."
            return
        self.engine.snapshot_path = os.path.join(HERE, "snapshot.png")

    def apply_preset(self, name):
        values = dict(core.DEFAULTS)
        for keep in ("keyboard", "monitor"):          # presets/reset never change these
            values[keep] = self.data["sync"].get(keep, values[keep])
        if name != "Balanced":
            values = {k: self.data["sync"][k] for k in core.DEFAULTS}
            values.update(PRESETS[name])
        for key, v in values.items():
            item = self.vars.get(key)
            if isinstance(item, tk.DoubleVar):
                item.set(float(v))
            elif isinstance(item, tuple):
                cb, options = item
                cb.set(dict(options).get(v, cb.get()))
                self.data["sync"][key] = v
                self.engine.update(**{key: v})
            elif key in core.DEFAULTS:
                self.data["sync"][key] = v
                self.engine.update(**{key: v})
        self.preset.set(name)
        self._save_later()

    def _save_options(self):
        self.data["autostart_sync"] = bool(self.auto_var.get())
        self.data["close_to_tray"] = bool(self.tray_var.get())
        save_settings(self.data)

    def on_close(self):
        """Window X button: hide to tray if that option is on, otherwise quit."""
        if self.tray and self.data["close_to_tray"]:
            self.hide_to_tray()
        else:
            self.quit()

    def hide_to_tray(self):
        try:
            self.tray.show()
        except Exception as e:                      # tray not available after all
            print("Tray failed:", e)
            self.tray = None
            self.root.iconify()
            return
        self.root.withdraw()
        save_settings(self.data)
        if not self.data["tray_tip_shown"]:
            self.data["tray_tip_shown"] = True
            save_settings(self.data)
            self.root.after(800, lambda: self.tray and self.tray.notify(
                "Still running in the tray. Right-click the icon to open or quit."))

    def show_window(self):
        self.root.deiconify()
        self.root.lift()
        self.root.attributes("-topmost", True)          # bring it in front of other windows
        self.root.after(300, lambda: self.root.attributes("-topmost", False))
        self.root.focus_force()
        if self.tray:
            self.tray.hide()

    def _toggle_boot(self):
        try:
            set_start_with_windows(self.boot_var.get())
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Couldn't change the Windows startup setting:\n{e}")
            self.boot_var.set(os.path.exists(startup_file()))

    def _save_later(self):
        if getattr(self, "_save_job", None):
            self.root.after_cancel(self._save_job)
        self._save_job = self.root.after(800, lambda: save_settings(self.data))

    def quit(self):
        if self.tray:
            self.tray.hide()
        self.engine.stop(wait=True)
        save_settings(self.data)
        self.root.destroy()

    # ---- engine -> UI (engine runs in its own thread) -----------------------
    def _on_frame(self, colours, stats):
        self.latest = colours
        self.latest_stats = stats

    def _on_status(self, msg):
        self.status_msg = msg

    def _refresh_buttons(self):
        running = self.engine.running
        testing = running and getattr(self, "_mode", "") == "test"
        if running and not testing:
            self.start_btn.configure(text="Stop sync", style="Stop.TButton", state="normal")
        else:
            self.start_btn.configure(text="Start sync", style="Accent.TButton",
                                     state="disabled" if testing else "normal")
        self.test_btn.configure(state="disabled" if running else "normal")
        self.snap_btn.configure(state="normal" if running and not testing else "disabled")

    def _tick(self):
        if os.path.exists(SHOW_FLAG):                     # someone opened the app again
            try:
                os.remove(SHOW_FLAG)
            except OSError:
                pass
            self.show_window()
        while True:
            try:
                ev = self.tray_events.get_nowait()
            except queue.Empty:
                break
            if ev == "open":
                self.show_window()
            elif ev == "toggle":
                self.toggle()
            elif ev == "quit":
                self.quit()
                return
        if self.found_board is not None:
            fb, self.found_board = self.found_board, None
            self._draw_board(fb)
            if not self.latest_stats.get("fps"):
                self.stats_lbl.configure(text=f"Live preview  |  {self.board_lbl_text}")
            if self.data.get("last_board") != fb.id:
                self.data["last_board"] = fb.id
                self._save_later()
        if self.latest is not None and len(self.latest) != len(self.key_items):
            self.latest = None                          # frame from the previous keyboard
        if self.latest is not None:
            for item, c in zip(self.key_items, self.latest):
                r, g, b = (int(max(0, min(255, v))) for v in c)
                fill = f"#{r:02x}{g:02x}{b:02x}" if (r, g, b) != (0, 0, 0) else "#1a1b20"
                self.kb.itemconfigure(item, fill=fill)
            self.latest = None
        st = self.latest_stats if self.engine.running else {}
        if st.get("fps"):
            where = "following an object" if st.get("following") else f"capturing {st.get('screen', '')}"
            ram = f"   |   {st['ram']:.0f} MB" if st.get("ram") else ""
            saver = " (memory saver)" if st.get("memory_saver") else ""
            self.stats_lbl.configure(text=f"{self.board_lbl_text}   |   {st['fps']:.0f} FPS   |   "
                                          f"{where}{ram}{saver}")
        running = self.engine.running
        if self.status_msg:
            msg = self.status_msg
            self.status_msg = None
            if self.engine.error:
                self.status_lbl.configure(text="Problem", foreground=BAD)
                if self.tray and self.tray.icon is not None:     # window is hidden in the tray
                    self.tray.notify(msg)
                else:
                    messagebox.showwarning(APP_NAME, msg)
            else:
                self.status_lbl.configure(text=msg if len(msg) < 70 else msg[:67] + "...",
                                          foreground=FG if running else MUTED)
                if len(msg) >= 70:                       # too long for the header: show it all
                    if self.tray and self.tray.icon is not None:
                        self.tray.notify(msg)
                    else:
                        messagebox.showinfo(APP_NAME, msg)
        colour = OK if running else (BAD if self.engine.error else MUTED)
        self.status_dot.itemconfigure(self.dot, fill=colour)
        if getattr(self, "_was_running", False) != running:
            self._was_running = running
            self._refresh_buttons()
            if self.tray:
                self.tray.refresh()
            if not running:
                if not self.engine.error:
                    self.status_lbl.configure(text="Stopped", foreground=MUTED)
                for item in self.key_items:
                    self.kb.itemconfigure(item, fill="#24252c")
                self.stats_lbl.configure(text=f"Live preview  |  {self.board_lbl_text}")
                if getattr(self, "_restart", False):        # keyboard was switched while syncing
                    self._restart = False
                    self.root.after(300, self.start)
        self.root.after(66, self._tick)


def main():
    root = tk.Tk()        # (DPI awareness is already set when aula_screen_sync loads)
    App(root, autostart="--autostart" in sys.argv)
    root.mainloop()
    # make sure nothing (e.g. the tray thread) keeps the app alive after Quit
    try:
        sys.stdout.flush(); sys.stderr.flush()
    finally:
        os._exit(0)


if __name__ == "__main__":
    main()
