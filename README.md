# OpenRGB Game of Life

Twelve live simulations on your per-key RGB keyboard, from Conway's **Game of Life** to **fluid dynamics**, **N-body gravity** and **Lenia**,, through [OpenRGB](https://openrgb.org).
Works on **Windows and macOS** with any keyboard OpenRGB can control in *Direct* mode.

**Effects.** Switch with **Right Ctrl + Left / Right** (remembered). Right after switching, the board dims for a moment and the number-row key of the new effect lights up (shown as **#** below).

| # | Effect | What you see |
|---|---|---|
| 1 | `life` | Game of Life. 🟡 New cells spark **gold**, 🟢 living cells glow **green** and 🔵 slowly cool to **blue** as they age, 🔴 dying cells flash **red**. **Every key you press drops a glider** at that key. Reseeds itself when the pattern dies out or freezes. |
| 2 | `fluid` | A Navier-Stokes fluid ("stable fluids" with vorticity confinement). **Every key press stirs the fluid and injects colour**, which swirls into vortices and drifts around the keyboard. Typing pushes the flow in the direction you type. Vivid lava-and-jungle colours (red, orange, gold, lime, green, crimson) that stay saturated where they blend. |
| 3 | `reaction` | Gray-Scott **reaction-diffusion** (Turing patterns). Two chemicals react and spread until the keyboard grows glowing-ember patterns like coral, animal spots, dividing cells or zebra stripes, slowly morphing from one kind to the next. **Every key press drops a fresh seed** that grows into the pattern. |
| 4 | `gravity` | **N-body gravity**. A gold star and red, orange, green and lime planets orbit and pull on each other. Each key glows with the gravitational influence of the bodies near it: a faint ember glow shows the star's gravity well, and each body lights the keys around it, leaving a short trail. **Every key press launches a new planet** from that key into orbit. Planets flung out of the system are replaced. |
| 5 | `brain` | **Brian's Brain**. Cells are off, on (amber) or dying (red); an off cell fires when exactly two neighbours are on. Endless **moving pulses**. A key press fires a pair of cells. |
| 6 | `wireworld` | **Wireworld**. Electrons (lime head, red tail) race along a copper circuit of wires, splitting at junctions and cancelling head-on. **Press a dark key to lay wire there; press a wire to send an electron.** |
| 7 | `ant` | **Langton's Ant**. One red ant (drawn with a short red trail, since it moves several cells per frame) flipping cells green on a large hidden grid, with the keyboard as a window that always keeps it in view. Chaos for about 10,000 steps (about a minute), then it suddenly builds a straight **highway**. A key press flips the cell under it. |
| 8 | `lenia` | **Lenia**, a continuous cellular automaton. Bioluminescent green **Orbium** creatures glide around the keyboard like living organisms; collisions merge, scatter or kill them. A key press releases a new creature. |
| 9 | `highlife` | **HighLife** (B36/S23). Like Life, but cells are also born with 6 neighbours, which gives it a **self-replicating** pattern. A key press drops a replicator. Magma colours: yellow births, orange cells that turn red with age. |
| 0 | `cyclic` | **Cyclic cellular automaton**. Each cell advances through a 12-step colour wheel (red, orange, gold, lime, green) when a neighbour is one step ahead. Random noise organises itself into **spirals and travelling waves**. A key press scrambles the cells under it. |
| - | `rule30` | **Rule 30** (or any elementary rule). Each new row is computed from the one above and scrolls down the keyboard: a waterfall of **chaotic triangles**, gold when new, fading to red. A key press flips that column. |
| = | `sandpile` | **Abelian sandpile**. Grains (dark green, lime, gold = 1, 2, 3) pile onto keys; a key with 4 topples into its neighbours, setting off **cascading avalanches** that flash red. Key presses drop extra grains. |

- 🔆 **Right Ctrl + Up / Down** changes brightness (remembered).
- 🔌 Runs in the background at login, **waits for your keyboard** (e.g. until a wireless keyboard is plugged in by cable) and starts OpenRGB for you.
- 🧭 Reads your keyboard's layout from OpenRGB, so the board fits any size: 60%, 75%, TKL, full size.

> Key presses are only used to drive the effects and the hotkeys. Nothing is logged, stored or sent anywhere.

## Requirements

| | |
|---|---|
| OpenRGB | 0.9 or newer (1.x recommended). Your keyboard must appear in OpenRGB with a **Direct** mode. |
| Python | 3.8 or newer |
| OS | Windows 10/11 (tested). macOS 12+ (scripts included, not yet tested on a real Mac: reports welcome). Linux should work but has no installer yet. |

**Is my keyboard supported?** Open OpenRGB. If your keyboard is listed and you can change individual key colours in *Direct* mode, it works.
Many wireless keyboards only expose RGB control **when connected by USB cable**.

## Install

### Windows
```powershell
winget install OpenRGB.OpenRGB
winget install Python.Python.3.12          # skip if you already have Python 3.8+
git clone https://github.com/crew-12-to-moon/OpenRGB-Game-of-Life.git
cd OpenRGB-Game-of-Life
powershell -ExecutionPolicy Bypass -File scripts\windows\install.ps1 -Device "Your Keyboard Name"
```
`-Device` is part of the name OpenRGB shows for your keyboard. Leave it out to use the first keyboard found.
The installer creates a virtual environment, writes `config.json`, adds a shortcut to your **Startup** folder and starts the effect.

| Task | Command |
|---|---|
| Start / restart | `scripts\windows\start.ps1` |
| Stop | `scripts\windows\stop.ps1` |
| Remove autostart | `scripts\windows\uninstall.ps1` |

### macOS
```bash
# install OpenRGB from https://openrgb.org into /Applications, then:
git clone https://github.com/crew-12-to-moon/OpenRGB-Game-of-Life.git
cd OpenRGB-Game-of-Life
./scripts/macos/install.sh --device "Your Keyboard Name"
```
Then allow the program to see key presses: **System Settings → Privacy & Security → Input Monitoring**, add and enable the Python shown by the installer, and run `./scripts/macos/start.sh`.
(If it still does not react to keys, also add the same Python under **Accessibility**.)

| Task | Command |
|---|---|
| Start / restart | `./scripts/macos/start.sh` |
| Stop | `./scripts/macos/stop.sh` |
| Remove autostart | `./scripts/macos/uninstall.sh` |

### Manual run (any OS)
```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt     # Windows: .venv\Scripts\pip
.venv/bin/python life.py --list      # show the devices OpenRGB sees
.venv/bin/python life.py             # run in the foreground (Ctrl+C to stop)
.venv/bin/python life.py --effect fluid   # start with a given effect
```

## Configure

Edit `config.json` (created from `config.example.json`), then restart.

| Setting | Default | Meaning |
|---|---|---|
| `device` | `""` | Part of the keyboard name; empty = first keyboard |
| `launch_openrgb` | `true` | Start OpenRGB (minimized, SDK server on) if it is not running |
| `openrgb_path` | `""` | Path to OpenRGB if it is not in the default place |
| `effect` | `"life"` | Effect at first start: any name from the effects table. After that, the last effect you picked with Right Ctrl + Left / Right is used |
| `step_seconds` | `0.8` | Life: time per generation (lower = faster, e.g. 0.35) |
| `seed_density` | `0.33` | Share of keys alive after a reseed |
| `stale_generations` | `12` | Reseed after this many generations without change |
| `colors.born / alive / old / dying / empty` | gold / green / blue / red / off | `[r, g, b]` colours |
| `age_start`, `age_full` | `3`, `14` | Generations over which living cells fade from `alive` to `old` |
| `fluid.palette` | red, orange, gold, lime, green, crimson | Colours injected by key presses, in turn |
| `fluid.intensity` | `1.0` | Peak fluid brightness (0–1) |
| `fluid.saturation` | `0.85` | Keeps blended colours vivid (0 = plain mixing, 1 = fully saturated) |
| `fluid.speed` | `1.0` | Simulation speed |
| `fluid.splat_force` | `8.0` | How hard a key press stirs the fluid (keys per second) |
| `fluid.splat_radius` | `1.6` | Size of a key press disturbance, in keys |
| `fluid.vorticity` | `4.0` | Vortex strength: 0 = smooth, higher = more swirls |
| `fluid.colour_fade`, `fluid.motion_fade` | `0.45`, `0.35` | How fast colour and motion die down (per second) |
| `fluid.ambient` | `0.35` | Gentle background stirring when idle (0 = dark when idle) |
| `fluid.resolution` | `4` | Simulation cells per key in each direction |
| `reaction.patterns` | coral, spots, mitosis, stripes | Pattern types, cycled in this order |
| `reaction.pattern_seconds` | `30` | Time on each pattern before morphing into the next |
| `reaction.steps_per_second` | `1200` | Reaction speed: higher = patterns grow faster |
| `reaction.colors.background / body / core` | dark ember / orange-red / gold | Colour from no chemical to the most |
| `reaction.resolution` | `3` | Simulation cells per key in each direction |
| `gravity.planets` | `4` | Planets always in orbit (lost ones are replaced) |
| `gravity.max_bodies` | `10` | Most planets at once; more key presses replace the oldest |
| `gravity.speed` | `1.0` | Simulation speed |
| `gravity.trail_fade` | `4.0` | How fast trails fade (per second); lower = longer trails |
| `gravity.star_color`, `planet_colors`, `field_color` | gold; green, red, orange, lime, mint; dark ember | Colours of the star, the planets (in turn) and the gravity-well glow |
| `highlife.colors` | yellow / orange / red / dark red | Like `colors`, for HighLife (uses `step_seconds` too) |
| `brain` | `step_seconds` 0.12, `colors.on / dying` | Brian's Brain speed and colours |
| `wireworld` | `step_seconds` 0.1, `colors.wire / head / tail` | Wireworld speed and colours |
| `ant` | `steps_per_second` 150, `reset_steps` 40000, `ant_trail` 0.4, `colors.cell / ant` | Ant speed, when to start over, seconds of red trail, colours |
| `lenia` | `creatures` 3, `steps_per_second` 20, `colors` (4 stops) | Creatures at start, speed, colour scale from empty to dense |
| `cyclic` | `states` 12, `steps_per_second` 8, `colors` (wheel) | Number of states in the cycle, speed, colour wheel it loops through |
| `rule30` | `rule` 30, `step_seconds` 0.15, `colors.new / old` | Any rule 0–255 (try 90, 110, 150), speed, colours |
| `sandpile` | `grains_per_second` 4, `key_grains` 3, `step_seconds` 0.05, `colors.1 / 2 / 3 / topple` | Drop rate, grains per key press, avalanche speed, colours |
| `host`, `port` | `127.0.0.1`, `6742` | OpenRGB SDK server |

Tip: LEDs show pure channels best. Colours built from full red/green/blue values (like `[255, 255, 0]`) look much cleaner than in-between mixes.

## How it works

`life.py` connects to the OpenRGB SDK server, finds your keyboard and reads its **matrix map**, the grid of which LED sits under which key.
Life runs on that grid with wrapping edges. The fluid runs on a grid 4× finer than the keys (advection, pressure projection and vorticity confinement, with NumPy), and each key shows the average colour under it.
Reaction-diffusion is the Gray-Scott model on a grid 3× finer than the keys: its feed and kill rates are eased from one pattern type to the next.
The cellular automata live in `automata.py`. Lenia, cyclic CA and Langton's Ant run on grids finer than (or larger than) the keyboard; Lenia uses FFT convolution with the Orbium creature from Bert Chan's Lenia.
Gravity integrates all body-to-body forces with velocity Verlet (8 substeps per frame, softened at close range), in a square space stretched to fill the keyboard.
Every frame is sent in *Direct* mode, about 40 times per second.
Key presses are matched to LEDs by name, so the glider, splash, seed or planet starts under the key you pressed.
Every 5 seconds it checks that the keyboard is still there. If it disappears (unplugged, switched to wireless), the program waits until it comes back.

## Troubleshooting

| Problem | Fix |
|---|---|
| Nothing happens | Check `life.log` in the folder. Make sure OpenRGB shows the keyboard, and that the keyboard is connected by cable if it is wireless. |
| "waiting for keyboard" forever | Run `life.py --list` and put part of the exact name into `device` in `config.json`. Close the manufacturer's own RGB software. |
| Keyboard flickers or fights | Another program (vendor software, an OpenRGB effect or profile) is also controlling it. Close it, or turn off its effect. |
| Gliders / splashes land on the wrong keys | Your layout's key names differ (e.g. ISO, non-US). Lighting still works; open an issue with your `--list` output. |
| macOS: no reaction to keys | Grant Input Monitoring (and Accessibility) to the Python from the installer message, then restart. |

## Keyboard guides

- [Kreo Swarm 75](docs/INSTALL-kreo-swarm-75.md)

## License

MIT
