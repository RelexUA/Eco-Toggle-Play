# EcoToggle (NV-UV Play edition)

[Русский](README.ru.md)

A lightweight Windows tray app that switches your PC between Eco and Performance in one click: the power plan, the screen refresh rate and your [NV-UV Play](https://github.com/christianp403-spec/NV-UV-Play) GPU profile together.

## Features

- One click on the tray icon: ECO ⇄ PERFORMANCE
- ECO: Power saver plan, 60 Hz and the NV-UV Play profile from slot 1
- PERFORMANCE: Ultimate Performance plan, 240 Hz and the stock GPU profile (Restore default)
- NV-UV Play stays in the tray: no window opens, nothing flashes on screen
- The tray icon shows the current mode (green leaf = ECO, orange bolt = PERFORMANCE)
- The path to NV-UV Play is found automatically, no setup needed
- Optional debug log, off by default
- Run at startup option in the installer
- English and Russian installer

## Installation

1. Download the installer from Releases.
2. Run it and follow the steps.
3. In NV-UV Play, save your eco profile to **slot 1** and leave Play running (it can stay in the tray).

## How it works

The app uses the command-line support of NV-UV Play, which controls the running instance:

| Mode | Command |
|---|---|
| ECO | `NV-UV-Play.exe --profile 1` |
| PERFORMANCE | `NV-UV-Play.exe --restore-default` |

The path to `NV-UV-Play.exe` is taken from the running Play, then remembered in `%LOCALAPPDATA%\EcoToggle\play_path.txt`, so it keeps working even if Play is closed at that moment. If it still cannot be found, start NV-UV Play once.

## Settings

The values are constants at the top of `eco_toggle.py` and are applied when you build or run it:

| Setting | Default | Meaning |
|---|---|---|
| `ECO_HZ` | `60` | refresh rate in ECO mode |
| `PERF_HZ` | `240` | refresh rate in PERFORMANCE mode |
| `ECO_PROFILE_SLOT` | `1` | NV-UV Play slot with the eco profile |
| `PLAY_PATH` | empty | path to `NV-UV-Play.exe`, normally not needed. If you set it, write it as `r"C:\path\NV-UV-Play.exe"` |

## Build from source

1. Install [Python](https://www.python.org/downloads/) and [Inno Setup](https://jrsoftware.org/isdl.php) 6.6 or newer.
2. Run `build.bat`.
3. Open `installer.iss` in Inno Setup and press Compile. The installer appears in the `installer` folder.

To run without building: `pip install -r requirements.txt`, then `pythonw eco_toggle.py`.

## Requirements and limitations

- Windows 10/11 with NV-UV Play 2.1.15 or newer (the version with command-line support). Play has its own requirements: see its [README](https://github.com/christianp403-spec/NV-UV-Play).
- NV-UV Play must be running. If its step fails, the power plan and the refresh rate are still switched.
- Only the primary monitor is switched.
- Whether the screen blinks while the refresh rate changes depends on your monitor and driver.
- If Ultimate Performance does not exist, the app creates it with the Microsoft default settings. If Windows refuses (some laptops with Modern Standby), it uses High performance or Balanced instead.
- The installer asks for administrator rights.
- Nothing is written to disk during normal work except `play_path.txt`. For troubleshooting, right-click the tray icon and enable **Журнал отладки** (debug log), switch once, and attach `debug.log` to your report. It is in `%LOCALAPPDATA%\EcoToggle` (next to the script when run from source).

## License

[MIT](LICENSE) © 2026 RelexUA

## Disclaimer

Unofficial project, not affiliated with or endorsed by the author of NV-UV Play, NVIDIA or Microsoft. NV-UV Play changes GPU voltage, clocks and power limits: the profile it applies is the one you saved in it, and using it is at your own risk. Windows is a trademark of Microsoft Corporation, NVIDIA is a trademark of NVIDIA Corporation. Provided as is, without warranty.
