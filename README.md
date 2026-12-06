# EcoToggle

[Русский](README.ru.md)

A lightweight Windows tray app that switches your PC between Eco and Performance in one click: the power plan and the screen refresh rate together.

## Features

- One click on the tray icon: ECO ⇄ PERFORMANCE
- ECO: Power saver plan and 60 Hz
- PERFORMANCE: Ultimate Performance plan and the highest refresh rate your monitor supports
- The tray icon shows the current mode (green leaf = ECO, orange bolt = PERFORMANCE)
- Refresh rates are detected automatically and can be overridden in `config.json`
- Run at startup option in the tray menu

## Installation

1. Download the installer from Releases.
2. Run it and follow the steps.

## Settings

Optional. Create `config.json` in `%LOCALAPPDATA%\EcoToggle` to override the detected rates:

```json
{ "eco_hz": 60, "perf_hz": 144 }
```

## Build from source

1. Install [Python](https://www.python.org/downloads/) and [Inno Setup](https://jrsoftware.org/isdl.php) 6.6 or newer.
2. Run `build.bat`.
3. Open `installer.iss` in Inno Setup and press Compile. The installer appears in the `installer` folder.

To run without building: `pip install -r requirements.txt`, then `pythonw eco_toggle.py`.

## Requirements and limitations

- Windows 10/11.
- Only the primary monitor is switched.
- Whether the screen blinks while the refresh rate changes depends on your monitor and driver.
- If Ultimate Performance does not exist, the app creates it with the Microsoft default settings. If Windows refuses (some laptops with Modern Standby), it uses High performance or Balanced instead.
- Every toggle writes what happened to `eco_toggle.log` in `%LOCALAPPDATA%\EcoToggle`. Attach it when reporting a problem.

## License

[MIT](LICENSE) © 2026 RelexUA