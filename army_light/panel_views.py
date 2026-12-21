"""Custom AppKit views for the compact menu-bar panel."""

import colorsys
import math
from pathlib import Path

import objc
from AppKit import (
    NSBezierPath,
    NSButton,
    NSColor,
    NSCompositingOperationColor,
    NSCompositingOperationDestinationIn,
    NSCompositingOperationSourceOver,
    NSEvenOddWindingRule,
    NSGradient,
    NSGraphicsContext,
    NSImage,
    NSImageSymbolConfiguration,
    NSMakeRect,
    NSSlider,
    NSTrackingActiveAlways,
    NSTrackingArea,
    NSTrackingInVisibleRect,
    NSTrackingMouseEnteredAndExited,
    NSView,
)

WHITE = (255, 255, 255)
TIP = 17


def color(rgb, alpha=1.0):
    return NSColor.colorWithSRGBRed_green_blue_alpha_(*(v / 255 for v in rgb), alpha)


def rounded(x, y, w, h, r):
    return NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(NSMakeRect(x, y, w, h), r, r)


def circle(x, y, radius):
    return NSBezierPath.bezierPathWithOvalInRect_(NSMakeRect(x - radius, y - radius, 2 * radius, 2 * radius))


def paint(path, fill):
    fill.setFill()
    path.fill()


def stroke(path, ink, width=1):
    ink.setStroke()
    path.setLineWidth_(width)
    path.stroke()


def gradient(*colors):
    return NSGradient.alloc().initWithColors_(colors)


def radial(cx, cy, radius, *colors):
    gradient(*colors).drawFromCenter_radius_toCenter_radius_options_((cx, cy), 0, (cx, cy), radius, 0)


def polygon(points):
    path = NSBezierPath.bezierPath()
    path.moveToPoint_(points[0])
    for p in points[1:]:
        path.lineToPoint_(p)
    path.closePath()
    return path


def symbol(name, tint=WHITE):
    image = NSImage.imageWithSystemSymbolName_accessibilityDescription_(name, None)
    if image:
        cfg = NSImageSymbolConfiguration.configurationWithPointSize_weight_(22, 0.1)
        cfg = cfg.configurationByApplyingConfiguration_(
            NSImageSymbolConfiguration.configurationWithPaletteColors_([color(tint)])
        )
        return image.imageWithSymbolConfiguration_(cfg)
    return None


def draw_symbol(image, cx, cy, size):
    if image:
        w, h = image.size()
        scale = size / max(w, h)
        w, h = w * scale, h * scale
        image.drawInRect_fromRect_operation_fraction_respectFlipped_hints_(
            NSMakeRect(cx - w / 2, cy - h / 2, w, h),
            NSMakeRect(0, 0, 0, 0),
            NSCompositingOperationSourceOver,
            1,
            True,
            None,
        )


class PanelBackground(NSView):
    tip_x = 214

    def isFlipped(self):
        return True

    def drawRect_(self, rect):
        w, h = self.bounds().size
        x = self.tip_x
        body = rounded(1, TIP, w - 2, h - TIP - 1, 20)
        arrow = NSBezierPath.bezierPath()
        arrow.moveToPoint_((x - 20, TIP + 1))
        arrow.curveToPoint_controlPoint1_controlPoint2_((x, 1), (x - 8, TIP + 1), (x - 7, 13))
        arrow.curveToPoint_controlPoint1_controlPoint2_((x + 20, TIP + 1), (x + 7, 13), (x + 8, TIP + 1))
        gradient(color((44, 45, 61)), color((17, 19, 31)), color((9, 13, 25))).drawInBezierPath_angle_(
            body, 80
        )
        stroke(body, color(WHITE, 0.28), 1.25)
        paint(arrow, color((43, 44, 59)))
        stroke(arrow, color(WHITE, 0.28), 1.25)
        rack = rounded(9, TIP + 308, w - 18, h - TIP - 318, 21)
        gradient(color((27, 27, 42)), color((14, 17, 27))).drawInBezierPath_angle_(rack, 90)
        stroke(rack, color(WHITE, 0.13))


class PortraitStage(NSView):
    """The globe and selected puppet share one continuous backdrop."""

    def initWithFrame_(self, frame):
        self = objc.super(PortraitStage, self).initWithFrame_(frame)
        if self is None:
            return None
        self.backdrop = NSImage.alloc().initWithContentsOfFile_(str(Path(__file__).with_name("stage.png")))
        self.portrait = None
        self.blended = None
        self.picking = False
        return self

    @objc.python_method
    def set_portrait(self, portrait):
        if portrait is self.portrait:
            return
        self.portrait = portrait
        self.blended = None
        if portrait:
            # Mask only the portrait's left edge. Keep the face and clothing
            # in their original colors, independent of the small swatch tint.
            size = portrait.size()
            self.blended = NSImage.alloc().initWithSize_(size)
            self.blended.lockFocus()
            try:
                portrait.drawInRect_(NSMakeRect(0, 0, *size))
                NSGraphicsContext.currentContext().setCompositingOperation_(
                    NSCompositingOperationDestinationIn
                )
                gradient(color(WHITE, 0), color(WHITE)).drawFromPoint_toPoint_options_(
                    (0, 0), (size.width * 0.29, 0), 2
                )
            finally:
                self.blended.unlockFocus()
        self.setNeedsDisplay_(True)

    def drawRect_(self, _rect):
        w, h = self.bounds().size
        stage = rounded(0.5, 0.5, w - 1, h - 1, 20)
        NSGraphicsContext.saveGraphicsState()
        stage.addClip()
        if self.backdrop:
            self.backdrop.drawInRect_(self.bounds())
        if self.blended and not self.picking:
            side = h + 12
            self.blended.drawInRect_(NSMakeRect(w - side, h - side, side, side))
        NSGraphicsContext.restoreGraphicsState()
        stroke(stage, color(WHITE, 0.12))


class FlatButton(NSButton):
    """Draw our own fills to avoid the standard glass bezel on colored swatches."""

    def initWithFrame_(self, frame):
        self = objc.super(FlatButton, self).initWithFrame_(frame)
        if self is None:
            return None
        self.setBordered_(False)
        self.setTitle_("")
        self.setWantsLayer_(True)
        self.fill = color(WHITE, 0.07)
        self.radius = 10
        self.icon = None
        self.icon_size = 19
        self.active = False
        self.outline = True
        self.active_outline = WHITE
        return self

    def acceptsFirstMouse_(self, _event):
        return True

    @objc.python_method
    def set_active(self, active, glow=(157, 77, 255)):
        self.active = active
        layer = self.layer()
        layer.setShadowColor_(color(glow).CGColor())
        layer.setShadowOpacity_(0.65 if active else 0)
        layer.setShadowRadius_(9)
        layer.setShadowOffset_((0, 0))
        self.setNeedsDisplay_(True)

    def drawRect_(self, _rect):
        w, h = self.bounds().size
        path = rounded(0.75, 0.75, w - 1.5, h - 1.5, self.radius)
        if self.fill:
            paint(path, self.fill)
            gradient(color(WHITE, 0.07), color(WHITE, 0)).drawInBezierPath_angle_(path, 60)
        if self.cell().isHighlighted():
            paint(path, color((0, 0, 0), 0.25))
        if self.outline:
            stroke(
                path,
                color(self.active_outline) if self.active else color(WHITE, 0.14),
                1.7 if self.active else 1,
            )
        self._draw_content(w, h)

    @objc.python_method
    def _draw_content(self, w, h):
        title = self.attributedTitle()
        stacked = self.icon and title.length()
        if self.icon:
            self._draw_icon(self.icon, w / 2, h * 0.34 if stacked else h / 2, self.icon_size)
        if title.length():
            th = title.size().height
            y = (h - th) / 2 + (10 if stacked else 0)
            title.drawInRect_(NSMakeRect(0, y, w, th))

    @objc.python_method
    def _draw_icon(self, image, cx, cy, size):
        draw_symbol(image, cx, cy, size)


class ConnectButton(FlatButton):
    indicator = None

    @objc.python_method
    def _draw_content(self, w, h):
        title = self.attributedTitle()
        tw, th = title.size()
        size = 8 if self.indicator else 17
        left = (w - tw - size - 7) / 2
        cx = left + size / 2
        if self.indicator:
            radial(cx, h / 2, 10, color(self.indicator, 0.55), color(self.indicator, 0))
            paint(circle(cx, h / 2, size / 2), color(self.indicator))
        else:
            draw_symbol(self.icon, cx, h / 2, size)
        title.drawAtPoint_((left + size + 7, (h - th) / 2))


class PortraitButton(FlatButton):
    """Tint each portrait while preserving the original light and shadow."""

    @objc.python_method
    def set_portrait(self, filename, rgb):
        path = Path(__file__).parent / "portraits" / filename
        self.portrait = NSImage.alloc().initWithContentsOfFile_(str(path))
        self.fill = None
        self.tint = rgb
        self.setNeedsDisplay_(True)

    def drawRect_(self, rect):
        w, h = self.bounds().size
        path = rounded(0.75, 0.75, w - 1.5, h - 1.5, self.radius)
        paint(path, color(self.tint))
        if self.portrait:
            NSGraphicsContext.saveGraphicsState()
            path.addClip()
            self.portrait.drawInRect_(self.bounds())
            NSGraphicsContext.currentContext().setCompositingOperation_(NSCompositingOperationColor)
            paint(path, color(self.tint, 0.78))
            NSGraphicsContext.restoreGraphicsState()
            gradient(color(self.tint, 0.05), color(self.tint, 0.45)).drawInBezierPath_angle_(path, 90)
            stroke(path, color(self.tint, 0.95), 1.5)
        objc.super(PortraitButton, self).drawRect_(rect)


class EffectButton(FlatButton):
    @objc.python_method
    def _draw_icon(self, image, cx, cy, size):
        if self.preview_rgb is not None:
            # Replace the glyph with a small lamp. Its center uses the same RGB
            # and brightness as the simulated globe, including dark phases.
            rgb = self.preview_rgb
            cy -= 2
            lamp = circle(cx, cy, 9)
            paint(lamp, color(rgb))
            stroke(lamp, color(WHITE, 0.55))
            radial(cx - 4, cy - 5, 5, color(WHITE, 0.6), color(WHITE, 0))
            ring = rounded(cx - 8, cy + 9, 16, 3, 1.5)
            paint(ring, color(rgb))
            stroke(ring, color(WHITE, 0.4), 0.7)
        elif self.effect == "Breath":
            wave = NSBezierPath.bezierPath()
            wave.moveToPoint_((cx - 10, cy))
            wave.curveToPoint_controlPoint1_controlPoint2_((cx, cy), (cx - 6, cy), (cx - 6, cy - 9))
            wave.curveToPoint_controlPoint1_controlPoint2_((cx + 10, cy), (cx + 6, cy + 9), (cx + 6, cy))
            stroke(wave, color(self.tint_rgb), 1.6)
        elif self.effect == "Color Cycle":
            for n in range(24):
                arc = NSBezierPath.bezierPath()
                arc.appendBezierPathWithArcWithCenter_radius_startAngle_endAngle_(
                    (cx, cy), 8.5, 15 * n, 15 * (n + 1) + 2
                )
                stroke(arc, color(hue_rgb(n / 24)), 4)
        else:
            draw_symbol(image, cx, cy, size)

    def initWithFrame_(self, frame):
        self = objc.super(EffectButton, self).initWithFrame_(frame)
        if self is None:
            return None
        self.effect = None
        self.tint_rgb = WHITE
        self.active_outline = (185, 123, 255)
        self.preview_rgb = None
        tracking = NSTrackingArea.alloc().initWithRect_options_owner_userInfo_(
            self.bounds(),
            NSTrackingMouseEnteredAndExited | NSTrackingActiveAlways | NSTrackingInVisibleRect,
            self,
            None,
        )
        self.addTrackingArea_(tracking)
        return self

    def drawRect_(self, rect):
        w, h = self.bounds().size
        path = rounded(1, 1, w - 2, h - 2, self.radius)
        if self.active:
            gradient(color((102, 57, 175)), color((44, 25, 88))).drawInBezierPath_angle_(path, 90)
            stroke(path, color((187, 122, 255)), 1.8)
        if self.preview_rgb is not None:
            # Keep the caption readable even during a white flash.
            rgb = self.preview_rgb
            gradient(
                color(rgb, 0.92), color(rgb, 0.54), color((8, 8, 14), 0.96), color((8, 8, 14), 0.98)
            ).drawInBezierPath_angle_(path, 90)
            stroke(path, color(WHITE, 0.65), 1.5)
        objc.super(EffectButton, self).drawRect_(rect)

    def mouseEntered_(self, _event):
        self.target().begin_preview(self.effect)

    def mouseExited_(self, _event):
        self.target().end_preview(self.effect)


class BrightnessSlider(NSSlider):
    def acceptsFirstMouse_(self, _event):
        return True

    def drawRect_(self, _rect):
        w, h = self.bounds().size
        knob = self.cell().knobRectFlipped_(self.isFlipped())
        track = rounded(w / 2 - 4.5, 5, 9, h - 10, 4.5)
        gradient(color((232, 232, 240)), color((88, 88, 98))).drawInBezierPath_angle_(track, 90)
        paint(circle(w / 2, knob.origin.y + knob.size.height / 2, 8.5), color(WHITE))


def hue_rgb(hue):
    return tuple(round(v * 255) for v in colorsys.hsv_to_rgb(hue, 1, 1))


# The wheel runs counter-clockwise from red, just right of twelve o'clock.
RED_ANGLE = math.radians(68)


class ColorButton(FlatButton):
    """Small hue ring that opens the full picker only when needed."""

    rgb = WHITE

    def drawRect_(self, rect):
        objc.super(ColorButton, self).drawRect_(rect)
        cx = self.bounds().size.width / 2
        for i in range(48):
            arc = NSBezierPath.bezierPath()
            arc.appendBezierPathWithArcWithCenter_radius_startAngle_endAngle_(
                (cx, cx), cx - 4, i * 7.5, (i + 1) * 7.5 + 2
            )
            stroke(arc, color(hue_rgb((1 - (i * 7.5 + 68) / 360) % 1)), 4)
        paint(circle(cx, cx, cx - 8), color(self.rgb))


class ColorWheel(NSView):
    """Update the local swatch while dragging and apply a single pick on release."""

    rgb = (154, 108, 255)
    dragging = False
    wheel = None

    def acceptsFirstMouse_(self, _event):
        return True

    @objc.python_method
    def _track(self, event):
        p = self.convertPoint_fromView_(event.locationInWindow(), None)
        c = self.bounds().size.width / 2
        dx, dy = p.x - c, p.y - c
        if math.hypot(dx, dy) > c * 0.5:
            self.rgb = hue_rgb(((math.atan2(dy, dx) - RED_ANGLE) / math.tau) % 1)
            self.setNeedsDisplay_(True)
            self.panel.show_pick(self.rgb)

    def mouseDown_(self, event):
        self.dragging = True
        self._track(event)

    def mouseDragged_(self, event):
        self._track(event)

    def mouseUp_(self, event):
        self._track(event)
        self.dragging = False
        self.panel.pick_color(self.rgb)

    @objc.python_method
    def _draw_wheel(self, c):
        image = NSImage.alloc().initWithSize_(self.bounds().size)
        image.lockFocus()
        path = circle(c, c, c - 4)
        path.appendBezierPath_(circle(c, c, c - 22))
        path.setWindingRule_(NSEvenOddWindingRule)
        path.addClip()
        for i in range(360):
            a = RED_ANGLE + math.radians(i)
            b = a + math.radians(3)
            wedge = polygon(
                [
                    (c, c),
                    (c + c * math.cos(a), c + c * math.sin(a)),
                    (c + c * math.cos(b), c + c * math.sin(b)),
                ]
            )
            paint(wedge, color(hue_rgb(i / 360)))
        image.unlockFocus()
        return image

    def drawRect_(self, _rect):
        c = self.bounds().size.width / 2
        if not self.wheel:
            self.wheel = self._draw_wheel(c)
        paint(circle(c, c, c - 4), color((14, 11, 28), 0.82))
        self.wheel.drawInRect_(self.bounds())
        paint(circle(c, c, 27), color(self.rgb))
        hue, saturation, _ = colorsys.rgb_to_hsv(*self.rgb)
        if saturation > 0.2:
            angle = RED_ANGLE + hue * math.tau
            thumb = circle(c + (c - 13) * math.cos(angle), c + (c - 13) * math.sin(angle), 10.5)
            paint(thumb, color(self.rgb))
            stroke(thumb, color(WHITE), 2.5)


class WandView(NSView):
    """A glass globe with a live color core and a dark metallic grip."""

    rgb = (154, 108, 255)
    glow = 1.0

    @objc.python_method
    def set_state(self, rgb, glow):
        if (rgb, glow) != (self.rgb, self.glow):
            self.rgb = rgb
            self.glow = glow
            self.setNeedsDisplay_(True)

    def drawRect_(self, _rect):
        cx, cy = self.bounds().size.width / 2, 98
        rgb = tuple(round(v * self.glow) for v in self.rgb)
        NSGraphicsContext.saveGraphicsState()
        NSBezierPath.bezierPathWithRect_(self.bounds()).addClip()
        radial(cx, cy, 95, color(rgb, 0.95), color(rgb, 0.85), color(rgb, 0.35), color(rgb, 0))
        globe = circle(cx, cy, 55)
        radial(
            cx,
            cy,
            55,
            color(rgb, 0.95),
            color(rgb),
            color(rgb, 0.93),
            color((30, 14, 28), 0.45),
            color((26, 18, 24), 0.42),
            color(WHITE, 0.46),
        )
        stroke(globe, color(WHITE, 0.35), 1.2)
        stroke(circle(cx, cy, 46), color(WHITE, 0.25))
        radial(cx - 24, cy + 27, 19, color(WHITE, 0.85), color(WHITE, 0.22), color(WHITE, 0.0))
        radial(cx, cy - 46, 26, color(rgb, 0.9), color(rgb, 0.0))
        grip = gradient(color((9, 7, 10)), color((61, 49, 53)), color((24, 20, 24)), color((5, 5, 8)))
        grip.drawInBezierPath_angle_(rounded(cx - 16, -4, 32, 54, 4), 0)
        collar = polygon([(cx - 18, 37), (cx - 25, 53), (cx + 25, 53), (cx + 18, 37)])
        grip.drawInBezierPath_angle_(collar, 0)
        stroke(collar, color((5, 4, 6), 0.7))
        # The verified V4 command drives both light sources with the same RGB.
        # Keep the lower ring visible against the dark collar, even on a fade.
        radial(cx, 50, 37, color(rgb, 0.75), color(rgb, 0))
        band = rounded(cx - 25, 46, 50, 8, 4)
        paint(band, color(rgb))
        gradient(color((0, 0, 0), 0.58), color(WHITE, 0.06), color((0, 0, 0), 0.58)).drawInBezierPath_angle_(
            band, 0
        )
        # Specular reflections fade out with the LEDs.
        intensity = max(rgb) / 255
        highlight = rounded(cx - 22, 50, 44, 2.5, 1.25)
        gradient(color(WHITE, 0), color(WHITE, 0.62 * intensity), color(WHITE, 0)).drawInBezierPath_angle_(
            highlight, 0
        )
        stroke(band, color(WHITE, 0.15 + 0.4 * intensity), 0.8)
        NSGraphicsContext.restoreGraphicsState()
