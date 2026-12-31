"""The manual's pictures (docs/manuel/images), taken from the application on drawn photos:
never a real one, nor a real name. Run again when the screen changes:
    .venv/bin/python tools/manual_pictures.py
Everything is made in a temporary folder; nothing of the person's is read."""

import os
import random
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "manuel" / "images"
SIZE = (1366, 768)
STEP_MS = 700  # Between two steps: the thumbnails come meanwhile.
SKIES = (((120, 180, 235), (225, 240, 250)), ((250, 170, 110), (255, 225, 180)),
         ((90, 120, 180), (240, 190, 170)), ((150, 205, 240), (235, 245, 250)))
# Folder, first photo of the day, how many.
DAYS = (("Bretagne", datetime(2024, 7, 13, 10), 7), ("Bretagne", datetime(2024, 7, 14, 10), 6),
        ("Famille", datetime(2024, 12, 25, 10), 5), ("Famille", datetime(2025, 5, 1, 10), 6))


def scene(k: int, w: int, h: int, chance: random.Random):
    """A landscape: the sea and a boat, hills, or a house, under one of the skies."""
    from PIL import Image, ImageDraw, ImageFilter
    picture = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(picture)
    top, low = SKIES[k % 4]
    hz = int(h * (.5 + .08 * (k % 3)))
    for y in range(hz):
        d.line([(0, y), (w, y)], fill=tuple(int(a + (b - a) * y / hz) for a, b in zip(top, low)))
    x, y, r = int(w * chance.uniform(.15, .85)), int(hz * chance.uniform(.3, .7)), h // 14
    d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 245, 200))
    if k % 3 == 0:
        d.rectangle([0, hz, w, h], fill=(50, 110, 150))
        d.polygon([(0, h), (0, int(h * .86)), (w, int(h * .93)), (w, h)], fill=(225, 205, 160))
        x, s = int(w * chance.uniform(.25, .7)), h // 6
        d.polygon([(x, hz + s // 2), (x, hz - s), (x + s * 2 // 3, hz + s // 3)], fill=(250, 250, 245))
        d.polygon([(x - s // 2, hz + s // 2), (x + s, hz + s // 2), (x + s // 2, hz + s), (x - s // 4, hz + s)],
                  fill=(150, 60, 50))
    elif k % 3 == 1:
        for down, colour in ((.0, (110, 130, 150)), (.12, (75, 105, 95)), (.26, (60, 120, 70))):
            ridge = [(int(w * i / 6), int(hz + h * down - chance.uniform(.05, .22) * h)) for i in range(7)]
            d.polygon([(0, h), *ridge, (w, h)], fill=colour)
    else:
        d.rectangle([0, hz, w, h], fill=(105, 160, 85))
        x, s = int(w * chance.uniform(.3, .6)), h // 5
        d.rectangle([x, hz - s // 2, x + int(s * 1.5), hz + s // 2], fill=(240, 232, 215))
        d.polygon([(x - s // 6, hz - s // 2), (x + int(s * .75), hz - int(s * 1.2)),
                   (x + int(s * 1.66), hz - s // 2)], fill=(140, 70, 60))
        d.rectangle([x + s // 2, hz, x + int(s * .8), hz + s // 2], fill=(70, 90, 130))
        d.rectangle([int(w * .13), hz - s // 3, int(w * .15), hz + s // 2], fill=(100, 70, 50))
        d.ellipse([int(w * .06), hz - s * 3 // 2, int(w * .22), hz - s // 5], fill=(60, 120, 60))
    return picture.filter(ImageFilter.GaussianBlur(.6))


def draw_photos(photos: Path) -> None:
    from PIL import Image
    chance, n = random.Random(4), 0
    for folder, first, count in DAYS:
        (photos / folder).mkdir(parents=True, exist_ok=True)
        for i in range(count):
            exif = Image.Exif()
            exif[36867] = exif[306] = (first + timedelta(minutes=7 * i, hours=i // 3)).strftime("%Y:%m:%d %H:%M:%S")
            exif[271], exif[272] = "Exemple", "Appareil"
            scene(n, 900 if i % 4 == 2 else 1600, 1200, chance).save(
                photos / folder / f"IMG_{1001 + n}.jpg", exif=exif, quality=88)
            n += 1


class Visit:
    """The screens, one after the other."""

    def __init__(self, page, window, data: Path) -> None:
        self.page, self.window, self.data = page, window, data
        self.library = page.library

    def steps(self) -> list:
        page, take = self.page, self.take
        wait = lambda: None  # noqa: E731
        return [
            self.say_things, wait, wait, take("grille"),
            page.tutorial.start, wait, wait, wait, wait, take("premiers-gestes"), page.tutorial.close,
            lambda: page.controller.check_all([e.path for e in page.grid.elements[1:4]]), wait, take("cochees"),
            self.back, lambda: self.type("! les photos de Lucie à Cancale en 2024"), take("demande"),
            lambda: self.type("! mets les photos de Lucie dans l'album Bretagne 2024"),
            lambda: page.suggestions.choose(0), wait, take("carte-demande"), self.back,
            lambda: page.display.setKind("large"), wait, wait, take("en-grand"),
            lambda: page.display.setKind("retouch"), wait, wait, take("retouche"),
            lambda: page.display.setKind("grid"), lambda: page.setTab("tags"), lambda: page.set_tag_kind("places"),
            wait, take("etiquettes"), lambda: page.setTab("photos"), page.display.toggleSummary, wait, wait,
            take("episodes"), page.display.toggleSummary, self.propose, wait, take("assistant"),
            page.proposals.dismiss]

    def take(self, name: str):
        def shoot() -> None:
            self.window.grabWindow().save(str(OUT / f"{name}.png"))
            print(name)
        return shoot

    def type(self, text: str) -> None:
        """In « Que faire ? », as the person does."""
        from PySide6.QtQuick import QQuickItem
        field = next(f for f in self.window.findChildren(QQuickItem)
                     if str(f.property("placeholderText") or "").startswith("Que faire"))
        field.setProperty("text", text)
        self.page.actions.typed(text, True)

    def say_things(self) -> None:
        from photospaces.core.commented import COMMENTABLE
        from photospaces.core.depicted import DEPICTIVE
        from photospaces.core.happened import DATABLE
        from photospaces.core.located import LOCATABLE
        library, controller = self.library, self.page.controller
        elements = sorted(library.elements(), key=lambda e: e.sort_key)
        ids = [e.id for e in elements]
        LOCATABLE.locate_new(library, ids[:7], "Cancale")
        LOCATABLE.locate_new(library, ids[7:10], "Saint-Malo")
        DEPICTIVE.identify_new(library, ids[2:9], "Lucie")
        DEPICTIVE.identify_new(library, ids[13:18], "Paul")
        DATABLE.put_in_new(library, ids[:13], "Vacances en Bretagne")
        DATABLE.put_in_new(library, ids[13:18], "Noël 2024")
        COMMENTABLE.comment(library, ids[12:13], "Le bateau, le jour où le vent est tombé.")
        controller.create_album("Bretagne 2024", [e.path for e in elements[:6]])
        controller.set_stars([elements[12].path, elements[10].path], 3)
        self.page.column.rebuild()
        self.back()

    def back(self) -> None:
        from photospaces.core import AllSource, Query, View
        page = self.page
        page.assistant.dismiss()
        self.type("")
        page.suggestions.hide()
        page.query = Query()
        page.set_view(View(AllSource()))
        page.controller.clear_selection()

    def propose(self) -> None:
        from photospaces.mcp.mailbox import Mailbox
        self.library.engine.set_meta("mcp/permission", "propose")
        self.page.proposals.follow_permission()
        there = [e.id for e in self.library.elements() if e.date.day == 14]
        Mailbox(self.data).ask("Rateable.rate", {"stars": "2"}, there, "14 juillet 2024")
        self.page.proposals.look()


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="manual-") as folder:
        apart = Path(folder)
        os.environ.update(QT_QPA_PLATFORM="offscreen", PHOTOSPACES_DATA_DIR=str(apart / "data"),
                          PHOTOSPACES_CACHE_DIR=str(apart / "cache"), XDG_CONFIG_HOME=str(apart / "conf"))
        draw_photos(apart / "Photos")

        from PySide6.QtCore import QTimer

        from photospaces.quick import __main__ as application
        load, failed = application.load, []

        def loaded(page, *args):
            engine = load(page, *args)
            window = engine.rootObjects()[0]
            window.resize(*SIZE)
            page.settings.setValue("welcome/seen", "true")  # Its window would hide the others.
            steps = Visit(page, window, apart / "data").steps()

            def go(i: int = 0) -> None:
                if i == len(steps):
                    application.QGuiApplication.quit()
                    return
                try:
                    steps[i]()
                except Exception as error:  # Said, and the others are taken all the same.
                    failed.append(f"step {i}: {type(error).__name__} {error}")
                QTimer.singleShot(STEP_MS, lambda: go(i + 1))

            QTimer.singleShot(5000, go)
            return engine

        application.load = loaded
        application.main([str(apart / "Photos")])
    print(*failed, sep="\n", file=sys.stderr)
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
