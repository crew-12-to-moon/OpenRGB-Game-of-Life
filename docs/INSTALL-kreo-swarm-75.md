# Kreo Swarm 75: installation guide (Windows)

Tested with a Kreo Swarm 75 on Windows 11, OpenRGB 1.1 and Python 3.8.

## What you need to know first

| | |
|---|---|
| RGB control from the PC works **only in wired (USB cable) mode** | Over the 2.4 GHz dongle or Bluetooth, the keyboard shows its built-in effects |
| USB ID in wired mode | `258A:010C` (SinoWealth chip), name **"Kreo Swarm"** |
| USB ID of the 2.4 GHz dongle | `3554:FA09`. This is the receiver, not the keyboard; OpenRGB cannot light keys through it |
| OpenRGB support | Built in: detected as **Kreo Swarm**, 75% ANSI layout, 6 × 16 grid, 96 LED slots (74 real keys) |
| Fn + arrow keys | Handled inside the keyboard and never reach Windows, so they cannot control this effect. Use **Right Ctrl + Up / Down** instead |

## 1. Install OpenRGB
```powershell
winget install OpenRGB.OpenRGB
```
This also installs PawnIO, a driver OpenRGB uses for motherboard and RAM lighting. The keyboard does not need it.
If OpenRGB later warns that *I2C/SMBus interfaces failed to initialize*, you can ignore it for the keyboard.

## 2. Install Python 3.8 or newer
Skip this if `py --version` already shows 3.8+.
```powershell
winget install Python.Python.3.12
```

## 3. Get the project and install it
```powershell
git clone https://github.com/crew-12-to-moon/OpenRGB-Game-of-Life.git
cd OpenRGB-Game-of-Life
powershell -ExecutionPolicy Bypass -File scripts\windows\install.ps1 -Device "Kreo Swarm"
```
The installer:
1. Creates a private Python environment in `.venv` and installs `openrgb-python` and `pynput`.
2. Writes `config.json` with `"device": "Kreo Swarm"`.
3. Adds **OpenRGB Game of Life** to your Startup folder, so it runs at every login.
4. Starts it right away.

## 4. Put the keyboard in wired mode
1. Connect the Swarm 75 with a **USB-C data cable**. Some cables only charge; if the keyboard does not type with the dongle unplugged, try another cable.
2. Switch the keyboard to **USB / wired mode** with its mode switch.
3. Within a few seconds the board lights up with Game of Life.

Unplug the cable or switch back to 2.4 GHz / Bluetooth and the keyboard returns to its own effects. The program keeps waiting in the background and takes over again when you go back to wired mode.

## Everyday use

| You want to | Do this |
|---|---|
| Brighter / dimmer | Hold **Right Ctrl**, press **Up** / **Down** |
| Switch effect (12 effects, see the README) | Hold **Right Ctrl**, press **Left** / **Right**. The number-row key of the new effect lights up for a moment (1 = Life … = = sandpile) |
| Interact (glider, splash, seed, planet, electron, creature, grains, ...) | Press any key |
| Restart | `scripts\windows\start.ps1` |
| Stop until next login | `scripts\windows\stop.ps1` |
| Stop starting at login | `scripts\windows\uninstall.ps1` |
| Go back to Kreo's built-in effects (while wired) | Stop the program, then **Fn + PrtSc** cycles the built-in effects |
| See what it is doing | Open `life.log` in the project folder |

## Change the colours
Edit `config.json`, then run `scripts\windows\start.ps1`. The current scheme:
```json
"colors": {
  "born":  [255, 255, 0],
  "alive": [0, 255, 0],
  "old":   [0, 90, 255],
  "dying": [255, 0, 0],
  "empty": [0, 0, 0]
}
```
On the Swarm 75's LEDs, **pure channels look best**: red, green, blue and full mixes like yellow `[255, 255, 0]` or cyan `[0, 255, 255]`.
In-between mixes (purples, lavender, warm whites) tend to look washed out or muddy on this keyboard.

The fluid effect's colours are the `fluid.palette` list in the same file (one colour per key press, in turn). `fluid.saturation` keeps blended colours vivid.
The reaction-diffusion colours are `reaction.colors` (`background`, `body`, `core`), and the gravity colours are `gravity.star_color`, `planet_colors` and `field_color`.

## Troubleshooting

| Problem | Fix |
|---|---|
| Keyboard keeps its own effects | It is not in wired mode, or the cable is charge-only. Check that it types with the dongle unplugged. |
| Nothing after login | OpenRGB is started automatically. Give it about 10 seconds, then check `life.log`. If OpenRGB is installed somewhere else, set `openrgb_path` in `config.json`. |
| Lights flicker between two patterns | Close **Kreo Kontrol** (the web app) and any OpenRGB effect or profile that is running. |
| OpenRGB window does not open / a copy runs as administrator | The copy started by the OpenRGB installer runs elevated. Close it once in Task Manager (or reboot); from then on the program starts OpenRGB normally. |
| `waiting for keyboard 'Kreo Swarm'` in the log | Run `.venv\Scripts\python life.py --list` with the keyboard wired, and copy the exact name into `config.json`. |

## How the Swarm 75 looks to OpenRGB (reference)
LEDs are numbered down the columns: `index = column × 6 + row`.
Row 0 is the Esc / F-key row, row 5 is the Ctrl / Space row. Some slots are empty (no key), which is why there are 96 slots for 74 keys.
