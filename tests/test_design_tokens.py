"""The frontend's CSS tokens are the single source of truth for colour; backend annotation colours must stay in sync with them."""
from pathlib import Path

from routevision.colors import css_token_rgb, oklch_rgb
from routevision.viz import RECEIVER_BGR, TEAM_BGR

CSS = str(Path(__file__).resolve().parents[1] / "frontend/src/index.css")
bgr = lambda rgb: (rgb[2], rgb[1], rgb[0])


def test_annotation_colours_match_frontend_tokens():
    assert TEAM_BGR[0] == bgr(css_token_rgb(CSS, "teamA")) and TEAM_BGR[1] == bgr(css_token_rgb(CSS, "teamB"))
    assert TEAM_BGR[-1] == bgr(css_token_rgb(CSS, "dim")) and RECEIVER_BGR == bgr(css_token_rgb(CSS, "route"))


def test_oklch_converter_known_values():
    assert oklch_rgb(1, 0, 0) == (255, 255, 255) and oklch_rgb(0, 0, 0) == (0, 0, 0)


def test_palette_has_no_blue_or_purple_chrome_and_keeps_corner_radii_small():
    css = Path(CSS).read_text()
    for name in ("bg", "side", "panel", "raised", "line", "fg", "mute", "dim", "accent"):
        r, g, b = css_token_rgb(CSS, name)
        assert not (b > r + 30 and b > g + 30), f"--color-{name} reads blue"          # no blue/purple UI chrome
    assert "--radius-sm: 4px" in css and "--radius-md: 6px" in css


def test_text_tokens_meet_wcag_aa_on_panel():
    def lum(rgb):
        f = lambda c: c / 255 / 12.92 if c / 255 <= 0.03928 else ((c / 255 + 0.055) / 1.055) ** 2.4
        return 0.2126 * f(rgb[0]) + 0.7152 * f(rgb[1]) + 0.0722 * f(rgb[2])
    panel = lum(css_token_rgb(CSS, "panel"))
    for name in ("fg", "mute", "dim", "accent", "warn", "bad", "ok"):
        l = lum(css_token_rgb(CSS, name))
        assert (l + 0.05) / (panel + 0.05) >= 4.5, name
