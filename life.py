#!/usr/bin/env python3
"""OpenRGB Game of Life: reactive lighting effects for any per-key RGB keyboard that OpenRGB supports.

Effects (hold Right Ctrl and press Left / Right to switch; the choice is remembered):
- life:  Conway's Game of Life. Each key press drops a glider at that key. New cells spark gold,
         living cells glow green and slowly cool to blue with age, dying cells flash red.
- fluid: a small Navier-Stokes ("stable fluids") simulation. Each key press stirs the fluid
         and injects vivid colour, which swirls into vortices and drifts around.
- reaction: Gray-Scott reaction-diffusion. Two chemicals react and spread into Turing patterns
         (coral, spots, dividing cells, stripes) that slowly morph from one kind to the next.
         Each key press drops a fresh seed that grows into the pattern.
- gravity: N-body gravity. A star and planets pull on each other; keys glow with the gravitational
         influence of the bodies near them. Each key press launches a new planet into orbit.
- brain, wireworld, ant, lenia, highlife, cyclic, rule30, sandpile: cellular automata
         (see automata.py; HighLife is below, next to Life).
- Right after switching, the board dims for a moment and the number-row key for the effect lights
  up (1 = life ... 9 = highlife, 0 = cyclic, - = rule30, = = sandpile).

- Reads the keyboard's key grid (matrix map) from OpenRGB, so it adapts to any layout.
- All colours and speeds are configurable in config.json.
- Hold Right Ctrl and press Up / Down to change brightness (remembered between runs).
- Runs as a background service: waits until OpenRGB and the keyboard are available
  (for example, until a wireless keyboard is plugged in by cable), and starts OpenRGB
  itself if needed. If the keyboard disappears, it waits for it to come back.

Key presses are only used to drive the effects and the hotkeys. Nothing is logged or stored.
"""
import argparse
import json
import math
import os
import platform
import random
import socket
import subprocess
import sys
import time

import numpy as np

import automata
from openrgb import OpenRGBClient
from openrgb.utils import DeviceType, RGBColor, ZoneType
from pynput import keyboard

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULTS = {
    "device": "",                    # part of the device name, e.g. "Kreo Swarm"; empty = first keyboard
    "host": "127.0.0.1",
    "port": 6742,
    "launch_openrgb": True,          # start OpenRGB (minimized, with SDK server) if it is not running
    "openrgb_path": "",              # empty = default install location for this OS
    "effect": "life",                # effect at first start, e.g. "life", "fluid", "lenia" (see README for all 12) (Right Ctrl + Left/Right switches)
    "step_seconds": 0.8,            # Game of Life: time per generation
    "seed_density": 0.33,
    "stale_generations": 12,         # reseed when the pattern freezes or loops for this long
    "fps": 40,
    "brightness": 1.0,               # starting brightness, 0.1 .. 1.0
    "colors": {
        "born": [255, 255, 0],       # gold spark for a new cell
        "alive": [0, 255, 0],        # green
        "old": [0, 90, 255],         # long-lived cells cool to blue
        "dying": [255, 0, 0],        # red flash, then fade out
        "empty": [0, 0, 0]
    },
    "age_start": 3,                  # generations before a cell starts turning to the "old" colour
    "age_full": 14,                  # generations until it is fully the "old" colour
    "fluid": {
        "palette": [                 # colours injected in turn: vivid "lava and jungle" tones
            [255, 0, 0],             # red
            [255, 70, 0],            # orange
            [255, 190, 0],           # gold
            [150, 255, 0],           # lime
            [0, 255, 50],            # green
            [255, 20, 10]            # crimson
        ],
        "intensity": 1.0,            # peak brightness of the fluid (0..1)
        "saturation": 0.85,          # keeps blended colours vivid (0 = plain mixing, 1 = fully saturated)
        "resolution": 4,             # simulation cells per key, in each direction
        "speed": 1.0,                # simulation speed multiplier
        "splat_force": 8.0,          # how hard a key press stirs the fluid (keys per second)
        "splat_radius": 1.6,         # size of a key press disturbance, in keys
        "vorticity": 4.0,            # vortex strength (0 = smooth, higher = more swirls)
        "colour_fade": 0.45,         # how fast colour fades (per second)
        "motion_fade": 0.35,         # how fast motion dies down (per second)
        "ambient": 0.35              # gentle background stirring when idle (0 = off)
    },
    "reaction": {
        "patterns": ["coral", "spots", "mitosis", "stripes"],   # cycled in this order
        "pattern_seconds": 30,       # time on each pattern before morphing into the next
        "steps_per_second": 1200,    # reaction speed: higher = patterns grow faster
        "resolution": 3,             # simulation cells per key, in each direction
        "colors": {                  # chemical concentration: none -> some -> most (glowing embers)
            "background": [12, 0, 0],
            "body": [255, 35, 0],
            "core": [255, 200, 0]
        }
    },
    "gravity": {
        "planets": 4,                # planets always in orbit (lost ones are replaced)
        "max_bodies": 10,            # most planets at once; key presses beyond this replace the oldest
        "speed": 1.0,                # simulation speed multiplier
        "trail_fade": 4.0,           # how fast trails fade (per second); lower = longer trails
        "star_color": [255, 170, 0],
        "planet_colors": [[0, 255, 0], [255, 0, 0], [255, 110, 0], [170, 255, 0], [0, 255, 120]],
        "field_color": [90, 8, 0]    # faint ember glow of the star's gravity well
    }
}
DEFAULTS.update(json.loads(json.dumps(automata.DEFAULTS)))
DEFAULTS["highlife"] = {
    "colors": {"born": [255, 255, 0], "alive": [255, 90, 0], "old": [255, 0, 0], "dying": [70, 0, 0], "empty": [0, 0, 0]}
}
STATE_FILE = os.path.join(HERE, ".state.json")     # remembers brightness
GLIDER = [(1, -1), (2, 0), (0, 1), (1, 1), (2, 1)]

# ---- key -> OpenRGB LED name ------------------------------------------------------------
K = keyboard.Key
SPECIAL = {
    "space": "Space", "enter": "Enter", "backspace": "Backspace", "tab": "Tab", "esc": "Escape",
    "caps_lock": "Caps Lock", "shift": "Left Shift", "shift_l": "Left Shift", "shift_r": "Right Shift",
    "ctrl": "Left Control", "ctrl_l": "Left Control", "ctrl_r": "Right Control",
    "alt": "Left Alt", "alt_l": "Left Alt", "alt_r": "Right Alt", "alt_gr": "Right Alt",
    "cmd": "Left Windows", "cmd_l": "Left Windows", "cmd_r": "Right Windows",
    "up": "Up Arrow", "down": "Down Arrow", "left": "Left Arrow", "right": "Right Arrow",
    "delete": "Delete", "insert": "Insert", "home": "Home", "end": "End",
    "page_up": "Page Up", "page_down": "Page Down", "print_screen": "Print Screen",
    "scroll_lock": "Scroll Lock", "pause": "Pause/Break", "num_lock": "Num Lock", "menu": "Menu",
}
SPECIAL.update({"f%d" % i: "F%d" % i for i in range(1, 25)})
# Windows virtual-key codes (used when a character key is pressed with Ctrl etc.)
VK = {0xC0: "`", 0xBD: "-", 0xBB: "=", 0xDB: "[", 0xDD: "]", 0xDC: "\\ (ANSI)", 0xBA: ";",
      0xDE: "'", 0xBC: ",", 0xBE: ".", 0xBF: "/"}
VK.update({0x41 + i: chr(0x41 + i) for i in range(26)})
VK.update({0x30 + i: str(i) for i in range(10)})
# characters, including shifted ones (US layout), mapped back to their key
CHARS = {"`": "`", "~": "`", "-": "-", "_": "-", "=": "=", "+": "=", "[": "[", "{": "[",
         "]": "]", "}": "]", "\\": "\\ (ANSI)", "|": "\\ (ANSI)", ";": ";", ":": ";", "'": "'",
         '"': "'", ",": ",", "<": ",", ".": ".", ">": ".", "/": "/", "?": "/"}
CHARS.update(dict(zip("!@#$%^&*()", "1234567890")))


def key_name(key):
    """Best-effort OpenRGB LED name for a pynput key event, or None."""
    if isinstance(key, K):
        return SPECIAL.get(key.name)
    vk = getattr(key, "vk", None)
    if platform.system() == "Windows" and vk in VK:
        return VK[vk]
    ch = getattr(key, "char", None)
    if ch:
        if ch.isalnum() and len(ch) == 1 and ch.isascii():
            return ch.upper()
        return CHARS.get(ch)
    return None


# ---- helpers ---------------------------------------------------------------------------
def load_config(path):
    cfg = json.loads(json.dumps(DEFAULTS))
    if path and os.path.exists(path):
        with open(path, encoding="utf-8-sig") as f:   # tolerate a BOM (Windows PowerShell)
            user = json.load(f)
        merge(cfg, user)
    return cfg


def merge(base, extra):
    """Merge extra into base; nested sections (like "colors") are merged key by key."""
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            merge(base[k], v)
        else:
            base[k] = v


def load_state():
    try:
        with open(STATE_FILE) as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(**kw):
    state = load_state()
    state.update(kw)
    try:
        with open(STATE_FILE, "w") as f:
            json.dump(state, f)
    except OSError:
        pass


LOG_FILE = os.path.join(HERE, "life.log")


def log(*a):
    line = " ".join([time.strftime("%Y-%m-%d %H:%M:%S")] + [str(x) for x in a])
    if sys.stdout is not None:                # console run
        print(line, flush=True)
    else:                                     # background run (pythonw / service): keep a short log file
        try:
            if os.path.exists(LOG_FILE) and os.path.getsize(LOG_FILE) > 256 * 1024:
                os.replace(LOG_FILE, LOG_FILE + ".old")
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except OSError:
            pass


def lerp(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def port_open(host, port):
    try:
        with socket.create_connection((host, port), timeout=1):
            return True
    except OSError:
        return False


def default_openrgb_path():
    system = platform.system()
    candidates = {
        "Windows": [r"C:\Program Files\OpenRGB\OpenRGB.exe", r"C:\Program Files (x86)\OpenRGB\OpenRGB.exe"],
        "Darwin": ["/Applications/OpenRGB.app/Contents/MacOS/OpenRGB"],
        "Linux": ["/usr/bin/openrgb", "/usr/local/bin/openrgb"],
    }.get(system, [])
    return next((p for p in candidates if os.path.exists(p)), None)


def ensure_openrgb(cfg):
    if port_open(cfg["host"], cfg["port"]):
        return
    if not cfg["launch_openrgb"]:
        return
    path = cfg["openrgb_path"] or default_openrgb_path()
    if not path:
        log("OpenRGB server not reachable and OpenRGB not found; set openrgb_path in config.json")
        return
    log("starting OpenRGB:", path)
    flags = 0x00000008 if platform.system() == "Windows" else 0   # DETACHED_PROCESS
    subprocess.Popen([path, "--server", "--server-port", str(cfg["port"]), "--startminimized"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
    for _ in range(30):
        if port_open(cfg["host"], cfg["port"]):
            return
        time.sleep(1)


def find_keyboard(client, wanted):
    for d in client.devices:
        if wanted and wanted.lower() in d.name.lower():
            return d
        if not wanted and d.type == DeviceType.KEYBOARD:
            return d
    return None


class Grid:
    """Key layout of a device: matrix size, LED index at each cell, and cell of each LED name."""

    def __init__(self, dev):
        zones = [z for z in dev.zones if z.type == ZoneType.MATRIX and getattr(z, "matrix_map", None)]
        self.n = len(dev.leds)
        self.led_at = {}
        if zones:
            z = max(zones, key=lambda z: len(z.leds))
            start = sum(len(zz.leds) for zz in dev.zones[:dev.zones.index(z)])
            self.rows, self.cols = len(z.matrix_map), len(z.matrix_map[0])
            for r, line in enumerate(z.matrix_map):
                for c, v in enumerate(line):
                    if v is not None:
                        self.led_at[(c, r)] = start + v
        else:                                  # no matrix: treat the LEDs as a single row
            self.rows, self.cols = 1, self.n
            self.led_at = {(c, 0): c for c in range(self.n)}
        self.cell_of = {}
        for (c, r), i in self.led_at.items():
            name = dev.leds[i].name.replace("Key: ", "") if dev.leds[i].name else ""
            if name:
                self.cell_of[name] = (c, r)


class Life:
    BIRTH, SURVIVE = {3}, {2, 3}          # B3/S23: Conway's rules

    def __init__(self, cfg, grid):
        self.cfg, self.g = cfg, grid
        self.cols_c = {k: tuple(v) for k, v in self.palette(cfg).items()}
        self.seed()
        self.prev = [[False] * grid.rows for _ in range(grid.cols)]
        self.timer = 0.0

    @staticmethod
    def palette(cfg):
        return cfg["colors"]

    def seed(self):
        g, d = self.g, self.cfg["seed_density"]
        self.cells = [[random.random() < d for _ in range(g.rows)] for _ in range(g.cols)]
        self.age = [[1 if self.cells[c][r] else 0 for r in range(g.rows)] for c in range(g.cols)]
        self.history, self.stale = [], 0

    def drop_glider(self, col, row):
        fx, fy = random.choice((1, -1)), random.choice((1, -1))
        for dc, dr in GLIDER:
            c, r = (col + dc * fx) % self.g.cols, (row + dr * fy) % self.g.rows
            if not self.cells[c][r]:
                self.cells[c][r] = True
                self.age[c][r] = 1
        self.stale = 0

    on_key = drop_glider

    def step(self):
        W, H, g = self.g.cols, self.g.rows, self.cells
        new = [[False] * H for _ in range(W)]
        for c in range(W):
            for r in range(H):
                nb = sum(g[(c + dc) % W][(r + dr) % H]
                         for dc in (-1, 0, 1) for dr in (-1, 0, 1) if dc or dr)
                new[c][r] = nb in self.SURVIVE if g[c][r] else nb in self.BIRTH
        self.prev, self.cells = g, new
        for c in range(W):
            for r in range(H):
                self.age[c][r] = self.age[c][r] + 1 if new[c][r] else 0
        key = tuple(tuple(x) for x in new)
        pop = sum(map(sum, new))
        self.stale = self.stale + 1 if (pop == 0 or key in self.history) else 0
        self.history = (self.history + [key])[-6:]
        if self.stale >= self.cfg["stale_generations"] or (pop == 0 and self.stale >= 3):
            self.seed()

    def render(self, dt):
        step = self.cfg["step_seconds"]
        self.timer += dt
        if self.timer >= step:
            self.timer -= step
            self.step()
        k = min(1.0, self.timer / (step * 0.5))
        C = self.cols_c
        a0, a1 = self.cfg["age_start"], self.cfg["age_full"]
        px = [C["empty"]] * self.g.n
        for (c, r), i in self.g.led_at.items():
            was, alive, a = self.prev[c][r], self.cells[c][r], self.age[c][r]
            if alive:
                target = C["born"] if a <= 1 else lerp(C["alive"], C["old"], min(1.0, max(0.0, (a - a0) / max(1, a1 - a0))))
                if a <= 1:
                    col = lerp(C["alive"] if was else C["empty"], target, k)
                elif a == 2:
                    col = lerp(C["born"], target, k)
                else:
                    col = target
            elif was:
                col = lerp(C["dying"], C["empty"], (k - 0.35) / 0.65) if k > 0.35 else lerp(C["alive"], C["dying"], k / 0.35)
            else:
                col = C["empty"]
            px[i] = col
        return px


class Fluid:
    """Stable-fluids simulation (Stam 1999) with vorticity confinement, on a grid finer than the keys.

    The domain wraps around at the edges, so colour that leaves one side comes back on the other.
    Each key shows the average colour of the simulation cells under it.
    """

    def __init__(self, cfg, grid):
        self.g, self.p = grid, cfg["fluid"]
        S = self.S = max(1, int(self.p["resolution"]))
        self.W, self.H = grid.cols * S, grid.rows * S
        self.u = np.zeros((self.H, self.W))          # velocity, simulation cells per second
        self.v = np.zeros((self.H, self.W))
        self.pressure = np.zeros((self.H, self.W))
        self.dye = np.zeros((self.H, self.W, 3))     # colour, 0..1 per channel
        self.Y, self.X = np.mgrid[0:self.H, 0:self.W].astype(float)
        self.palette = [np.array(c, float) / 255 for c in self.p["palette"]] or [np.ones(3)]
        self.next_colour = 0
        self.last_key = None                          # (col, row, time) of the previous key press
        self.t = random.uniform(0, 100)
        cells = list(grid.led_at.items())
        self.cols = np.array([c for (c, r), i in cells], int)
        self.rows = np.array([r for (c, r), i in cells], int)
        self.idx = np.array([i for (c, r), i in cells], int)

    # -- field operations (periodic boundaries) --
    @staticmethod
    def ddx(f):
        return 0.5 * (np.roll(f, -1, 1) - np.roll(f, 1, 1))

    @staticmethod
    def ddy(f):
        return 0.5 * (np.roll(f, -1, 0) - np.roll(f, 1, 0))

    def sample(self, f, x, y):
        """Bilinear sample of f at (x, y), wrapping around the edges."""
        x0, y0 = np.floor(x), np.floor(y)
        fx, fy = x - x0, y - y0
        i0 = x0.astype(int) % self.W
        j0 = y0.astype(int) % self.H
        i1, j1 = (i0 + 1) % self.W, (j0 + 1) % self.H
        if f.ndim == 3:
            fx, fy = fx[..., None], fy[..., None]
        return ((f[j0, i0] * (1 - fx) + f[j0, i1] * fx) * (1 - fy) +
                (f[j1, i0] * (1 - fx) + f[j1, i1] * fx) * fy)

    def project(self):
        """Make the velocity field divergence-free (incompressible), which is what creates swirls."""
        div = self.ddx(self.u) + self.ddy(self.v)
        p = self.pressure
        for _ in range(20):
            p = (np.roll(p, 1, 0) + np.roll(p, -1, 0) + np.roll(p, 1, 1) + np.roll(p, -1, 1) - div) * 0.25
        self.pressure = p
        self.u -= self.ddx(p)
        self.v -= self.ddy(p)

    def splat(self, x, y, fx, fy, colour, sigma, amount):
        dx = (self.X - x + self.W / 2) % self.W - self.W / 2
        dy = (self.Y - y + self.H / 2) % self.H - self.H / 2
        g = np.exp(-(dx * dx + dy * dy) / (2 * sigma * sigma))
        self.u += fx * g
        self.v += fy * g
        self.dye += (amount * g)[..., None] * colour

    def palette_at(self, t):
        """Smoothly cycle through the palette (used by the idle stirrers)."""
        n = len(self.palette)
        k = t % n
        a = int(k)
        return self.palette[a] + (self.palette[(a + 1) % n] - self.palette[a]) * (k - a)

    def on_key(self, col, row):
        S, now = self.S, time.time()
        last = self.last_key
        if last and now - last[2] < 1.5 and (last[0], last[1]) != (col, row):
            dx = (col - last[0] + self.g.cols / 2) % self.g.cols - self.g.cols / 2   # typing direction
            dy = (row - last[1] + self.g.rows / 2) % self.g.rows - self.g.rows / 2
        else:
            a = random.uniform(0, 2 * math.pi)
            dx, dy = math.cos(a), math.sin(a)
        n = math.hypot(dx, dy) or 1.0
        speed = self.p["splat_force"] * S
        colour = self.palette[self.next_colour % len(self.palette)]
        self.next_colour += 1
        self.splat(col * S + (S - 1) / 2, row * S + (S - 1) / 2, speed * dx / n, speed * dy / n,
                   colour, self.p["splat_radius"] * S * 0.5, 1.0)
        self.last_key = (col, row, now)

    def stir(self, dt):
        """Two slow wandering stirrers so the fluid is never completely still."""
        amb = self.p["ambient"]
        if amb <= 0:
            return
        for k, phase in ((0, 0.0), (1, 2.1)):
            t = self.t * (0.11 + 0.04 * k) + phase
            x = self.W * (0.5 + 0.45 * math.sin(t * 1.3))
            y = self.H * (0.5 + 0.40 * math.sin(t * 2.1 + k))
            vx, vy = math.cos(t * 1.3) * 1.3, math.cos(t * 2.1 + k) * 2.1 * self.H / self.W
            n = math.hypot(vx, vy) or 1.0
            acc = amb * 12.0 * self.S
            self.splat(x, y, acc * dt * vx / n, acc * dt * vy / n,
                       self.palette_at(self.t * 0.08 + k * len(self.palette) / 2), self.S * 0.7, amb * 1.2 * dt)

    def step(self, dt):
        self.t += dt
        self.stir(dt)
        # vorticity confinement: push fluid around existing vortices, which keeps the swirls alive
        w = self.ddx(self.v) - self.ddy(self.u)
        aw = np.abs(w)
        nx, ny = self.ddx(aw), self.ddy(aw)
        n = np.sqrt(nx * nx + ny * ny) + 1e-6
        eps = self.p["vorticity"]
        self.u += dt * eps * (ny / n) * w
        self.v -= dt * eps * (nx / n) * w
        self.project()
        # advection: carry velocity and colour along the flow (semi-Lagrangian)
        bx, by = self.X - dt * self.u, self.Y - dt * self.v
        self.u, self.v = self.sample(self.u, bx, by), self.sample(self.v, bx, by)
        self.project()
        fade = math.exp(-self.p["motion_fade"] * dt)
        self.u *= fade
        self.v *= fade
        self.dye = self.sample(self.dye, self.X - dt * self.u, self.Y - dt * self.v)
        self.dye *= math.exp(-self.p["colour_fade"] * dt)
        np.clip(self.dye, 0.0, 1.5, out=self.dye)

    def render(self, dt):
        self.step(dt * self.p["speed"])
        S, g = self.S, self.g
        keys = self.dye.reshape(g.rows, S, g.cols, S, 3).mean(axis=(1, 3))   # average per key
        # Keep each key's hue, push it towards full saturation (so blended colours stay vivid
        # instead of turning muddy or white), and roll its brightness off smoothly.
        peak = keys.max(axis=2, keepdims=True)
        hue = keys / np.maximum(peak, 1e-6)
        low = hue.min(axis=2, keepdims=True) * self.p["saturation"]
        hue = (hue - low) / (1.0 - low)
        level = (1.0 - np.exp(-3.0 * peak)) * self.p["intensity"]
        keys = hue * level * 255
        px = np.zeros((g.n, 3))
        px[self.idx] = keys[self.rows, self.cols]
        return px.tolist()


class Reaction:
    """Gray-Scott reaction-diffusion: two chemicals react and spread, forming Turing patterns
    (coral, spots, dividing cells, stripes). The pattern type slowly morphs from one to the next;
    a key press drops a fresh seed of the second chemical at that key."""

    PATTERNS = {"coral": (0.0545, 0.062), "spots": (0.030, 0.062),      # feed rate f, kill rate k
                "mitosis": (0.0367, 0.0649), "stripes": (0.029, 0.057)}
    DU, DV = 0.5, 0.25                                                  # diffusion rates

    def __init__(self, cfg, grid):
        self.g, self.p = grid, cfg["reaction"]
        S = self.S = max(1, int(self.p["resolution"]))
        self.W, self.H = grid.cols * S, grid.rows * S
        self.U = np.ones((self.H, self.W))
        self.V = np.zeros((self.H, self.W))
        self.Y, self.X = np.mgrid[0:self.H, 0:self.W]
        self.order = [n for n in self.p["patterns"] if n in self.PATTERNS] or ["coral"]
        self.current = 0
        self.f, self.k = self.PATTERNS[self.order[0]]
        self.clock, self.pending_steps = 0.0, 0.0
        c = self.p["colors"]
        self.stops = [np.array(c[n], float) for n in ("background", "body", "core")]
        cells = list(grid.led_at.items())
        self.cols = np.array([c for (c, r), i in cells], int)
        self.rows = np.array([r for (c, r), i in cells], int)
        self.idx = np.array([i for (c, r), i in cells], int)
        self.reseed()

    def seed(self, x, y, radius):
        dx = (self.X - x + self.W / 2) % self.W - self.W / 2
        dy = (self.Y - y + self.H / 2) % self.H - self.H / 2
        m = dx * dx + dy * dy <= radius * radius
        self.U[m] = 0.5
        self.V[m] = 0.25 + np.random.random(m.sum()) * 0.05

    def reseed(self):
        self.U[:] = 1.0
        self.V[:] = 0.0
        for _ in range(4):
            self.seed(random.uniform(0, self.W), random.uniform(0, self.H), self.S * 0.9)

    def on_key(self, col, row):
        S = self.S
        self.seed(col * S + (S - 1) / 2, row * S + (S - 1) / 2, S * 0.9)

    @staticmethod
    def lap(a):
        r = np.roll
        ud = r(a, 1, 0) + r(a, -1, 0)                       # up + down
        edges = ud + r(a, 1, 1) + r(a, -1, 1)
        corners = r(ud, 1, 1) + r(ud, -1, 1)
        return 0.2 * edges + 0.05 * corners - a

    def render(self, dt):
        # slowly morph from one pattern type to the next
        self.clock += dt
        if self.clock > self.p["pattern_seconds"]:
            self.clock = 0.0
            self.current = (self.current + 1) % len(self.order)
        tf, tk = self.PATTERNS[self.order[self.current]]
        ease = min(1.0, dt / 3.0)
        self.f += (tf - self.f) * ease
        self.k += (tk - self.k) * ease
        # react and diffuse
        self.pending_steps += dt * self.p["steps_per_second"]
        n = min(int(self.pending_steps), 80)
        self.pending_steps -= int(self.pending_steps)
        U, V, f, k = self.U, self.V, self.f, self.k
        for _ in range(n):
            uvv = U * V * V
            U += self.DU * self.lap(U) - uvv + f * (1 - U)
            V += self.DV * self.lap(V) + uvv - (f + k) * V
        if V.max() < 0.02:                   # pattern died out
            self.reseed()
        # colour: background -> body -> core by concentration of the second chemical
        S, g = self.S, self.g
        x = np.clip(V.reshape(g.rows, S, g.cols, S).mean(axis=(1, 3)) / 0.33, 0.0, 1.0)[..., None]
        a, b, c = self.stops
        keys = np.where(x < 0.5, a + (b - a) * (x * 2), b + (c - b) * (x * 2 - 1))
        px = np.zeros((g.n, 3))
        px[self.idx] = keys[self.rows, self.cols]
        return px.tolist()


class Gravity:
    """N-body gravity: a star with planets that pull on each other (velocity Verlet integration).

    Each key glows with the gravitational influence of the bodies near it: a faint blue field
    shows the star's gravity well, and each body lights the keys around it, leaving a short trail.
    A key press launches a new planet from that key into orbit. Planets that are flung out of the
    system are replaced, so there is always something orbiting.
    """

    G = 0.08            # gravitational constant (simulation units)
    SOFT = 0.06         # softening length: avoids infinite forces at close passes

    def __init__(self, cfg, grid):
        self.g, self.p = grid, cfg["gravity"]
        self.planet_colors = [np.array(c, float) for c in self.p["planet_colors"]] or [np.full(3, 255.0)]
        self.star_color = np.array(self.p["star_color"], float)
        self.field_color = np.array(self.p["field_color"], float)
        self.next_colour = 0
        # bodies: position, velocity, mass, colour, glow radius (keys), is_star
        self.pos = np.zeros((1, 2))
        self.vel = np.zeros((1, 2))
        self.mass = np.array([1.0])
        self.col = [self.star_color]
        self.radius = [1.1]
        self.star = [True]
        for _ in range(int(self.p["planets"])):
            a = random.uniform(0, 2 * math.pi)
            r = random.uniform(0.4, 0.95)
            self.add_planet(r * math.cos(a), r * math.sin(a), ecc=random.uniform(0.9, 1.1))
        # key centres in key units
        cells = list(grid.led_at.items())
        self.kx = np.array([c for (c, r), i in cells], float)
        self.ky = np.array([r for (c, r), i in cells], float)
        self.idx = np.array([i for (c, r), i in cells], int)
        self.hx, self.hy = (grid.cols - 1) / 2, (grid.rows - 1) / 2
        self.trail = np.zeros((len(cells), 3))

    # simulation space is a square about [-1, 1]; it is stretched to fill the keyboard
    def to_keys(self, x, y):
        return self.hx + x * self.hx / 0.9, self.hy + y * self.hy / 0.9

    def to_sim(self, kx, ky):
        return (kx - self.hx) * 0.9 / max(self.hx, 1e-6), (ky - self.hy) * 0.9 / max(self.hy, 1e-6)

    def add_planet(self, x, y, ecc=1.0):
        """Add a planet at (x, y) moving at roughly circular-orbit speed around the star."""
        star = self.pos[0]
        dx, dy = x - star[0], y - star[1]
        r = math.hypot(dx, dy)
        if r < 0.2:                                   # too close to the star: start just outside
            a = random.uniform(0, 2 * math.pi) if r < 1e-6 else math.atan2(dy, dx)
            dx, dy, r = 0.2 * math.cos(a), 0.2 * math.sin(a), 0.2
            x, y = star[0] + dx, star[1] + dy
        v = math.sqrt(self.G * self.mass[0] / r) * ecc
        sense = random.choice((1, -1))
        vx, vy = -dy / r * v * sense, dx / r * v * sense
        planets = [i for i, s in enumerate(self.star) if not s]
        if len(planets) >= int(self.p["max_bodies"]):  # full: drop the oldest planet
            self.remove(planets[0])
        self.pos = np.vstack([self.pos, [x, y]])
        self.vel = np.vstack([self.vel, [vx + self.vel[0][0], vy + self.vel[0][1]]])
        self.mass = np.append(self.mass, random.uniform(0.005, 0.02))
        self.col.append(self.planet_colors[self.next_colour % len(self.planet_colors)])
        self.next_colour += 1
        self.radius.append(0.75)
        self.star.append(False)

    def remove(self, i):
        self.pos = np.delete(self.pos, i, 0)
        self.vel = np.delete(self.vel, i, 0)
        self.mass = np.delete(self.mass, i)
        for lst in (self.col, self.radius, self.star):
            del lst[i]

    def on_key(self, col, row):
        x, y = self.to_sim(col, row)
        self.add_planet(x, y, ecc=random.uniform(0.85, 1.15))

    def accel(self, pos):
        d = pos[None, :, :] - pos[:, None, :]           # d[i, j] = pos[j] - pos[i]
        r2 = (d * d).sum(axis=2) + self.SOFT ** 2
        inv = self.G * self.mass[None, :] / (r2 * np.sqrt(r2))
        np.fill_diagonal(inv, 0.0)
        return (d * inv[..., None]).sum(axis=1)

    def step(self, dt):
        sub = 8
        h = dt / sub
        acc = self.accel(self.pos)
        for _ in range(sub):                           # velocity Verlet (leapfrog)
            self.vel += 0.5 * h * acc
            self.pos += h * self.vel
            acc = self.accel(self.pos)
            self.vel += 0.5 * h * acc
        # keep the system centred on its centre of mass
        m = self.mass[:, None]
        self.pos -= (self.pos * m).sum(axis=0) / m.sum()
        self.vel -= (self.vel * m).sum(axis=0) / m.sum()
        # replace planets flung out of the system
        far = [i for i in range(len(self.mass)) if not self.star[i] and np.hypot(*self.pos[i]) > 2.0]
        for i in reversed(far):
            self.remove(i)
        while sum(1 for s in self.star if not s) < int(self.p["planets"]):
            a = random.uniform(0, 2 * math.pi)
            r = random.uniform(0.5, 0.95)
            self.add_planet(r * math.cos(a), r * math.sin(a))

    def render(self, dt):
        self.step(dt * self.p["speed"])
        bx, by = self.to_keys(self.pos[:, 0], self.pos[:, 1])
        dx = self.kx[:, None] - bx[None, :]
        dy = self.ky[:, None] - by[None, :]
        d2 = dx * dx + dy * dy                           # key-to-body distance squared, in keys
        # gravity well of all bodies (potential), shown as a faint field
        phi = (self.mass[None, :] / np.sqrt(d2 + 2.0)).sum(axis=1)
        field = np.clip(phi * 1.3 - 0.15, 0.0, 1.0)[:, None] ** 2 * self.field_color
        # each body lights the keys around it
        rad = np.array(self.radius)[None, :] ** 2
        glow = (rad / (d2 + rad)) ** 2
        bodies = glow @ np.array(self.col)
        now = np.clip(field + bodies, 0.0, 255.0)
        self.trail = np.maximum(self.trail * math.exp(-self.p["trail_fade"] * dt), now)
        px = np.zeros((self.g.n, 3))
        px[self.idx] = self.trail
        return px.tolist()


class HighLife(Life):
    """HighLife (B36/S23): like Life, but a dead cell with 6 neighbours is also born. That one change
    gives it a replicator, a pattern that makes copies of itself. A key press drops a replicator."""
    BIRTH = {3, 6}
    REPLICATOR = [(2, 0), (3, 0), (4, 0), (1, 1), (4, 1), (0, 2), (4, 2), (0, 3), (3, 3), (0, 4), (1, 4), (2, 4)]

    @staticmethod
    def palette(cfg):
        return cfg["highlife"]["colors"]

    def on_key(self, col, row):
        for dc, dr in self.REPLICATOR:
            c, r = (col + dc - 2) % self.g.cols, (row + dr - 2) % self.g.rows
            if not self.cells[c][r]:
                self.cells[c][r] = True
                self.age[c][r] = 1
        self.stale = 0


EFFECTS = {"life": Life, "fluid": Fluid, "reaction": Reaction, "gravity": Gravity,
           "brain": automata.BriansBrain, "wireworld": automata.Wireworld, "ant": automata.LangtonsAnt,
           "lenia": automata.Lenia, "highlife": HighLife, "cyclic": automata.Cyclic,
           "rule30": automata.Rule30, "sandpile": automata.Sandpile}
ORDER = list(EFFECTS)


class App:
    def __init__(self, cfg):
        self.cfg = cfg
        state = load_state()
        try:
            self.brightness = float(state.get("brightness", cfg["brightness"]))
        except (TypeError, ValueError):
            self.brightness = cfg["brightness"]
        start = cfg.get("effect_override") or state.get("effect") or cfg["effect"]
        self.effect_name = start if start in EFFECTS else ORDER[0]
        self.wanted = self.effect_name         # set by the hotkey thread, applied by the frame loop
        self.rctrl = False
        self.pending = []                      # key cells pressed since the last frame
        self.fx = None

    # input runs on pynput's thread; only queue events here
    def on_press(self, key):
        if key == K.ctrl_r:
            self.rctrl = True
            return
        if self.rctrl and key in (K.up, K.down):
            step = 0.1 if key == K.up else -0.1
            self.brightness = round(min(1.0, max(0.1, self.brightness + step)), 2)
            save_state(brightness=self.brightness)
            return
        if self.rctrl and key in (K.left, K.right):
            i = ORDER.index(self.wanted) + (1 if key == K.right else -1)
            self.wanted = ORDER[i % len(ORDER)]
            save_state(effect=self.wanted)
            return
        name = key_name(key)
        if name:
            self.pending.append(name)

    def on_release(self, key):
        if key == K.ctrl_r:
            self.rctrl = False

    # When a keyboard is plugged in or switched to wired mode, its USB interfaces appear one by one
    # and OpenRGB re-detects it several times, so it can vanish and reappear for a few seconds.
    # These timings ride that out instead of restarting on every blip.
    POLL_S = 0.5        # how often to look for the keyboard while waiting
    SETTLE_S = 2.0      # it must stay present this long before we start
    CHECK_S = 2.0       # how often to confirm it is still there while running
    GRACE_S = 10.0      # how long it may be missing before we count it as gone

    def find(self, client):
        client.update()                        # socket errors propagate: OpenRGB itself is gone
        return find_keyboard(client, self.cfg["device"])

    def wait_until_settled(self, client):
        """Block until the keyboard has been present for SETTLE_S continuously."""
        since = None
        while True:
            dev = self.find(client)
            now = time.time()
            if dev is None:
                since = None
            elif since is None:
                since = now
            elif now - since >= self.SETTLE_S:
                return dev
            time.sleep(self.POLL_S)

    def reattach(self, client):
        """Keyboard missing or a write failed: wait up to GRACE_S for it to come back."""
        end = time.time() + self.GRACE_S
        while time.time() < end:
            dev = self.find(client)
            if dev is not None:
                return dev
            time.sleep(self.POLL_S)
        return None

    def attach(self, dev):
        grid = Grid(dev)
        try:
            dev.set_mode("direct")
        except Exception:
            pass
        same = self.fx is not None and (self.fx.g.cols, self.fx.g.rows, self.fx.g.n) == (grid.cols, grid.rows, grid.n)
        if same:
            self.fx.g = grid                   # keep the running effect across reconnects
        else:
            self.fx = EFFECTS[self.effect_name](self.cfg, grid)
        return grid

    MARK_KEYS = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "-", "="]

    def mark_effect(self, px, grid):
        """Right after switching, dim the board and light the number-row key for the effect."""
        i = ORDER.index(self.effect_name)
        px = [[v * 0.2 for v in p] for p in px]
        if i < len(self.MARK_KEYS):
            cell = grid.cell_of.get(self.MARK_KEYS[i])
            if cell in grid.led_at:
                px[grid.led_at[cell]] = [255, 255, 255]
        return px

    def run_device(self, client, dev):
        grid = self.attach(dev)
        log("running %s on %s (%d x %d grid, %d LEDs)" % (self.effect_name, dev.name, grid.cols, grid.rows, grid.n))
        period = 1.0 / self.cfg["fps"]
        last, last_check = time.time(), time.time()
        while True:
            now = time.time()
            dt, last = min(0.1, now - last), now
            if self.wanted != self.effect_name:
                self.effect_name = self.wanted
                self.fx = EFFECTS[self.effect_name](self.cfg, grid)
                self.pending.clear()
                log("switched to", self.effect_name)
                self.marker_until = now + 1.2
            while self.pending:
                cell = grid.cell_of.get(self.pending.pop(0))
                if cell:
                    self.fx.on_key(*cell)
            px = self.fx.render(dt)
            if now < getattr(self, "marker_until", 0):
                px = self.mark_effect(px, grid)
            b = self.brightness
            ok = True
            try:
                dev.set_colors([RGBColor(*[int(min(255, max(0, v)) * b) for v in p]) for p in px], fast=True)
            except (ConnectionError, OSError):
                raise                          # OpenRGB closed: handled by run()
            except Exception:
                ok = False                     # device list changed under us
            if not ok or now - last_check > self.CHECK_S:
                last_check = now
                fresh = self.find(client)
                if fresh is None or not ok:
                    fresh = self.reattach(client)
                    if fresh is None:
                        log("keyboard gone; waiting for it to come back")
                        return
                    grid = self.attach(fresh)
                    log("keyboard re-detected by OpenRGB; continuing")
                dev = fresh                    # always write to the current device object
            time.sleep(max(0.0, period - (time.time() - now)))

    def run(self):
        listener = keyboard.Listener(on_press=self.on_press, on_release=self.on_release)
        listener.daemon = True
        listener.start()
        while True:
            try:
                ensure_openrgb(self.cfg)
                client = OpenRGBClient(self.cfg["host"], self.cfg["port"], "OpenRGB-Game-of-Life")
                while True:
                    if self.find(client) is None:
                        log("waiting for keyboard%s (plug it in by cable / wired mode)" %
                            (" '%s'" % self.cfg["device"] if self.cfg["device"] else ""))
                    dev = self.wait_until_settled(client)
                    self.run_device(client, dev)
            except KeyboardInterrupt:
                return
            except Exception as e:            # OpenRGB closed, device vanished mid-write, ...
                log("lost connection (%s); retrying" % e.__class__.__name__)
                time.sleep(5)


def main():
    p = argparse.ArgumentParser(description="Reactive lighting effects (Game of Life, fluid, gravity, cellular automata) on an OpenRGB keyboard.")
    p.add_argument("--config", default=os.path.join(HERE, "config.json"), help="path to config.json")
    p.add_argument("--list", action="store_true", help="list OpenRGB devices and exit")
    p.add_argument("--effect", choices=ORDER, help="start with this effect")
    args = p.parse_args()
    cfg = load_config(args.config)
    cfg["effect_override"] = args.effect
    if args.list:
        ensure_openrgb(cfg)
        client = OpenRGBClient(cfg["host"], cfg["port"], "OpenRGB-Game-of-Life")
        for d in client.devices:
            print("%-40s %-10s %d LEDs" % (d.name, d.type.name, len(d.leds)))
        return
    App(cfg).run()


if __name__ == "__main__":
    sys.exit(main())
