# Install & Troubleshooting

Download the Mac app from [Releases](https://github.com/jjanisheck/army-light/releases)
and drag it to **Applications**, or build the current panel from source.
If you already have the app, skip to [Connect the lightstick](#connect-the-lightstick).

---

## Prerequisites

- For the v0.4.0 ZIP, use an Apple silicon Mac with macOS 14 or later and
  Bluetooth. The ZIP includes Python and the app’s dependencies.
- A BTS ARMY Bomb Ver. 4, switch in **Bluetooth mode**, **not connected to the phone
  app** (only one device can hold the link at a time).
- To build from source: Python 3.9+ (`python3 --version`).

---

## Build the .app

```bash
git clone https://github.com/jjanisheck/army-light.git
cd army-light
make dev          # venv + install (incl. py2app)
make app          # -> dist/ARMY Light.app
open "dist/ARMY Light.app"
```

Drag `dist/ARMY Light.app` to **/Applications** to keep it.

The bundle is a menu-bar agent (`LSUIElement` — no Dock icon) and declares
`NSBluetoothAlwaysUsageDescription`, so macOS attributes the Bluetooth prompt to
ARMY Light itself.

**First launch** — The v0.4.0 download has an ad hoc signature. It has no
Developer ID signature or Apple notarization, so macOS may block it. If you
trust the download, try opening the app, then check **System Settings →
Privacy & Security** for **Open Anyway**. See [Apple’s guide to opening Mac apps](https://support.apple.com/en-us/102445).
For a damaged or modified archive,
download a fresh copy and check its SHA-256 digest.

**Launch at login:** System Settings → General → Login Items → **＋** → add
`ARMY Light.app`.

---

## Grant Bluetooth permission

The first BLE call triggers a one-time macOS permission prompt — allow it.

- Running the **.app**: the prompt is attributed to *ARMY Light*.
- Running from a **terminal** (dev mode): the prompt is attributed to your
  terminal app (Terminal / iTerm). Grant it under **System Settings → Privacy &
  Security → Bluetooth**.

Gotcha: if permission is missing, scans silently return **zero devices** with no
error. If nothing shows up, check here first.

---

## Connect the lightstick

1. Disconnect the phone app. Put the lightstick in Bluetooth mode and look for
   the blinking blue light.
2. Open ARMY LIGHT and click the purple heart near the clock. The app runs in
   the menu bar, so you won’t see a Dock icon.
3. Click **CONNECT** or choose a portrait to connect and set a color in one step.
   Allow Bluetooth access if prompted.

| Button | What to do |
| --- | --- |
| **CONNECT** | Click to scan. If the button is red, hover over it for the error and click to retry. |
| **CONNECTING** (amber) | Wait while the Mac scans and the lightstick restarts its Bluetooth session. This can take several seconds. |
| **CONNECTED** (green) | Choose colors and effects. Clicking **CONNECTED** starts a fresh scan. |

<p align="center">
  <a href="mac-panel.png"><img src="mac-panel.png" alt="Connected panel with Purple and Solid selected" width="360"></a>
</p>

To test the connection, pick a portrait. The lightstick should change color.
Hover over **Aurora** to preview it on your Mac, then click to play it on the
lightstick. See the [visual guide](../README.md#pick-a-color-and-preview-an-effect)
for the wheel and both rows of effects.

Click the heart to hide or reopen the panel. Right-click it for **White light**,
**Log**, **Config** and **Quit**.

---

## Run from source (developers)

```bash
make dev          # venv + editable install + dev tools
make run          # launch the menu-bar app (python -m army_light)
make test         # pytest
make lint         # ruff
```

`python -m army_light` works with no install at all (just
`pip install -r requirements.txt`). The `army-light` console command requires an
editable install; `make dev` upgrades setuptools first (Python 3.9 venvs ship a
version too old for this project's metadata, which otherwise installs an empty
"UNKNOWN" package).

Config and logs live under `~/Library/Application Support/ArmyLight/` and
`~/Library/Logs/ArmyLight/`. Set `ARMYLIGHT_HOME=/some/dir` to relocate both.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| Nothing in the menu bar | Look for the purple heart near the clock. Quit other instances and relaunch. |
| `scan` / app finds no wand | Grant Bluetooth (above). Confirm the wand is on, switch in **Bluetooth mode**, and disconnected from the phone app. |
| Wand never appears | It only advertises when on and not already connected. Disconnect from the phone, power-cycle, try again. |
| Connects but color does nothing | Confirm the protocol with `army-light probe <addr>` (see [PROTOCOL.md](PROTOCOL.md)), then `army-light set-config …`. Check `~/Library/Logs/ArmyLight/army_light.log`. |
| Button returns to CONNECT | Check that the lightstick is awake and in Bluetooth mode. Release any phone connection and click **CONNECT** to rescan. |
| The panel changes but the lightstick does not | Hovering only previews an effect. Click to apply it and check the brightness slider. If it still does not respond, click the connection button to rescan. |
| Part of the panel is off screen | Click the heart to close and reopen the panel on the current display. Scroll inside the panel if the available space is smaller than the controls. |
| The ZIP appears damaged | Download the ZIP and matching `.sha256` file into the same folder. In that folder, run `shasum -a 256 -c ARMY.Light-0.4.0-macOS-arm64.zip.sha256`. Discard the ZIP if verification fails. |
| Permission prompt never appeared | Toggle the app/terminal off and on under Privacy & Security → Bluetooth, then retry. |

The discovery CLI (`scan`, `inspect`, `probe`, `monitor`) and the protocol itself
are documented in **[PROTOCOL.md](PROTOCOL.md)**.
