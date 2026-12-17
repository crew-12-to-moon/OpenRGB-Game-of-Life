#!/usr/bin/env python3
"""OpenRGB Game of Life: Conway's Game of Life on any per-key RGB keyboard that OpenRGB supports.

- Reads the keyboard's key grid (matrix map) from OpenRGB, so it adapts to any layout.
- Each key press drops a glider at that key.
- New cells spark gold, living cells glow green and slowly cool to blue with age,
  dying cells flash red. All colours are configurable in config.json.
- Hold Right Ctrl and press Up / Down to change brightness (remembered between runs).
- Runs as a background service: waits until OpenRGB and the keyboard are available
  (for example, until a wireless keyboard is plugged in by cable), and starts OpenRGB
  itself if needed. If the keyboard disappears, it waits for it to come back.

Key presses are only used to place gliders and change brightness. Nothing is logged or stored.
"""
import argparse
import json
import os
import platform
import random
import socket
import subprocess
import sys
import time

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
    "step_seconds": 0.35,            # time per generation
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
    "age_full": 14                   # generations until it is fully the "old" colour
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
        colors = user.pop("colors", {})
        cfg.update(user)
        cfg["colors"].update(colors)
    return cfg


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
    def __init__(self, cfg, grid):
        self.cfg, self.g = cfg, grid
        self.cols_c = {k: tuple(v) for k, v in cfg["colors"].items()}
        self.seed()
        self.prev = [[False] * grid.rows for _ in range(grid.cols)]
        self.timer = 0.0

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

    def step(self):
        W, H, g = self.g.cols, self.g.rows, self.cells
        new = [[False] * H for _ in range(W)]
        for c in range(W):
            for r in range(H):
                nb = sum(g[(c + dc) % W][(r + dr) % H]
                         for dc in (-1, 0, 1) for dr in (-1, 0, 1) if dc or dr)
                new[c][r] = nb == 3 or (g[c][r] and nb == 2)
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


class App:
    def __init__(self, cfg):
        self.cfg = cfg
        self.brightness = cfg["brightness"]
        try:
            with open(STATE_FILE) as f:
                self.brightness = float(json.load(f)["brightness"])
        except Exception:
            pass
        self.rctrl = False
        self.pending = []                      # key cells pressed since the last frame
        self.life = None

    # input runs on pynput's thread; only queue events here
    def on_press(self, key):
        if key == K.ctrl_r:
            self.rctrl = True
            return
        if self.rctrl and key in (K.up, K.down):
            step = 0.1 if key == K.up else -0.1
            self.brightness = round(min(1.0, max(0.1, self.brightness + step)), 2)
            try:
                with open(STATE_FILE, "w") as f:
                    json.dump({"brightness": self.brightness}, f)
            except OSError:
                pass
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
        same = self.life is not None and (self.life.g.cols, self.life.g.rows, self.life.g.n) == (grid.cols, grid.rows, grid.n)
        if same:
            self.life.g = grid                 # keep the running game across reconnects
        else:
            self.life = Life(self.cfg, grid)
        return grid

    def run_device(self, client, dev):
        grid = self.attach(dev)
        log("running on %s (%d x %d grid, %d LEDs)" % (dev.name, grid.cols, grid.rows, grid.n))
        period = 1.0 / self.cfg["fps"]
        last, last_check = time.time(), time.time()
        while True:
            now = time.time()
            dt, last = min(0.1, now - last), now
            while self.pending:
                cell = grid.cell_of.get(self.pending.pop(0))
                if cell:
                    self.life.drop_glider(*cell)
            px = self.life.render(dt)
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
    p = argparse.ArgumentParser(description="Conway's Game of Life on an OpenRGB keyboard.")
    p.add_argument("--config", default=os.path.join(HERE, "config.json"), help="path to config.json")
    p.add_argument("--list", action="store_true", help="list OpenRGB devices and exit")
    args = p.parse_args()
    cfg = load_config(args.config)
    if args.list:
        ensure_openrgb(cfg)
        client = OpenRGBClient(cfg["host"], cfg["port"], "OpenRGB-Game-of-Life")
        for d in client.devices:
            print("%-40s %-10s %d LEDs" % (d.name, d.type.name, len(d.leds)))
        return
    App(cfg).run()


if __name__ == "__main__":
    sys.exit(main())
