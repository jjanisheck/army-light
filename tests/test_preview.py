"""Effect previews run without AppKit, Bluetooth, or a controller."""

import pytest

from army_light.effects import EFFECTS, OFF
from army_light.preview import Preview

RED = (240, 0, 0)
BLUE = (0, 0, 240)


@pytest.mark.parametrize("label", EFFECTS)
def test_every_preview_can_skip_frames(label):
    colors = (RED, BLUE)[:EFFECTS[label].arity]
    preview = Preview(label, colors, 10)
    for now in (10, 10.25, 11.5, 33):
        rgb = preview.color(now)
        assert len(rgb) == 3
        assert all(0 <= channel <= 255 for channel in rgb)


def test_solid_stays_at_the_selected_color():
    preview = Preview("Solid", (BLUE,), 0)
    assert preview.color(100) == BLUE


def test_duo_fade_uses_both_picks_and_interpolates_the_fade():
    preview = Preview("Duo Fade", (RED, BLUE), 0)
    assert preview.color(0) == RED
    assert preview.color(0.65) == (120, 0, 120)
    assert preview.color(1.2) == BLUE
    assert preview.color(2.3) == RED


def test_blink_cuts_and_strobe_is_slowed_only_in_the_preview():
    blink = Preview("Blink", (RED,), 0)
    assert blink.color(0.59) == RED
    assert blink.color(0.6) == OFF
    assert next(EFFECTS["Strobe"].steps(RED))[2] == 0.15
    strobe = Preview("Strobe", (RED,), 0)
    assert strobe.color(0.25) == RED
    assert strobe.color(0.4) == OFF
