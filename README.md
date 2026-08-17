# PC Info Widget

A small always-on-top desktop widget for Windows that shows:

- Local time and date
- Current weather (via [Open-Meteo](https://open-meteo.com/), no API key)
- CPU and GPU temperatures

Default theme: **full black background** with **dark red** readable text, rounded corners, and a thin red border.

## Build installer (Windows)

Build a standalone executable and setup installer:

```powershell
.\build.ps1
```

Outputs:

| File | Description |
|------|-------------|
| `dist\PCInfoWidget.exe` | Portable app — no Python required |
| `dist\PCInfoWidget-Setup.exe` | Full installer (requires [Inno Setup 6](https://jrsoftware.org/isinfo.php)) |

The installer adds Start Menu and optional desktop/startup shortcuts. `config.json` is created beside the exe on first launch from the bundled example.

## Quick start (development)

```powershell
pip install -r requirements.txt
copy config.example.json config.json
python run.py
```

Edit `config.json` to set your latitude, longitude, and city label.

## Controls

- **Drag** anywhere on the widget to move it (frameless window). Position is remembered.
- **Drag edges or corners** to resize. Size is remembered.
- **Click `°C` / `°F`** next to `WEATHER` or `HARDWARE` to toggle that section's unit. The two are independent.
- **Click the date** to switch between `MM/DD/YY` and `DD/MM/YY`.
- **Right-click** for menu: weather unit, hardware unit, date format, **lock position**, **lock size**, toggle always-on-top, **check for updates**, exit.

The clock shows hours stacked above minutes, with the weekday and numeric date beside it.

**Lock position** disables dragging so the widget can't be nudged out of place. **Lock size** disables edge/corner resizing. The two locks are independent and both persist across restarts.

## Configuration

| Key | Description |
|-----|-------------|
| `latitude` / `longitude` | Weather location (auto-filled when `auto_location` is true) |
| `city_label` | Display name shown in the widget, e.g. `Girard, KS` |
| `auto_location` | Detect location from your public IP on startup (default true) |
| `weather_refresh_seconds` | How often to refresh weather (default 600) |
| `hardware_refresh_seconds` | How often to refresh temps (default 5) |
| `always_on_top` | Keep widget above other windows |
| `frameless` | Borderless draggable widget (default true) |
| `locked` | Prevent dragging the widget (default false) |
| `size_locked` | Prevent resizing the widget (default false) |
| `window_x` / `window_y` | Saved on-screen position |
| `temperature_unit` | `celsius` or `fahrenheit` for hardware temps |
| `weather_unit` | `celsius` or `fahrenheit` for the weather line |
| `date_format` | `mdy` for MM/DD/YY, `dmy` for DD/MM/YY |
| `update_url` | Release manifest or GitHub releases API URL; empty disables updates |
| `auto_check_updates` | Check quietly on startup and prompt only when an update exists |
| `auto_height` | Hug the content vertically; set to false automatically once you resize the window |
| `window_width` / `window_height` | Saved window size; never smaller than the content |

## Updating

The widget can update itself. Right-click and choose **Check for updates**; if a newer
version exists you get a prompt, and choosing **Update now** downloads the installer and
runs it silently. The widget closes and the installer relaunches it.

Updates are off until you point `update_url` at a release source. Two formats work:

**GitHub Releases** — attach `PCInfoWidget-Setup.exe` to a release and tag it `v1.1.0`:

```json
{ "update_url": "https://api.github.com/repos/OWNER/REPO/releases/latest" }
```

**Plain JSON manifest** hosted anywhere:

```json
{
  "version": "1.1.0",
  "url": "https://example.com/PCInfoWidget-Setup.exe",
  "notes": "What changed in this release.",
  "sha256": "optional-but-recommended"
}
```

When `sha256` is present the download is rejected unless the hash matches. With
`auto_check_updates` enabled the app checks quietly on startup and only speaks up when a
newer version is published.

### Releasing a new version

1. Bump `VERSION` (a single line, e.g. `1.1.0`). The app and installer both read it.
2. Rebuild: `.\build.ps1`
3. Publish `dist\PCInfoWidget-Setup.exe` and update your manifest or GitHub release.

Because the installer keeps a stable `AppId`, installing over an existing copy upgrades it
in place and preserves `config.json`.

## Hardware notes

Temperature sources are tried in this order:

1. **[LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor)** (or Open Hardware Monitor) via WMI — **best CPU/GPU readings**. Keep LHM running in the background.
2. **CPU fallback**: Windows thermal zone performance counters (`typeperf` / `Get-Counter`).
3. **GPU fallback**: `nvidia-smi` (works with 32-bit Python via Sysnative path resolution).

Note: thermal zone CPU readings reflect ACPI zone temps, not always the CPU die. Install LibreHardwareMonitor for precise CPU temps.

Optional: install `wmi` for an alternate CPU fallback path:

```powershell
pip install wmi
```

## Theme

The default theme is `themes/dark_red.py`:

- Background: `#000000`
- Primary text / border: `#B83232`
- Muted text: `#8B2525`
- Bright accents: `#D64545`
