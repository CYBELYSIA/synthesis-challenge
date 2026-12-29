"""Generate the static 1200x630 OpenGraph / Twitter social preview card (og-image.png).

Uses only numpy and the Python standard library so `site/build.py` runs under
`uv sync --frozen --no-dev` without committing a binary image to git.
"""

import math
import re
import struct
import zlib

import numpy as np

WIDTH = 1200
HEIGHT = 630

# Clean geometric stroke glyphs on a (0..1, 0..1) unit cell (y=0 top, y=1 bottom).
_GLYPHS = {
    "A": [((0.0, 1.0), (0.5, 0.0), (1.0, 1.0)), ((0.18, 0.66), (0.82, 0.66))],
    "B": [((0.0, 0.0), (0.0, 1.0), (0.72, 1.0), (0.95, 0.86), (0.95, 0.64), (0.72, 0.50), (0.0, 0.50)),
          ((0.0, 0.0), (0.66, 0.0), (0.88, 0.13), (0.88, 0.37), (0.66, 0.50))],
    "C": [((0.95, 0.18), (0.76, 0.0), (0.28, 0.0), (0.05, 0.22), (0.05, 0.78), (0.28, 1.0), (0.76, 1.0), (0.95, 0.82))],
    "D": [((0.0, 0.0), (0.0, 1.0), (0.58, 1.0), (0.92, 0.78), (0.92, 0.22), (0.58, 0.0), (0.0, 0.0))],
    "E": [((0.92, 0.0), (0.0, 0.0), (0.0, 1.0), (0.92, 1.0)), ((0.0, 0.50), (0.76, 0.50))],
    "F": [((0.92, 0.0), (0.0, 0.0), (0.0, 1.0)), ((0.0, 0.50), (0.74, 0.50))],
    "G": [((0.94, 0.18), (0.74, 0.0), (0.26, 0.0), (0.05, 0.22), (0.05, 0.78), (0.26, 1.0), (0.78, 1.0), (0.95, 0.80),
           (0.95, 0.52), (0.54, 0.52))],
    "H": [((0.0, 0.0), (0.0, 1.0)), ((1.0, 0.0), (1.0, 1.0)), ((0.0, 0.50), (1.0, 0.50))],
    "I": [((0.18, 0.0), (0.82, 0.0)), ((0.50, 0.0), (0.50, 1.0)), ((0.18, 1.0), (0.82, 1.0))],
    "J": [((0.20, 0.0), (0.92, 0.0)), ((0.72, 0.0), (0.72, 0.78), (0.52, 1.0), (0.22, 1.0), (0.04, 0.82))],
    "K": [((0.0, 0.0), (0.0, 1.0)), ((0.95, 0.0), (0.0, 0.56)), ((0.30, 0.39), (0.98, 1.0))],
    "L": [((0.0, 0.0), (0.0, 1.0), (0.92, 1.0))],
    "M": [((0.0, 1.0), (0.0, 0.0), (0.50, 0.58), (1.0, 0.0), (1.0, 1.0))],
    "N": [((0.0, 1.0), (0.0, 0.0), (1.0, 1.0), (1.0, 0.0))],
    "O": [((0.26, 0.0), (0.74, 0.0), (0.96, 0.22), (0.96, 0.78), (0.74, 1.0), (0.26, 1.0), (0.04, 0.78),
           (0.04, 0.22), (0.26, 0.0))],
    "P": [((0.0, 1.0), (0.0, 0.0), (0.68, 0.0), (0.94, 0.16), (0.94, 0.40), (0.68, 0.56), (0.0, 0.56))],
    "Q": [((0.26, 0.0), (0.74, 0.0), (0.96, 0.22), (0.96, 0.78), (0.74, 1.0), (0.26, 1.0), (0.04, 0.78),
           (0.04, 0.22), (0.26, 0.0)), ((0.64, 0.72), (1.02, 1.04))],
    "R": [((0.0, 1.0), (0.0, 0.0), (0.68, 0.0), (0.94, 0.16), (0.94, 0.40), (0.68, 0.54), (0.0, 0.54)),
          ((0.52, 0.54), (0.96, 1.0))],
    "S": [((0.92, 0.16), (0.74, 0.0), (0.24, 0.0), (0.06, 0.16), (0.06, 0.34), (0.24, 0.48), (0.76, 0.54),
           (0.95, 0.68), (0.95, 0.84), (0.74, 1.0), (0.22, 1.0), (0.04, 0.84))],
    "T": [((0.0, 0.0), (1.0, 0.0)), ((0.50, 0.0), (0.50, 1.0))],
    "U": [((0.04, 0.0), (0.04, 0.78), (0.26, 1.0), (0.74, 1.0), (0.96, 0.78), (0.96, 0.0))],
    "V": [((0.0, 0.0), (0.50, 1.0), (1.0, 0.0))],
    "W": [((0.0, 0.0), (0.22, 1.0), (0.50, 0.42), (0.78, 1.0), (1.0, 0.0))],
    "X": [((0.04, 0.0), (0.96, 1.0)), ((0.96, 0.0), (0.04, 1.0))],
    "Y": [((0.02, 0.0), (0.50, 0.50), (0.98, 0.0)), ((0.50, 0.50), (0.50, 1.0))],
    "Z": [((0.04, 0.0), (0.96, 0.0), (0.04, 1.0), (0.96, 1.0))],
    "0": [((0.26, 0.0), (0.74, 0.0), (0.94, 0.22), (0.94, 0.78), (0.74, 1.0), (0.26, 1.0), (0.06, 0.78),
           (0.06, 0.22), (0.26, 0.0)), ((0.22, 0.78), (0.78, 0.22))],
    "1": [((0.22, 0.18), (0.54, 0.0), (0.54, 1.0)), ((0.18, 1.0), (0.88, 1.0))],
    "2": [((0.08, 0.20), (0.28, 0.0), (0.74, 0.0), (0.94, 0.18), (0.94, 0.38), (0.06, 1.0), (0.96, 1.0))],
    "3": [((0.08, 0.14), (0.28, 0.0), (0.74, 0.0), (0.92, 0.16), (0.92, 0.36), (0.70, 0.48), (0.40, 0.48)),
          ((0.70, 0.48), (0.94, 0.62), (0.94, 0.84), (0.74, 1.0), (0.26, 1.0), (0.06, 0.86))],
    "4": [((0.70, 1.0), (0.70, 0.0), (0.04, 0.68), (0.96, 0.68))],
    "5": [((0.90, 0.0), (0.14, 0.0), (0.08, 0.44), (0.70, 0.42), (0.94, 0.60), (0.94, 0.84), (0.74, 1.0),
           (0.26, 1.0), (0.06, 0.86))],
    "6": [((0.86, 0.10), (0.66, 0.0), (0.30, 0.0), (0.06, 0.24), (0.06, 0.80), (0.26, 1.0), (0.74, 1.0),
           (0.94, 0.80), (0.94, 0.62), (0.74, 0.44), (0.26, 0.44), (0.06, 0.62))],
    "7": [((0.04, 0.0), (0.96, 0.0), (0.36, 1.0))],
    "8": [((0.26, 0.48), (0.08, 0.34), (0.08, 0.16), (0.28, 0.0), (0.72, 0.0), (0.92, 0.16), (0.92, 0.34),
           (0.74, 0.48), (0.26, 0.48), (0.06, 0.64), (0.06, 0.84), (0.26, 1.0), (0.74, 1.0), (0.94, 0.84),
           (0.94, 0.64), (0.74, 0.48))],
    "9": [((0.14, 0.90), (0.34, 1.0), (0.70, 1.0), (0.94, 0.76), (0.94, 0.20), (0.74, 0.0), (0.26, 0.0),
           (0.06, 0.20), (0.06, 0.38), (0.26, 0.56), (0.74, 0.56), (0.94, 0.38))],
    "-": [((0.12, 0.52), (0.88, 0.52))],
    "+": [((0.10, 0.52), (0.90, 0.52)), ((0.50, 0.16), (0.50, 0.88))],
    "=": [((0.10, 0.36), (0.90, 0.36)), ((0.10, 0.68), (0.90, 0.68))],
    ".": [((0.46, 0.94), (0.54, 0.94))],
    ":": [((0.48, 0.30), (0.52, 0.30)), ((0.48, 0.76), (0.52, 0.76))],
    "/": [((0.86, 0.0), (0.14, 1.0))],
    " ": [],
}


# The Unitary Foundation wordmark, as drawn by src/assets/svg/logo.svg in the source of the foundation's website,
# unitary.foundation
# (viewBox 295 x 69): a yellow block, then the black letters. Absolute M, H, V, L and Z commands only.
_UF_LOGO_SIZE = (295.0, 69.0)
_UF_LOGO_PATHS = (
    ("yellow", (
        "M197.618 0.5H0.166016V68.5H294.833V35.2556H197.618V0.5Z"
    )),
    ("black", (
        "M30.4623 32.9741H0.166992V2.67886H6.36507V27.0078H24.4959V2.67886H30.4623V32.9741ZM60.977 8.87694V32"
        ".9741H55.0106V14.8433H42.8462V32.9741H36.8798V8.87694H60.977ZM73.1668 1.11486V5.80686H67.2004V1.1148"
        "6H73.1668ZM67.2004 9.22449H73.1668V32.9741H67.2004V9.22449ZM85.329 14.8433V27.0078H97.4934V32.9741H7"
        "9.3626V0.999007H85.329V8.87694H97.4934V14.8433H85.329ZM127.959 8.81901V32.9162H103.63V18.4347H121.76"
        "1V14.4958H103.63V8.81901H127.959ZM121.761 27.5291V23.3584H109.828V27.5291H121.761ZM153.007 8.87694V2"
        "0.8097H146.809V14.8433H140.206V32.9741H134.008V8.87694H153.007ZM182.542 32.9741L172.463 42.9374H167."
        "771V39.0563L174.085 32.9741H158.445V8.87694H164.411V27.0078H176.576V8.87694H182.542V32.9741Z"
    )),
    ("black", (
        "M6.13336 44.4082V50.6062H30.2306V56.5726H6.13336V68.7371H0.166992V38.4418H30.2306V44.4082H6.13336ZM6"
        "1.2087 44.6399V68.7371H36.8798V44.6399H61.2087ZM55.0106 50.6062H43.0779V62.7707H55.0106V50.6062ZM91."
        "5239 68.7371H67.4267V44.6399H73.3931V62.7707H85.5575V44.6399H91.5239V68.7371ZM121.731 44.6399V68.737"
        "1H115.765V50.6062H103.601V68.7371H97.6342V44.6399H121.731ZM152.284 36.5882V68.7371H127.955V44.6399H1"
        "46.086V36.5882H152.284ZM146.086 62.7707V50.6062H133.921V62.7707H146.086ZM182.604 44.5819V68.6791H158"
        ".275V54.1977H176.406V50.2587H158.275V44.5819H182.604ZM176.406 63.292V59.1214H164.473V63.292H176.406Z"
        "M194.619 50.6062V62.7707H206.783V68.7371H188.653V36.7619H194.619V44.6399H206.783V50.6062H194.619ZM21"
        "8.887 36.8778V41.5698H212.92V36.8778H218.887ZM212.92 44.9874H218.887V68.7371H212.92V44.9874ZM249.411"
        " 44.6399V68.7371H225.083V44.6399H249.411ZM243.213 50.6062H231.281V62.7707H243.213V50.6062ZM279.727 4"
        "4.6399V68.7371H273.76V50.6062H261.596V68.7371H255.629V44.6399H279.727Z"
    )),
)


def _hex_rgb(code: str):
    code = code.lstrip("#")
    return np.array([int(code[0:2], 16), int(code[2:4], 16), int(code[4:6], 16)], dtype=np.float32)


def _blend(canvas, mask, color, alpha=1.0):
    a = np.clip(mask * alpha, 0.0, 1.0)[..., None]
    canvas[:] = canvas * (1.0 - a) + color[None, None, :] * a


def _draw_segment(canvas, x0, y0, x1, y1, radius, color, alpha=1.0, square=False):
    pad = int(math.ceil(radius + 2.0))
    xmin = max(0, int(math.floor(min(x0, x1))) - pad)
    xmax = min(canvas.shape[1], int(math.ceil(max(x0, x1))) + pad + 1)
    ymin = max(0, int(math.floor(min(y0, y1))) - pad)
    ymax = min(canvas.shape[0], int(math.ceil(max(y0, y1))) + pad + 1)
    if xmin >= xmax or ymin >= ymax:
        return
    xs = np.arange(xmin, xmax, dtype=np.float32)[None, :]
    ys = np.arange(ymin, ymax, dtype=np.float32)[:, None]
    dx, dy = x1 - x0, y1 - y0
    l2 = dx * dx + dy * dy
    # Square caps, as in the foundation's blocky lettering, on horizontal and vertical strokes only: on a slanted
    # stroke a square cap would stick out past the joint as a spike.
    if square and (abs(dx) < 1e-6 or abs(dy) < 1e-6):
        # The distance is the larger of the distance across the stroke and how far past an end the pixel lies.
        length = math.sqrt(l2) if l2 > 1e-6 else 0.0
        ux, uy = (dx / length, dy / length) if length else (1.0, 0.0)
        along = (xs - x0) * ux + (ys - y0) * uy
        across = np.abs(-(xs - x0) * uy + (ys - y0) * ux)
        past = np.maximum(np.maximum(-along, along - length), 0.0)
        dist = np.maximum(across, past)
    elif l2 < 1e-6:
        dist = np.hypot(xs - x0, ys - y0)
    else:
        t = np.clip(((xs - x0) * dx + (ys - y0) * dy) / l2, 0.0, 1.0)
        dist = np.hypot(xs - (x0 + t * dx), ys - (y0 + t * dy))
    cov = np.clip(radius + 0.75 - dist, 0.0, 1.5) / 1.5
    _blend(canvas[ymin:ymax, xmin:xmax], cov, color, alpha)


def _fill_rect(canvas, x, y, w, h, color, alpha=1.0):
    """Fill an axis-aligned rectangle with square corners, anti-aliased on fractional edges."""
    x0, x1 = max(0, int(math.floor(x))), min(canvas.shape[1], int(math.ceil(x + w)))
    y0, y1 = max(0, int(math.floor(y))), min(canvas.shape[0], int(math.ceil(y + h)))
    if x0 >= x1 or y0 >= y1:
        return
    ys = np.arange(y0, y1, dtype=np.float32)[:, None]
    xs = np.arange(x0, x1, dtype=np.float32)[None, :]
    cov_x = np.clip(np.minimum(xs + 1.0, x + w) - np.maximum(xs, x), 0.0, 1.0)
    cov_y = np.clip(np.minimum(ys + 1.0, y + h) - np.maximum(ys, y), 0.0, 1.0)
    _blend(canvas[y0:y1, x0:x1], cov_y * cov_x, color, alpha)


def _frame(canvas, x, y, w, h, width, color, alpha=1.0):
    """A square-cornered outline `width` pixels thick, drawn inside the rectangle."""
    _fill_rect(canvas, x, y, w, width, color, alpha)
    _fill_rect(canvas, x, y + h - width, w, width, color, alpha)
    _fill_rect(canvas, x, y + width, width, h - 2 * width, color, alpha)
    _fill_rect(canvas, x + w - width, y + width, width, h - 2 * width, color, alpha)


def _path_polygons(d):
    """The closed polygons of an SVG path that uses only absolute M, H, V, L and Z commands."""
    polys, cur, pos = [], [], (0.0, 0.0)
    for cmd, args in re.findall(r"([MHVLZ])([^MHVLZ]*)", d):
        nums = [float(v) for v in re.findall(r"-?\d*\.?\d+(?:e-?\d+)?", args)]
        if cmd == "M":
            if cur:
                polys.append(cur)
            pos = (nums[0], nums[1])
            cur = [pos]
            nums = nums[2:]
            cmd = "L"  # further pairs after M are line-tos
        if cmd == "L":
            for i in range(0, len(nums), 2):
                pos = (nums[i], nums[i + 1])
                cur.append(pos)
        elif cmd == "H":
            for v in nums:
                pos = (v, pos[1])
                cur.append(pos)
        elif cmd == "V":
            for v in nums:
                pos = (pos[0], v)
                cur.append(pos)
        elif cmd == "Z" and cur:
            polys.append(cur)
            pos, cur = cur[0], []
    if cur:
        polys.append(cur)
    return polys


def _fill_path(canvas, d, x, y, scale, color, alpha=1.0, samples=4):
    """Fill an M/H/V/L/Z path, even-odd, at (x, y) and `scale`, with `samples`^2 supersampling."""
    polys = [[(x + px * scale, y + py * scale) for px, py in poly] for poly in _path_polygons(d)]
    xs_all = [p[0] for poly in polys for p in poly]
    ys_all = [p[1] for poly in polys for p in poly]
    x0, x1 = max(0, int(math.floor(min(xs_all)))), min(canvas.shape[1], int(math.ceil(max(xs_all))) + 1)
    y0, y1 = max(0, int(math.floor(min(ys_all)))), min(canvas.shape[0], int(math.ceil(max(ys_all))) + 1)
    offs = (np.arange(samples, dtype=np.float64) + 0.5) / samples
    sx = (np.arange(x0, x1, dtype=np.float64)[:, None] + offs[None, :]).ravel()
    sy = (np.arange(y0, y1, dtype=np.float64)[:, None] + offs[None, :]).ravel()
    px, py = sx[None, :], sy[:, None]
    inside = np.zeros((sy.size, sx.size), dtype=bool)
    for poly in polys:
        for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
            if ay == by:
                continue
            crosses = (ay > py) != (by > py)
            xcross = ax + (py - ay) * (bx - ax) / (by - ay)
            inside ^= crosses & (px < xcross)
    cov = inside.reshape(y1 - y0, samples, x1 - x0, samples).mean(axis=(1, 3)).astype(np.float32)
    _blend(canvas[y0:y1, x0:x1], cov, color, alpha)


def _draw_uf_logo(canvas, x, y, height, yellow, black):
    """The Unitary Foundation wordmark with its top-left corner at (x, y), `height` pixels tall."""
    scale = height / _UF_LOGO_SIZE[1]
    for fill, parts in _UF_LOGO_PATHS:
        _fill_path(canvas, "".join(parts), x, y, scale, yellow if fill == "yellow" else black)
    return _UF_LOGO_SIZE[0] * scale


def _measure_text(text, char_w, tracking=0.34):
    total = 0.0
    for i, ch in enumerate(text.upper()):
        total += char_w * (0.55 if ch in ("I", ".", ":", " ") else 1.0)
        if i + 1 < len(text):
            total += char_w * tracking
    return total


def _draw_text(canvas, text, x, y, char_w, char_h, stroke_r, color, alpha=1.0, tracking=0.34, square=False):
    cur_x = float(x)
    for ch in text.upper():
        if ch not in _GLYPHS:
            raise ValueError(f"og-image: no glyph for {ch!r} in {text!r}; add it to _GLYPHS")
        strokes = _GLYPHS[ch]
        advance = char_w * (0.55 if ch in ("I", ".", ":", " ") else 1.0)
        for poly in strokes:
            for (ax, ay), (bx, by) in zip(poly, poly[1:]):
                _draw_segment(
                    canvas,
                    cur_x + ax * advance,
                    y + ay * char_h,
                    cur_x + bx * advance,
                    y + by * char_h,
                    stroke_r,
                    color,
                    alpha,
                    square,
                )
        cur_x += advance + char_w * tracking
    return cur_x


def _encode_png(rgb: np.ndarray) -> bytes:
    """Encode a uint8 (H, W, 3) RGB array as an uncompressed-filter PNG."""
    h, w, _ = rgb.shape
    raw = b"".join(b"\x00" + rgb[row].tobytes() for row in range(h))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, level=9)) + chunk(b"IEND", b"")


def format_epsilon(epsilon) -> str:
    """Write the suite's epsilon the way the card shows it: 0.001 -> "1E-3", 2.5e-4 -> "2.5E-4"."""
    mantissa, exponent = f"{float(epsilon):.12e}".split("e")
    return f"{float(mantissa):g}E{int(exponent)}"


def render_og_image_png(epsilon, site_url) -> bytes:
    """Render the 1200x630 social preview card PNG bytes.

    ``epsilon`` is the suite's target error and ``site_url`` the board's public
    URL; both are drawn on the card, and a character with no glyph fails the build.
    """
    # The palette of unitary.foundation (its tailwind.config.cjs): white, black, the brand yellow #FFFF00,
    # and its greys. Flat colour, square corners and black outlines, as on the foundation's own cards.
    white = _hex_rgb("#ffffff")
    black = _hex_rgb("#000000")
    yellow = _hex_rgb("#ffff00")
    grey = _hex_rgb("#5c5c5c")  # gray-700
    light = _hex_rgb("#b8b8b8")  # gray-400

    canvas = np.empty((HEIGHT, WIDTH, 3), dtype=np.float32)
    canvas[:] = white

    # The foundation's wordmark, top left.
    _draw_uf_logo(canvas, 72, 52, 60, yellow, black)

    # Title: black block letters on yellow bars, as in the foundation's own share image.
    tw, th, tr = 44.0, 64.0, 5.5
    for k, word in enumerate(("SYNTHESIS", "CHALLENGE")):
        ty = 168 + k * 96
        w = _measure_text(word, tw, tracking=0.30)
        _fill_rect(canvas, 60, ty - 14, w + 30, th + 28, yellow)
        _draw_text(canvas, word, 74, ty, tw, th, tr, black, tracking=0.30, square=True)

    # Subtitle.
    for k, line in enumerate(("VERIFIED CLIFFORD+T CIRCUITS FOR", "HAMILTONIAN EVOLUTION")):
        _draw_text(canvas, line, 74, 384 + k * 34, 13.5, 21.0, 1.8, black, tracking=0.36, square=True)

    # Two solid black labels with white mono text, like the headings on unitary.foundation.
    lx = 72.0
    for label in (f"EPSILON = {format_epsilon(epsilon)}", "T-COUNT / T-DEPTH / ANCILLAS"):
        w = _measure_text(label, 9.5, tracking=0.32)
        _fill_rect(canvas, lx, 494, w + 36, 42, black)
        _draw_text(canvas, label, lx + 18, 508, 9.5, 14.5, 1.4, white, tracking=0.32, square=True)
        lx += w + 36 + 14

    # Footer URL.
    footer = site_url.split("://", 1)[-1].rstrip("/")
    _draw_text(canvas, footer, 74, 568, 8.8, 13.0, 1.15, grey, tracking=0.34, square=True)

    # Right panel: a black-framed box with a black title bar, the Pareto frontier and a Clifford+T schematic.
    rx, ry, rw, rh = 758, 92, 376, 456
    _fill_rect(canvas, rx, ry, rw, rh, white)
    _frame(canvas, rx, ry, rw, rh, 4, black)
    _fill_rect(canvas, rx, ry, rw, 52, black)
    _draw_text(canvas, "PARETO FRONTIER", rx + 26, ry + 18, 11.0, 16.0, 1.6, yellow, tracking=0.38, square=True)

    # Axes.
    ax0, ay0 = rx + 40, ry + 280
    ax1, ay1 = rx + rw - 32, ry + 96
    _draw_segment(canvas, ax0, ay0, ax1, ay0, 1.6, black, square=True)
    _draw_segment(canvas, ax0, ay0, ax0, ay1, 1.6, black, square=True)
    _draw_text(canvas, "T-COUNT", rx + rw - 112, ay0 + 14, 8.2, 12.0, 1.1, grey, tracking=0.32, square=True)
    _draw_text(canvas, "T-DEPTH", ax0 + 12, ay1 - 4, 8.2, 12.0, 1.1, grey, tracking=0.32, square=True)

    # Dominated points: small grey squares, strictly above or right of the frontier.
    for dx, dy in ((ax0 + 150, ay1 + 50), (ax0 + 215, ay1 + 80), (ax0 + 250, ay1 + 38), (ax0 + 278, ay1 + 110)):
        _fill_rect(canvas, dx - 5, dy - 5, 10, 10, light)

    # The frontier: a black staircase through yellow squares outlined in black.
    frontier_pts = [(ax0 + 48, ay1 + 36), (ax0 + 108, ay1 + 98), (ax0 + 186, ay1 + 138), (ax0 + 268, ay1 + 158)]
    # Each step runs across at the higher depth, then down, so every corner sits
    # at a dominated point (the next count, the previous depth), never below the frontier.
    for a, b in zip(frontier_pts, frontier_pts[1:]):
        _draw_segment(canvas, a[0], a[1], b[0], a[1], 1.8, black, square=True)
        _draw_segment(canvas, b[0], a[1], b[0], b[1], 1.8, black, square=True)
    for fx, fy in frontier_pts:
        _fill_rect(canvas, fx - 9, fy - 9, 18, 18, black)
        _fill_rect(canvas, fx - 6, fy - 6, 12, 12, yellow)

    # Compact Clifford+T circuit below the chart: black wires, an H box, yellow T boxes, two CNOTs.
    cy_top = ry + 338
    for k in range(3):
        wy = cy_top + k * 36
        _draw_segment(canvas, rx + 36, wy, rx + rw - 36, wy, 1.2, black, square=True)
    for gx, gy, lbl, fill in ((rx + 68, cy_top, "H", white), (rx + 158, cy_top + 36, "T", yellow),
                              (rx + 252, cy_top + 72, "T", yellow)):
        _fill_rect(canvas, gx - 16, gy - 15, 32, 30, black)
        _fill_rect(canvas, gx - 13, gy - 12, 26, 24, fill)
        _draw_text(canvas, lbl, gx - 5, gy - 7, 10.0, 14.0, 1.5, black, tracking=0.2, square=True)
    for cx, y_ctrl, y_tgt in ((rx + 118, cy_top, cy_top + 36), (rx + 206, cy_top + 36, cy_top + 72)):
        _draw_segment(canvas, cx, y_ctrl, cx, y_tgt, 1.5, black, square=True)
        _fill_rect(canvas, cx - 5, y_ctrl - 5, 10, 10, black)
        _fill_rect(canvas, cx - 10, y_tgt - 10, 20, 20, black)
        _fill_rect(canvas, cx - 7, y_tgt - 7, 14, 14, white)
        _draw_segment(canvas, cx - 5, y_tgt, cx + 5, y_tgt, 1.2, black, square=True)
        _draw_segment(canvas, cx, y_tgt - 5, cx, y_tgt + 5, 1.2, black, square=True)

    rgb = np.clip(np.rint(canvas), 0, 255).astype(np.uint8)
    return _encode_png(rgb)
