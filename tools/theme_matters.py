"""The matters of the themes (presentation/themes): paper, cloth, concrete, leather, drawn here
and not photographed, so that they join edge to edge and belong to no one.

    .venv/bin/python tools/theme_matters.py
"""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

OUT = Path(__file__).parent.parent / "src" / "photospaces" / "presentation" / "data" / "themes"
rng = np.random.default_rng(4)


def cloud(height: int, width: int, size: float, stretch: float = 1.0) -> np.ndarray:
    """Noise softened over ``size`` pixels (``stretch`` times more across); it joins edge to edge."""
    y, x = np.fft.fftfreq(height)[:, None], np.fft.fftfreq(width)[None]
    soft = np.exp(-2 * (np.pi * size) ** 2 * (y**2 + (x * stretch) ** 2))
    made = np.fft.ifft2(np.fft.fft2(rng.normal(size=(height, width))) * soft).real
    return made / made.std()


def save(name: str, ink: tuple[int, int, int], cover: np.ndarray) -> None:
    """``ink`` over the theme's colour, more or less."""
    cover = np.clip(cover, 0, 255).astype("uint8")
    Image.fromarray(np.dstack([np.full_like(cover, c) for c in ink] + [cover]), "RGBA").save(OUT / name, optimize=True)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    n = 512
    save("old-paper.png", (110, 74, 30), 7 + cloud(n, n, .8) * 2.2 + cloud(n, n, 5) * 2 + cloud(n, n, 40) * 3.5)
    # Cardboard: short fibres lying across.
    save("card.png", (44, 58, 48), 12 + cloud(n, n, .7, 2) * 2.5 + cloud(n, n, .6) * 2 + cloud(n, n, 50) * 2.5)
    # Tissue paper, crumpled then smoothed: the slopes of a cloud, lit from a side.
    hills = cloud(n, n, 16) + cloud(n, n, 34) * 1.4
    slope = np.roll(hills, 1, 0) - np.roll(hills, -1, 0) + np.roll(hills, 1, 1) - np.roll(hills, -1, 1)
    save("tissue.png", (92, 84, 64), 7 + slope / slope.std() * 4.5 + cloud(n, n, .7) * 1.2)
    # Kraft: flecks of straw.
    fleck = np.clip(cloud(n, n, 1.1, 3) - 2.7, 0, None) * 45
    save("kraft.png", (122, 66, 14), 9 + cloud(n, n, .7) * 3 + cloud(n, n, 40) * 3 + fleck)
    # A painted backdrop: broad strokes of a brush, crossing.
    strokes = cloud(n, n, 16) * .5 + cloud(n, n, 30) * .8 + cloud(n, n, 60)
    save("canvas.png", (24, 52, 92), 16 + strokes * 11 + cloud(n, n, .6) * 1.5)
    save("metal.png", (30, 38, 44), 11 + cloud(n, n, .5, 90) * 4.5 + cloud(n, n, 60) * 2)
    w, h = 12, 240
    save("leather.png", (24, 6, 4), 34 + cloud(h, w, 1.3) * 26 + cloud(h, w, .6) * 8)
    pieces()


FINE = 4  # Drawn larger, then reduced: smooth edges.


def piece(name: str, width: int, height: int, draw, tiled: str = "") -> None:
    """A drawn piece; ``tiled``: it goes on the same past that side (« x », « y »)."""
    big = Image.new("RGBA", (width * FINE, height * FINE), (0, 0, 0, 0))
    draw(ImageDraw.Draw(big), lambda *v: [c * FINE for c in v])
    big.resize((width, height), Image.BOX if tiled else Image.LANCZOS).save(OUT / name, optimize=True)


def pieces() -> None:
    def spiral(d, at):  # Every 22 px: a hole on each page, the wire over the fold.
        for x in (4, 22):
            d.ellipse(at(x - 2.6, 8.4, x + 2.6, 13.6), fill=(70, 48, 26, 150))
        for dy, ink, wide in ((1.6, (60, 40, 20, 70), 3.2), (0, (112, 104, 96, 255), 3), (-.5, (232, 228, 220, 255), 1.1)):
            d.arc(at(3, 4.5 + dy, 23, 16.5 + dy), 180, 360, fill=ink, width=int(wide * FINE))
    piece("spiral.png", 26, 22, spiral, "y")

    def holes(d, at):  # The film's, lighter: the table shows through.
        d.rounded_rectangle(at(6, 3.5, 14, 11), radius=1.8 * FINE, fill=(246, 249, 249, 255))
    piece("holes.png", 20, 15, holes, "x")

    def dots(d, at):
        d.ellipse(at(11.2, 11.2, 12.8, 12.8), fill=(150, 104, 48, 92))
    piece("dots.png", 24, 24, dots, "xy")

    def washi(d, at):  # Paper tape: sun yellow, slanted stripes.
        d.rectangle(at(0, 2, 24, 28), fill=(247, 184, 62, 235))
        for x in range(-36, 36, 12):
            d.polygon(at(x, 28, x + 5, 28, x + 31, 2, x + 26, 2), fill=(255, 212, 112, 255))
    piece("washi.png", 24, 30, washi, "x")

    def tape(d, at):  # Its ends torn by the teeth of the roll.
        left = [v for i in range(7) for v in (1 + 2 * (i % 2), 1 + i * 16 / 6)]
        right = [v for i in reversed(range(7)) for v in (59 - 2 * (i % 2), 1 + i * 16 / 6)]
        d.polygon(at(*left, *right), fill=(250, 226, 160, 205))
        d.rectangle(at(4, 2, 56, 3), fill=(255, 250, 225, 110))
    piece("tape.png", 60, 18, tape)

    def deckle(d, at):  # A print, its shadow, its edge in waves of 8 px.
        for shift, ink in ((1.2, (40, 44, 34, 46)), (0, (206, 198, 178, 255)), (None, (255, 253, 246, 255))):
            r, by = (3.6, shift) if shift is not None else (3, 0)
            d.rectangle(at(4 + by, 4 + by, 44 + by, 44 + by), fill=ink)
            for i in range(6):
                for cx, cy in ((4 + 8 * i, 4), (4 + 8 * i, 44), (4, 4 + 8 * i), (44, 4 + 8 * i)):
                    d.ellipse(at(cx - r + by, cy - r + by, cx + r + by, cy + r + by), fill=ink)
    piece("deckle.png", 48, 48, deckle)

    def pencil(d, at):  # A line by hand.
        points = [(x, 3 + .7 * np.sin(x / 120 * 2 * np.pi) + .35 * np.sin(x / 120 * 6 * np.pi)) for x in range(0, 121, 2)]
        d.line([c * FINE for p in points for c in p], fill=(92, 84, 76, 190), width=int(1.3 * FINE))
    piece("pencil.png", 120, 6, pencil, "x")

    def gaffer(d, at):
        left = [v for i in range(9) for v in (1.2 + 1.8 * (i * 7 % 3) / 2, i * 30 / 8)]
        right = [v for i in reversed(range(9)) for v in (58.8 - 1.8 * (i * 5 % 3) / 2, i * 30 / 8)]
        d.polygon(at(*left, *right), fill=(30, 32, 35, 255))
        for y in range(2, 30, 3):  # Its threads.
            d.line(at(3, y, 57, y), fill=(48, 51, 55, 255), width=FINE // 2)
    piece("gaffer.png", 60, 30, gaffer)

    def frame(d, at):  # Grease pencil: four strokes, each going a little past the corner.
        def stroke(x0, y0, x1, y1, bend):
            for t in np.linspace(0, 1, 700):
                x = x0 + (x1 - x0) * t + bend * np.sin(t * np.pi) * (y1 != y0 and abs(y1 - y0) > 50)
                y = y0 + (y1 - y0) * t + bend * np.sin(t * np.pi) * (abs(x1 - x0) > 50)
                r = 1.9 + .5 * np.sin(5 * t) + rng.uniform(-.3, .3)
                d.ellipse(at(x - r, y - r, x + r, y + r), fill=(200, 30, 22, int(rng.uniform(190, 250))))
        stroke(3, 9, 296, 6, 1.5)
        stroke(292, 2, 294, 217, -1.5)
        stroke(297, 212, 5, 214, -1.5)
        stroke(8, 218, 7, 3, 1.5)
    piece("frame.png", 300, 220, frame)

    def dog_ear(d, at):  # A print's corner folded towards us: under it the box, on it the paper's back.
        d.polygon(at(0, 0, 34, 0, 0, 34), fill=(232, 226, 211, 255))
        d.polygon(at(36, 0, 36, 36, 0, 36), fill=(30, 36, 26, 60))
        d.polygon(at(34, 0, 33, 33, 0, 34), fill=(255, 253, 244, 255))
        d.line(at(34, 0, 0, 34), fill=(196, 186, 160, 255), width=FINE)
        for y, x in ((20, 18), (25, 13), (30, 8)):  # Lines of a pen.
            d.line(at(x, y, 30, y), fill=(31, 90, 85, 190), width=int(1.4 * FINE))
    piece("dog-ear.png", 38, 38, dog_ear)

    def cloth_corner(d, at):
        d.polygon(at(0, 0, 37, 0, 0, 37), fill=(90, 50, 16, 60))
        d.polygon(at(0, 0, 34, 0, 0, 34), fill=(204, 122, 34, 255))
        for k in range(2, 34, 2):  # Its weave.
            d.line(at(k, 0, 0, k), fill=(222, 146, 58, 150), width=FINE // 2)
        for k in range(0, 27, 6):  # Its seam.
            d.line(at(27 - k, 1 + k, 24 - k, 4 + k), fill=(255, 236, 190, 255), width=FINE)
    piece("corner-cloth.png", 38, 38, cloth_corner)

    def wash(d, at):  # Watercolour: uneven edges, the pigment gathered there.
        xs = np.linspace(4, 396, 80)
        top = 5 + np.cumsum(rng.normal(0, .35, 80)).clip(-3, 4)
        low = 25 + np.cumsum(rng.normal(0, .35, 80)).clip(-4, 3)
        edge = [*zip(xs, top), (399, 13), *reversed(list(zip(xs, low))), (1, 17)]
        flat = [c * FINE for p in edge for c in p]
        d.polygon(flat, fill=(232, 158, 52, 120))
        d.line(flat + flat[:2], fill=(204, 122, 34, 120), width=FINE)
    piece("wash.png", 400, 30, wash)


if __name__ == "__main__":
    main()
