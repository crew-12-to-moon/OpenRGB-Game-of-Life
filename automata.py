"""Cellular-automaton effects for life.py: Brian's Brain, Wireworld, Langton's Ant, Lenia,
Cyclic CA, Rule 30 (any elementary rule) and the Abelian sandpile.

Each effect class takes (cfg, grid) and offers on_key(col, row) and render(dt) -> list of [r, g, b]
per LED, like the effects in life.py. `grid` gives cols, rows, n (LED count) and led_at[(col, row)].
"""
import math
import random
from collections import deque

import numpy as np

DEFAULTS = {
    "brain": {
        "step_seconds": 0.12,
        "colors": {"on": [255, 150, 0], "dying": [140, 0, 0]}          # amber sparks, red embers
    },
    "wireworld": {
        "step_seconds": 0.1,
        "colors": {"wire": [70, 30, 0], "head": [150, 255, 0], "tail": [255, 0, 0]}   # copper, lime, red
    },
    "ant": {
        "steps_per_second": 150,     # ant moves; a highway usually appears after ~10,000 steps
        "reset_steps": 40000,        # start over with a clean grid after this many steps
        "ant_trail": 0.4,            # seconds of red trail behind the ant (it moves several cells per frame)
        "colors": {"cell": [0, 255, 40], "ant": [255, 0, 0]}          # green cells, red ant
    },
    "lenia": {
        "creatures": 3,              # Orbium creatures at the start (and after a reset)
        "steps_per_second": 20,
        "colors": [[0, 0, 0], [0, 70, 5], [0, 255, 60], [230, 255, 0]]    # low -> high: bioluminescent green
    },
    "cyclic": {
        "states": 12,                # number of states in the cycle
        "steps_per_second": 8,
        "colors": [[255, 0, 0], [255, 100, 0], [255, 220, 0], [100, 255, 0], [0, 255, 60]]   # colour wheel, loops
    },
    "rule30": {
        "rule": 30,                  # any elementary CA rule 0..255 (try 90, 110, 150)
        "step_seconds": 0.15,
        "colors": {"new": [255, 200, 0], "old": [255, 0, 0]}
    },
    "sandpile": {
        "grains_per_second": 4,      # grains dropped at random places
        "key_grains": 3,             # grains a key press drops on that key
        "step_seconds": 0.05,        # one toppling wave per step, so avalanches are visible
        "colors": {"1": [0, 80, 0], "2": [140, 255, 0], "3": [255, 190, 0], "topple": [255, 0, 0]}
    },
}


def neighbours(a, wrap=True):
    """Sum of the 8 neighbours of each cell (Moore neighbourhood)."""
    if not wrap:
        p = np.pad(a, 1)
        H, W = a.shape
        return sum(p[1 + dy:1 + dy + H, 1 + dx:1 + dx + W]
                   for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx)
    r = np.roll
    ud = r(a, 1, 0) + r(a, -1, 0)
    return ud + r(a, 1, 1) + r(a, -1, 1) + r(ud, 1, 1) + r(ud, -1, 1)


def gradient(x, stops):
    """Map values 0..1 onto a list of colour stops."""
    stops = np.asarray(stops, float)
    t = np.clip(x, 0, 1) * (len(stops) - 1)
    i = np.minimum(t.astype(int), len(stops) - 2)
    f = (t - i)[..., None]
    return stops[i] * (1 - f) + stops[i + 1] * f


class CellEffect:
    """Shared plumbing: a fixed time step, key-level colour image, and smooth fades between frames."""
    SECTION = ""
    FADE = 0.06          # seconds to fade between colours

    def __init__(self, cfg, grid):
        self.g, self.p = grid, cfg[self.SECTION]
        self.W, self.H = grid.cols, grid.rows
        cells = list(grid.led_at.items())
        self.kc = np.array([c for (c, r), i in cells], int)
        self.kr = np.array([r for (c, r), i in cells], int)
        self.idx = np.array([i for (c, r), i in cells], int)
        self.shown = np.zeros((self.H, self.W, 3))
        self.timer = 0.0

    def period(self):
        return self.p.get("step_seconds", 0.1)

    def advance(self, dt):
        self.timer += dt
        n = 0
        while self.timer >= self.period() and n < 50:
            self.timer -= self.period()
            self.step()
            n += 1

    def render(self, dt):
        self.advance(dt)
        target = self.image()
        self.shown += (target - self.shown) * min(1.0, dt / self.FADE)
        px = np.zeros((self.g.n, 3))
        px[self.idx] = self.shown[self.kr, self.kc]
        return px.tolist()

    def colour(self, name):
        return np.array(self.p["colors"][name], float)


class BriansBrain(CellEffect):
    """Cells are off, on or dying. An off cell turns on when exactly two neighbours are on;
    on cells always start dying, dying cells switch off. This makes endless moving pulses."""
    SECTION = "brain"

    def __init__(self, cfg, grid):
        super().__init__(cfg, grid)
        self.s = np.zeros((self.H, self.W), int)
        self.quiet = 0
        self.seed()

    def seed(self):
        self.s = np.where(np.random.random((self.H, self.W)) < 0.3, 1, 0)

    def step(self):
        on = (self.s == 1).astype(int)
        n = neighbours(on)
        self.s = np.where((self.s == 0) & (n == 2), 1, np.where(self.s == 1, 2, 0))
        self.quiet = self.quiet + 1 if on.sum() < 3 else 0
        if self.quiet > 8:
            self.seed()

    def on_key(self, col, row):
        self.s[row, col] = 1
        self.s[row, (col + 1) % self.W] = 1      # a pair of on cells launches pulses
        self.quiet = 0

    def image(self):
        img = np.zeros((self.H, self.W, 3))
        img[self.s == 1] = self.colour("on")
        img[self.s == 2] = self.colour("dying")
        return img


class Wireworld(CellEffect):
    """A circuit of wires carries electrons (head + tail). Wires that meet split electrons,
    and electrons that meet head-on cancel out.
    Press a key on a dark spot to lay a piece of wire there; press a wire to send an electron."""
    SECTION = "wireworld"
    EMPTY, HEAD, TAIL, WIRE = 0, 1, 2, 3

    def __init__(self, cfg, grid):
        super().__init__(cfg, grid)
        W, H = self.W, self.H
        s = np.zeros((H, W), int)
        s[0, :] = s[H - 1, :] = s[:, 0] = s[:, W - 1] = self.WIRE      # outer ring
        if H >= 5:
            s[H // 2, :] = self.WIRE                                     # middle line
        for c in (W // 3, 2 * W // 3):
            s[:, c] = self.WIRE                                          # two cross wires
        self.s = s
        self.idle = 0
        for _ in range(3):
            self.inject()

    def inject(self):
        wires = np.argwhere(self.s == self.WIRE)
        if len(wires):
            r, c = wires[random.randrange(len(wires))]
            self.s[r, c] = self.HEAD

    def step(self):
        s = self.s
        n = neighbours((s == self.HEAD).astype(int))
        new = s.copy()
        new[s == self.HEAD] = self.TAIL
        new[s == self.TAIL] = self.WIRE
        new[(s == self.WIRE) & ((n == 1) | (n == 2))] = self.HEAD
        self.s = new
        self.idle = self.idle + 1 if not (new == self.HEAD).any() else 0
        if self.idle > 15:
            self.inject()
            self.idle = 0

    def on_key(self, col, row):
        if self.s[row, col] == self.EMPTY:
            self.s[row, col] = self.WIRE
        elif self.s[row, col] == self.WIRE:
            self.s[row, col] = self.HEAD

    def image(self):
        img = np.zeros((self.H, self.W, 3))
        img[self.s == self.WIRE] = self.colour("wire")
        img[self.s == self.HEAD] = self.colour("head")
        img[self.s == self.TAIL] = self.colour("tail")
        return img


class LangtonsAnt(CellEffect):
    """An ant on a large hidden grid: on a dark cell it turns right, on a lit cell left, flips the
    cell and steps forward. After about 10,000 steps of chaos it suddenly builds a straight
    "highway". The keyboard is a window that follows the ant. A key press flips the cell under it."""
    SECTION = "ant"
    N = 160
    FADE = 0.12

    def __init__(self, cfg, grid):
        super().__init__(cfg, grid)
        self.reset()

    def reset(self):
        self.world = np.zeros((self.N, self.N), np.uint8)
        self.x, self.y, self.d = 0, 0, 0        # unwrapped position; direction 0=up,1=right,2=down,3=left
        self.cx, self.cy = 0.0, 0.0              # camera
        self.steps = 0
        self.pending = 0.0
        n = max(1, int(self.p["steps_per_second"] * self.p["ant_trail"]))
        self.path = deque(maxlen=n)              # the ant's most recent positions, newest last

    def advance(self, dt):
        self.pending += dt * self.p["steps_per_second"]
        n = int(self.pending)
        self.pending -= n
        w, N = self.world, self.N
        for _ in range(min(n, 2000)):
            i, j = self.y % N, self.x % N
            self.d = (self.d + (1 if w[i, j] == 0 else 3)) % 4
            w[i, j] ^= 1
            self.x += (0, 1, 0, -1)[self.d]
            self.y += (-1, 0, 1, 0)[self.d]
            self.path.append((self.x, self.y))
        self.steps += n
        if self.steps > self.p["reset_steps"]:
            self.reset()
        k = min(1.0, dt * 2.5)                   # camera eases towards the ant
        self.cx += (self.x - self.cx) * k
        self.cy += (self.y - self.cy) * k
        # ...but never lets it leave the keyboard (the board is only a few rows tall)
        mx, my = min(2, self.W // 4), min(1, self.H // 4)
        x0, y0 = self.window()
        if self.x < x0 + mx:
            self.cx -= x0 + mx - self.x
        elif self.x > x0 + self.W - 1 - mx:
            self.cx += self.x - (x0 + self.W - 1 - mx)
        if self.y < y0 + my:
            self.cy -= y0 + my - self.y
        elif self.y > y0 + self.H - 1 - my:
            self.cy += self.y - (y0 + self.H - 1 - my)

    def window(self):
        x0 = int(round(self.cx)) - self.W // 2
        y0 = int(round(self.cy)) - self.H // 2
        return x0, y0

    def on_key(self, col, row):
        x0, y0 = self.window()
        self.world[(y0 + row) % self.N, (x0 + col) % self.N] ^= 1

    def image(self):
        x0, y0 = self.window()
        ys = (np.arange(self.H) + y0) % self.N
        xs = (np.arange(self.W) + x0) % self.N
        return self.world[np.ix_(ys, xs)][..., None] * self.colour("cell")

    def render(self, dt):
        # The cells fade smoothly, but the ant is drawn on top at full strength: it moves several
        # cells per frame, so fading it would leave it too faint to see. A short red trail of its
        # latest positions shows where it is going, even when it crosses a spot with no key.
        self.advance(dt)
        self.shown += (self.image() - self.shown) * min(1.0, dt / self.FADE)
        img = self.shown.copy()
        x0, y0 = self.window()
        red = self.colour("ant")
        n = len(self.path)
        for k, (x, y) in enumerate(self.path):  # oldest first, so the newest ends on top
            c, r = x - x0, y - y0
            if 0 <= c < self.W and 0 <= r < self.H:
                a = ((k + 1) / n) ** 2           # trail fades towards its tail
                img[r, c] = img[r, c] * (1 - a) + red * a
        px = np.zeros((self.g.n, 3))
        px[self.idx] = img[self.kr, self.kc]
        return px.tolist()


ORBIUM = np.array([   # Orbium unicaudatus, the classic Lenia glider (Bert Chan), R=13
    [0, 0, 0, 0, 0, 0, .1, .14, .1, 0, 0, .03, .03, 0, 0, .3, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, .08, .24, .3, .3, .18, .14, .15, .16, .15, .09, .2, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, .15, .34, .44, .46, .38, .18, .14, .11, .13, .19, .18, .45, 0, 0, 0],
    [0, 0, 0, 0, .06, .13, .39, .5, .5, .37, .06, 0, 0, 0, .02, .16, .68, 0, 0, 0],
    [0, 0, 0, .11, .17, .17, .33, .4, .38, .28, .14, 0, 0, 0, 0, 0, .18, .42, 0, 0],
    [0, 0, .09, .18, .13, .06, .08, .26, .32, .32, .27, 0, 0, 0, 0, 0, 0, .82, 0, 0],
    [.27, 0, .16, .12, 0, 0, 0, .25, .38, .44, .45, .34, 0, 0, 0, 0, 0, .22, .17, 0],
    [0, .07, .2, .02, 0, 0, 0, .31, .48, .57, .6, .57, 0, 0, 0, 0, 0, 0, .49, 0],
    [0, .59, .19, 0, 0, 0, 0, .2, .57, .69, .76, .76, .49, 0, 0, 0, 0, 0, .36, 0],
    [0, .58, .19, 0, 0, 0, 0, 0, .67, .83, .9, .92, .87, .12, 0, 0, 0, 0, .22, .07],
    [0, 0, .46, 0, 0, 0, 0, 0, .7, .93, 1, 1, 1, .61, 0, 0, 0, 0, .18, .11],
    [0, 0, .82, 0, 0, 0, 0, 0, .47, 1, 1, .98, 1, .96, .27, 0, 0, 0, .19, .1],
    [0, 0, .46, 0, 0, 0, 0, 0, .25, 1, 1, .84, .92, .97, .54, .14, .04, .1, .21, .05],
    [0, 0, 0, .4, 0, 0, 0, 0, .09, .8, 1, .82, .8, .85, .63, .31, .18, .19, .2, .01],
    [0, 0, 0, .36, .1, 0, 0, 0, .05, .54, .86, .79, .74, .72, .6, .39, .28, .24, .13, 0],
    [0, 0, 0, .01, .3, .07, 0, 0, .08, .36, .64, .7, .64, .6, .51, .39, .29, .19, .04, 0],
    [0, 0, 0, 0, .1, .24, .14, .1, .15, .29, .45, .53, .52, .46, .4, .31, .21, .08, 0, 0],
    [0, 0, 0, 0, 0, .08, .21, .21, .22, .29, .36, .39, .37, .33, .26, .18, .09, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, .03, .13, .19, .22, .24, .24, .23, .18, .13, .05, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, .02, .06, .08, .09, .07, .05, .01, 0, 0, 0, 0, 0]])


class Lenia(CellEffect):
    """Lenia: a continuous cellular automaton (smooth states, smooth space and time).
    Orbium creatures glide around the keyboard like small living organisms; when they collide
    they can merge, scatter or die. A key press releases a new creature at that key."""
    SECTION = "lenia"
    S, R = 4, 9                     # simulation cells per key; kernel radius
    MU, SIGMA, T = 0.15, 0.015, 10  # growth centre and width; time resolution
    FADE = 0.1

    def __init__(self, cfg, grid):
        super().__init__(cfg, grid)
        self.SW, self.SH = self.W * self.S, self.H * self.S
        y, x = np.mgrid[0:self.SH, 0:self.SW]
        dx = (x + self.SW // 2) % self.SW - self.SW // 2
        dy = (y + self.SH // 2) % self.SH - self.SH // 2
        r = np.sqrt(dx * dx + dy * dy) / self.R
        k = np.where((r > 0) & (r < 1), np.exp(4 - 1 / np.clip(r * (1 - r), 1e-9, None)), 0.0)
        self.K = np.fft.fft2(k / k.sum())
        n = int(round(20 * self.R / 13))
        sel = np.clip((np.arange(n) * 13 / self.R).astype(int), 0, 19)
        self.creature = ORBIUM[np.ix_(sel, sel)]        # Orbium resized to this kernel
        self.single = self.creature.sum()
        self.pending = 0.0
        self.reset()

    def reset(self):
        self.A = np.zeros((self.SH, self.SW))
        for _ in range(int(self.p["creatures"])):
            self.place(random.uniform(0, self.SW), random.uniform(0, self.SH))

    def place(self, x, y):
        c = np.rot90(self.creature, random.randrange(4))
        if random.random() < 0.5:
            c = c[::-1]
        h, w = c.shape
        ys = (np.arange(h) + int(y) - h // 2) % self.SH
        xs = (np.arange(w) + int(x) - w // 2) % self.SW
        self.A[np.ix_(ys, xs)] = np.maximum(self.A[np.ix_(ys, xs)], c)

    def on_key(self, col, row):
        if self.A.sum() < 5 * self.single:        # crowded boards fuse into a static mesh
            self.place((col + 0.5) * self.S, (row + 0.5) * self.S)

    def advance(self, dt):
        self.pending += dt * self.p["steps_per_second"]
        n = min(int(self.pending), 10)
        self.pending -= int(self.pending)
        for _ in range(n):
            U = np.real(np.fft.ifft2(np.fft.fft2(self.A) * self.K))
            G = 2 * np.exp(-((U - self.MU) ** 2) / (2 * self.SIGMA ** 2)) - 1
            self.A = np.clip(self.A + G / self.T, 0, 1)
        m = self.A.sum()
        if m < 0.3 * self.single or m > 8 * self.single:   # all died, or exploded into a static mesh
            self.reset()

    def image(self):
        k = self.A.reshape(self.H, self.S, self.W, self.S).mean(axis=(1, 3))
        return gradient(k * 1.6, self.p["colors"])


class Cyclic(CellEffect):
    """Cyclic cellular automaton: each cell has one of N colours and advances to the next colour
    when a neighbour already has it. Random noise organises itself into rotating spirals and waves.
    A key press scrambles the cells under it, which starts new spirals."""
    SECTION = "cyclic"
    S = 2
    FADE = 0.08

    def __init__(self, cfg, grid):
        super().__init__(cfg, grid)
        self.N = max(3, int(self.p["states"]))
        self.SW, self.SH = self.W * self.S, self.H * self.S
        self.s = np.random.randint(0, self.N, (self.SH, self.SW))
        hue = np.arange(self.N) / self.N
        self.cos, self.sin = np.cos(2 * np.pi * hue), np.sin(2 * np.pi * hue)
        self.still = 0

    def period(self):
        return 1.0 / self.p["steps_per_second"]

    def step(self):
        nxt = (self.s + 1) % self.N
        r = np.roll
        n = sum((r(r(self.s, dy, 0), dx, 1) == nxt).astype(int)
                for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx)
        new = np.where(n >= 1, nxt, self.s)
        self.still = self.still + 1 if (new == self.s).all() else 0
        self.s = new
        if self.still > 5:
            self.s = np.random.randint(0, self.N, (self.SH, self.SW))

    def on_key(self, col, row):
        S = self.S
        ys = (np.arange(-1, S + 1) + row * S) % self.SH
        xs = (np.arange(-1, S + 1) + col * S) % self.SW
        self.s[np.ix_(ys, xs)] = np.random.randint(0, self.N, (len(ys), len(xs)))

    def image(self):
        # average the cells under each key as angles on the colour wheel (keeps colours clean)
        c = self.cos[self.s].reshape(self.H, self.S, self.W, self.S).mean(axis=(1, 3))
        s = self.sin[self.s].reshape(self.H, self.S, self.W, self.S).mean(axis=(1, 3))
        pos = (np.arctan2(s, c) / (2 * np.pi)) % 1.0        # 0..1 around the colour wheel
        level = np.clip(np.hypot(c, s) * 1.3, 0, 1)
        stops = np.asarray(self.p["colors"], float)
        t = pos * len(stops)
        i = t.astype(int) % len(stops)
        f = (t - np.floor(t))[..., None]
        rgb = stops[i] * (1 - f) + stops[(i + 1) % len(stops)] * f
        return rgb * level[..., None]


class Rule30(CellEffect):
    """Elementary cellular automaton (Rule 30 by default): each new row is computed from the row
    above, and the rows scroll down the keyboard like a waterfall of chaotic triangles.
    A key press flips that column in the newest row."""
    SECTION = "rule30"
    FADE = 0.08

    def __init__(self, cfg, grid):
        super().__init__(cfg, grid)
        self.L = max(64, self.W * 4)             # a wide hidden ring so the pattern stays chaotic
        self.x0 = (self.L - self.W) // 2         # window onto the middle of the ring
        row = np.zeros(self.L, int)
        row[self.L // 2] = 1
        self.rows = [row] + [np.zeros(self.L, int)] * (self.H - 1)
        rule = int(self.p["rule"]) & 255
        self.table = np.array([(rule >> i) & 1 for i in range(8)])

    def step(self):
        top = self.rows[0]
        code = (np.roll(top, 1) << 2) | (top << 1) | np.roll(top, -1)
        new = self.table[code]
        if new.min() == new.max():               # died out or filled up: restart from noise
            new = (np.random.random(self.L) < 0.5).astype(int)
        self.rows = [new] + self.rows[:-1]

    def on_key(self, col, row):
        self.rows[0] = self.rows[0].copy()
        self.rows[0][self.x0 + col] ^= 1

    def image(self):
        img = np.zeros((self.H, self.W, 3))
        new, old = self.colour("new"), self.colour("old")
        for r in range(self.H):
            age = r / max(1, self.H - 1)
            col = (new + (old - new) * age) * (1.0 - 0.6 * age)
            img[r] = self.rows[r][self.x0:self.x0 + self.W, None] * col
        return img


class Sandpile(CellEffect):
    """Abelian sandpile: grains drop onto the keys; a key holding 4 grains topples and passes one
    to each neighbour, which can set off avalanches across the whole keyboard. Grains that fall off
    the edge are lost. Key presses drop extra grains."""
    SECTION = "sandpile"
    FADE = 0.04

    def __init__(self, cfg, grid):
        super().__init__(cfg, grid)
        self.z = np.random.randint(0, 4, (self.H, self.W))
        self.flash = np.zeros((self.H, self.W))
        self.drops = 0.0

    def step(self):
        dt = self.period()
        self.flash *= math.exp(-6 * dt)
        unstable = self.z >= 4
        if unstable.any():                        # one toppling wave per step
            t = unstable.astype(int)
            self.z -= 4 * t
            p = np.pad(t, 1)
            self.z += p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]
            self.flash[unstable] = 1.0
        else:
            self.drops += dt * self.p["grains_per_second"]
            while self.drops >= 1:
                self.drops -= 1
                self.z[random.randrange(self.H), random.randrange(self.W)] += 1

    def on_key(self, col, row):
        self.z[row, col] += int(self.p["key_grains"])

    def image(self):
        img = np.zeros((self.H, self.W, 3))
        for k in (1, 2, 3):
            img[self.z == k] = self.colour(str(k))
        img[self.z >= 4] = self.colour("topple")
        top = self.colour("topple")
        return np.maximum(img, self.flash[..., None] * top)
