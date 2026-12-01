"""OKLCH to sRGB conversion, so annotated-video colours can be derived from (and tested against) the frontend's CSS tokens."""
import math
import re
from pathlib import Path


def oklch_rgb(L: float, C: float, H: float) -> tuple[int, int, int]:
    a, b = C * math.cos(math.radians(H)), C * math.sin(math.radians(H))
    l_, m_, s_ = L + 0.3963377774 * a + 0.2158037573 * b, L - 0.1055613458 * a - 0.0638541728 * b, L - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l_ ** 3, m_ ** 3, s_ ** 3
    lin = (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
           -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)
    enc = lambda c: 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1 / 2.4)) - 0.055
    r, g, bl = (round(min(1.0, max(0.0, enc(max(c, 0.0)))) * 255) for c in lin)
    return r, g, bl


def css_token_rgb(css_file: str, name: str) -> tuple[int, int, int]:
    """Read `--color-<name>: oklch(L C H);` from a CSS file."""
    m = re.search(rf"--color-{name}:\s*oklch\(([\d.]+)\s+([\d.]+)\s+([\d.]+)\)", Path(css_file).read_text())
    if not m:
        raise KeyError(name)
    return oklch_rgb(*(float(x) for x in m.groups()))
