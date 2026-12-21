# 💜 ARMY LIGHT

Control an **ARMY Bomb Ver. 4** from your Mac’s menu bar. Pick a puppet to set
the color, adjust the brightness, and preview an effect before it reaches the
lightstick.

<p align="center">
  <a href="docs/mac-panel.png"><img src="docs/mac-panel.png" alt="Purple portrait and steady purple light with Solid selected" width="395"></a>
  <a href="docs/mac-flicker.png"><img src="docs/mac-flicker.png" alt="Yellow portrait with Flicker active at 85% brightness" width="395"></a>
</p>
<p align="center">A steady <strong>Purple</strong> glow and a candlelike <strong>Yellow</strong> flicker.</p>

[**Watch the 48-second tutorial**](docs/quick-start.mp4) · [Get the app](#get-the-app) ·
[Puppet gallery](#color-presets) · [Troubleshooting](docs/INSTALL.md) · [Stream Deck](streamdeck/README.md)

## Connect your lightstick

1. Disconnect the phone app and put the lightstick in Bluetooth mode. Look for
   the blinking blue light.
2. Open ARMY LIGHT and click the purple heart in the menu bar. Click **CONNECT**
   and allow Bluetooth access if macOS asks.
3. Wait for the button to turn green and read **CONNECTED**. Try **Yellow**
   and **Flicker**, then choose **Blue** to keep the same motion in a
   different color.

The first scan takes several seconds. After that, the app keeps the connection
open. Click the heart again to hide the panel while the effect plays.

## Pick a color and preview an effect

<p align="center">
  <a href="docs/mac-picker.png"><img src="docs/mac-picker.png" alt="Color wheel open beside a blue globe at 75% brightness" width="395"></a>
  <a href="docs/mac-preview.png"><img src="docs/mac-preview.png" alt="Aurora button and globe glowing mint while Pink and Solid remain selected" width="395"></a>
</p>

**Custom color** — Click the rainbow ring beside the power button. Drag around
the wheel to preview a hue on the globe. Release to apply it and bring the
puppet back.

**Hover preview** — Hover over an effect to see it on the button and globe.
In the Aurora preview above, the lightstick stays solid pink while the panel
shows mint. Click to start the effect. Click it again to return to Solid.

**Brightness and power** — Drag the vertical slider to dim both the globe and
lower ring. They share one color and fade on the V4. The power button turns
the light off or restores your selected color.

### Effects

The top row uses your selected color. The bottom row supplies its own colors.
[See the panel in motion](armylight.gif).

| Your color | Motion | Theme | Colors and motion |
| --- | --- | --- | --- |
| **Solid** | Steady light | **Candle** | Amber and gold with irregular dips |
| **Breath** | Slow fade in and out | **Ice** | Deep blue to frost with a white sparkle |
| **Pulse** | Double heartbeat with a softer echo | **Cycle** | A smooth trip around the color wheel |
| **Flicker** | Candle’s rhythm in your chosen hue | **Aurora** | Waves of mint, teal and violet |
| **Blink** | Even on and off beats | **Party** | Quick color changes and a sweep every fourth beat |
| **Strobe** | Rapid flashes, slower in preview | **Jungle** | Green fades with bursts of gold and orange |

## Color presets

The seven tinted buttons follow this order. Select one in the app to see the
puppet in its original colors beside the globe. Open any portrait below for
the full-size image.

| Blue | Pink | Black | Red |
| :---: | :---: | :---: | :---: |
| [<img src="army_light/portraits/blue.png" alt="Blue puppet portrait" width="180">](assets/portraits/blue.png) | [<img src="army_light/portraits/pink.png" alt="Pink puppet portrait" width="180">](assets/portraits/pink.png) | [<img src="army_light/portraits/black.png" alt="Black puppet portrait" width="180">](assets/portraits/black.png) | [<img src="army_light/portraits/red.png" alt="Red puppet portrait" width="180">](assets/portraits/red.png) |

| Yellow | Green | Purple |
| :---: | :---: | :---: |
| [<img src="army_light/portraits/yellow.png" alt="Yellow puppet portrait" width="250">](assets/portraits/yellow.png) | [<img src="army_light/portraits/green.png" alt="Green puppet portrait" width="250">](assets/portraits/green.png) | [<img src="army_light/portraits/purple.png" alt="Purple puppet portrait" width="250">](assets/portraits/purple.png) |

## Get the app

On an **Apple silicon Mac running macOS 14 or later**, download the macOS
ZIP from [Releases](https://github.com/jjanisheck/army-light/releases).
Quit any earlier version, unzip the download and drag `ARMY Light.app` to
**Applications**. The v0.4.0 build is ad hoc signed and has no Apple
notarization. See the [install guide](docs/INSTALL.md) for first launch and
Bluetooth permissions.

Or build the current panel from source with Python 3.9+.

```bash
git clone https://github.com/jjanisheck/army-light.git
cd army-light
make dev          # create a venv + install
make app          # build dist/ARMY Light.app
open "dist/ARMY Light.app"
```

Drag `dist/ARMY Light.app` to **Applications** to keep it, and add it to **Login
Items** to start at boot. For a personal build, set your own bundle ID with
`export ARMYLIGHT_BUNDLE_ID=com.you.armylight` (or put that in a gitignored
`local.mk`).

<p align="center">
  <img src="comeonwing.gif" alt="Glowing wand" width="220">
</p>

### Run it plugged in (no batteries)

The wand runs on 3× AAA (~5 hours) — fine for concerts, not for a permanent desk
light. A **AAA battery eliminator** (~$15.49,
[this one on Amazon](https://www.amazon.com/dp/B0874HWL2L)) swaps the batteries
for dummy cells wired to a wall adapter, so the wand stays on forever:

<p align="center">
  <img src="powersupply.jpg" alt="AAA battery power supply adapter — dummy cells wired to a wall plug" width="420">
</p>

Drop the dummy cells into the battery compartment and, with a little careful
winding, route the flat cable so it comes out at the bottom of the handle — the
cap still closes over it. (You *could* Dremel/drill a hole for the wire, but you
don't have to.)

## Requirements

macOS with Bluetooth, and a BTS ARMY Bomb **Ver. 4** ("BTS_V4 LS"). Building
from source needs Python 3.9+.

## How it works

AppKit draws the panel on the main thread. A background asyncio thread
handles Bluetooth through `bleak`. After a one-time handshake, the app streams
four-byte color and fade commands over a persistent connection. Hover previews
run the same effect generators locally. See the [protocol guide](docs/PROTOCOL.md)
for the packet format, connection sequence and discovery tools.

> Status: **verified end-to-end on a real ARMY Bomb Ver. 4** (`BTS_V4 LS`,
> Elcomtec). The Fanlight-family format used by sibling lightsticks ships as a
> fallback. If a color doesn't take on your unit, the built-in `army-light
> probe` tool finds the right values — see the protocol doc.

## Stream Deck / Shortcuts / automation

While ARMY LIGHT is running, it accepts local requests at
`http://127.0.0.1:8722`. Change `control_port` in the config file to move
the server, or set it to `0` to disable it.

| Action | Example paths |
| --- | --- |
| Set a solid color | `/color/red`, `/color/army-purple`, `/color/00ff7f`, `/color/255,0,0` |
| Animate one color | `/effect/flicker?color=blue`, `/effect/blink?color=blue` |
| Play a theme | `/effect/cycle`, `/effect/aurora` |
| More remote effects | `/effect/glow-cycle`, `/effect/duo-fade?color=red&color2=blue` |
| Adjust playback | `/brightness/40`, `/stop`, `/off` |
| Check or reset the link | `/status`, `/reconnect` |

The panel’s **Cycle** also accepts `/effect/color-cycle`. Older shortcuts
using `/effect/shimmer` now start **Flicker**.

To put Aurora on a Stream Deck key, drag **System → Website** onto the key,
enter `http://127.0.0.1:8722/effect/aurora` and enable **GET request in
background**. In Apple Shortcuts, use **Get Contents of URL** with the same
address.

The [Stream Deck plugin](streamdeck/README.md) includes color swatches,
themed icons, brightness presets and custom actions. To install it manually,
run the following commands from the repository root. They restart Stream Deck.

```bash
cp -R streamdeck/com.armylight.control.sdPlugin \
  ~/Library/Application\ Support/com.elgato.StreamDeck/Plugins/
killall "Stream Deck"; open -a "Elgato Stream Deck"
```

Then drag actions from the **ARMY Light** category onto keys. No build step, no
dependencies — the plugin just calls the localhost remote above.

From a terminal it's just `curl http://127.0.0.1:8722/color/red`.

## Run from source (developers)

```bash
make dev
make run          # python -m army_light
make test         # pytest
make lint         # ruff
```

The `army-light` command (after `pip install -e .`) exposes the discovery CLI:
`scan`, `inspect`, `probe`, `monitor`. See [docs/PROTOCOL.md](docs/PROTOCOL.md).
The [native iOS app](ios/README.md) uses the same V4 protocol.

## License

[The Unlicense](LICENSE) — public domain. Do whatever you want.

## Contributing

Issues and PRs welcome. Run `make lint test` before opening a PR. If you confirm
the protocol on a specific ARMY Bomb version, please note it in an issue.
