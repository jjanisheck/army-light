"""The menu-bar app — a persistent overlay panel (daily-use mode).

Clicking the menu-bar icon toggles a floating panel that STAYS OPEN while you
click colors and effects (and while other apps have focus), until you click the
icon again. Built directly on AppKit via PyObjC (a rumps dependency, so nothing
new) because NSMenu always self-dismisses on click — a panel doesn't.

The wand previews colors and effects locally until the user commits a pick.

Threading model is unchanged: all clicks hand work to WandController's
background asyncio loop; an NSTimer polls controller state back into the panel.
"""

from __future__ import annotations

import colorsys
import logging
import subprocess
import sys
import time

import objc
from AppKit import (
    NSApplication,
    NSBackingStoreBuffered,
    NSColor,
    NSEventMaskLeftMouseUp,
    NSEventMaskRightMouseUp,
    NSEventModifierFlagControl,
    NSEventTypeRightMouseUp,
    NSFloatingWindowLevel,
    NSFont,
    NSFontAttributeName,
    NSForegroundColorAttributeName,
    NSMakeRect,
    NSMenu,
    NSMenuItem,
    NSMutableParagraphStyle,
    NSPanel,
    NSParagraphStyleAttributeName,
    NSScreen,
    NSScrollView,
    NSStatusBar,
    NSTextField,
    NSVariableStatusItemLength,
    NSWindowCollectionBehaviorCanJoinAllSpaces,
    NSWindowStyleMaskBorderless,
    NSWindowStyleMaskNonactivatingPanel,
    NSWorkspace,
)
from Foundation import NSAttributedString, NSObject, NSTimer

from . import APP_NAME, config
from .controller import WandController
from .panel_views import (
    TIP,
    WHITE,
    BrightnessSlider,
    ColorButton,
    ColorWheel,
    ConnectButton,
    EffectButton,
    FlatButton,
    PanelBackground,
    PortraitButton,
    PortraitStage,
    WandView,
    symbol,
)
from .panel_views import (
    color as _ns,
)
from .preview import Preview

log = logging.getLogger(__name__)

WIDTH = 428
PAD = 13
ACCENT = (200, 155, 255)
GREEN = (69, 224, 138)  # connection dot ok
RED = (255, 97, 97)  # connection dot off

# Display order also matches the README gallery and portrait filenames.
COLOR_PRESETS = {
    "Blue": (43, 127, 255),
    "Pink": (255, 143, 200),
    "Black": (27, 27, 32),
    "Red": (255, 59, 59),
    "Yellow": (255, 200, 61),
    "Green": (54, 200, 113),
    "Purple": (154, 108, 255),
}

# Keep the remote's existing /effect/color-cycle name.
TILE_TITLES = {"Color Cycle": "Cycle"}
COLOR_MODES = {
    "Solid": "paintpalette",
    "Breath": "waveform.path",
    "Pulse": "waveform.path.ecg",
    "Flicker": "flame",
    "Blink": "light.beacon.max",
    "Strobe": "bolt.fill",
}
THEMES = {
    "Candle": ("flame.fill", (255, 160, 55)),
    "Ice": ("snowflake", (129, 218, 255)),
    "Color Cycle": ("circle.hexagongrid", (255, 125, 237)),
    "Aurora": ("water.waves", (98, 255, 213)),
    "Party": ("party.popper.fill", (255, 213, 83)),
    "Jungle": ("leaf.fill", (111, 231, 94)),
}

DEFAULT_EFFECT_RGB = COLOR_PRESETS["Red"]


def led_rgb(rgb):
    """Map a screen swatch color to an LED-true color.

    The design palette uses screen-pretty pastels (e.g. Red = #FF4D4D), but on
    the wand the embedded white component renders as a pink/washed glow with a
    white pool at the diffuser base. Fully saturate colorful picks (same hue),
    keep whites/blacks/grays neutral."""
    h, s, v = colorsys.rgb_to_hsv(rgb[0] / 255, rgb[1] / 255, rgb[2] / 255)
    if s >= 0.25:
        s = 1.0  # colorful pick → pure hue, no white contamination
    elif s <= 0.12:
        s = 0.0  # white / black / gray → keep neutral
    r, g, b = colorsys.hsv_to_rgb(h, s, v)
    return (round(r * 255), round(g * 255), round(b * 255))


def _attr(text, size, color, bold=False, align="center"):
    para = NSMutableParagraphStyle.alloc().init()
    para.setAlignment_({"left": 0, "center": 1, "right": 2}[align])
    font = NSFont.boldSystemFontOfSize_(size) if bold else NSFont.systemFontOfSize_(size)
    return NSAttributedString.alloc().initWithString_attributes_(
        text,
        {
            NSFontAttributeName: font,
            NSForegroundColorAttributeName: color,
            NSParagraphStyleAttributeName: para,
        },
    )


class PanelApp(NSObject):
    """Status item + floating panel. Lives on the main/AppKit thread."""

    def initWithSettings_(self, settings):  # noqa: N802
        self = objc.super(PanelApp, self).init()
        if self is None:
            return None
        self.settings = settings
        self.controller = WandController(settings)
        self.controller.start()
        self._selected_rgb = DEFAULT_EFFECT_RGB
        self._playback_timer = None
        self._last_solid = None
        self._swatches = []  # (button, rgb)
        self._fx_buttons = {}  # label -> button
        self._preview = None
        self._preview_timer = None
        self._build_status_item()
        self._build_panel()
        self.refresh_(None)
        self._server = None
        if settings.control_port:
            try:
                from .server import ControlServer

                self._server = ControlServer(self.controller, settings.control_port)
                self._server.start()
            except OSError as e:
                log.error("Control server failed to start: %s", e)
        self._timer = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            1.0, self, "refresh:", None, True
        )
        return self

    # ---- UI construction ------------------------------------------------------
    @objc.python_method
    def _build_status_item(self):
        self._item = NSStatusBar.systemStatusBar().statusItemWithLength_(NSVariableStatusItemLength)
        btn = self._item.button()
        self._icons = [_attr(heart, 16, _ns((166, 115, 255))) for heart in ("♡", "♥")]
        btn.setAttributedTitle_(self._icons[0])
        btn.setToolTip_("ARMY LIGHT · Right-click for more options")
        btn.setTarget_(self)
        btn.sendActionOn_(NSEventMaskLeftMouseUp | NSEventMaskRightMouseUp)
        btn.setAction_("statusClicked:")

    def statusClicked_(self, sender):
        event = NSApplication.sharedApplication().currentEvent()
        if event and (
            event.type() == NSEventTypeRightMouseUp or event.modifierFlags() & NSEventModifierFlagControl
        ):
            self.end_preview()
            self._tools.popUpMenuPositioningItem_atLocation_inView_(
                None, (0, sender.bounds().size.height), sender
            )
        else:
            self.togglePanel_(sender)

    @objc.python_method
    def _label(self, text, y, size=11, bold=False, color=None, x=PAD, w=None, align="left"):
        lbl = NSTextField.labelWithString_(text)
        lbl.setAttributedStringValue_(_attr(text, size, color or _ns((242, 242, 245)), bold, align))
        lbl.setFrame_(NSMakeRect(x, y, w or (WIDTH - 2 * PAD), size + 8))
        self._content.addSubview_(lbl)
        return lbl

    @objc.python_method
    def _button(self, frame, action, icon=None, radius=10, cls=FlatButton):
        b = cls.alloc().initWithFrame_(frame)
        b.setTarget_(self)
        b.setAction_(action)
        b.radius = radius
        if icon:
            b.icon = symbol(icon)
        self._content.addSubview_(b)
        return b

    @objc.python_method
    def _build_panel(self):
        height = TIP + 448
        style = NSWindowStyleMaskBorderless | NSWindowStyleMaskNonactivatingPanel
        self._panel = NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(0, 0, WIDTH, height), style, NSBackingStoreBuffered, False
        )
        self._panel.setLevel_(NSFloatingWindowLevel)
        self._panel.setOpaque_(False)
        self._panel.setBackgroundColor_(NSColor.clearColor())
        self._panel.setHidesOnDeactivate_(False)
        self._panel.setBecomesKeyOnlyIfNeeded_(True)
        self._panel.setCollectionBehavior_(NSWindowCollectionBehaviorCanJoinAllSpaces)

        # Retain full-size controls on very small screens. The viewport can
        # shrink independently if the Dock or a display leaves too little space.
        self._viewport = NSScrollView.alloc().initWithFrame_(NSMakeRect(0, 0, WIDTH, height))
        self._viewport.setDrawsBackground_(False)
        self._viewport.setAutohidesScrollers_(True)
        self._panel.setContentView_(self._viewport)
        self._content = PanelBackground.alloc().initWithFrame_(NSMakeRect(0, 0, WIDTH, height))
        self._viewport.setDocumentView_(self._content)
        self._build_header()
        self._build_colors()
        self._build_effects()
        self._build_tools()

    @objc.python_method
    def _build_header(self):
        self._label("💜", TIP + 14, size=32, x=12, w=49, align="center")
        self._label(APP_NAME.upper(), TIP + 21, size=18, bold=True, x=65, w=139)
        self._color_button = self._button(
            NSMakeRect(212, TIP + 16, 35, 35), "togglePicker:", radius=17, cls=ColorButton
        )
        self._color_button.setToolTip_("Choose a custom color")
        self._color_button.setAccessibilityLabel_("Color wheel")
        self._power = self._button(
            NSMakeRect(255, TIP + 16, 35, 35), "powerClicked:", icon="power", radius=17
        )
        self._power.active_outline = ACCENT
        self._power.setAccessibilityLabel_("Toggle power")
        self._power.setToolTip_("Turn on")
        self._connect = self._button(
            NSMakeRect(297, TIP + 16, 118, 35),
            "reconnectClicked:",
            icon="arrow.triangle.2.circlepath",
            radius=17,
            cls=ConnectButton,
        )
        self._connection_state = None

    @objc.python_method
    def _build_colors(self):
        self._stage = PortraitStage.alloc().initWithFrame_(NSMakeRect(9, TIP + 68, 410, 176))
        self._content.addSubview_(self._stage)
        self._wand = WandView.alloc().initWithFrame_(NSMakeRect(47, TIP + 68, 190, 176))
        self._content.addSubview_(self._wand)
        self._wheel = ColorWheel.alloc().initWithFrame_(NSMakeRect(250, TIP + 81, 150, 150))
        self._wheel.setHidden_(True)
        self._wheel.panel = self
        self._wheel.rgb = self._selected_rgb
        self._wheel.setToolTip_("Drag to preview a color. Release to apply.")
        self._content.addSubview_(self._wheel)

        self._label("☀", TIP + 79, size=17, x=21, w=30, align="center")
        self._slider = BrightnessSlider.alloc().initWithFrame_(NSMakeRect(24, TIP + 101, 24, 106))
        self._slider.setAccessibilityLabel_("Brightness")
        self._slider.setMinValue_(0.05)
        self._slider.setMaxValue_(1.0)
        self._slider.setDoubleValue_(1.0)
        self._slider.setContinuous_(True)
        self._slider.setTarget_(self)
        self._slider.setAction_("brightnessChanged:")
        self._content.addSubview_(self._slider)
        self._bval = self._label("", TIP + 210, size=12, x=9, w=54, align="center")

        gap = 4
        side = (WIDTH - 2 * PAD - gap * (len(COLOR_PRESETS) - 1)) / len(COLOR_PRESETS)
        for i, (name, rgb) in enumerate(COLOR_PRESETS.items()):
            frame = NSMakeRect(PAD + i * (side + gap), TIP + 276 - side / 2, side, side)
            b = self._button(frame, "colorClicked:", cls=PortraitButton)
            b.setTag_(i)
            b.set_portrait(f"{name.lower()}.png", rgb)
            b.setToolTip_(name)
            b.setAccessibilityLabel_(name)
            self._swatches.append((b, rgb))
        self._select(self._selected_rgb)

    @objc.python_method
    def _build_effects(self):
        for i, label in enumerate((*COLOR_MODES, *THEMES)):
            icon = COLOR_MODES[label] if label in COLOR_MODES else THEMES[label][0]
            row, col = divmod(i, 6)
            frame = NSMakeRect(14 + 67 * col, TIP + 315 + 60 * row, 64, 56)
            b = self._button(frame, "effectClicked:", icon=icon, radius=12, cls=EffectButton)
            b.effect = label
            b.icon_size = 21
            if label in THEMES:
                b.icon = symbol(icon, THEMES[label][1])
            title = TILE_TITLES.get(label, label)
            b.setAttributedTitle_(_attr(title, 12, _ns(WHITE)))
            b.setAccessibilityLabel_(title)
            self._fx_buttons[label] = b
        self._tint_modes()

    @objc.python_method
    def _tint_modes(self):
        # Lift the icon color so dark presets still read on the panel.
        tint = tuple(round(channel * 0.56 + 112) for channel in self._selected_rgb)
        for label, icon in COLOR_MODES.items():
            button = self._fx_buttons[label]
            button.tint_rgb = tint
            button.icon = symbol(icon, tint)
            button.setNeedsDisplay_(True)

    @objc.python_method
    def _build_tools(self):
        self._tools = NSMenu.alloc().initWithTitle_(APP_NAME)
        for title, action in [
            ("White light", "whiteClicked:"),
            ("Log", "logClicked:"),
            ("Config", "configClicked:"),
            ("Quit", "quitClicked:"),
        ]:
            if title == "Quit":
                self._tools.addItem_(NSMenuItem.separatorItem())
            item = self._tools.addItemWithTitle_action_keyEquivalent_(title, action, "")
            item.setTarget_(self)

    @objc.python_method
    def _effect_colors(self, label):
        return (led_rgb(self._selected_rgb),) if label in COLOR_MODES else ()

    @objc.python_method
    def begin_preview(self, label):
        self.end_preview()
        self._preview = Preview(label, self._effect_colors(label), time.monotonic())
        self.previewTick_(None)
        if label == "Solid" or NSWorkspace.sharedWorkspace().accessibilityDisplayShouldReduceMotion():
            return
        self._preview_timer = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            1 / 30, self, "previewTick:", None, True
        )

    def previewTick_(self, _timer):
        rgb = self._preview.color(time.monotonic())
        brightness = self.controller.brightness
        self._wand.set_state(rgb, brightness)
        rgb = tuple(round(channel * brightness) for channel in rgb)
        button = self._fx_buttons[self._preview.label]
        if button.preview_rgb != rgb:
            button.preview_rgb = rgb
            button.setNeedsDisplay_(True)

    @objc.python_method
    def end_preview(self, label=None):
        if not self._preview or (label and label != self._preview.label):
            return
        if self._preview_timer:
            self._preview_timer.invalidate()
            self._preview_timer = None
        button = self._fx_buttons[self._preview.label]
        button.preview_rgb = None
        button.setNeedsDisplay_(True)
        self._preview = None
        self.refresh_(None)

    @objc.python_method
    def _sync_playback(self):
        # Render hardware fades locally between the controller's packet writes.
        # The fast timer only runs for a visible, animating panel.
        animate = (
            self._panel.isVisible()
            and self.controller.connected
            and self.controller.current_effect not in (None, "Strobe")
            and not NSWorkspace.sharedWorkspace().accessibilityDisplayShouldReduceMotion()
        )
        if animate and self._playback_timer is None:
            self._playback_timer = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
                1 / 30, self, "playbackTick:", None, True
            )
        elif not animate and self._playback_timer is not None:
            self._playback_timer.invalidate()
            self._playback_timer = None

    def playbackTick_(self, _timer):
        if self._preview or self._wheel.dragging:
            return
        c = self.controller
        fade = c.output_fade
        if self._playback_timer and fade:
            self.show_pick(fade.at(time.monotonic()))
        else:
            self.show_pick(c.last_rgb or self._selected_rgb)

    # ---- actions (ObjC selectors) ---------------------------------------------
    def togglePanel_(self, _sender):  # noqa: N802
        if self._panel.isVisible():
            self.end_preview()
            self._show_picker(False)
            self._panel.orderOut_(None)
            self._sync_playback()
            return
        self._fit_panel()
        self._panel.orderFrontRegardless()
        self._sync_playback()

    @objc.python_method
    def _fit_panel(self):
        btn = self._item.button()
        rect = btn.window().convertRectToScreen_(btn.convertRect_toView_(btn.bounds(), None))
        screen = btn.window().screen() or NSScreen.mainScreen()
        self._position_panel(rect, screen.visibleFrame())

    @objc.python_method
    def _position_panel(self, anchor, visible):
        margin = 6
        size = self._content.frame().size
        w = min(size.width, visible.size.width - 2 * margin)
        h = min(size.height, visible.size.height - 2 * margin)
        left, bottom = visible.origin.x + margin, visible.origin.y + margin
        right = visible.origin.x + visible.size.width - margin
        top = visible.origin.y + visible.size.height - margin
        x = min(max(left, anchor.origin.x + anchor.size.width / 2 - round(w * 0.59)), right - w)
        y = max(bottom, min(top, anchor.origin.y - margin) - h)
        self._content.tip_x = max(44, min(WIDTH - 44, anchor.origin.x + anchor.size.width / 2 - x))
        self._content.setNeedsDisplay_(True)
        self._viewport.setHasVerticalScroller_(h < size.height)
        self._viewport.setHasHorizontalScroller_(w < size.width)
        self._panel.setFrame_display_(NSMakeRect(x, y, w, h), True)
        self._content.scrollPoint_((0, 0))

    @objc.python_method
    def _show_picker(self, visible):
        self._wheel.setHidden_(not visible)
        self._stage.picking = visible
        self._stage.setNeedsDisplay_(True)
        self._color_button.set_active(visible)
        self._color_button.setToolTip_("Close color wheel" if visible else "Choose a custom color")

    def togglePicker_(self, _sender):
        self._show_picker(self._wheel.isHidden())

    def colorClicked_(self, sender):  # noqa: N802
        self.pick_color(self._swatches[sender.tag()][1])

    def whiteClicked_(self, _sender):
        self.pick_color(WHITE)

    @objc.python_method
    def show_pick(self, rgb):
        self._wand.set_state(rgb, self.controller.brightness)

    @objc.python_method
    def pick_color(self, rgb):
        self._show_picker(False)
        self._select(rgb)
        active = self.controller.current_effect
        if active in COLOR_MODES:
            self.controller.start_effect(active, self._effect_colors(active))
        else:
            self.controller.set_color(led_rgb(rgb))

    def effectClicked_(self, sender):  # noqa: N802
        label = sender.effect
        self._show_picker(False)
        self.end_preview()
        if label == "Solid" or self.controller.current_effect == label:
            self.controller.set_color(led_rgb(self._selected_rgb))
        else:
            self.controller.start_effect(label, self._effect_colors(label))

    def powerClicked_(self, _sender):
        if self._is_on():
            self.controller.set_color((0, 0, 0))
        else:
            self.pick_color(self._selected_rgb)

    @objc.python_method
    def _show_connection(self, connecting, connected=False, error=None):
        state = (connecting, connected, error)
        if state == self._connection_state:
            return
        self._connection_state = state
        if connecting:
            label, dot = "CONNECTING", (255, 195, 83)
            hint = "Looking for the lightstick…"
        elif connected:
            label, dot = "CONNECTED", GREEN
            hint = "Connected. Click to reconnect."
        else:
            label, dot = "CONNECT", RED if error else None
            hint = f"{error}. Click to retry." if error else "Scan for the lightstick and connect"

        button = self._connect
        button.setEnabled_(not connecting)
        button.indicator = dot
        button.fill = _ns(dot, 0.12) if dot else _ns(WHITE, 0.07)
        button.setAttributedTitle_(_attr(label, 11, _ns(dot or WHITE), bold=True))
        button.setAccessibilityLabel_(label.capitalize())
        button.setToolTip_(hint)
        button.setNeedsDisplay_(True)

    def reconnectClicked_(self, _sender):  # noqa: N802
        self._show_connection(connecting=True)
        self.controller.reconnect()

    def logClicked_(self, _sender):  # noqa: N802
        subprocess.run(["open", str(config.log_path())], check=False)

    def configClicked_(self, _sender):  # noqa: N802
        subprocess.run(["open", str(config.config_path())], check=False)

    def quitClicked_(self, _sender):  # noqa: N802
        log.info("Quitting.")
        if self._server:
            self._server.stop()
        self.controller.shutdown()
        NSApplication.sharedApplication().terminate_(None)

    def brightnessChanged_(self, sender):  # noqa: N802
        value = float(sender.doubleValue())
        self._show_brightness(value)
        self._wand.set_state(self._wand.rgb, value)
        self.controller.set_brightness(value)

    @objc.python_method
    def _show_brightness(self, value):
        self._bval.setAttributedStringValue_(_attr(f"{round(value * 100)}%", 12, _ns(WHITE), align="center"))

    @objc.python_method
    def _is_on(self):
        c = self.controller
        return c.current_effect is not None or c.last_rgb not in (None, (0, 0, 0))

    def refresh_(self, _timer):
        c = self.controller
        on = self._is_on()
        self._item.button().setAttributedTitle_(self._icons[int(c.connected and on)])
        if self._power.active != on:
            self._power.fill = _ns((119, 64, 225)) if on else _ns(WHITE, 0.07)
            self._power.setToolTip_("Turn off" if on else "Turn on")
            self._power.set_active(on)
        self._show_connection(c.connecting, c.connected, c.last_error)
        # A solid color may also have come from a Shortcut or Stream Deck.
        if not c.current_effect and not self._wheel.dragging and not self._preview:
            if c.last_rgb and c.last_rgb != (0, 0, 0) and c.last_rgb != self._last_solid:
                self._last_solid = c.last_rgb
                if c.last_rgb != led_rgb(self._selected_rgb):
                    preset = next((rgb for rgb in COLOR_PRESETS.values() if led_rgb(rgb) == c.last_rgb), None)
                    self._select(preset or c.last_rgb)
        self._sync_playback()
        self.playbackTick_(None)
        self._show_brightness(c.brightness)
        if not self._slider.cell().isHighlighted():
            self._slider.setDoubleValue_(c.brightness)
        for label, button in self._fx_buttons.items():
            active = label == (c.current_effect or "Solid")
            if button.active != active:
                button.set_active(active)

    @objc.python_method
    def _select(self, rgb):
        self._selected_rgb = rgb
        if self._fx_buttons:
            self._tint_modes()
        self._color_button.rgb = rgb
        self._color_button.setNeedsDisplay_(True)
        self._wheel.rgb = rgb
        self._wheel.setNeedsDisplay_(True)
        self.show_pick(rgb)
        for button, swatch in self._swatches:
            button.set_active(rgb == swatch, swatch)
            if rgb == swatch:
                self._stage.set_portrait(button.portrait)


def run(settings: config.Settings) -> None:
    log.info("Starting %s panel app.", APP_NAME)
    app = NSApplication.sharedApplication()
    app.setActivationPolicy_(1)  # accessory: no Dock icon
    delegate = PanelApp.alloc().initWithSettings_(settings)
    assert delegate is not None
    if "--show-panel" in sys.argv:
        delegate.performSelector_withObject_afterDelay_("togglePanel:", None, 0.25)
    app.run()
