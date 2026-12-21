"""Local simulations for the Mac panel. No controller or Bluetooth calls."""

from __future__ import annotations

from .effects import EFFECTS, RGB, Fade


class Preview:
    """Play an independent effect generator, simulating the wand's hardware fades."""

    def __init__(self, label: str, colors: tuple[RGB, ...], now: float):
        self.label = label
        if label == "Solid":
            self.fade = Fade(colors[0], colors[0], now, 0)
            self.end = float("inf")
            return
        self.steps = EFFECTS[label].steps(*colors)
        # Display the initial color immediately, then play the generator's fades.
        first, transition, delay = next(self.steps)
        self.fade = Fade(first, first, now, 0)
        self.end = now + (min(delay, 0.15) if transition else self._duration(delay))

    def _duration(self, delay: float) -> float:
        # Slow down the strobe on screen to avoid rapid flashing.
        return 0.35 if self.label == "Strobe" else delay

    def color(self, now: float) -> RGB:
        while now >= self.end:
            target, transition, delay = next(self.steps)
            self.fade = Fade(self.fade.at(self.end), target, self.end, transition)
            self.end += self._duration(delay)
        return self.fade.at(now)
