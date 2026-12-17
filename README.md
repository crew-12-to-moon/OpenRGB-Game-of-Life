# OpenRGB Game of Life

Conway's **Game of Life**, a **fluid simulation**, **reaction-diffusion** and **N-body gravity** running live on your per-key RGB keyboard, through [OpenRGB](https://openrgb.org).
Works on **Windows and macOS** with any keyboard OpenRGB can control in *Direct* mode.

**Effects.** Switch with **Right Ctrl + Left / Right** (remembered).

| Effect | What you see |
|---|---|
| `life` | Game of Life. 🟡 New cells spark **gold**, 🟢 living cells glow **green** and 🔵 slowly cool to **blue** as they age, 🔴 dying cells flash **red**. **Every key you press drops a glider** at that key. Reseeds itself when the pattern dies out or freezes. |
| `fluid` | A Navier-Stokes fluid ("stable fluids" with vorticity confinement). **Every key press stirs the fluid and injects colour**, which swirls into vortices and drifts around the keyboard. Typing pushes the flow in the direction you type. Vivid lava-and-ocean colours (red, orange, gold, aqua, blue) that stay saturated where they blend. |
| `reaction` | Gray-Scott **reaction-diffusion** (Turing patterns). Two chemicals react and spread until the keyboard grows organic patterns like coral, animal spots, dividing cells or zebra stripes, slowly morphing from one kind to the next. **Every key press drops a fresh seed** that grows into the pattern. |
| `gravity` | **N-body gravity**. A gold star and coloured planets orbit and pull on each other. Each key glows with the gravitational influence of the bodies near it: a faint blue glow shows the star's gravity well, and each body lights the keys around it, leaving a short trail. **Every key press launches a new planet** from that key into orbit. Planets flung out of the system are replaced. |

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
| `effect` | `"life"` | Effect at first start: `life`, `fluid`, `reaction` or `gravity`. After that, the last effect you picked with Right Ctrl + Left / Right is used |
| `step_seconds` | `0.8` | Life: time per generation (lower = faster, e.g. 0.35) |
| `seed_density` | `0.33` | Share of keys alive after a reseed |
| `stale_generations` | `12` | Reseed after this many generations without change |
| `colors.born / alive / old / dying / empty` | gold / green / blue / red / off | `[r, g, b]` colours |
| `age_start`, `age_full` | `3`, `14` | Generations over which living cells fade from `alive` to `old` |
| `fluid.palette` | red, orange, gold, aqua, sky blue, deep blue | Colours injected by key presses, in turn |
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
| `reaction.colors.background / body / core` | deep teal / coral / sand | Colour from no chemical to the most |
| `reaction.resolution` | `3` | Simulation cells per key in each direction |
| `gravity.planets` | `4` | Planets always in orbit (lost ones are replaced) |
| `gravity.max_bodies` | `10` | Most planets at once; more key presses replace the oldest |
| `gravity.speed` | `1.0` | Simulation speed |
| `gravity.trail_fade` | `4.0` | How fast trails fade (per second); lower = longer trails |
| `gravity.star_color`, `planet_colors`, `field_color` | gold; cyan, green, red, blue, yellow; deep blue | Colours of the star, the planets (in turn) and the gravity-well glow |
| `host`, `port` | `127.0.0.1`, `6742` | OpenRGB SDK server |

Tip: LEDs show pure channels best. Colours built from full red/green/blue values (like `[255, 255, 0]`) look much cleaner than in-between mixes.

## How it works

`life.py` connects to the OpenRGB SDK server, finds your keyboard and reads its **matrix map**, the grid of which LED sits under which key.
Life runs on that grid with wrapping edges. The fluid runs on a grid 4× finer than the keys (advection, pressure projection and vorticity confinement, with NumPy), and each key shows the average colour under it.
Reaction-diffusion is the Gray-Scott model on a grid 3× finer than the keys: its feed and kill rates are eased from one pattern type to the next.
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
