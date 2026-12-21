"""App-driven effect step generators.

The V4 wand's firmware-effect registers are guarded (blind writes crash the
firmware — see tasks/2026-06-03-effects-menu-design.md), so all effects are
driven by the app over the verified color+commit path. Each effect is an
infinite generator of steps:

    (rgb, transition, delay_s)

`transition` is the wand's fade byte (10ms units, 0 = hard cut); `delay_s` is
how long the controller sleeps before the next step. Pure functions — the
controller's effect task does the I/O.
"""

from __future__ import annotations

import colorsys
import random
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Callable

RGB = tuple[int, int, int]
Step = tuple[RGB, int, float]

OFF: RGB = (0, 0, 0)


@dataclass(frozen=True)
class Fade:
    """One V4 color transition, shared by hover and live playback displays."""

    start: RGB
    target: RGB
    begin: float
    transition: int

    def at(self, now: float) -> RGB:
        elapsed = max(0.0, now - self.begin)
        if elapsed >= self.transition / 100:
            return self.target
        fraction = elapsed * 100 / self.transition
        return tuple(round(x + (y - x) * fraction) for x, y in zip(self.start, self.target))


def _intensity(rgb: RGB, level: float) -> RGB:
    return tuple(round(channel * level) for channel in rgb)


def _hsv(h: float, s: float = 1.0, v: float = 1.0) -> RGB:
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return (round(r * 255), round(g * 255), round(b * 255))


def blink(rgb: RGB) -> Iterator[Step]:
    """Hard on/off, 0.6s per phase."""
    while True:
        yield (rgb, 0, 0.6)
        yield (OFF, 0, 0.6)


def breath(rgb: RGB) -> Iterator[Step]:
    """Slow fade in/out. transition=120 → 1.2s fade; sleep slightly longer so
    the fade completes before the opposite one starts."""
    while True:
        yield (rgb, 120, 1.3)
        yield (OFF, 120, 1.3)


def pulse(rgb: RGB) -> Iterator[Step]:
    """A double heartbeat with a weaker echo and a long tail."""
    while True:
        yield (rgb, 7, 0.14)
        yield (_intensity(rgb, 0.25), 12, 0.17)
        yield (_intensity(rgb, 0.82), 8, 0.13)
        yield (_intensity(rgb, 0.08), 44, 0.73)


def strobe(rgb: RGB) -> Iterator[Step]:
    """Rapid hard on/off flashing, 150ms per phase."""
    while True:
        yield (rgb, 0, 0.15)
        yield (OFF, 0, 0.15)


def duo_fade(rgb_a: RGB, rgb_b: RGB) -> Iterator[Step]:
    """Smooth gradient back and forth between two colors (1s fades)."""
    while True:
        yield (rgb_a, 100, 1.1)
        yield (rgb_b, 100, 1.1)


def cycle(steps: int = 24) -> Iterator[Step]:
    """Walk the hue wheel in `steps` increments, fading 0.5s per step
    (~12s per revolution at the default)."""
    wheel = [_hsv(i / steps) for i in range(steps)]
    while True:
        for rgb in wheel:
            yield (rgb, 50, 0.5)


def candle() -> Iterator[Step]:
    """Dancing gold flame with a deeper orange dip between gusts."""
    while True:
        for _ in range(random.randint(4, 8)):
            warmth = random.uniform(0.066, 0.12)
            yield (_hsv(warmth, 1.0, random.uniform(0.68, 1)), 9, random.uniform(0.12, 0.26))
        yield ((112, 28, 0), 19, 0.24)
        yield ((255, 156, 12), 8, 0.20)


def flicker(rgb: RGB) -> Iterator[Step]:
    """Follow Candle's brightness, dips and timing while holding the chosen hue."""
    for flame, transition, delay in candle():
        yield (_intensity(rgb, max(flame) / 255), transition, delay)


# The classic seven, in order.
ROYGBIV: list[RGB] = [
    (255, 0, 0),      # red
    (255, 80, 0),     # orange
    (255, 210, 0),    # yellow
    (0, 255, 0),      # green
    (0, 0, 255),      # blue
    (75, 0, 130),     # indigo
    (160, 0, 255),    # violet
]


def rainbow() -> Iterator[Step]:
    """ROYGBIV in order — a deliberate march: 0.8s fade into each color, then
    hold it, ~2s per color (≈14s per full rainbow)."""
    while True:
        for rgb in ROYGBIV:
            yield (rgb, 80, 2.0)


def glow_cycle(steps: int = 12) -> Iterator[Step]:
    """Breathe brightness through the hue wheel: swell up bright in a color,
    dim low in the SAME color (1.3s hardware fades each way), then advance to
    the next hue while dim so the color change is hidden in the dark."""
    while True:
        for i in range(steps):
            yield (_hsv(i / steps, 1.0, 1.0), 130, 1.4)   # swell up
            yield (_hsv(i / steps, 1.0, 0.10), 130, 1.4)  # dim down, same hue


# Theme palettes (whole-globe — the V4 exposes no per-zone control over BLE).
JUNGLE_COLORS: list[RGB] = [
    (10, 120, 25),    # deep canopy
    (40, 200, 30),    # leaf green
    (120, 220, 40),   # sunlit lime
    (0, 160, 90),     # fern
    (210, 160, 20),   # golden sunlight
    (255, 120, 0),    # tropical flower
    (0, 140, 120),    # rainforest teal
]

ICE_COLORS: list[RGB] = [
    (160, 220, 255),  # pale ice blue
    (90, 170, 255),   # glacier blue
    (0, 200, 255),    # cyan
    (200, 235, 255),  # frost
    (60, 100, 220),   # deep cold blue
    (255, 255, 255),  # sparkle white
]


def jungle() -> Iterator[Step]:
    """Long green canopy fades punctuated by two flashes of sunlight."""
    while True:
        for i in (0, 3, 6, 1, 2):
            yield (JUNGLE_COLORS[i], 115, 1.25)
        yield (JUNGLE_COLORS[4], 12, 0.23)
        yield (JUNGLE_COLORS[1], 24, 0.35)
        yield (JUNGLE_COLORS[5], 15, 0.27)


def ice() -> Iterator[Step]:
    """Build from deep blue into frost, then sparkle and recede."""
    while True:
        for i, fade, delay in [(4, 80, 0.9), (2, 65, 0.72), (0, 55, 0.65),
                               (5, 0, 0.18), (1, 19, 0.32), (3, 8, 0.22), (1, 95, 1.2)]:
            yield (ICE_COLORS[i], fade, delay)


def aurora() -> Iterator[Step]:
    """Waves of mint, teal and violet that rise out of a dark blue base."""
    while True:
        yield ((0, 246, 154), 145, 1.55)
        yield ((0, 86, 133), 105, 1.1)
        yield ((86, 20, 243), 155, 1.65)
        yield ((220, 60, 255), 85, 0.95)
        yield ((19, 6, 70), 145, 1.55)
        yield ((0, 180, 196), 95, 1.0)


def party() -> Iterator[Step]:
    """Syncopated saturated jumps, with a smooth sweep on the fourth beat."""
    hue = random.random()
    while True:
        for transition, delay in [(0, 0.36), (0, 0.18), (0, 0.18), (32, 0.48)]:
            hue = (hue + random.uniform(0.22, 0.58)) % 1.0
            yield (_hsv(hue), transition, delay)


@dataclass(frozen=True)
class Effect:
    steps: Callable[..., Iterator[Step]]
    arity: int  # how many colors the effect takes (0, 1, or 2)


# Stable controller and remote names. The Mac panel chooses its own subset and order.
EFFECTS: dict[str, Effect] = {
    "Blink": Effect(blink, arity=1),
    "Breath": Effect(breath, arity=1),
    "Strobe": Effect(strobe, arity=1),
    "Duo Fade": Effect(duo_fade, arity=2),
    "Color Cycle": Effect(cycle, arity=0),
    "Rainbow": Effect(rainbow, arity=0),
    "Glow Cycle": Effect(glow_cycle, arity=0),
    "Candle": Effect(candle, arity=0),
    "Party": Effect(party, arity=0),
    "Jungle": Effect(jungle, arity=0),
    "Ice": Effect(ice, arity=0),
    "Pulse": Effect(pulse, arity=1),
    "Flicker": Effect(flicker, arity=1),
    "Aurora": Effect(aurora, arity=0),
}
