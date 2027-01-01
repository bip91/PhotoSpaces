"""The QML main page: its logic (quick/page.py, quick/grid.py), and the QML loads clean."""

import json
import os
import tempfile
from datetime import datetime
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="photospaces-test-config-")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtCore import QCoreApplication, QSettings, Qt  # noqa: E402, QUrl
from PySide6.QtGui import QGuiApplication  # noqa: E402

from photospaces.core.commented import COMMENTABLE
from photospaces.core.depicted import DEPICTIVE
from photospaces.core.editable import EDITABLE
from photospaces.core.happened import DATABLE
from photospaces.core.located import LOCATABLE
from photospaces.core.search import NameCriterion
from photospaces.core import Library, ThumbnailCache  # noqa: E402
from photospaces.quick.page import MainPage  # noqa: E402
from photospaces.core.depicted import Tag  # noqa: E402
from photospaces.presentation.actions import Invocation, find as core_find  # noqa: E402
from photospaces.presentation.targets import One, Subject  # noqa: E402

from conftest import make_photo, snapshot_tree  # noqa: E402

K = Qt.Key
SHIFT = Qt.KeyboardModifier.ShiftModifier.value
CTRL = Qt.KeyboardModifier.ControlModifier.value


@pytest.fixture(scope="module")
def app():
    from photospaces.quick.gcguard import MainThreadGarbageCollector

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    app.setOrganizationName("PhotoSpacesTests")
    collector = MainThreadGarbageCollector(app)
    yield app
    collector.stop()


@pytest.fixture
def root(tmp_path):
    root = tmp_path / "photos"
    # Two days: six photos on 1 July 2019, two on 24 December 2019.
    for i in range(6):
        make_photo(root / "Vacances" / f"v{i}.jpg", datetime(2019, 7, 1, 10 + i))
    make_photo(root / "Noël" / "n0.jpg", datetime(2019, 12, 24, 10))
    make_photo(root / "Noël" / "n1.jpg", datetime(2019, 12, 24, 11))
    return root


@pytest.fixture
def page(app, root, tmp_path):
    library = Library()
    library.open_folder(root)
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    page = MainPage(library, settings=settings, outputs=tmp_path / "Sorties")
    page.grid.set_width(3 * 240 + 2 * 12)  # Three 4:3 tiles a row at most.
    questions = []
    page.questions.ask.connect(lambda *args: questions.append(args))
    page.asked = questions
    yield page
    page.stop()


def names(page, paths=None):
    paths = page.library.selection if paths is None else paths
    return sorted(p.name for p in paths)


def index(page, name):
    return next(i for i, e in enumerate(page.grid.elements) if e.name == name)


# -- the grid's gestures --------------------------------------------------------------

def test_rows_are_days_then_justified_tiles(page):
    kinds = [r.kind for r in page.grid.rows]
    assert kinds[0] == "day" and kinds.count("day") == 2
    assert all(len(r.tiles) <= 3 for r in page.grid.rows)
    assert sum(len(r.tiles) for r in page.grid.rows) == 8


def test_shift_arrows_check_a_range_that_follows_the_cursor(page):
    g = page.grid
    g.press(0, 0)
    g.key(K.Key_Right, SHIFT)
    g.key(K.Key_Right, SHIFT)
    assert len(page.library.selection) == 3
    g.key(K.Key_Left, SHIFT)  # Going back gives back what the gesture had checked.
    assert len(page.library.selection) == 2
    stack = page.controller.undo_stack
    steps = stack.count()
    g.keyReleased(K.Key_Shift)
    stack.undo()  # One step for the whole gesture.
    assert len(page.library.selection) == 0 and stack.index() == steps - 1


def test_ctrl_click_toggles_and_shift_click_from_an_unchecked_anchor_unchecks(page):
    g = page.grid
    g.checkAll = None
    page.actions.item("check_all").trigger()
    assert len(page.library.selection) == 8
    g.press(1, CTRL)  # Unchecked: the anchor now unchecks.
    g.press(3, SHIFT)
    assert len(page.library.selection) == 5


def test_up_and_down_go_to_the_nearest_photo_of_the_next_row_across_days(page):
    g = page.grid
    g.press(0, 0)
    g.key(K.Key_Down, 0)
    between = g.rows[g.rowOf(0) + 1:g.rowOf(g.current)]
    assert g.rowOf(g.current) > g.rowOf(0) and all(r.kind == "day" for r in between)
    g.key(K.Key_End, 0)
    g.key(K.Key_Up, 0)
    assert g.rows[g.rowOf(g.current)].kind == "tiles"
    assert g.current < len(g.elements) - 2  # Into the other day.


def test_ctrl_a_checks_the_view_and_keeps_the_other_checks(page, root):
    page.controller.check_all([root / "Noël" / "n0.jpg"])
    page.column.choose(next(k for k in page.column.entries if "Vacances" in k))
    page.grid.selectAll()
    assert names(page) == ["n0.jpg"] + [f"v{i}.jpg" for i in range(6)]


def test_space_toggles_the_current_photo_and_delete_trashes_it(page, root):
    g = page.grid
    g.press(index(page, "v2.jpg"), 0)
    g.key(K.Key_Space, 0)
    assert names(page) == ["v2.jpg"]
    g.key(K.Key_Delete, 0)
    assert not (root / "Vacances" / "v2.jpg").exists()  # In the internal trash, restorable.
    page.undo()
    assert (root / "Vacances" / "v2.jpg").exists()


def test_the_mark_checks_and_nothing_is_checked_in_the_trash(page):
    page.grid.mark(0)
    assert len(page.library.selection) == 1
    page.actions.item("trash").triggerOn(1)
    page.column.choose("trash")
    page.grid.mark(0)
    page.grid.key(K.Key_Space, 0)
    assert len(page.library.selection) == 1


def test_a_day_header_checks_then_unchecks_its_day(page):
    day = next(r for r, row in enumerate(page.grid.rows) if row.kind == "day")
    page.checks.toggleDay(day)
    count = len(page.library.selection)
    assert count in (2, 6)
    page.checks.toggleDay(day)
    assert len(page.library.selection) == 0


# -- views and search ------------------------------------------------------------------

def test_the_view_is_the_first_tag_and_its_cross_shows_everything(page):
    folder = next(k for k in page.column.entries if k.endswith("Vacances"))
    page.column.choose(folder)
    assert page.search.tags[0]["label"] == "Dossier : Vacances"
    assert len(page.grid.elements) == 6
    page.search.enter("v1")
    assert [t["label"] for t in page.search.tags][1].endswith("v1")
    page.search.removeTag(-1)  # All photos, the criterion kept.
    assert page.search.tags[0]["index"] == 0 and len(page.grid.elements) == 1
    page.search.clear()
    assert page.search.tags == [] and len(page.grid.elements) == 8


def test_typing_suggests_and_a_kind_of_filter_fills_the_field(page):
    page.search.typed("", True)
    assert page.suggestions.mode == "search"
    facet = next(i for i, s in enumerate(page.suggestions.items) if s.criterion is None)
    text = page.suggestions.choose(facet)
    assert text.endswith(": ") and page.suggestions.mode == "search"
    value = next(i for i, s in enumerate(page.suggestions.items) if s.criterion is not None)
    assert page.suggestions.choose(value) == ""
    assert page.suggestions.mode == "" and len(page.query.criteria) == 1


def test_the_type_menu_filters(page):
    items = page.search.typeMenu()
    photos = next(item for item in items if item["text"].startswith("Photos"))
    page.menus.run(photos["id"])
    assert page.search.tags[-1]["label"] == "Type : Photos"


def test_the_tags_that_do_not_fit_in_the_bar_are_in_its_menu(page):
    folder = next(k for k in page.column.entries if k.endswith("Vacances"))
    page.column.choose(folder)
    page.search.enter("v1")
    items = page.search.moreMenu(1)  # Only the view fits.
    hidden = next(i for i in items if i["text"].endswith("v1  ×"))
    assert [i["text"] for i in items][-2:] == ["Enregistrer cette recherche…", "Tout effacer"]
    page.menus.run(hidden["id"])
    assert [t["label"] for t in page.search.tags] == ["Dossier : Vacances"]
    items = page.search.moreMenu(1)
    assert not any("×" in i["text"] for i in items)
    page.menus.run(items[-1]["id"])
    assert page.search.tags == []


def test_the_checked_photos_stand_out_only_when_there_are_some(page):
    line = lambda: page.column.entries["checked"]  # noqa: E731
    assert not line().emphasis
    page.checks.toggleDay(0)
    assert line().emphasis


def test_a_search_saved_becomes_a_rule(page):
    page.search.enter("v1")
    page.search.save()
    token, kind = page.asked[-1][:2]
    assert kind == "name"
    page.questions.answer(token, True, "Une seule")
    assert page.view.label == "Une seule" and page.search.tags[0]["label"] == "Règle : Une seule"
    assert len(page.grid.elements) == 1
    assert any(line["label"] == "Une seule" for line in page.column.lines)


def test_a_person_named_is_found_on_the_main_page_by_the_filter_and_undone_in_one_step(page):
    from photospaces.core.depicted import Tag
    lib = page.library
    v0, v1 = (lib.get(next(e.path for e in page.grid.elements if e.name == n)) for n in ("v0.jpg", "v1.jpg"))
    person = page.controller.do_on(DEPICTIVE.identify_new, [Tag(v0.id, (0.1, 0.1, 0.2, 0.2)), Tag(v1.id)], "Mamie")
    assert not any(line["label"] == "Mamie" for line in page.column.lines)  # Not in the main column.
    page.search.typed("mam", True)
    found = next(s for s in page.suggestions.items if s.criterion is not None and s.text == "Personne : Mamie")
    assert found.count == 2
    page.suggestions.choose(page.suggestions.items.index(found))
    assert names(page, [e.path for e in page.grid.elements]) == ["v0.jpg", "v1.jpg"]
    page.undo()  # The naming: nobody.
    assert list(lib.people) == []


# -- actions -------------------------------------------------------------------------------

def test_a_new_album_asks_its_name_and_repeat_adds_to_it(page):
    page.grid.mark(0)
    items = page.bar.verb("tidy").menu()
    page.menus.run(menu_line(find_in(page, items, "Été"), "Nouvel album « Été »")["id"])
    album = page.library.collections.albums()[0]
    assert album.name == "Été" and len(album.members) == 1
    assert page.actions.repeatText == "Répéter : Ajouter à « Été »"
    page.grid.mark(1)
    page.actions.repeat()
    assert len(page.library.collections.albums()[0].members) == 2
    page.undo()
    page.undo()
    assert len(page.library.collections.albums()[0].members) == 1


def test_the_action_line_runs_what_is_chosen(page):
    page.grid.mark(0)
    page.actions.typed("préf", False)
    assert page.suggestions.mode == "action"
    first = page.suggestions.lines[0]
    assert first["enabled"]
    page.suggestions.choose(0)
    assert page.library.stars(page.grid.elements[0].path) == 3


def test_repeat_offers_only_what_was_done_to_photos(page):
    page.grid.mark(0)
    page.actions.run(Invocation("rate", "2", ""))
    page.actions.item("clear").trigger()
    page.actions.run(Invocation("bigger", "", ""))
    assert page.actions.repeatText == "Répéter : Noter : 2 étoiles"
    assert not any("décocher" in i["text"] or "texte" in i["text"] for i in page.actions.repeatMenu())


def test_what_is_done_to_the_checked_photos_leaves_those_out_of_the_view_checked(page):
    page.grid.mark(0)
    page.grid.mark(1)
    page.set_query(page.query.add(NameCriterion("n0")))  # One view, both checks.
    assert len(page.grid.elements) < 2 and page.checks.count == 2
    for action, argument in (("turn_left", ""), ("rate", "1"), ("person_on_new", "Lucie"), ("undo", "")):
        page.actions.run(Invocation(action, argument, ""))
        assert page.checks.count == 2, action


def test_a_filter_asked_for_in_the_action_line_becomes_a_tag(page):
    """« Montrer : … »: the search bar says what is shown, no photo changes, the checks stay."""
    before = len(page.grid.elements)
    page.actions.typed("noël", False)  # Nothing checked: first, Enter changes no photo.
    line = page.suggestions.lines[0]
    assert (line["text"], line["detail"].split(" · ")[0]) == ("Montrer : Noël", "Dossier")
    page.suggestions.choose(0)
    assert [t["label"] for t in page.search.tags] == ["Dossier : Noël"]
    assert 0 < len(page.grid.elements) < before and int(line["count"]) == len(page.grid.elements)
    page.search.clear()
    page.grid.mark(0)
    page.library.collections.create_album("Noël en famille", [])
    page.actions.typed("noël", False)  # Something checked: what can be done with it first.
    texts = [line["text"] for line in page.suggestions.lines]
    assert texts.index("Ajouter à « Noël en famille »") < texts.index("Montrer : Noël")
    page.actions.typed("montrer noël", False)  # Its verb: the filter first.
    assert page.suggestions.lines[0]["text"] == "Montrer : Noël"
    page.actions.typed("corbeille", False)
    assert page.suggestions.lines[0]["text"] == "Mettre à la corbeille"
    assert page.checks.count == 1


def test_emptying_the_trash_asks_first_and_no_keeps_everything(page, root):
    page.actions.item("trash").triggerOn(0)
    before = snapshot_tree(root)
    page.column.choose("trash")
    page.actions.item("empty_trash").trigger()
    token, kind = page.asked[-1][:2]
    assert kind == "confirm"
    page.questions.answer(token, False, "")
    assert snapshot_tree(root) == before and page.checks.trashCount == 1
    page.actions.item("empty_trash").trigger()
    page.questions.answer(page.asked[-1][0], True, "")
    assert page.checks.trashCount == 0


def test_a_photo_trashed_from_the_bar_comes_back_from_the_trash(page, root):
    page.actions.item("trash").triggerOn(index(page, "n0.jpg"))
    assert not (root / "Noël" / "n0.jpg").exists()
    page.column.choose("trash")
    assert page.trashMode and page.checks.text == "1 élément dans la corbeille"
    # Its bar, by its traits: in the trash, put back and see large; no stars.
    assert [b["key"] for b in page.actions.bar(0, 0, 400)] == ["restore", "large", ""]
    assert not page.grid.mode.tile(0, 1, 1)["checkable"]
    page.actions.item("restore").triggerOn(0)
    assert (root / "Noël" / "n0.jpg").exists()


def test_a_photos_bar_comes_from_its_traits(page):
    bar = page.actions.bar(index(page, "n0.jpg"), 2, 400)
    assert [(b["key"], b["side"]) for b in bar] == [
        ("trash", "left"), ("more_stars", "right"), ("large", "right"), ("", "right")]
    assert bar[1]["icon"] == "stars_2" and bar[1]["tint"] == "star"
    # The button shows the rating, in its square: none is one star in dashes.
    assert {page.actions.bar(index(page, "n0.jpg"), n, 400)[1]["width"] for n in range(4)} == {36}
    assert page.actions.bar(index(page, "n0.jpg"), 0, 400)[1]["icon"] == "stars_0"


def test_a_narrow_photo_s_bar_keeps_what_fits_the_rest_in_its_menu(page):
    """The trash, the gap and « … » always; on the right the last verbs leave
    first, for « … » (the stars: the choices of « Noter »)."""
    i = index(page, "n0.jpg")

    def keys(stars, width):
        return [b["key"] for b in page.actions.bar(i, stars, width)]
    assert keys(3, 139) == ["trash", "more_stars", ""]  # See large has left.
    assert keys(3, 110) == ["trash", ""]  # The stars too.
    assert keys(3, 400) == ["trash", "more_stars", "large", ""]
    for width in (110, 139, 175, 400):
        bar = page.actions.bar(i, 3, width)
        assert 2 + sum(b["width"] for b in bar) + 24 + 2 <= max(width, 2 + 36 + 24 + 36 + 2)

    page.grid.tile_width = lambda k: 110
    page.library.set_stars([page.grid.element(i).path], 3)
    menu = [m["text"] for m in page.actions.photoMenu(i)]
    assert menu[:5] == ["Noter : 3 étoiles", "Noter : 2 étoiles", "Noter : 1 étoile",
                        "Retirer la note", "Voir en grand"]
    assert menu.count("Voir en grand") == 1


def test_the_bar_counts_the_checks_outside_the_view(page):
    page.grid.mark(index(page, "n0.jpg"))
    page.column.choose(next(k for k in page.column.entries if k.endswith("Vacances")))
    assert page.checks.text == "1 photo cochée"
    assert page.checks.outsideText == "dont 1 hors de cette vue"


def test_text_size_steps_and_stays(page):
    size = page.display.fontSize
    page.display.changeFontSize(1)
    assert page.display.fontSize > size
    assert int(page.settings.value("font_size")) == page.display.fontSize


# -- the QML -----------------------------------------------------------------------------

def test_the_qml_page_loads_without_a_warning(page, tmp_path):
    from PySide6.QtCore import QtMsgType, qInstallMessageHandler

    from photospaces.quick.__main__ import load

    warnings = []

    def handler(kind, context, message):
        if kind != QtMsgType.QtDebugMsg and ".qml" in (context.file or "") + message:
            warnings.append(message)

    previous = qInstallMessageHandler(handler)
    try:
        engine = load(page, page.keys, ThumbnailCache(tmp_path / "cache"), False)
        assert engine.rootObjects()
        app = QtWidgets.QApplication.instance()
        for _ in range(20):
            app.processEvents()
        page.grid.press(0, 0)  # The current photo's bar, the menus' data.
        page.column.choose("trash")
        page.column.choose("all")
        for _ in range(10):
            app.processEvents()
        page.open_large(page.grid.elements[0].path)  # The big view, in this window, its sheet open.
        page.sheet.toggleFile()
        page.viewer.setTemplate("four")
        for _ in range(20):
            app.processEvents()
        page.retouch.open()  # The panel « Retouche », the crop frame and the dial.
        page.retouch.setRatio("4x3")
        for _ in range(20):
            app.processEvents()
        page.display.setKind("large")
        page.viewer.slideshow()  # Full screen, its own window.
        for _ in range(20):
            app.processEvents()
        page.slideshow.next()
        page.slideshow.toggle()
        for _ in range(10):
            app.processEvents()
        page.slideshow.close()
        page.book.open([e.path for e in page.grid.elements], None, "Toutes les photos")
        for _ in range(20):
            app.processEvents()
        page.book.next()
        for _ in range(10):
            app.processEvents()
        page.book.close()
        page.sheet.toggleFile()
        page.viewer.close()
        for _ in range(10):
            app.processEvents()
        engine.rootObjects()[0].close()
        engine.deleteLater()
        for _ in range(10):
            app.processEvents()
    finally:
        qInstallMessageHandler(previous)
    assert warnings == []


def test_clicks_and_keys_in_the_qml_reach_the_page(page, tmp_path):
    from PySide6.QtCore import QPointF
    from PySide6.QtTest import QTest

    from photospaces.quick.__main__ import load

    engine = load(page, page.keys, ThumbnailCache(tmp_path / "cache"), False)
    window = engine.rootObjects()[0]
    window.resize(1440, 900)
    app = QtWidgets.QApplication.instance()

    def settle():
        for _ in range(30):
            app.processEvents()
        QTest.qWait(80)

    def find(item, name):
        if item.objectName() == name:
            return item
        for child in item.childItems():
            found = find(child, name)
            if found is not None:
                return found
        return None

    def centre(name):
        item = find(window.contentItem(), name)
        assert item is not None, name
        return item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()

    settle()
    Mod, Left = Qt.KeyboardModifier, Qt.MouseButton.LeftButton
    QTest.mouseClick(window, Left, Mod.NoModifier, centre("mark-0"))  # The round mark.
    settle()
    assert len(page.library.selection) == 1
    QTest.mouseClick(window, Left, Mod.NoModifier, centre("tile-1"))  # The photo: current.
    settle()
    assert page.grid.current == 1 and len(page.library.selection) == 1
    QTest.mouseClick(window, Left, Mod.ControlModifier, centre("tile-2"))
    settle()
    assert len(page.library.selection) == 2
    QTest.keyClick(window, Qt.Key.Key_Right)
    QTest.keyClick(window, Qt.Key.Key_Space)
    settle()
    assert page.grid.current == 3 and len(page.library.selection) == 3
    QTest.keyClick(window, Qt.Key.Key_Z, Mod.ControlModifier)  # Undo.
    settle()
    assert len(page.library.selection) == 2
    QTest.keyClick(window, Qt.Key.Key_A, Mod.ControlModifier)
    settle()
    assert len(page.library.selection) == 8
    window.close()
    engine.deleteLater()
    settle()


def test_retouching_is_the_big_views_panel_one_step_each(page):
    """« Retoucher » (R): the big view, one photo, the panel « Retouche »; each
    gesture changes the recipe, one undo step; the frame shows the photo
    uncropped with its crop frame; the history of the session goes back."""
    page.actions.item("large").triggerOn(2)
    assert page.viewer.shown
    page.viewer.editCurrent()
    r, path = page.retouch, page.grid.elements[2].path
    assert r.shown and page.viewer.template == "one" and page.display_kind == "retouch"
    r.turn(1)
    r.adjust("light", 12)
    r.straighten(2.5)
    r.effect("bw")
    r.amount(80)
    recipe = page.library.edits.get(path)
    assert [op.kind for op in recipe.operations] == ["orient", "straighten", "adjust", "effect"]
    assert r.values["light"] == 12 and r.values["effect"] == "bw" and r.values["amount"] == 80
    r.setRatio("square")
    frame = page.viewer.frames[0]
    assert frame["crop"]["w"] < 1 or frame["crop"]["h"] < 1  # Drawn on the photo, uncropped.
    assert [h["label"] for h in r.history] == ["Original", "Tourner à droite", "Lumière +12", "Redresser +2,5°",
                                               "Noir et blanc", "Noir et blanc 80 %", "Recadrer"]
    page.undo()  # « Annuler »: the crop goes; the history greys it.
    assert page.library.edits.get(path).get("crop") is None and r.history[-1]["undone"]
    r.goTo(2)  # Back to « Lumière +12 », a new step.
    assert [op.kind for op in page.library.edits.get(path).operations] == ["orient", "adjust"]
    r.original()
    assert not page.library.edits.get(path)
    page.undo()
    assert page.library.edits.get(path)
    page.display.setKind("large")
    assert not r.shown and page.viewer.frames[0]["crop"] is None


def test_correct_automatically_takes_a_lamp_s_cast_away_one_step(page):
    """« Corriger automatiquement » (Picasa's « J'ai de la chance »): measured on
    the photo at the click, kept as values in its recipe; « Retirer » takes it
    away; a photo already right is said so, nothing changed. « Sépia » is no
    longer offered."""
    from PIL import Image, ImageDraw
    page.actions.item("large").triggerOn(2)
    page.viewer.editCurrent()
    r, path = page.retouch, page.grid.elements[2].path
    image = Image.new("RGB", (400, 300), (136, 128, 115))  # A gray card under a lamp (the test's own photo).
    ImageDraw.Draw(image).rectangle((0, 0, 130, 300), fill=(249, 235, 212))
    image.save(path, quality=95)
    assert not r.values["balanced"]
    r.auto()
    balance = page.library.edits.get(path).get("balance")
    assert balance is not None and balance.blue > balance.red and r.values["balanced"]
    assert r.history[-1]["label"] == "Correction automatique"
    r.adjust("warmth", 10)  # The sliders go on from there.
    r.unbalance()
    assert page.library.edits.get(path).get("balance") is None and page.library.edits.get(path).get("adjust")
    page.undo()
    assert page.library.edits.get(path).get("balance") == balance
    Image.linear_gradient("L").resize((400, 300)).convert("RGB").save(path)  # Neutral, black to white: right.
    r.unbalance()
    r.auto()
    assert page.library.edits.get(path).get("balance") is None and page.asked[-1][2] == "Corriger automatiquement"
    assert "sepia" not in [e["key"] for e in r.effects]


def test_delete_while_retouching_takes_the_retouch_away_never_the_photo(page):
    """Suppr in « Retouche »: the retouch goes (one undo step); the photo stays.
    Seen large, not retouching: the photo to the trash, as before."""
    page.actions.item("large").triggerOn(2)
    page.viewer.editCurrent()
    r, path = page.retouch, page.grid.elements[2].path
    r.turn(1)
    page.viewer.deletePressed()
    assert path.exists() and not page.library.trashed() and not page.library.edits.get(path)
    page.undo()
    assert page.library.edits.get(path)
    page.display.setKind("large")
    page.viewer.deletePressed()
    assert page.library.trashed()


def test_the_crop_and_the_straightening_taken_away_alone(page):
    """« Retirer le recadrage », « Retirer le redressement »: each its own step, the rest kept."""
    page.actions.item("large").triggerOn(2)
    page.viewer.editCurrent()
    r, path = page.retouch, page.grid.elements[2].path
    r.adjust("light", 12)
    r.straighten(3)
    r.crop(0.1, 0.1, 0.5, 0.5)
    assert r.values["cropped"] and r.values["degrees"] == 3
    r.uncrop()
    assert [op.kind for op in page.library.edits.get(path).operations] == ["straighten", "adjust"]
    r.unstraighten()
    assert [op.kind for op in page.library.edits.get(path).operations] == ["adjust"]
    assert [h["label"] for h in r.history][-2:] == ["Sans recadrage", "Sans redressement"]
    page.undo()
    assert page.library.edits.get(path).get("straighten") is not None


def test_retouching_is_a_display_opened_by_its_verb_not_from_the_map(page):
    """A display of its own (2026-12-20), opened by « Retoucher », no more in the
    switch at the top (2026-12-29): from the grid,
    the current photo alone, its tools on the right (not the sheet); Échap goes
    back where it came from, « En grand » to the big view as it was; refused on
    the map, which has no current photo."""
    assert "retouch" not in {k["key"] for k in page.display.kinds}
    page.grid.set_current(2)
    page.display.setKind("retouch")
    assert page.display_kind == "retouch" and page.retouch.shown and not page.sheet.shown
    assert page.retouch.path() == page.grid.elements[2].path
    assert page.retouch.title == page.grid.elements[2].name
    page.retouch.leave()  # Échap: back to the grid.
    assert page.display_kind == "grid" and not page.retouch.shown
    page.open_large(page.grid.elements[1].path)
    page.viewer.setTemplate("four")
    page.display.setKind("retouch")
    assert page.viewer.template == "one"
    page.display.setKind("large")
    assert page.display_kind == "large" and page.viewer.template == "four" and page.sheet.shown
    page.display.setKind("retouch")
    page.display.setKind("grid")
    assert page.display_kind == "grid" and not page.retouch.on
    page._map.show([page.grid.elements[0].path], "Toutes")
    assert page.display_kind == "map"
    assert "carte" in page.display_refused("retouch")
    page.display.setKind("retouch")
    assert page.display_kind == "map"


def test_the_same_retouching_on_the_other_checked_photos(page):
    paths = [e.path for e in page.grid.elements[:3]]
    page.selection.check_all(paths)
    page.open_large(paths[0])
    page.retouch.open()
    page.retouch.size(1024)
    assert "Faire de même sur les 2 autres cochées" in page.retouch.othersText
    page.retouch.applyToChecked()
    assert all(page.library.edits.get(p).get("resize").long_side == 1024 for p in paths)
    page.undo()
    assert not page.library.edits.get(paths[1]) and page.library.edits.get(paths[0])


def test_the_photos_size_lays_the_rows_out_again_and_stays(page):
    rows = len(page.grid.rows)
    page.display.setPhotoSize(400)
    assert page.display.photoSize == 400 and len(page.grid.rows) > rows
    assert page.grid.row_height == 400
    page.display.setPhotoSize(10_000)  # Clamped.
    assert page.display.photoSize == page.display.photoSizeMax
    page.display.stepPhotoSize(-1)
    assert page.display.photoSize == page.display.photoSizeMax - 20
    assert int(page.settings.value("display/photo_size")) == page.display.photoSize


def test_a_days_card_follows_the_text_size(page):
    header = page.grid.rows[0].height
    page.display.changeFontSize(2)
    assert page.grid.rows[0].height > header


def test_a_button_is_given_an_action_that_knows_where_it_is_offered(page):
    item = page.actions.item
    page.actions.item("clear").trigger()
    assert item("trash").shown and not item("trash").enabled
    assert item("trash").tip.endswith("cochez d'abord des photos")
    assert item("check_all").enabled and not item("restore_all").shown
    page.actions.item("trash").trigger()  # Refused: nothing checked, nothing trashed.
    assert page.checks.trashCount == 0
    page.column.choose("trash")
    assert not item("trash").shown and item("restore_all").shown and item("empty_trash").shown
    assert not item("check_all").shown and not item("rate").shown  # Nothing is checked in there.
    assert not item("empty_trash").enabled and item("empty_trash").reason == "la corbeille est vide"


def test_the_menu_of_one_photo_comes_from_the_actions(page):
    texts = [i["text"] for i in page.actions.photoMenu(0)]
    assert texts == ["Joindre à un courriel", "Copier", "Ouvrir avec l'application habituelle", "Montrer le dossier",
                     "Cocher toute la journée", "Informations…"]
    page.actions.item("clear").trigger()
    page.menus.run(page.actions.photoMenu(0)[4]["id"])  # Cocher toute la journée.
    day = page.grid.element(0).day
    assert {e.path for e in page.grid.elements if e.day == day} <= set(page.library.selection)


def test_the_star_of_a_photo_adds_one_then_goes_back_to_none(page):
    path = page.grid.element(0).path
    seen = []
    for _ in range(4):
        page.actions.item("more_stars").triggerOn(0)
        seen.append(page.library.stars(path))
    assert seen == [1, 2, 3, 0]
    page.undo()
    assert page.library.stars(path) == 3


def test_rating_the_checked_photos_offers_its_choices(page):
    rate = page.actions.item("rate")
    page.grid.mark(0)
    page.actions.refresh()
    page.actions.ensure()  # Done soon, or now when asked.
    assert rate.shown and rate.enabled
    menu = page.bar.verb("tidy").menu()
    stars = [m for m in menu if m["icon"].startswith("stars_")]
    assert [m["text"] for m in stars] == ["3 étoiles", "2 étoiles", "1 étoile", "Aucune étoile"]
    page.menus.run(stars[1]["id"])  # ★★
    assert page.library.stars(page.grid.element(0).path) == 2


def test_a_rating_filter_follows_the_stars(page):
    path = page.grid.element(0).path
    page.actions.item("more_stars").triggerOn(0)
    page.actions.item("more_stars").triggerOn(0)  # ★★
    page.search.typed("Note : ", False)
    assert [l["text"] for l in page.suggestions.lines][:2] == ["Note : au moins ★", "Note : au moins ★★"]
    page.suggestions.choose(1)
    assert [e.path for e in page.grid.elements] == [path]
    page.actions.item("more_stars").triggerOn(0)  # ★★★: still there.
    assert [e.path for e in page.grid.elements] == [path]
    page.actions.item("more_stars").triggerOn(0)  # None: it goes.
    assert page.grid.elements == []
    page.undo()
    assert [e.path for e in page.grid.elements] == [path]


def test_a_rule_on_ratings_is_saved_and_follows_the_stars(page):
    from photospaces.core.search import RatingCriterion
    path = page.grid.element(0).path
    page.actions.item("more_stars").triggerOn(0)
    page.set_query(page.query.add(RatingCriterion(1)))
    page.search.save()
    page.questions.answer(page.asked[-1][0], True, "Mes préférées")
    rule = next(c for c in page.library.collections if c.name == "Mes préférées")
    assert not rule.is_album
    page.set_query(page.query.__class__())
    page.column.choose(f"collection:{rule.id}")
    assert [e.path for e in page.grid.elements] == [path]
    page.actions.item("more_stars").triggerOn(0)  # ★★
    page.actions.item("more_stars").triggerOn(0)  # ★★★
    page.actions.item("more_stars").triggerOn(0)  # None: it leaves the rule.
    assert page.grid.elements == []


def test_an_analysis_runs_in_the_background_and_its_photos_come_in(page, monkeypatch):
    from PySide6.QtTest import QTest
    from photospaces.core.origins import ORIGINS, Computed
    from photospaces.core.search import LabelCriterion
    seen = []
    analysis = Computed("Analyse des photos",
                        lambda path: ("voiture",) if path.name.startswith("v") else ())
    monkeypatch.setitem(ORIGINS, "Detected.objects", analysis)
    page.controller.progress.connect(lambda text, done, total: seen.append((text, done, total)))
    page.set_query(page.query.add(LabelCriterion("voiture", "Detected.objects", "Contient")))
    for _ in range(200):
        if not page.controller.busy():
            break
        QTest.qWait(10)
    assert sorted(e.name for e in page.grid.elements) == [f"v{i}.jpg" for i in range(6)]
    assert any(text.startswith("Analyse des photos") and total == 8 for text, done, total in seen)
    assert seen[-1] == ("", 0, 0)  # Done: the bar goes.
    assert analysis.pending(page.library.elements()) == []


def test_photos_grouped_by_month_then_a_group_shown_alone(page):
    """« Par jour ▾ » offers the levels of the date; the choice is kept; a
    group's title shows only its photos, in place of another date asked."""
    from photospaces.core import DateCriterion
    assert page.display.grouping == "Par jour"
    menu = page.display.groupingMenu()
    assert [m["text"] for m in menu][:4] == ["Regrouper par date", "✓ Jour", "Mois", "Année"]
    page.menus.run(menu[2]["id"])
    assert page.display.grouping == "Par mois"
    assert [d.title for d in page.grid.days] == ["Décembre 2019", "Juillet 2019"]
    assert page.settings.value("display/grouping") == "Datable.taken_at/month"

    page.set_query(page.query.add(DateCriterion.year(2019)))
    header = next(r for r, row in enumerate(page.grid.rows)
                  if row.kind == "day" and page.grid.days[row.day].title == "Juillet 2019")
    page.showGroup(header)
    assert [c.label for c in page.query.criteria] == ["Mois : juillet 2019"]  # The year gave way.
    assert sorted(e.name for e in page.grid.elements) == [f"v{i}.jpg" for i in range(6)]


def test_the_episodes_a_cell_each_then_all_its_photos_and_back(page):
    """The episodes (docs/maquette/Resume.html, core/episodes): the mosaic
    button shows a cell per episode, a band per year; a click on a cell shows
    all its photos, the path above the grid; back by the path, Escape or the
    condition's cross; « … » names it, which makes an event."""
    from photospaces.quick.grid import GridModel
    vacances = sorted((e for e in page.grid.elements if e.name.startswith("v")), key=lambda e: e.name)
    page.library.set_stars([vacances[3].path], 2)
    page.display.toggleSummary()
    assert page.display.summary and page.display.grouping == "Épisodes"
    assert [d.title for d in page.grid.days] == ["2019"]
    assert len(page.grid.members) == 8 and len(page.grid.elements) == 2
    assert [type(c).__name__ for c in page.grid.mode.cells] == ["Episode", "Everyday"]  # Christmas: two photos, the everyday.
    assert page.grid.elements[0] is vacances[3]  # The starred one.
    row = page.grid.rowOf(0)
    tiles = page.grid.data(page.grid.index(row), GridModel.TILES)
    assert (tiles[0]["label"], tiles[0]["caption"]) == ("", "Lun. 1er juil. · 6 photos")
    assert (tiles[1]["label"], tiles[1]["caption"]) == ("Au fil des jours", "Oct. – déc. · 2 photos")
    assert page.grid.data(page.grid.index(row - 1), GridModel.COUNT) == "8 photos · 2 épisodes"
    page.rows.selectAll()  # A cell is not a photo: nothing to check.
    assert len(page.selection) == 0
    menu = page.episodes.menu(0)
    assert [(m["text"], m["enabled"]) for m in menu] == [
        ("Nommer cet épisode…", True), ("Couper…", False),  # One outing: nothing to cut.
        ("Rattacher au précédent", False), ("Rattacher au suivant", False), ("Voir les photos", True)]

    page.grid.press(0, 0)  # All its photos.
    assert page.drill.path == ["Tous les épisodes", "1er juillet 2019"]
    assert [c.label for c in page.query.criteria] == ["Date : 1er juillet 2019"]
    assert not page.display.summary and page.display.grouping == "Par jour"
    assert len(page.grid.elements) == 6 and page.grid.element(page.grid.current) is vacances[3]

    assert page.drill.up()  # Escape: back onto the cell one came from.
    assert page.drill.path == [] and page.query.criteria == ()
    assert page.display.summary and page.grid.current == 0

    page.grid.press(0, 0)
    page.set_query(page.query.remove(page.query.criteria[0]))  # The condition's cross: back up too.
    assert page.drill.path == [] and page.display.summary

    page.episodes.name(0)  # « Nommer cet épisode… »: an event, then its name under the cell.
    page.questions.answer(page.asked[-1][0], True, "Vacances à Cancale")
    tiles = page.grid.data(page.grid.index(page.grid.rowOf(0)), GridModel.TILES)
    assert tiles[0]["label"] == "Vacances à Cancale"
    page.controller.undo_stack.undo()
    assert page.grid.mode.name(0) == ""

    page.display.toggleSummary()
    assert not page.display.summary and len(page.grid.elements) == 8


def test_the_episodes_show_in_the_grid_even_from_large(page):
    """The mosaic clicked while « En grand » shows: back to the grid, the episodes in it."""
    page.show_as("large")
    assert page.display_kind == "large"
    page.display.toggleSummary()
    assert page.display_kind == "grid" and page.display.summary


def test_the_grouping_chosen_comes_back(app, root, tmp_path):
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    settings.setValue("display/grouping", "Datable.taken_at/year")
    library = Library()
    library.open_folder(root)
    page = MainPage(library, settings=settings, outputs=tmp_path / "Sorties")
    try:
        assert page.display.grouping == "Par année"
        settings.setValue("display/grouping", "Gone.away/level")  # An attribute no more: by day.
        again = MainPage(library, settings=settings)
        assert again.display.grouping == "Par jour"
        again.stop()
    finally:
        page.stop()



# -- seeing large (quick/viewer.py, docs/05 A15) ---------------------------------------


def test_seeing_large_shows_the_view_from_the_photo_chosen(page):
    v = page.viewer
    page.open_large(page.grid.elements[2].path)
    assert v.shown and v.template == "one" and v.title == "Toutes les photos"
    assert [f["name"] for f in v.frames] == [page.grid.elements[2].name]
    assert v.where.startswith("Photo 3 sur 8 · ")
    v.setTemplate("two")  # The same photo stays first; the choice is kept.
    assert [f["name"] for f in v.frames] == [e.name for e in page.grid.elements[2:4]]
    assert v.where.startswith("Photos 3 et 4 sur 8") and page.settings.value("viewer/template") == "two"
    assert all(f["image"].startswith("image://large/") for f in v.frames)
    v.next()
    assert [f["name"] for f in v.frames] == [e.name for e in page.grid.elements[4:6]]
    assert v.frames[0]["current"] and not v.frames[1]["current"]
    v.choose(v.frames[1]["path"])
    v.close()  # Back to the grid, on the last photo seen.
    assert not v.shown and page.grid.current == 5


def test_the_big_view_checks_rates_and_trashes_and_moves_on(page):
    v = page.viewer
    first = page.grid.elements[0]
    page.open_large(first.path)
    v.toggleCurrent()  # Space.
    assert first.path in page.library.selection and v.frames[0]["checked"]
    v.trigger("more_stars", v.frames[0]["path"])
    assert v.frames[0]["stars"] == 1
    v.trashCurrent()  # Delete: the next one takes its place.
    assert not page.library.get(first.path)
    assert v.frames[0]["name"] == page.grid.elements[0].name
    page.undo()  # It comes back, before; the page stays on the photo it shows.
    assert v.where.startswith("Photo 2 sur 8") and len(page.grid.elements) == 8
    assert v.counts.startswith("1 cochée")


def test_a_photo_seen_large_has_the_grids_bar_and_nothing_under_it(page):
    """Two levels, as in the grid: the photo's translucent bar (the trash on the
    left, the stars and « … » on the right; no « Voir en grand », we are in it);
    what does not fit goes to « … », after « Retoucher… »."""
    v = page.viewer
    page.open_large(page.grid.elements[0].path)
    path = v.frames[0]["path"]
    assert v.frames[0]["current"] and not v.frames[0]["ring"]  # Alone: no ring to say which.
    assert [(b["key"], b["side"]) for b in v.bar(path, 0, 700)] == [
        ("trash", "left"), ("more_stars", "right"), ("", "right")]
    assert [b["key"] for b in v.bar(path, 0, 130)] == ["trash", ""]  # The stars have left.
    assert [m["text"] for m in v.menu(path, 130)][:5] == [
        "Retoucher…", "Noter : 3 étoiles", "Noter : 2 étoiles", "Noter : 1 étoile", "Retirer la note"]
    assert v.menu(path, 700)[0]["text"] == "Retoucher…"


def test_the_strip_shows_the_whole_sequence_with_its_marks(page):
    from photospaces.quick.strip import CHECKED, DAY, IMAGE
    v = page.viewer
    page.grid.mark(3)
    page.open_large(page.grid.elements[0].path)
    strip = v.strip
    assert strip.rowCount() == 8 and v.stripIndex == 0
    assert strip.data(strip.index(3), CHECKED) and not strip.data(strip.index(0), CHECKED)
    assert strip.data(strip.index(0), DAY) != "" and strip.data(strip.index(0), IMAGE).startswith("image://thumb/")
    v.setTemplate("two")
    v.showAt(1)  # On the page: chosen there.
    assert v.stripIndex == 1 and v.frames[0]["name"] == page.grid.elements[0].name
    v.showAt(5)  # Elsewhere: the first of its page.
    assert v.stripIndex == 5 and v.frames[0]["name"] == page.grid.elements[5].name
    seen = []
    strip.dataChanged.connect(lambda a, b, roles: seen.append(list(roles)))
    v.toggleCurrent()
    assert seen and seen[-1] == [CHECKED] and strip.data(strip.index(5), CHECKED)


def test_the_sheet_says_the_current_photos_facts_in_the_grid_and_large(page):
    """« Fiche » (I): closed at first in the grid, open in the big view; on the
    current photo alone, which it follows; its file's properties folded."""
    sheet = page.sheet
    assert not sheet.shown and sheet.sections == []
    sheet.toggle()
    assert sheet.shown and page.settings.value("sheet/grid") in (True, "true")
    page.grid.set_current(1)
    assert sheet.title == page.grid.elements[1].name
    keys = [s["key"] for s in sheet.sections]
    assert keys[:4] == ["when", "where", "events", "people"] and keys[-2:] == ["albums", "file"]
    assert sheet.sections[0]["text"]  # « Samedi 15 août 2024, 16 h 21 ».
    assert sheet.sections[-1]["rows"] == []
    sheet.toggleFile()
    assert sheet.sections[-1]["rows"][0]["heading"]
    sheet.toggle()  # Closed in the grid…
    page.open_large(page.grid.elements[3].path)
    assert sheet.shown and sheet.title == page.grid.elements[3].name  # … open large.
    page.viewer.next()
    assert sheet.title == page.grid.elements[4].name


def test_the_sheet_writes_on_its_photo_alone(page):
    """Each fact written on the current photo alone, one undo step each; the
    other checked photos only mentioned."""
    from photospaces.core.online import Candidate
    lib, sheet = page.library, page.sheet
    first, second = page.grid.elements[0], page.grid.elements[1]
    page.selection.check_all([first.path, second.path])
    page.open_large(first.path)
    assert sheet.others == 1 and "pour écrire sur les 2" in sheet.othersText
    sheet.setStars(2)
    assert lib.stars(first.path) == 2 and lib.stars(second.path) == 0
    sheet.setStars(2)  # The same again: none.
    assert lib.stars(first.path) == 0
    album = page.controller.create_album("Été", [])
    menu = sheet.addMenu("albums")
    page.menus.run(next(m for m in menu if m["text"] == "Été")["id"])
    albums = next(s for s in sheet.sections if s["key"] == "albums")
    assert albums["chips"] == [{"id": album.id, "text": "Été"}]
    assert lib.collections.get(album.id).members == (first.id,)
    sheet.remove("albums", album.id)
    assert lib.collections.get(album.id).members == ()
    page.undo()
    assert lib.collections.get(album.id).members == (first.id,)
    LOCATABLE.locate_found(lib, [first.id], Candidate("Cancale", "Cancale", 48.68, -1.85,
                                                  (("France", "country"), ("Cancale", "town")), {"osm": "1"}))
    where = next(s for s in sheet.sections if s["key"] == "where")
    assert [c["text"] for c in where["chips"]] == [lib.places.title(lib.places.located()[first.id])]
    sheet.remove("where", where["chips"][0]["id"])
    assert first.id not in lib.places.located()
    items = sheet.writeMenu()  # « Écrire sur les 2… »: the bar's menus, on both.
    assert [i["text"] for i in items if i["heading"]] == ["Où", "À quelle occasion", "Dans un album", "Étoiles"]
    page.menus.run(next(i for i in items if i["text"] == "3 étoiles")["id"])
    assert lib.stars(first.path) == 3 and lib.stars(second.path) == 3


def test_the_checked_photos_are_seen_large_with_the_last_template(page):
    page.settings.setValue("viewer/template", "four")
    for i in (1, 3, 5):
        page.grid.mark(i)
    page.actions.item("large").trigger()
    assert page.viewer.title == "Photos cochées" and page.viewer.template == "four"
    assert len([f for f in page.viewer.frames if not f["empty"]]) == 3



# -- the slideshow (quick/slideshow.py, docs/05 A15) -------------------------------------


def test_the_slideshow_shows_the_view_with_a_card_for_each_day(page):
    s = page.slideshow
    page.actions.item("slideshow").trigger()  # Nothing checked: the whole view.
    assert s.shown and s.playing and s.card == page.grid.days[0].title
    assert s.cardDetail == "2 photos" and s.image == "" and s.ahead.startswith("image://large/")
    assert s.timer.isActive() and s.timer.interval() == 3000  # A card: time to read it.
    s._tick()
    assert s.card == "" and s.image.startswith("image://large/") and s.where == "Toutes les photos · 1 sur 8"
    assert s.timer.interval() == 5000
    s.setSeconds(8)
    assert s.timer.interval() == 8000 and page.settings.value("slideshow/seconds") == 8
    s.toggle()  # Pause.
    assert not s.playing and not s.timer.isActive()
    while s.show.can_go_on():
        s.next()
    s.toggle()
    s._tick()  # The end: it stays on the last photo.
    assert s.ended and not s.playing and s.where.endswith("8 sur 8")
    s.toggle()  # Again, from the start.
    assert s.playing and s.card == page.grid.days[0].title
    s.close()
    assert not s.shown and not s.timer.isActive()


def test_the_slideshow_of_the_checked_photos_and_from_the_big_view(page):
    for i in (0, 1, 5):
        page.grid.mark(i)
    page.actions.item("slideshow").trigger()
    assert page.slideshow.where == "Photos cochées · 1 sur 3"
    page.slideshow.close()
    page.open_large(page.grid.elements[4].path)
    page.viewer.slideshow()  # From the current photo, not its day's card.
    assert page.slideshow.card == "" and page.slideshow.where.endswith("5 sur 8")
    page.slideshow.close()
    assert page.viewer.shown  # Back to where it started.


def test_a_slideshow_kept_is_an_album_and_plays_again_as_kept(page):
    from photospaces.core.attributes import grouping
    s, lib = page.slideshow, page.library
    for i in (0, 1, 5):
        page.grid.mark(i)
    page.display.set_grouping(grouping("Datable.taken_at", "month"))
    page.actions.item("slideshow").trigger()
    s.setSeconds(8)
    assert s.keepText == "Garder en album…"
    s.keep()  # Checked photos: a new album, named in the main window.
    assert not s.shown
    token, kind, *_ = page.asked[-1]
    page.questions.answer(token, True, "Vacances en diaporama")
    album = next(c for c in lib.collections if c.name == "Vacances en diaporama")
    assert len(album.members) == 3
    assert album.views == {"slideshow": {"seconds": 8, "grouping": "Datable.taken_at/month"}}

    page.display.set_grouping(grouping("Datable.taken_at", "day"))  # The grid, by day again.
    page.settings.setValue("slideshow/seconds", 3)
    page.column.choose(next(k for k in page.column.entries if k.endswith(album.id)))
    line = page.view.source.key  # In its « … ».
    page.menus.run(menu_line(page.column.lineMenu(line), "Diaporama")["id"])  # As it was kept: 8 s, by month.
    assert s.seconds == 8 and s.show.grouping.key == "Datable.taken_at/month"
    assert s.keepText == "Garder dans « Vacances en diaporama »"
    s.setSeconds(12)
    s.keep()  # Its own collection: kept there, one step to undo.
    assert s.kept == "Gardé dans « Vacances en diaporama »" and s.shown
    assert lib.collections.get(album.id).view("slideshow")["seconds"] == 12
    page.undo()
    assert lib.collections.get(album.id).view("slideshow")["seconds"] == 8
    s.close()


def test_a_caption_is_written_in_the_big_view_and_said_in_the_slideshow(page):
    from photospaces.core.commented import COMMENTABLE
    lib = page.library
    paths = [e.path for e in page.grid.elements[:3]]
    album = page.controller.create_album("Été", paths)
    page.column.choose(next(k for k in page.column.entries if k.endswith(album.id)))
    page.open_large(paths[1])
    menu = page.viewer.menu(str(paths[1]), 700)
    assert menu[0]["text"] == "Légende…"
    page.menus.run(menu[0]["id"])
    token, kind, *_ = page.asked[-1]
    page.questions.answer(token, True, "Le phare")
    frame = next(f for f in page.viewer.frames if f["path"] == str(paths[1]))
    assert frame["caption"] == "Le phare"
    page.undo()
    assert next(f for f in page.viewer.frames if f["path"] == str(paths[1]))["caption"] == ""
    page.redo()
    page.viewer.slideshow()  # From the current photo: its caption under it.
    assert page.slideshow.caption == "Le phare"
    page.slideshow.next()
    assert page.slideshow.caption == ""
    COMMENTABLE.comment(lib, lib.ids_of(paths), "Un **beau** jour\n\nEt la suite, plus longue.")
    page.controller.marks_changed.emit()  # No caption: its comment, its first paragraph.
    assert page.slideshow.caption == "Un beau jour"
    assert page.slideshow.show.captions[lib.ids_of([paths[1]])[0]] == "Le phare"  # The album's own words first.
    page.slideshow.close()
    page.viewer.close()
    page.column.choose("all")  # Not an album: no caption to write.
    page.open_large(paths[1])
    assert page.viewer.menu(str(paths[1]), 700)[0]["text"] != "Légende…"



# -- the book (quick/book.py, docs/05 A15 V4b) -------------------------------------------

def test_the_book_lays_out_the_view_and_is_kept_as_a_view_of_its_album(page):
    from photospaces.core.attributes import grouping
    from photospaces.presentation.viewers import PageLayout
    lib, book = page.library, page.book
    page.actions.item("book").trigger()  # Nothing checked: the whole view, two photos a page.
    assert book.shown and book.template == "book-two"
    left, right = book.pages
    kinds = [f["kind"] for f in left["frames"]]
    assert kinds[0] == "chapter" and kinds.count("photo") == 2 and "caption" not in kinds
    assert left["frames"][0]["text"] == page.grid.days[0].title
    assert book.where.startswith("Pages 1 et 2 sur ") and book.where.endswith("8 photos")
    assert not book.captionable  # Not an album: nothing to write.
    book.setTemplate("book-four")
    assert page.settings.value("book/template") == "book-four"
    book.next()
    assert book.canBack
    book.keep()  # Not an album: a new one, named in the main window.
    token, *_ = page.asked[-1]
    page.questions.answer(token, True, "Le livre de l'été")
    album = next(c for c in lib.collections if c.name == "Le livre de l'été")
    assert album.views == {"book": {"template": "book-four", "layout": PageLayout("4-grid").to_dict(),
                                    "pages": {}, "grouping": "Datable.taken_at/day"}}
    assert book.kept == "Gardé dans « Le livre de l'été »" and book.captionable
    path = page.grid.elements[0].path
    book.caption(str(path))  # A click on a photo: its words in the album.
    token, *_ = page.asked[-1]
    page.questions.answer(token, True, "Le matin")
    book.previous()  # Back to the first spread: its caption under it.
    assert "Le matin" in [f.get("text") for p in book.pages for f in p["frames"]]
    book.close()

    page.display.set_grouping(grouping("Datable.taken_at", "month"))
    page.settings.setValue("book/template", "book-one")
    page.column.choose(next(k for k in page.column.entries if k.endswith(album.id)))
    line = page.view.source.key
    page.menus.run(menu_line(page.column.lineMenu(line), "Livre")["id"])  # As kept: four a page, by day.
    assert book.template == "book-four" and book.book.grouping.key == "Datable.taken_at/day"
    assert book.book.captions == {lib.ids_of([path])[0]: "Le matin"}
    book.close()
    page.slideshow.open([e.path for e in page.grid.elements], None, album.name, album.id)
    page.slideshow.keep()  # A second view of the same album.
    page.slideshow.close()
    assert {"Diaporama", "Livre"} <= {i["text"] for i in page.column.lineMenu(line)}
    assert set(lib.collections.get(album.id).views) == {"slideshow", "book"}


# -- outputs (quick/outputs.py, docs/05 A15 V5) -------------------------------------------


def answer_last(page, yes=True):
    token, *_ = page.asked[-1]
    page.questions.answer(token, yes, "")


def test_a_pdf_of_the_checked_photos_says_what_goes_out_first(app, page, root, tmp_path):
    (root / "Noël" / "menu.pdf").write_bytes(b"%PDF-1.4 fake")  # A file without a picture.
    for folder in page.library.roots:
        page.library.refresh(folder)
    page.refresh()
    before = snapshot_tree(root)
    pdf_file = next(e for e in page.grid.elements if e.name.endswith(".pdf"))
    page.grid.mark(index(page, pdf_file.name))
    for i in (1, 2, 3):
        page.grid.mark(i)
    page.actions.item("pdf").trigger()
    _, kind, title, text, detail, yes, *_ = page.asked[-1]
    assert kind == "confirm" and text.startswith("« Photos cochées » : 3 photos sur ")
    assert "GPS" in detail and "Restent de côté : 1 fichier (" + pdf_file.name in detail
    assert str(tmp_path / "Sorties") in detail
    answer_last(page)
    assert page.outputs.busy
    page.outputs.wait()
    app.processEvents()
    assert not page.outputs.busy and page.outputs.last == tmp_path / "Sorties" / "Photos cochées.pdf"
    assert page.outputs.last.read_bytes().startswith(b"%PDF")
    assert page.asked[-1][2] == "PDF" and "C'est prêt" in page.asked[-1][3]
    assert snapshot_tree(root) == before  # Nothing next to the photos.


def copied(page):
    """What another program would paste, once the photos are ready."""
    for _ in range(2):  # Made, then put together.
        page.sending.batch.pool.waitForDone()
        QCoreApplication.processEvents()
    page.sending._aside.waitForDone()
    return QGuiApplication.clipboard().mimeData()


def files_of(data):
    """The files a file manager would paste."""
    from PySide6.QtCore import QUrl
    kind, *urls = bytes(data.data("x-special/gnome-copied-files").data()).decode().split("\n")
    assert kind == "copy"
    return [Path(QUrl(u).toLocalFile()) for u in urls]


def test_photos_copied_are_pasted_elsewhere_as_shown(page, root, tmp_path):
    from PySide6.QtGui import QImage
    page.sending._folder = tmp_path / "copies"
    lent = []
    page.sending.destinations["clipboard"].lending.lend = lambda files: lent.append(files) or {"application/vnd.portal.filetransfer": b"42"}
    before = snapshot_tree(root)
    page.copy()  # Nothing current, nothing checked: nothing.
    page.grid.set_current(2)
    page.controller.do_on(EDITABLE.turn, [page.grid.elements[2].id], 1)
    page.copy()  # The current photo: a file, and a picture for a text.
    data = copied(page)
    (first,) = files_of(data)
    assert first.name == page.grid.elements[2].name and QImage(data.imageData()).size().toTuple() == (48, 64)
    assert data.html().count("<img ") == 1 and 'src="data:image/jpeg;base64,' in data.html()  # For a message.
    assert str(tmp_path) not in data.html() and 'width="48" height="64"' in data.html()
    assert page.notice.text.startswith("1 photo copiée")
    assert not page.asked  # Nothing asked.
    (root / "Noël" / "menu.pdf").write_bytes(b"%PDF-1.4 fake")
    page.library.refresh(page.library.roots[0])
    page.refresh()
    for name in ("menu.pdf", "v0.jpg", "v1.jpg", "n0.jpg"):
        page.grid.mark(index(page, name))
    (root / "Noël" / "menu.pdf").unlink()
    page.copy()  # What is checked, first.
    data = copied(page)
    assert [f.name for f in files_of(data)] == ["n0.jpg", "v1.jpg", "v0.jpg"]  # As shown, the last first.
    assert lent[-1] == files_of(data)  # For a program kept apart.
    assert bytes(data.data("application/vnd.portal.filetransfer").data()) == b"42"
    assert data.html().count("<img ") == 3 and not data.hasImage() and "3 photos copiées" in page.notice.text
    assert "Laissé de côté : 1 document" in page.notice.text
    assert not data.hasUrls() and not data.hasText()  # Pasted as text, it would tell where they are.
    assert all((tmp_path / "copies") in f.parents for f in files_of(data))
    assert first.exists()  # The copy before stays: a message being written reads it later.
    assert snapshot_tree(root) == before


def test_a_copy_stopped_leaves_the_clipboard_and_old_ones_go(page, tmp_path):
    import os
    folder = page.sending._folder = tmp_path / "copies"
    (folder / "old").mkdir(parents=True)
    os.utime(folder / "old", (0, 0))
    QGuiApplication.clipboard().setText("avant")
    page.sending.destinations["clipboard"].lending.lend = lambda files: {}
    page.grid.mark(0)
    page.copy()
    assert page.progress.stoppable
    page.stopWork()
    assert copied(page).text() == "avant" and not page.sending.batch.running
    page.menus.run(menu_line(page.bar.verb("share").menu(), "Copier sans les noms de fichiers")["id"])
    # Nothing lent (Windows): the plain list.
    assert [u.fileName() for u in copied(page).urls()] == ["Photo.jpg"] and not (folder / "old").exists()


def test_photos_are_attached_to_a_new_message_where_the_person_writes_hers(page, root, tmp_path):
    from photospaces.quick.lending import Lending
    from photospaces.quick.mailers import Thunderbird, WebPage
    page.sending._folder = tmp_path / "copies"
    mail, opened, lent, lending = page.sending.destinations["mail"], [], [], Lending()

    class Mine(Thunderbird):
        def start(self, files):
            opened.append(files)
            return True

    class Web(WebPage):
        def go(self):
            opened.append("gmail")
            return True
    mail.find = lambda: [Mine(["thunderbird"]), Web(page.links.get("gmail"))]
    page.grid.mark(index(page, "v0.jpg"))
    page.grid.mark(index(page, "v1.jpg"))
    page.menus.run(menu_line(page.bar.verb("share").menu(), "Joindre à un courriel")["id"])
    token, kind, _, text, *_ = page.asked[-1]  # The first time only: where.
    assert kind == "choose" and text == "Où écrivez-vous vos courriels ?" and not page.sending.batch.running
    page.questions.answer(token, True, "0")
    copied(page)
    assert [f.name for f in opened[-1]] == ["v1.jpg", "v0.jpg"] and all(f.exists() for f in opened[-1])
    assert page.notice.text == "Un message s'ouvre dans Thunderbird, avec les 2 photos jointes."

    mail.find = lambda: [Mine(["thunderbird"], "snap.thunderbird", lending)]  # Kept apart: lent to it alone.
    lending.lend_to = lambda who, files: lent.append(who) or [Path("/lent") / f.name for f in files]
    asked = len(page.asked)
    page.actions.item("mail").trigger()
    copied(page)
    assert lent == ["snap.thunderbird"] and opened[-1] == [Path("/lent/v1.jpg"), Path("/lent/v0.jpg")]
    assert len(page.asked) == asked  # Nothing asked again.
    lending.lend_to = lambda who, files: []
    page.actions.item("mail").trigger()
    copied(page)
    assert len(opened) == 2 and page.asked[-1][3] == "Rien n'a été joint."

    mail.find, mail.HEAVY = lambda: [Mine(["thunderbird"]), Web(page.links.get("gmail"))], 10  # Too heavy: asked first.
    page.actions.item("mail").trigger()
    copied(page)
    assert len(opened) == 2 and "refusent" in page.asked[-1][3]
    answer_last(page)
    assert len(opened) == 3

    mail.HEAVY = 18_000_000
    page.actions.item("mailer").trigger()  # « Changer de messagerie… »: in the browser.
    page.questions.answer(page.asked[-1][0], True, "1")
    page.actions.item("mail").trigger()
    copied(page)
    assert "Ctrl+V" in page.asked[-1][3] and len(opened) == 3  # Said before the browser covers us.
    answer_last(page)
    data = QGuiApplication.clipboard().mimeData()
    assert opened[-1] == "gmail" and data.html().count("<img ") == 2
    assert not data.hasUrls()  # Firefox would show the page the first file, and nothing else.
    Web.most = 1
    page.actions.item("mail").trigger()
    assert "que 1 photos" in page.asked[-1][3] and not page.sending.batch.running


def test_photos_go_to_a_folder_or_a_zip_named_and_numbered_as_said(page, root, tmp_path):
    import zipfile
    from PySide6.QtCore import QUrl
    page.sending._folder, key = tmp_path / "copies", tmp_path / "Clé de Nina"
    key.mkdir()
    (root / "Noël" / "film.mp4").write_bytes(b"not a film")
    page.library.refresh(page.library.roots[0])
    page.refresh()
    before, window = snapshot_tree(root), page.sendWindow
    opened, choosing = [], []
    window.opened.connect(lambda: opened.append(window.title))
    window.chooseFolder.connect(lambda: choosing.append(1))
    for name in ("film.mp4", "v0.jpg", "v1.jpg"):
        page.grid.mark(index(page, name))
    share = page.bar.verb("share")
    page.menus.run(menu_line(share.menu(), "Dans un dossier, sur une clé…")["id"])
    assert opened == ["Copier 2 photos dans un dossier"] and window.go == "Choisir le dossier…"
    assert window.aside == "Laissé de côté : 1 vidéo." and "film.mp4" in window.left[0]
    assert window.weight.startswith("Environ 1 Mo")
    window.setSize("full")
    window.accept("Été: chez Nina")
    assert choosing
    window.toFolder(QUrl.fromLocalFile(str(root / "Noël")))  # Among her photos: never.
    assert "n'y écrit rien" in page.asked[-1][4] and not page.sending.batch.running
    window.toFolder(QUrl.fromLocalFile(str(key)))
    copied(page)
    made = key / "Été chez Nina"
    assert sorted(f.name for f in made.iterdir()) == ["Été chez Nina 001.jpg", "Été chez Nina 002.jpg"]
    assert "C'est prêt" in page.asked[-1][3]

    page.menus.run(menu_line(share.menu(), "Clé de Nina")["id"])  # Kept: straight there, as last time.
    assert opened[-1] == "Copier 2 photos dans « Clé de Nina »" and window.size == "full" and window.go == "Copier"
    window.accept("Été chez Nina")
    copied(page)
    assert (key / "Été chez Nina (2)").is_dir() and len(list(made.iterdir())) == 2  # Never over it.
    window.open("folder", [e.path for e in page.library.elements()], "Tout", str(key))
    window.accept("Tout")
    page.stopWork()
    copied(page)
    assert sorted(p.name for p in key.iterdir()) == ["Été chez Nina", "Été chez Nina (2)"]  # Nothing left behind.

    page.menus.run(menu_line(share.menu(), "Dans un seul fichier (zip)…")["id"])
    assert window.size == "mail"
    window.accept("Été")
    copied(page)
    with zipfile.ZipFile(page.outputs.folder / "Été.zip") as z:
        assert sorted(z.namelist()) == ["Été 001.jpg", "Été 002.jpg"] and z.testzip() is None
    key.rename(tmp_path / "ailleurs")  # The key taken away.
    page.menus.run(menu_line(share.menu(), "Clé de Nina")["id"])
    assert "n'est pas là" in page.asked[-1][3]
    assert snapshot_tree(root) == before


def test_photos_go_to_a_nextcloud_seen_by_a_link(page, root, tmp_path):
    from test_nextcloud import Server
    server, opened, asked, accounts = Server(), [], page.asked, page.accounts
    accounts.web, accounts.opener = server.web, opened.append
    secrets = {}
    accounts.vault.put = lambda key, secret: secrets.update({key: secret}) or True
    accounts.vault.get = lambda key: secrets.get(key, "")
    accounts.vault.forget = lambda key: secrets.pop(key, None)

    def done():
        accounts._work.pool.waitForDone()
        accounts._aside.pool.waitForDone()
        QCoreApplication.processEvents()
    before, window = snapshot_tree(root), page.sendWindow
    page.grid.mark(index(page, "v0.jpg"))
    share = page.bar.verb("share")
    page.menus.run(menu_line(share.menu(), "Relier un Nextcloud…")["id"])  # None yet: linked first.
    page.questions.answer(asked[-1][0], True, "http://cloud.exemple.org")
    done()
    assert "protégée" in asked[-1][4] and not opened
    page.menus.run(menu_line(share.menu(), "Relier un Nextcloud…")["id"])
    page.questions.answer(asked[-1][0], True, "cloud.exemple.org")
    done()
    assert opened == [server.BASE + "/ok"]
    accounts._again.timeout.emit()  # Not yet.
    done()
    assert not accounts.clouds and accounts._again.isActive()
    server.agreed = True
    accounts._again.timeout.emit()
    done()
    (cloud,) = accounts.clouds
    assert cloud.user == "nina" and secrets == {cloud.key: "secret"}
    assert "secret" not in page.settings.value("accounts/nextcloud")
    assert window.title == "Envoyer 1 photo sur cloud.exemple.org" and window.online and not window.place
    window.setLasting("week")
    window.accept("Été")
    copied(page)
    assert list(server.tree["PhotoSpaces/Été"]) == ["Été 001.jpg"] and "en ligne" in asked[-1][3]
    answer_last(page)
    assert QGuiApplication.clipboard().text() == server.BASE + "/s/abc"

    server.full = True  # No room: said, nothing left there.
    page.menus.run(menu_line(share.menu(), "cloud.exemple.org")["id"])
    assert window.lasting == "week"  # As last time.
    window.accept("Noël")
    copied(page)
    assert "assez de place" in asked[-1][4] and set(server.tree) == {"", "PhotoSpaces", "PhotoSpaces/Été"}
    accounts.forget(cloud.key)
    answer_last(page)
    done()
    assert not accounts.clouds and not secrets and server.asked[-1][1].endswith("/apppassword")
    assert snapshot_tree(root) == before


def test_a_zip_goes_where_the_person_says_and_there_again(page, tmp_path):
    from PySide6.QtCore import QUrl
    window, there = page.sendWindow, tmp_path / "Mes envois"
    there.mkdir()
    paths = [page.grid.elements[0].path]
    window.open("zip", paths, "Été")
    assert window.place == "Sorties"
    window.toFolder(QUrl.fromLocalFile(str(there)))  # « Changer… »: the window stays.
    assert window.place == str(there) and not page.sending.batch.running
    window.accept("Été")
    copied(page)
    assert (there / "Été.zip").is_file()
    data = QGuiApplication.clipboard().mimeData()  # Copied too, itself, not its pictures.
    assert files_of(data) == [there / "Été.zip"] and data.hasUrls() and not data.hasHtml()
    window.open("zip", paths, "Été")
    assert window.place == str(there)
    there.rename(tmp_path / "ailleurs")  # Taken away: « Sorties ».
    window.open("zip", paths, "Été")
    assert window.place == "Sorties"


def test_a_zip_is_ready_for_a_site_opened_in_the_browser(page, tmp_path, monkeypatch):
    from photospaces.quick.sendwindow import ToSite
    downloads, window, opened = tmp_path / "Téléchargements", page.sendWindow, []
    downloads.mkdir()
    monkeypatch.setattr(ToSite, "usual", staticmethod(lambda page: downloads))
    window.opener = opened.append
    page.grid.mark(index(page, "v0.jpg"))
    page.menus.run(menu_line(page.bar.verb("share").menu(), "Zaclys, album")["id"])
    assert window.title == "Préparer 1 photo pour Zaclys, album" and window.place == str(downloads)
    assert not window.online and "Rien ne part sans vous" in window.where
    window.accept("Été")
    copied(page)
    assert (downloads / "Été.zip").is_file() and "« Été.zip »" in page.asked[-1][4]
    assert "Attention" not in page.asked[-1][4] and not opened  # Nothing opens before she says so.
    answer_last(page)
    assert opened == [str(downloads), "https://zzz.zaclys.com/partage-photos-facile,a75"]


def test_the_book_prints_and_makes_a_web_page_as_shown(app, page, tmp_path):
    from PySide6.QtPrintSupport import QPrinter
    paths = [e.path for e in page.grid.elements]
    album = page.controller.create_album("Été", paths)
    page.library.collections.set_caption(album.id, page.library.ids_of([paths[0]])[0], "Le phare")
    page.book.open(paths, None, "Été", album.id)
    page.book.setTemplate("book-four")
    menu = page.book.outputMenu()
    assert [m["text"] for m in menu] == ["Faire un PDF…", "Imprimer…", "Faire une page Web…"]
    page.menus.run(menu[2]["id"])  # The Web page.
    answer_last(page)
    page.outputs.wait()
    app.processEvents()
    folder = page.outputs.last
    assert folder.name == "Été" and "Le phare" in (folder / "index.html").read_text(encoding="utf-8")

    printer = QPrinter()  # No dialog: a printer that writes a file.
    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    printer.setOutputFileName(str(tmp_path / "imprimé.pdf"))
    page.printer = printer
    page.menus.run(page.book.outputMenu()[1]["id"])
    assert page.asked[-1][3] == "« Été » : 8 photos sur 3 pages."  # Four a page, a page a day.
    answer_last(page)
    page.outputs.wait()
    app.processEvents()
    assert (tmp_path / "imprimé.pdf").read_bytes().startswith(b"%PDF")
    assert page.asked[-1][3] == "Les pages sont parties vers l'imprimante."
    page.book.close()


def test_the_current_photo_stays_even_when_its_element_was_made_again(page):
    from dataclasses import replace
    grid = page.grid
    grid.set_current(3)
    kept = grid.element(3)
    grid.set_elements(list(grid.elements), kept)  # The same object.
    assert grid.current == 3
    remade = [replace(e) for e in grid.elements]  # Read again: other objects, same paths.
    grid.set_elements(remade, kept)
    assert grid.current == 3 and grid.element(3) is remade[3]
    grid.set_elements(remade[:2], kept)  # Gone: the first one.
    assert grid.current == 0


def test_the_person_makes_a_page_of_their_own_keeps_it_and_finds_it_again(page):
    lib, book = page.library, page.book
    page.actions.item("book").trigger()
    book.choose("pattern", "1+2")  # One wide photo, two under it.
    assert book.template == "" and book.templateName.startswith("Ma page")
    assert book.book.template.per_page == 3  # (A chapter may fill it less.)
    book.choose("fill", True)
    assert all(f["fill"] for f in book.pages[0]["frames"] if f["kind"] == "photo")
    book.keepTemplate()
    token, *_ = page.asked[-1]
    page.questions.answer(token, True, "Vacances")
    own = next(iter(lib.layouts))
    assert book.template == own.id and book.templateName == "Vacances"
    assert [t["label"] for t in book.templates if t["own"]] == ["Vacances"]
    book.chooseTemplate("book-two")
    book.choose("pattern", "1+2")
    book.choose("fill", True)  # The same choices: the template they are.
    assert book.template == own.id
    book.close()
    page.actions.item("book").trigger()  # Next time: the last page chosen.
    assert book.template == own.id
    book.deleteTemplate(own.id)
    token, *_ = page.asked[-1]
    page.questions.answer(token, True, "")
    assert list(lib.layouts) == [] and book.template == "" and book.choices["pattern"] == "1+2"
    page.controller.undo_stack.undo()
    assert book.template == own.id


def test_a_page_of_the_book_is_laid_out_on_its_own_and_its_photos_moved(page):
    from photospaces.presentation.viewers import PageLayout
    lib, book = page.library, page.book
    paths = [e.path for e in page.grid.elements]
    album = page.controller.create_album("Été", paths)
    page.book.open(paths, None, "Été", album.id)
    book.togglePanel()
    first = [len([f for f in p["frames"] if f["kind"] == "photo"]) for p in book.pages]
    book.choosePage(1)  # The right page: the panel's choices are for it.
    assert book.scope == 1 and book.scopeText == "Page 2" and book.pages[1]["chosen"]
    book.choose("pattern", "1")
    assert book.pageOwn and book.pages[1]["own"] and book.template == "book-one"
    assert len([f for f in book.pages[1]["frames"] if f["kind"] == "photo"]) == 1
    assert [len([f for f in p["frames"] if f["kind"] == "photo"]) for p in book.pages][0] == first[0]
    book.wholeBook()
    assert book.template == "book-two"  # The rest of the book.
    # Moving a photo: the album's order, a step to undo.
    second = book.pages[0]["frames"]
    photos = [f["path"] for f in second if f["kind"] == "photo"]
    book.choosePhoto(photos[0])
    assert not book.canEarlier and book.canLater
    book.move(+1)
    members = lib.collections.get(album.id).members
    assert lib.ids_of([Path(photos[1])])[0] == members[0] and lib.ids_of([Path(photos[0])])[0] == members[1]
    assert [f["path"] for f in book.pages[0]["frames"] if f["kind"] == "photo"][:2] == photos[::-1]
    page.controller.undo_stack.undo()
    assert [f["path"] for f in book.pages[0]["frames"] if f["kind"] == "photo"][:2] == photos
    book.keep()  # Its page of its own, kept with the album.
    kept = lib.collections.get(album.id).view("book")
    assert kept["pages"] == {"1": {"template": "book-one", "layout": PageLayout("1").to_dict()}}
    book.close()
    book.open(paths, None, "Été", album.id)
    assert book.pages[1]["own"]


# -- faces to name (quick/faces.py) -----------------------------------------------------

@pytest.fixture
def face_page(app, root, tmp_path):
    np = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    from photospaces.core.faces import MODELS, Face, FaceCache, FaceRecogniser
    from photospaces.core.objects import ObjectCache, ObjectRecogniser
    from photospaces.core.recognition import Recognition
    library = Library()
    library.open_folder(root)
    models = tmp_path / "models"
    recognition = Recognition(models, [FaceRecogniser(FaceCache()), ObjectRecogniser(ObjectCache())])
    page = MainPage(library, settings=QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat),
                    outputs=tmp_path / "Sorties", recognition=recognition)
    page.asked = []
    page.questions.ask.connect(lambda *args: page.asked.append(args))
    page.grid.set_width(3 * 240 + 2 * 12)

    def faces_of(seed, n):  # n faces of one person.
        rng = np.random.default_rng(seed)
        centre = rng.normal(size=128)
        vectors = [centre / np.linalg.norm(centre) + rng.normal(size=128) * 0.01 for _ in range(n)]
        return [Face((0.3, 0.2, 0.2, 0.25), 0.9, (v / np.linalg.norm(v)).astype(np.float32).tobytes())
                for v in vectors]
    page.fill_models = lambda: [(models.mkdir(exist_ok=True), (models / m.file).write_bytes(b"x"))
                                for m in MODELS]
    page.faces_of = faces_of
    yield page
    page.stop()


def test_faces_are_looked_for_only_after_the_download_is_accepted(face_page):
    page = face_page
    page.setTab("tags")
    line = next(l for l in page.column.end if l["key"] == "recognise")
    assert line["label"] == "Reconnaître les visages…"
    page.column.choose("recognise")
    token, kind, title, text = page.asked[-1][:4]
    assert kind == "confirm" and "Mo" in text  # Nothing downloaded without the person's yes.
    page.questions.answer(token, False, "")
    assert not page.controller.recognising()


def found_faces(page):
    """Four faces of one person on « Vacances », two of another on « Noël »."""
    lib = page.library
    vacances = sorted((e for e in lib.elements() if e.path.parent.name == "Vacances"), key=lambda e: e.name)
    noel = sorted((e for e in lib.elements() if e.path.parent.name == "Noël"), key=lambda e: e.name)
    page.controller.faces.put([(e, [f]) for e, f in zip(vacances, page.faces_of(1, 4))]
                              + [(e, [f]) for e, f in zip(noel, page.faces_of(2, 2))])
    page.setTab("tags")
    page.refresh()
    page.column.rebuild()


def test_the_tab_tags_shows_the_faces_by_likeness_with_checks_of_their_own(face_page):
    page, lib = face_page, face_page.library
    page.controller.check_all([next(iter(lib.elements())).path])  # A photo checked, tab « Photos ».
    found_faces(page)
    assert page.currentTab == "tags" and page.view.source.key == "faces:unnamed"
    assert [(l["label"], l["count"]) for l in page.column.lines if l["kind"] == "entry"] == [
        ("À nommer", "6"), ("Non identifiés", "0")]
    assert [d.group.title for d in page.grid.days] == ["Visages semblables"] * 2
    tile = page.grid.data(page.grid.index(1), page.grid.TILES)[0]
    assert tile["src"].startswith("image://face/") and tile["w"] == tile["h"]
    assert page.checks.text == "Rien de coché"  # The photo's check stays in its tab.
    page.checks.toggleDay(0)
    assert page.checks.text == "4 visages cochés" and len(lib.selection) == 1
    shown = {k: page.actions.item(k).shown for k in ("name_new", "unidentify", "trash", "rate")}
    assert shown == {"name_new": True, "unidentify": True, "trash": False, "rate": False}
    page.undo()  # The checks of the faces, on the one undo stack.
    assert page.checks.count == 0
    page.setTab("photos")
    assert page.view.source.key == "all" and page.checks.text == "1 photo cochée"


def test_naming_the_faces_checked_new_then_by_completion(face_page):
    page, lib = face_page, face_page.library
    found_faces(page)
    page.checks.toggleDay(0)
    page.actions.run(Invocation("name_new", "", "Nouvelle personne"))
    page.questions.answer(page.asked[-1][0], True, "Mamie")
    mamie = lib.people.find("Mamie")
    assert mamie is not None and page.checks.count == 0
    assert [(l["label"], l["count"]) for l in page.column.lines if l["kind"] == "entry"] == [
        ("À nommer", "2"), ("Non identifiés", "0"), ("Mamie", "4")]
    page.actions.typed("nommer ma", False)  # « Que faire ? » completes the people named.
    assert any(s.text == "Nommer : Mamie" for s in page.suggestions.items)
    page.suggestions.hide()
    page.checks.toggleDay(0)  # The other two: Mamie too, by the menu.
    menu = page.bar.verb("say").menu()
    assert [i["text"] for i in menu] == ["2 visages cochés", "Chercher ou ajouter une personne…", "Qui", "Mamie",
                                         "Non identifié"]
    page.menus.run(menu_line(menu, "Mamie")["id"])
    assert page.grid.elements == [] and len(list(lib.people)) == 1
    page.undo()
    assert len(page.grid.elements) == 2


def test_a_person_has_her_faces_then_those_like_her_and_her_photos_on_the_main_page(face_page):
    page, lib = face_page, face_page.library
    found_faces(page)
    first = page.grid.elements[:2]
    page.controller.set_selection(frozenset(m.key for m in first), "Coche", selection=page.selection)
    page.actions.run(Invocation("name_new", "Lucie", "Nouvelle personne « Lucie »"))
    lucie = lib.people.find("Lucie")
    page.column.choose(f"faces:{lucie.id}")
    assert [i["text"] for i in page.column.lineMenu(f"faces:{lucie.id}")] == [
        "Lucie", "Voir ses photos", "Date de naissance…", "Renommer…", "Supprimer…"]
    assert [m.state for m in page.grid.elements] == ["named", "named", "recognised", "recognised"]
    (line,) = [l for l in page.column.lines if l["key"] == f"faces:{lucie.id}"]
    assert line["count"] == "4" and "dont 2 reconnus automatiquement" in line["tooltip"]
    assert not lib.people.tags(lucie.id)[2:]  # Never written as the person's word.
    assert page.actions.item("confirm_person").shown and page.actions.item("not_person").shown
    page.controller.set_selection(frozenset({page.grid.elements[3].key}), "Coche", selection=page.selection)
    page.actions.run(page.actions.invocation(core_find("not_person")))  # « Pas Lucie »: not proposed again.
    assert len(page.grid.elements) == 3
    page.controller.set_selection(frozenset({page.grid.elements[2].key}), "Coche", selection=page.selection)
    page.actions.run(page.actions.invocation(core_find("confirm_person")))
    assert [m.state for m in page.grid.elements] == ["named"] * 3
    page.menus.run(menu_line(page.column.lineMenu(f"faces:{lucie.id}"), "Voir ses photos")["id"])
    assert page.currentTab == "photos" and page.search.tags[-1]["label"] == "Personne : Lucie"
    assert len(page.grid.elements) == 3
    page.undo()  # « C'est Lucie » undone: recognised still, her photos the same.
    assert len(lib.people.tags(lucie.id)) == 2 and len(page.grid.elements) == 3


def test_the_sheet_says_a_face_recognised_and_lets_it_be_put_right(face_page):
    page, lib = face_page, face_page.library
    found_faces(page)
    page.controller.set_selection(frozenset(m.key for m in page.grid.elements[:2]), "Coche", selection=page.selection)
    page.actions.run(Invocation("name_new", "Lucie", "Nouvelle personne « Lucie »"))
    lucie = lib.people.find("Lucie")
    evident = next(m for m in lib.faces.members(lib) if m.state == "recognised")
    page.setTab("photos")
    page.grid.set_current(page.grid.index_of(evident.path))
    page.sheet.toggle()

    def faces():
        return next(s for s in page.sheet.sections if s["key"] == "people")["faces"]
    assert [(f["name"], f["recognised"], f["unnamed"]) for f in faces()] == [("Lucie", True, False)]
    menu = page.sheet.faceMenu(0)
    assert [i["text"] for i in menu][:3] == ["Ce visage", "Chercher ou ajouter une personne…", "Qui"]
    assert menu_line(menu, "C'est Lucie")
    page.menus.run(menu_line(menu, "Pas Lucie")["id"])
    assert [(f["name"], f["unnamed"]) for f in faces()] == [("À nommer", True)]
    assert evident.element.id not in lib.faces.recognised(lib, lucie.id)


def test_faces_left_unidentified_go_to_their_line(face_page):
    page, lib = face_page, face_page.library
    found_faces(page)
    page.checks.toggleDay(2)
    page.actions.run(Invocation("unidentify", "", "Non identifié"))
    assert [(l["label"], l["count"]) for l in page.column.lines if l["kind"] == "entry"] == [
        ("À nommer", "4"), ("Non identifiés", "2")]
    page.column.choose("faces:unidentified")
    assert len(page.grid.elements) == 2


def test_a_band_says_at_once_who_all_its_faces_are_or_that_they_are_nobody(face_page):
    from photospaces.core import View
    from photospaces.core.naming import FacesSource
    page, lib = face_page, face_page.library
    np = pytest.importorskip("numpy")
    from photospaces.core.faces import Face
    axes = np.linalg.qr(np.random.default_rng(3).normal(size=(128, 7)))[0].T  # Alike by 0.5: proposed, not evident.
    faces = [Face((0.3, 0.2, 0.2, 0.25), 0.9, ((axes[0] + axes[i + 1]) / np.sqrt(2)).astype(np.float32).tobytes())
             for i in range(6)]
    page.controller.faces.put([(e, [f]) for e, f in zip(sorted(lib.elements(), key=lambda e: e.name), faces)])
    page.setTab("tags")
    page.refresh()

    def verbs():
        return page.grid.data(page.grid.index(0), page.grid.VERBS)
    assert verbs() == ["Non identifiés"]
    page.actions.host.name_faces([m.key for m in page.grid.elements[:2]], "Lucie", new=True)
    lucie = lib.people.find("Lucie")
    assert verbs() == ["C'est Lucie", "Non identifiés"]
    assert page.grid.data(page.grid.index(1), page.grid.VERBS) == []  # A header's alone.
    page.checks.sayOfDay(0, 0)
    assert len(lib.people.tags(lucie.id)) == 6 and page.grid.elements == []
    page.undo()  # One step.
    assert len(page.grid.elements) == 4
    page.checks.sayOfDay(0, 1)
    assert page.grid.elements == [] and lib.faces.counts(lib)["unidentified"] == 4
    page.undo()
    page.set_view(View(FacesSource(person_id=lucie.id, label="Lucie")))
    rows = [i for i, r in enumerate(page.grid.rows) if r.kind == "day"]
    assert [len(page.grid.data(page.grid.index(r), page.grid.VERBS)) for r in rows] == [0, 2]  # Hers; « Peut-être ».


def test_the_screen_stays_where_it_was_when_what_is_shown_changes(face_page):
    """Scrolled away from the current photo: it went back to it at every action."""
    page, lib = face_page, face_page.library
    elements = sorted(lib.elements(), key=lambda e: e.name)
    page.controller.faces.put([(e, [f]) for e, f in zip(elements, [
        f for seed in range(4) for f in page.faces_of(seed + 1, 2)])])
    page.setTab("tags")
    grid = page.grid
    assert grid.held() == []  # A new view: from the top.
    order = [m.key for m in grid.elements]
    grid.seen(4, 7)  # The third and fourth groups on screen; the current one is the first.
    page.refresh()
    assert grid.current == 0 and grid.held() == [5, 5, False] and grid.held() == []  # Once.
    assert grid.headOf(5) == 4 and grid.headOf(4) == 4 and grid.headOf(0) == 0
    grid.seen(4, 7)
    moved = []
    grid.currentRowChanged.connect(moved.append)
    page.checks.toggleDay(4)  # Where the person works; the page does not move.
    assert moved == []
    assert grid.elements[grid.current].key == order[4]
    page.actions.run(Invocation("unidentify", "", "Non identifié"))
    assert grid.held() == [5, 5, True] and grid.elements[grid.current].key == order[6]  # What follows, in its place.


def test_after_naming_the_cursor_stays_where_the_faces_were(face_page):
    """It went back to the first face of the page: the round mark did not move
    it, and the current face gone, it started again at the top."""
    page, lib = face_page, face_page.library
    elements = sorted(lib.elements(), key=lambda e: e.name)
    faces = [f for seed in range(4) for f in page.faces_of(seed + 1, 2)]  # Four people, twice each.
    page.controller.faces.put([(e, [f]) for e, f in zip(elements, faces)])
    page.setTab("tags")
    page.refresh()
    grid = page.grid
    order = [m.key for m in grid.elements]
    grid.mark(2)  # The second group, by the round marks.
    assert grid.current == 2
    grid.mark(3)
    page.actions.run(Invocation("name_new", "Paul", "Nouvelle personne « Paul »"))
    assert [m.key for m in grid.elements] == order[:2] + order[4:]
    assert grid.elements[grid.current].key == order[4]  # What follows them, not the first.
    grid.press(5, 0)  # The last group: nothing after it, the one before.
    grid.mark(4)
    grid.mark(5)
    page.actions.run(Invocation("unidentify", "", "Non identifié"))
    assert grid.elements[grid.current].key == order[5]


def test_a_face_confirmed_goes_up_with_hers_the_cursor_does_not_follow_it(face_page):
    page, lib = face_page, face_page.library
    found_faces(page)
    page.controller.set_selection(frozenset({page.grid.elements[0].key}), "Coche", selection=page.selection)
    page.actions.run(Invocation("name_new", "Lucie", "Nouvelle personne « Lucie »"))
    page.column.choose(f"faces:{lib.people.find('Lucie').id}")
    grid = page.grid
    assert [m.state for m in grid.elements] == ["named"] + ["recognised"] * 3
    following = grid.elements[3].key
    grid.mark(2)
    page.actions.run(page.actions.invocation(core_find("confirm_person")))
    assert grid.elements[grid.current].key == following


def test_the_face_picture_is_a_square_around_the_face(root):
    from photospaces.quick.providers import face_picture
    picture = face_picture(root / "Vacances" / "v0.jpg", (0.4, 0.4, 0.1, 0.1), 64)
    assert picture.size == (64, 64)




def test_the_kind_of_tag_is_chosen_from_a_list_the_kinds_to_come_greyed(face_page):
    page = face_page
    page.setTab("tags")
    assert page.column.tagKind == "Personnes"
    items = page.column.tagKindMenu()
    assert [(i["text"], i["enabled"]) for i in items] == [
        ("✓ Personnes", True), ("Objets", True), ("Lieux", True), ("Événements", True), ("Toutes les étiquettes  (bientôt)", False),
        ("Autres données", True)]


def entries(page):
    return [(l["depth"], l["label"], l["count"]) for l in page.column.lines if l["kind"] == "entry"]


def test_things_proposed_are_confirmed_from_the_tab_and_found_on_the_photos(face_page):
    page, lib = face_page, face_page.library
    objects = page.recognisers["objects"].recogniser
    passerine = objects.thing("passerine.n.01").classes[0]
    photos = sorted((e for e in lib.elements() if e.kind.value == "photo"), key=lambda e: e.name)[:3]
    objects.cache.put([(e, [(passerine, 0.9)]) for e in photos])
    page.setTab("tags")
    page.set_tag_kind("things")
    assert page.view.source.key == "things:proposed" and len(page.grid.elements) == 3
    assert page.grid.days[0].title.startswith("Peut-être : Passereaux")
    assert entries(page) == [(0, "À confirmer", "3"), (0, "Animaux", "3")]  # The roots, closed.
    page.column.choose("thing:animal.n.01")  # One click: its photos, its branch open.
    assert page.view.source.key == "thing:animal.n.01"
    assert entries(page)[1:] == [(0, "Animaux", "3"), (1, "Oiseaux", "3")]
    page.column.choose("thing:animal.n.01")  # Again, open and shown: closed.
    assert entries(page)[1:] == [(0, "Animaux", "3")]
    page.column.choose("things:proposed")
    assert page.checks.text == "Rien de coché"
    page.checks.toggleDay(0)
    assert page.checks.count == 3 and len(lib.selection) == 0  # The tab's own checks.
    menu = [i["text"] for i in page.bar.verb("say").menu()]
    assert menu[:8] == ["3 photos cochées", "Chercher ou ajouter une catégorie…", "Ce qu'on y voit", "C'est bien cela", "Pas cela", "Passereaux", "Oiseaux",
                        "Aussi"]
    assert menu[7:] == ["Aussi", "Qui", "Où", "À quelle occasion", "Commentaire…"]
    page.actions.run(Invocation("confirm_thing", "", "C'est bien cela"))
    assert page.grid.elements == [] and page.checks.count == 0
    assert lib.things.of("passerine.n.01") is not None
    passerines = lib.things.of("passerine.n.01").id
    assert {l.attributes.get("by") for l in lib.engine.links("tagged", target=passerines)} == {"objects:1"}
    assert lib.things.of("animal.n.01") is not None  # Its parents made with it, in the universe.
    page.column.choose("thing:animal.n.01")
    page.column.choose("thing:bird.n.01")
    assert entries(page)[1:] == [(0, "Animaux", "3"), (1, "Oiseaux", "3"), (2, "Passereaux", "3")]
    assert len(page.grid.elements) == 3
    assert page.grid.days[0].title.startswith("Passereaux")  # Confirmed: no « Peut-être ».
    page.controller.set_selection(frozenset({page.grid.elements[0].path}), "Coche", selection=page.selection)
    page.actions.run(page.actions.invocation(core_find("refuse_thing")))  # « Pas cela »: not a passerine.
    assert len(page.grid.elements) == 3  # Still a bird, maybe: proposed as « Oiseaux ».
    assert page.grid.days[-1].title.startswith("Peut-être : Oiseaux")
    page.setTab("photos")
    page.search.typed("anim", True)
    found = next(s for s in page.suggestions.items if s.criterion is not None and s.text == "Objet : Animaux")
    assert found.count == 2  # A category's filter finds what is under it.
    page.undo()  # The refusal,
    page.undo()  # the check before it,
    page.undo()  # then the confirmation: back to be confirmed.
    assert lib.things.of("passerine.n.01") is None  # Made by the confirmation: gone with it.
    page.setTab("tags")
    assert page.view.source.key == "thing:bird.n.01" and len(page.grid.elements) == 3  # All proposed again.


def test_the_person_makes_and_arranges_her_categories(face_page):
    """The « … » of a category's line: under it, elsewhere, elsewhere too; a new one said of photos."""
    page, lib = face_page, face_page.library
    objects = page.recognisers["objects"].recogniser
    photos = sorted((e for e in lib.elements() if e.kind.value == "photo"), key=lambda e: e.name)[:2]
    objects.cache.put([(e, [(objects.thing("passerine.n.01").classes[0], 0.9)]) for e in photos])
    page.setTab("tags")
    page.set_tag_kind("things")
    page.column.choose("thing:animal.n.01")
    menu = page.column.lineMenu("thing:bird.n.01")
    assert [i["text"] for i in menu] == ["Oiseaux", "Nouvelle catégorie dessous…", "Renommer…",
                                         "Déplacer vers", "Aussi dans"]  # On no photo yet, not hers.
    page.menus.run(menu_line(menu, "Nouvelle catégorie dessous…")["id"])
    page.questions.answer(page.asked[-1][0], True, "Rouges-gorges")
    assert (2, "Rouges-gorges", "0") in entries(page)  # Its branch open: seen.
    page.undo()
    assert not any(label == "Rouges-gorges" for _, label, _ in entries(page))
    page.actions.host.add_category(lib.things.of("bird.n.01").id, "Rouges-gorges")
    hers = lib.things.find("Rouges-gorges").key
    there = page.menus.open(menu_line(page.column.lineMenu(f"thing:{hers}"), "Déplacer vers")["id"])
    page.menus.run(menu_line(there, "En haut de la liste")["id"])
    assert (0, "Rouges-gorges", "0") in entries(page)
    page.column.choose("thing:bird.n.01")
    page.checks.toggleDay(0)
    page.actions.run(Invocation("new_thing", "Mésange bleue", ""))
    assert lib.things.path(lib.things.find("Mésange bleue").key) == "Animaux › Oiseaux › Mésange bleue"
    assert len(lib.things.tagged(lib.things.find("Mésange bleue").id)) == 2
    page.column.choose(f"thing:{hers}")
    assert page.view.source.thing == hers and page.grid.elements == []
    page.actions.run(Invocation("rename", "Buses", ""), Subject(id=hers, name="Rouges-gorges"))
    assert "Buses" in page.view.source.tag(lib)
    page.actions.run(Invocation("delete", "", ""), Subject(id=hers, name="Buses"))
    assert page.view.source.key == "things:proposed"  # Gone: what it showed too.


def test_a_place_and_an_event_are_put_elsewhere_from_their_line(page):
    lib, ids = page.library, [e.id for e in page.library.elements()]
    brittany = LOCATABLE.locate_new(lib, ids[:2], "Bretagne").id
    mount = LOCATABLE.locate_new(lib, ids[2:4], "Mont-Saint-Michel").id
    party = DATABLE.put_in_new(lib, ids[:2], "Chez Paul").id
    page.set_tag_kind("places")
    page.setTab("tags")
    page.column.rebuild()
    assert entries(page)[1:] == [(0, "Bretagne", "2"), (0, "Mont-Saint-Michel", "2")]
    there = page.menus.open(menu_line(page.column.lineMenu(f"place:{mount}"), "Déplacer vers")["id"])
    assert [i["text"] for i in there][1:] == ["Chercher dans la liste…", "Revenir", "Bretagne"]  # At the top already.
    page.menus.run(menu_line(there, "Bretagne")["id"])
    assert entries(page)[1:] == [(0, "Bretagne", "4"), (1, "Mont-Saint-Michel", "2")]  # Its branch open.
    page.undo()
    assert lib.places.get(mount).parent is None and lib.places.get(brittany) is not None
    page.set_tag_kind("events")
    there = page.menus.open(menu_line(page.column.lineMenu(f"event:{party}"), "Déplacer vers")["id"])
    page.menus.run(menu_line(find_in(page, there, "voyag"), "Voyages")["id"])
    assert entries(page)[1:] == [(0, "Voyages", "2"), (1, "Chez Paul", "2")]


def test_things_are_settled_as_shown_in_one_step_and_nothing_is_said_of_a_photo_not_shown(face_page):
    page, lib = face_page, face_page.library
    objects = page.recognisers["objects"].recogniser
    bird, boat = (objects.thing(k).classes[0] for k in ("passerine.n.01", "vessel.n.02"))
    one, two, aside = sorted((e for e in lib.elements() if e.kind.value == "photo"), key=lambda e: e.name)[:3]
    objects.cache.put([(one, [(bird, 0.9)]), (two, [(boat, 0.9)]), (aside, [(boat, 0.9)])])
    page.setTab("tags")
    page.set_tag_kind("things")
    page.column.choose("thing:animal.n.01")  # ``one`` alone.
    page.actions.host.confirm_thing([one.path, aside.path], "")
    assert set(lib.things.said()[0]) == {one.id}
    page.undo()
    page.column.choose("things:proposed")
    page.actions.host.confirm_thing([one.path, two.path], "")
    assert lib.things.said()[0] == {one.id: {"passerine.n.01"}, two.id: {"vessel.n.02"}}
    page.undo()  # Two categories, one step.
    assert lib.things.said()[0] == {}


def test_each_kind_of_tag_is_found_again_as_it_was_left(face_page):
    """A perspective per tab and kind of tag (presentation/perspectives): view, search, checks."""
    page, lib = face_page, face_page.library
    objects = page.recognisers["objects"].recogniser
    photos = sorted((e for e in lib.elements() if e.kind.value == "photo"), key=lambda e: e.name)[:2]
    objects.cache.put([(e, [(objects.thing("passerine.n.01").classes[0], 0.9)]) for e in photos])
    page.setTab("tags")
    page.set_tag_kind("things")
    page.column.choose("thing:animal.n.01")
    page.checks.toggleDay(0)
    assert page.checks.count == 2
    page.set_tag_kind("people")
    assert page.view.source.key == "faces:unnamed" and page.checks.count == 0  # Its own.
    page.setTab("photos")
    assert page.view.source.key == "all" and page.selection is lib.selection
    page.setTab("tags")
    page.set_tag_kind("things")
    assert page.view.source.key == "thing:animal.n.01" and page.checks.count == 2  # As left.
    assert set(page.perspectives) == {"photos", "tags:people", "tags:things"}


def test_other_data_shows_the_cameras_with_their_own_verbs(page):
    """« Autres données » (core/records): cameras as cards, filtered, with their own verbs."""
    from photospaces.presentation.actions import Invocation
    from photospaces.core.search import Query
    from photospaces.core.attributes import parse_term
    lib = page.library
    nikon = [e for e in lib.elements() if e.path.parent.name == "Vacances"]
    phone = [e for e in lib.elements() if e.path.parent.name == "Noël"]
    lib.apply_dates([(e.path, e.taken_at, (40, 30), "NIKON Z 5") for e in nikon]
                    + [(e.path, e.taken_at, (40, 30), "Apple iPhone 12") for e in phone])
    page.set_tag_kind("data")
    page.setTab("tags")
    assert page.view.source.key == "data:cameras"
    assert [e.name for e in page.grid.elements] == ["NIKON Z 5", "Apple iPhone 12"]  # Most photos first.
    assert page.grid.days[0].title == "Propriétaire à dire"
    page.set_query(Query().add(parse_term("décembre 2019")))  # The filter still works: by their photos.
    assert [e.name for e in page.grid.elements] == ["Apple iPhone 12"]
    page.set_query(Query())
    page.checks.toggleDay(0)
    assert page.checks.text == "2 appareils cochés"
    page.selection.uncheck([page.grid.elements[1].key])
    page.actions.run(Invocation("camera_owner_new", "Papa", "Propriétaire : « Papa »"))
    assert lib.cameras.owner("NIKON Z 5", lib.people)[1].name == "Papa"
    assert page.grid.days[0].title == "Appareils de Papa"
    page.actions.run(Invocation("camera_clock", "-1 h", "Horloge : -1 h"))
    assert lib.cameras.get("NIKON Z 5").offset == -3600
    assert "horloge −1 h" in page.grid.elements[0].caption
    page.controller.undo_stack.undo()
    assert lib.cameras.get("NIKON Z 5").offset == 0
    page.actions.run(Invocation("camera_photos", "", "Voir ses photos"))
    assert page.tab == "photos" and [c.label for c in page.query.criteria] == ["Appareil : NIKON Z 5"]
    assert sorted(e.name for e in page.grid.elements) == sorted(e.name for e in nikon)


def test_places_are_said_by_outing_and_found_by_their_branch(page):
    """« Lieux » (core/places): À localiser by outing; « Localiser… » makes or finds a place."""
    from photospaces.presentation.actions import Invocation
    from photospaces.core.search import Query, TagCriterion
    lib = page.library
    page.set_tag_kind("places")
    page.setTab("tags")
    assert page.view.source.key == "places:unlocated"
    assert [d.title for d in page.grid.days] == ["Mardi 24 décembre 2019, 10 h 00 – 11 h 00",
                                                  "Lundi 1 juillet 2019, 10 h 00 – 15 h 00"]  # Latest first.
    summer = page.grid.days[1]
    page.selection.check_all([e.path for e in page.grid.elements[summer.first:summer.last]])  # The summer outing.
    page.actions.run(Invocation("locate_new", "Bretagne", "Localiser : « Bretagne »"))
    bretagne = lib.places.find("Bretagne").id
    assert [d.title for d in page.grid.days] == ["Mardi 24 décembre 2019, 10 h 00 – 11 h 00"]  # Located: gone.
    page.column.choose(f"place:{bretagne}")
    assert len(page.grid.elements) == 6 and page.checks.count == 0  # Located: unchecked.
    page.selection.check_all([page.grid.elements[0].path])
    page.actions.run(Invocation("locate_new", "Cancale", "Localiser : « Cancale »"))  # Made in the place shown.
    cancale = lib.places.find("Cancale")
    assert cancale.parent == bretagne and lib.places.title(cancale.id) == "Cancale (Bretagne)"
    assert len(page.grid.elements) == 6  # Bretagne finds Cancale's too.
    page.setTab("photos")
    page.set_query(Query().add(TagCriterion(bretagne, "Bretagne")))
    assert len(page.grid.elements) == 6
    page.set_query(Query().add(TagCriterion(cancale.id, "Cancale")))
    assert len(page.grid.elements) == 1
    page.controller.undo_stack.undo()
    assert lib.places.find("Cancale") is None and len(page.grid.elements) == 0


def test_a_located_photo_proposes_its_place_to_its_outing(page):
    """A photo located proposes its place to the rest of its outing (core/places.proposals)."""
    from photospaces.presentation.actions import Invocation
    lib = page.library
    page.set_tag_kind("places")
    page.setTab("tags")
    summer = page.grid.days[1]
    first = page.grid.elements[summer.first].path
    page.selection.check_all([first])
    page.actions.run(Invocation("locate_new", "Cancale", "Localiser : « Cancale »"))
    cancale = lib.places.find("Cancale").id
    assert [d.title.split(" · ")[0] for d in page.grid.days] == ["Mardi 24 décembre 2019, 10 h 00 – 11 h 00",
                                                                "Peut-être : Cancale"]
    proposed = lib.places.proposals(lib)
    assert len(proposed) == 5 and {p.subject for p in proposed.values()} == {cancale}
    assert {p.by for p in proposed.values()} == {"outings:1"}
    maybe = page.grid.days[1]
    paths = [e.path for e in page.grid.elements[maybe.first:maybe.last]]
    page.selection.check_all(paths[:2])
    page.actions.run(Invocation("locate_proposed", "", "C'est bien ici"))
    links = lib.engine.links("tagged", target=cancale)
    assert len(links) == 3 and sorted(str(l.attributes.get("by")) for l in links) == ["None", "outings:1", "outings:1"]
    assert page.checks.count == 0  # Gone from « À localiser ».
    page.selection.check_all([paths[2]])
    page.actions.run(Invocation("unlocate", "", "Pas ici"))  # Refused: never proposed there again.
    assert len(lib.places.proposals(lib)) == 2
    page.column.choose(f"place:{cancale}")
    # Said at 10, 11, 12 h; proposed at 14, 15 h (13 h refused: not shown, the gap cuts the outing).
    assert [d.title.split(" · ")[0] for d in page.grid.days] == ["Lundi 1 juillet 2019, 10 h 00 – 12 h 00",
                                                                "Peut-être"]
    assert len(page.grid.elements) == 5  # Three said, two proposed.


def test_a_place_is_searched_online_only_after_a_warning(page):
    """« Chercher le lieu en ligne… » (quick/online.py): warned, chosen, put in its place; never online here."""
    import json
    from photospaces.presentation.actions import Invocation
    from photospaces.core.online import Nominatim, OnlineServices
    sent = []
    cancale = {"name": "Cancale", "addresstype": "town", "lat": "48.676", "lon": "-1.852",
               "osm_type": "relation", "osm_id": 74823, "extratags": {"wikidata": "Q211385"},
               "address": {"town": "Cancale", "county": "Ille-et-Vilaine", "state": "Bretagne", "country": "France"}}
    page.online.services = OnlineServices([Nominatim(lambda url, h: sent.append(url) or json.dumps([cancale]).encode())])
    page.online.background = False
    lib = page.library
    page.set_tag_kind("places")
    page.setTab("tags")
    paths = [e.path for e in page.grid.elements[:2]]
    page.selection.check_all(paths)
    page.actions.run(Invocation("locate_online", "Cancale", "Chercher « Cancale » en ligne"))
    token, kind, *_ = page.asked[-1]
    assert kind == "warn" and "OpenStreetMap" in page.asked[-1][3] and not sent  # Nothing left yet.
    page.questions.answer(token, False, "")  # « Ne rien envoyer ».
    assert not sent
    page.actions.run(Invocation("locate_online", "Cancale", "Chercher « Cancale » en ligne"))
    page.questions.answer(page.asked[-1][0], True, "remember")  # Sent, and not warned again.
    assert len(sent) == 1
    token, kind, *_, choices = page.asked[-1]
    assert kind == "choose" and choices == "Cancale, Ille-et-Vilaine, Bretagne, France"
    page.questions.answer(token, True, "0")
    place = lib.places.find("Cancale")
    assert [p.name for p in lib.places.chain(place.id)] == ["France", "Bretagne", "Ille-et-Vilaine", "Cancale"]
    assert {lib.places.located()[i] for i in lib.ids_of(paths)} == {place.id}
    page.selection.check_all([page.grid.elements[0].path])
    page.actions.run(Invocation("locate_online", "Cancale", "Chercher « Cancale » en ligne"))
    assert page.asked[-1][1] == "choose" and len(sent) == 2  # « Ne plus me prévenir » kept.
    page.controller.undo_stack.undo()
    assert lib.places.find("Cancale") is None


def test_a_new_place_typed_asks_whether_to_look_it_up_online(page):
    """« Nouveau lieu… » with a service: looked up online to be ranked, or kept as one's own."""
    import json
    from photospaces.presentation.actions import Invocation
    from photospaces.core.online import Nominatim, OnlineServices
    fougeres = {"name": "Fougères", "addresstype": "town", "lat": "48.35", "lon": "-1.2",
                "osm_type": "relation", "osm_id": 1, "extratags": {},
                "address": {"town": "Fougères", "county": "Ille-et-Vilaine", "state": "Bretagne", "country": "France"}}
    page.online.services = OnlineServices([Nominatim(lambda url, h: json.dumps([fougeres]).encode())])
    page.online.background = False
    lib = page.library
    page.set_tag_kind("places")
    page.setTab("tags")
    page.selection.check_all([page.grid.elements[0].path])
    page.actions.run(Invocation("locate_new", "Fougères", "Localiser : « Fougères »"))
    assert page.asked[-1][1] == "choose"
    page.questions.answer(page.asked[-1][0], True, "0")  # Look it up online: warned, then chosen.
    page.questions.answer(page.asked[-1][0], True, "")
    page.questions.answer(page.asked[-1][0], True, "0")
    assert [p.name for p in lib.places.chain(lib.places.find("Fougères").id)][0] == "France"
    page.selection.check_all([page.grid.elements[0].path])
    page.actions.run(Invocation("locate_new", "chez Mamie", "Localiser : « chez Mamie »"))
    page.questions.answer(page.asked[-1][0], True, "1")  # Kept as one's own: nothing sent.
    assert lib.places.find("chez Mamie").parent is None


def test_a_place_line_has_its_own_menu(page):
    """« … » on a place's line (presentation/kinds): Wikipédia and the map in the browser,
    warned first; « Chercher en ligne pour le ranger… » puts a place named by hand in the base."""
    import json
    from photospaces.core.online import Nominatim, OnlineServices, OpenStreetMapMap, Wikipedia
    fougeres = {"name": "Fougères", "addresstype": "town", "lat": "48.35", "lon": "-1.2",
                "osm_type": "relation", "osm_id": 1, "extratags": {"wikidata": "Q214564"},
                "address": {"town": "Fougères", "county": "Ille-et-Vilaine", "state": "Bretagne", "country": "France"}}
    page.online.services = OnlineServices([Nominatim(lambda url, h: json.dumps([fougeres]).encode()),
                                           Wikipedia(), OpenStreetMapMap()])
    page.online.background = False
    opened = []
    page.online.opener = opened.append
    lib = page.library
    elements = lib.elements()
    LOCATABLE.locate_new(lib, [e.id for e in elements[:3]], "Fougères")  # Named by hand, as before.
    fougeres_id = lib.places.find("Fougères").id
    page.set_tag_kind("places")
    page.setTab("tags")
    page.column.rebuild()
    line = f"place:{fougeres_id}"
    assert next(l for l in page.column.lines if l.get("line") == line)["menu"]

    def menu():
        return {i["text"]: i for i in page.column.lineMenu(line)}
    unknown = "Voir sur la carte  (on ne sait pas encore où il se trouve)"
    assert list(menu()) == ["Fougères", "Voir sur Wikipédia", unknown, "Chercher en ligne pour le ranger…",
                            "Renommer…", "Supprimer…", "Déplacer vers"]
    assert not menu()[unknown]["enabled"]
    page.menus.run(menu()["Voir sur Wikipédia"]["id"])
    assert page.asked[-1][1] == "warn" and not opened
    page.questions.answer(page.asked[-1][0], True, "")
    assert opened == ["https://fr.wikipedia.org/w/index.php?search=Foug%C3%A8res"]
    page.menus.run(menu()["Chercher en ligne pour le ranger…"]["id"])
    page.questions.answer(page.asked[-1][0], True, "")  # Warned.
    page.questions.answer(page.asked[-1][0], True, "0")  # Chosen.
    assert [p.name for p in lib.places.chain(fougeres_id)] == ["France", "Bretagne", "Ille-et-Vilaine", "Fougères"]
    assert len(lib.places.tagged(fougeres_id)) == 3
    for above in lib.places.chain(fougeres_id)[:-1]:  # Its branches opened, as the person would.
        page.column.toggleOpen(f"place:{above.id}")
    page.menus.run(menu()["Voir sur Wikipédia"]["id"])
    page.questions.answer(page.asked[-1][0], True, "remember")
    assert opened[-1].endswith("GoToLinkedPage/frwiki/Q214564")  # By its Wikidata identifier now.
    page.menus.run(menu()["Voir sur la carte"]["id"])
    page.questions.answer(page.asked[-1][0], True, "")
    assert opened[-1].startswith("https://www.openstreetmap.org/?mlat=48.35000&mlon=-1.20000")


def test_events_new_known_removed_and_found_by_the_filter(page):
    """« Nouvel événement… » asks its category (the one its name says first), « Événement… »
    adds to one known, « Retirer de l'événement » in the event shown; « Événement : … » filters."""
    from photospaces.presentation.actions import Invocation
    lib = page.library
    elements = lib.elements()
    page.set_tag_kind("events")
    page.setTab("tags")
    assert page.view.source.key == "events:unsaid"
    page.selection.check_all([e.path for e in elements[:3]])
    page.actions.run(Invocation("event_new", "Anniversaire de Lucie 2024", ""))
    kind, text = page.asked[-1][1], page.asked[-1][3]
    assert kind == "choose"
    page.questions.answer(page.asked[-1][0], True, "0")  # The category guessed: « Vie de famille › Anniversaire ».
    event = lib.events.find("Anniversaire de Lucie 2024")
    assert lib.events.category_of(event.id).name == "Anniversaire"
    assert sorted(lib.events.tagged(event.id)) == sorted(e.id for e in elements[:3])
    assert not len(page.selection)  # They left « À classer ».
    page.selection.check_all([elements[3].path])
    page.actions.ensure()
    assert page.actions.item("event").enabled
    page.actions.run(Invocation("event", event.id, ""))
    assert elements[3].id in lib.events.tagged(event.id)
    above, node = [], lib.events.get(event.parent)
    while node is not None:
        above.insert(0, node)
        node = lib.events.get(node.parent) if node.parent else None
    assert [n.name for n in above] == ["Vie de famille", "Anniversaire"]
    for node in above:  # Its branches opened, as the person would.
        page.column.toggleOpen(f"event:{node.id}")
    page.column.choose(f"event:{event.id}")
    maybe = page.view.source.memo["maybe"]
    assert page.view.source.event == event.id
    assert len([e for e in page.grid.elements if e.path not in maybe]) == 4  # Then « Peut-être » (its outing).
    page.selection.check_all([elements[0].path])
    page.actions.ensure()
    page.actions.item("event_remove").trigger()
    assert elements[0].id not in lib.events.tagged(event.id)
    page.controller.undo_stack.undo()
    assert elements[0].id in lib.events.tagged(event.id)
    page.setTab("photos")
    page.search.typed("Événement : anniv", False)
    texts = [l["text"] for l in page.suggestions.lines]
    assert "Événement : Anniversaire de Lucie 2024" in texts


def test_the_bar_offers_events_and_places_on_their_kind(page):
    """« Qui, où, quoi » opens on the question of the kind the page works on; on
    « Photos », one line each, which opens its own menu, and back."""
    assert page.shownKind == ""
    page.set_tag_kind("events")
    page.setTab("tags")
    assert page.shownKind == "events"
    page.selection.check_all([e.path for e in page.grid.elements[:2]])
    say = page.bar.verb("say")
    assert [m["text"] for m in say.menu()][:2] == ["2 photos cochées", "Chercher ou ajouter un événement…"]
    DATABLE.put_in_new(page.library, [page.library.elements()[-1].id], "Noël 2023", "christmas")
    page.actions.refresh()
    assert "Noël 2023" in [m["text"] for m in say.menu()]
    page.set_tag_kind("places")
    assert page.shownKind == "places"
    page.setTab("photos")
    page.grid.mark(0)
    menu = say.menu()
    assert [m["text"] for m in menu] == ["1 photo cochée", "Chercher une personne, un lieu…", "Qui", "Où", "À quelle occasion", "Ce qu'on y voit",
                                        "Commentaire…"]
    where = page.menus.open(menu[3]["id"])
    assert [m["text"] for m in where] == ["1 photo cochée · Où", "Chercher ou ajouter un lieu…", "Revenir"]
    assert [m["text"] for m in page.menus.open(where[2]["id"])] == [m["text"] for m in menu]


def test_an_event_proposes_its_outing_and_the_person_says_yes_or_no(page):
    """In an event, its outing's other photos are « Peut-être »: « C'est bien cela » puts them
    in it, « Pas cet événement » leaves them out for good."""
    lib = page.library
    trip = sorted((e for e in lib.elements() if e.path.parent.name == "Vacances"), key=lambda e: e.name)
    event = DATABLE.put_in_new(lib, [trip[0].id], "Vacances 2019").id  # Without a category.
    page.set_tag_kind("events")
    page.setTab("tags")
    page.column.choose(f"event:{event}")
    maybe = [e for e in page.grid.elements if e.path in page.view.source.memo["maybe"]]
    assert [e.name for e in maybe] and trip[0] not in maybe
    page.selection.check_all([maybe[0].path])
    page.actions.ensure()
    assert page.actions.item("event_proposed").enabled
    page.actions.item("event_proposed").trigger()
    assert maybe[0].id in lib.events.tagged(event)
    page.selection.check_all([maybe[1].path])
    page.actions.ensure()
    page.actions.item("event_refuse").trigger()
    assert maybe[1].id not in lib.events.proposals(lib)
    assert maybe[1].path not in {e.path for e in page.grid.elements}
    page.controller.undo_stack.undo()
    assert lib.events.proposals(lib)[maybe[1].id].subject == event


def test_a_person_line_says_her_birth_and_an_event_line_its_dates_and_people(page):
    """« Date de naissance… » on a person's line writes her birth event (core/events);
    « Dates… » and « Ajouter une personne… » on an event's line."""
    from datetime import date
    from photospaces.core.depicted import Tag
    lib = page.library
    elements = lib.elements()
    DEPICTIVE.identify_new(lib, [Tag(elements[0].id)], "Lucie")
    lucie = lib.people.find("Lucie").id
    page.kinds["people"].ready_alone = True  # As with faces.
    page.set_tag_kind("people")
    page.setTab("tags")
    page.column.rebuild()

    def menu(line):
        return {i["text"]: i for i in page.column.lineMenu(line)}
    page.menus.run(menu(f"faces:{lucie}")["Date de naissance…"]["id"])
    page.questions.answer(page.asked[-1][0], True, "14 juin 2015")
    assert lib.events.born(lucie) == date(2015, 6, 14)
    line = next(l for l in page.column.lines if l.get("line") == f"faces:{lucie}")
    assert "14/06/2015" in line["tooltip"]
    page.controller.undo_stack.undo()
    assert lib.events.born(lucie) is None
    event = DATABLE.put_in_new(lib, [elements[1].id], "Kermesse 2019", "school_fair").id
    page.set_tag_kind("events")
    for node in ("École et travail", "Kermesse"):
        page.column.toggleOpen(f"event:{lib.events.find(node).id}")
    line = next(l for l in page.column.lines if l.get("line") == f"event:{event}")
    assert line["menuTip"] == "Ce qu'on peut faire de « Kermesse 2019 »"
    page.menus.run(menu(f"event:{event}")["Dates…"]["id"])
    page.questions.answer(page.asked[-1][0], True, "22/06/2019 – 23/06/2019")
    assert lib.events.period(event, lib) == (date(2019, 6, 22), date(2019, 6, 23))
    page.menus.run(menu(f"event:{event}")["Lucie"]["id"])  # Under « Qui cela concerne ».
    page.questions.answer(page.asked[-1][0], True, "0")  # The principal.
    assert lib.events.people_of(event) == [(lucie, "principal")]
    page.menus.run(menu(f"event:{event}")["Dates…"]["id"])
    page.questions.answer(page.asked[-1][0], True, "")  # Empty: from its photos again.
    assert not lib.events.get(event).start


def test_the_map_shows_the_checked_photos_by_place_warned_first(page):
    """« Carte »: warned first (the map's images come from the network), then one point
    per place; a click on a point shows its photos on « Photos », by « Lieu : … »."""
    from photospaces.presentation.actions import Invocation
    from photospaces.core.online import Candidate, OnlineServices, OpenStreetMapTiles
    page.online.services = OnlineServices([OpenStreetMapTiles()])
    lib = page.library
    elements = lib.elements()
    cancale = Candidate("Cancale", "Cancale", 48.68, -1.85, (("France", "country"), ("Cancale", "town")), {"osm": "1"})
    LOCATABLE.locate_found(lib, [e.id for e in elements[:2]], cancale)
    page.selection.check_all([e.path for e in elements[:3]])
    page.actions.run(Invocation("map", "", "Carte"))
    assert page.asked[-1][1] == "warn" and not page.map.shown
    page.questions.answer(page.asked[-1][0], True, "")
    assert page.map.shown
    assert [(p["name"], p["count"]) for p in page.map.points] == [("Cancale", 2)]
    assert page.map.where == "1 lieu · 2 photos · 1 sans lieu connu"
    assert page.map.points[0]["image"].startswith("image://thumb/")
    page.map.choose(page.map.points[0]["place"])
    assert not page.map.shown and page.currentTab == "photos"
    assert {e.path for e in page.grid.elements} == {e.path for e in elements[:2]}


def test_the_page_shows_its_view_as_grid_large_or_map(page):
    """« Grille | En grand | Carte » (docs/05, « Accès aux vues »): the same view, the
    column and the search kept; another view or search, the display shown follows."""
    from photospaces.core import FolderSource, View
    from photospaces.core.online import OnlineServices, OpenStreetMapTiles
    page.online.services = OnlineServices([OpenStreetMapTiles()])
    d = page.display
    assert [k["label"] for k in d.kinds] == ["Grille", "En grand", "Carte"] and d.kind == "grid"
    page.grid.set_current(2)
    chosen = page.grid.elements[2]
    d.setKind("large")
    assert d.kind == "large" and page.viewer.presentation.current_element().path == chosen.path
    folder = page.library.roots[0] / "sub" if (page.library.roots[0] / "sub").is_dir() else page.library.roots[0]
    page.set_view(View(FolderSource(folder)))  # Another view: seen large in its turn.
    assert page.viewer.shown and {f["path"] for f in page.viewer.frames} <= {str(e.path) for e in page.grid.elements}
    d.setKind("map")  # Warned first: still large until then.
    assert page.asked[-1][1] == "warn" and d.kind == "large"
    page.questions.answer(page.asked[-1][0], True, "")
    assert d.kind == "map" and not page.viewer.shown
    page.set_view(View(FolderSource(page.library.roots[0])))
    assert page.map.shown and page.map.title == page.view.label  # Followed, not warned again.
    d.setKind("grid")
    assert d.kind == "grid" and not page.map.shown and not page.viewer.shown


def test_see_offers_the_presentations_on_the_checked_or_the_view(page):
    items = page.bar.verb("look").menu()
    assert [i["text"] for i in items] == ["Les 8 photos affichées", "En grand", "Diaporama", "Livre", "Sur la carte"]
    page.menus.run(items[2]["id"])
    assert page.slideshow.shown
    page.slideshow.close()
    page.open_large(page.grid.elements[3].path)  # Seen large: from the current photo.
    items = page.bar.verb("look").menu()
    assert [i["text"] for i in items][:2] == ["La photo affichée", "Diaporama, à partir de cette photo"]
    page.menus.run(items[1]["id"])
    assert page.slideshow.show.page().elements[0].path == page.grid.elements[3].path


def test_the_map_zooms_by_the_slider_and_looks_again_at_what_changes(page):
    """The display zone's slider is the map's zoom; other places, or other photos
    checked, and the map looks again so that they show (the checked ones first)."""
    from photospaces.core.online import Candidate, OnlineServices, OpenStreetMapTiles
    page.online.services = OnlineServices([OpenStreetMapTiles()])
    lib = page.library
    elements = lib.elements()
    for i, (name, lat, lon) in enumerate((("Cancale", 48.68, -1.85), ("Nice", 43.7, 7.27))):
        LOCATABLE.locate_found(lib, [elements[i].id], Candidate(name, name, lat, lon, (("France", "country"),
                                                                                  (name, "town")), {"osm": name}))
    page.display.setKind("map")
    page.questions.answer(page.asked[-1][0], True, "")
    m = page.map
    m.setZoom(30)
    assert m.zoom == 18
    m.stepZoom(-1)
    assert m.zoom == 17
    fitted = []
    m.refit.connect(lambda: fitted.append(True))
    whole = m.fit(800, 600, False)
    page.selection.check_all([elements[1].path])
    page._selection_changed()
    assert fitted and sorted(p["checked"] for p in m.points) == [False, True]
    near = m.fit(800, 600, False)  # The checked one alone: closer.
    assert near["zoom"] > whole["zoom"] and m.fit(800, 600, True) == whole


def test_a_face_on_the_sheet_is_named_by_the_bars_menu_on_it_alone(face_page):
    """A click on a face of the sheet: « Nommer ▾ » on that face alone, the
    sheet staying on its photo."""
    page, lib = face_page, face_page.library
    found_faces(page)
    page.setTab("photos")
    photo = lib.get(min((m.element.path for m in lib.faces.members(lib) if m.element.path.parent.name == "Vacances"),
                        key=lambda p: p.name))
    page.grid.set_current(page.grid.index_of(photo.path))
    page.sheet.toggle()
    people = next(s for s in page.sheet.sections if s["key"] == "people")
    assert [(f["name"], f["unnamed"]) for f in people["faces"]] == [("À nommer", True)]
    menu = page.sheet.faceMenu(people["faces"][0]["id"])
    assert [i["text"] for i in menu][2:] == ["Qui", "Non identifié"]  # Nobody named yet.
    page.menus.run(menu_line(find_in(page, menu, "Mamie"), "Nouvelle personne « Mamie »")["id"])
    mamie = lib.people.find("Mamie")
    assert [p.id for p, _ in lib.people.on(photo.id)] == [mamie.id]  # That face alone.
    assert page.sheet.title == photo.name
    people = next(s for s in page.sheet.sections if s["key"] == "people")
    assert [f["name"] for f in people["faces"]] == ["Mamie"]
    texts = [i["text"] for i in page.sheet.faceMenu(0)]
    assert "Pas Mamie" in texts and "C'est Mamie" not in texts  # Said already.
    other = next(m for m in lib.faces.members(lib) if m.state == "unnamed")  # Another face: Mamie offered.
    page.actions.run(Invocation("name_new", "", "Nommer"), One((other.key,)))
    assert page.questions.known == ["Mamie"]
    page.questions.answer(page.asked[-1][0], True, "Mamie")  # Taken from the list: the same person.
    assert len(list(lib.people)) == 1 and len(lib.people.tags(mamie.id)) == 2


def test_the_files_properties_are_what_the_file_says(page):
    """No trait list, no « Aucun lieu » against a place said: the file, the shot,
    its GPS position only if it has one."""
    page.sheet.toggle()
    page.sheet.toggleFile()
    rows = next(s for s in page.sheet.sections if s["key"] == "file")["rows"]
    headings = [r["value"] for r in rows if r["heading"]]
    assert headings == ["Fichier", "Prise de vue"]
    assert not any("c'est un élément" in r["value"] for r in rows)


def test_the_grid_and_the_strip_show_a_photo_as_edited(page):
    """A new recipe, a new thumbnail address (its digest): the grid's tile and
    the big view's strip ask for the photo as edited."""
    path = page.grid.elements[1].path
    plain = page.keys.address(path)
    assert plain.count("/") == 3  # « image://thumb/<n> »
    page.open_large(path)
    page.retouch.turn(1)
    edited = page.keys.address(path)
    assert edited.startswith(plain + "/")
    tiles = [t for row in range(page.grid.rowCount()) for t in
             (page.grid.data(page.grid.index(row), page.grid.TILES) or [])]
    assert edited in [t["src"].rstrip("~") for t in tiles]  # « ~ »: not waited for while made.
    from photospaces.quick.strip import IMAGE
    strip = page.viewer.strip
    assert edited in [strip.data(strip.index(i), IMAGE) for i in range(strip.rowCount())]
    page.undo()
    assert page.keys.address(path) == plain


def test_a_tile_takes_the_proportions_of_its_photo_as_edited(page):
    """Turned, a photo's tile turns too; the recipes followed by the journal
    (an undo as well), as a full read finds them."""
    from photospaces.core.edits import Recipe
    grid, edits = page.grid, page.library.edits
    element = grid.elements[1]
    assert element.width and element.height  # Its size known: the tile follows the recipe.

    def ratio():
        tile = next(t for row in range(grid.rowCount()) for t in (grid.data(grid.index(row), grid.TILES) or [])
                    if t["i"] == grid.index_of(element.path))
        return tile["w"] / tile["h"]
    before = ratio()
    page.open_large(element.path)
    page.retouch.turn(1)
    assert abs(ratio() - 1 / before) < 0.1
    page.undo()
    assert abs(ratio() - before) < 0.05
    page.retouch.turn(1)
    fresh = {e.path: edits.get(e.path) for e in grid.elements}
    assert {e.path: edits.of(e) for e in grid.elements} == fresh  # As a full read finds them.
    assert sum(1 for r in fresh.values() if r) == 1


def test_the_page_writes_the_recipes_beside_the_photos_when_asked(page):
    """With a SidecarWriter (« --xmp »): a moment after the last gesture, and
    when the application closes; an undo written as well."""
    from photospaces.core import sidecar
    page.beside.writer = sidecar.SidecarWriter(page.library)
    page.library.set_writing(page.library.roots[0], "now")
    path = page.grid.elements[0].path
    page.open_large(path)
    page.retouch.turn(1)
    assert page.beside.timer.isActive()
    page.beside.write()
    assert sidecar.read(path)["recipe"][0]["op"] == "orient"
    page.undo()
    page.stop()  # Closing: written.
    assert not sidecar.sidecar_path(path).exists()


def test_a_sidecar_not_written_is_said_once(page):
    from photospaces.core import sidecar
    page.beside.writer = sidecar.SidecarWriter(page.library)
    page.library.set_writing(page.library.roots[0], "now")
    path = page.grid.elements[0].path
    sidecar.sidecar_path(path).write_bytes(b"not xml")
    page.open_large(path)
    page.retouch.turn(1)
    page.beside.write()
    assert page.asked[-1][1:3] == ("message", "Retouche gardée") and path.name in page.asked[-1][4]
    asked = len(page.asked)
    page.retouch.turn(1)
    page.beside.write()
    assert len(page.asked) == asked  # Said once.
    assert sidecar.sidecar_path(path).read_bytes() == b"not xml"


def test_a_version_is_saved_in_sorties_unless_beside_is_allowed(page, tmp_path):
    """« Enregistrer comme version »: the photo as edited, a picture of its own;
    beside its original only where writing beside the photos is allowed (« --xmp
    DOSSIER »), else in « Sorties »; a photo not edited, said."""
    from PySide6.QtCore import QCoreApplication
    from photospaces.core import sidecar
    from photospaces.core.paths import within
    path = page.grid.elements[0].path
    page.open_large(path)
    page.versions.save([path])
    assert page.asked[-1][2] == "Enregistrer comme version"  # Not edited: nothing written.
    page.show_as("retouch")
    page.retouch.turn(1)
    page.actions.item("save_version").trigger()  # The photo on the screen.
    page.versions.wait()
    for _ in range(5):
        QCoreApplication.instance().processEvents()
    (made,) = page.versions.last
    assert made.parent == page.outputs.folder and made.name.endswith("_ps.jpg")
    page.beside.writer = sidecar.SidecarWriter(page.library, within(path.parent))
    page.library.set_writing(page.library.roots[0], "now")
    page.show_as("grid")
    page.actions.item("save_version").triggerOn(0)  # By the action, on this photo.
    page.versions.wait()
    for _ in range(5):
        QCoreApplication.instance().processEvents()
    (beside,) = page.versions.last
    assert beside == path.with_name(path.stem + "_ps.jpg")
    assert page.asked[-1][2] == "Version enregistrée" and "à côté de l'original" in page.asked[-1][4]


def test_a_version_is_marked_on_its_tile_and_tied_to_its_original_on_the_sheet(page, root):
    """A version (ours, LightZone's « _lzn »…) known by what its file says:
    « Version » on its tile; the sheet of each says the other, a click shows it."""
    from photospaces.core.edits import Orient, Recipe
    from photospaces.core.versions import save_version
    original = root.resolve() / "Noël" / "n0.jpg"
    made = save_version(original, Recipe((Orient(1, False),)))
    page.library.refresh(root.resolve(), read_dates=True)
    page.refresh(keep_position=False)
    tiles = {t["name"]: t for row in range(page.grid.rowCount())
             for t in (page.grid.data(page.grid.index(row), page.grid.TILES) or [])}
    assert tiles[made.name]["version"] == "under" and "n0.jpg" not in tiles  # Beside it: under its version.
    page.originals.toggle(page.grid.index_of(made))  # Its badge: the original shown.
    sheet = page.sheet
    sheet.toggle()
    page.grid.set_current(page.grid.index_of(original))
    (versions,) = [s for s in sheet.sections if s["key"] == "versions"]
    assert versions["title"] == "Versions" and [c["text"] for c in versions["chips"]] == [made.name]
    sheet.goTo(versions["chips"][0]["id"])
    assert page.grid.element(page.grid.current).path == made
    (of,) = [s for s in sheet.sections if s["key"] == "versions"]
    assert of["title"] == "Version de" and of["chips"][0]["text"] == "n0.jpg"
    page.grid.set_current(page.grid.index_of(root.resolve() / "Noël" / "n1.jpg"))
    assert not [s for s in sheet.sections if s["key"] == "versions"]


def test_an_original_under_its_version_its_badge_shows_it(page, root):
    """Originals under their version (presentation/originals): hidden from the view by
    default, counted in the band's title; the version's badge shows it beside
    it and hides it again; « Montrer » shows them all, kept."""
    from dataclasses import replace
    from photospaces.quick.grid import GridModel
    make_photo(root / "Noël" / "n0_ps.jpg", datetime(2019, 12, 24, 10))
    library = page.library
    library.refresh(root, read_dates=True)
    version = library.get(root / "Noël" / "n0_ps.jpg")
    library._elements[version.path] = replace(version, derived_from="n0.jpg")  # As its XMP would say.
    library._elements._changed()
    page.refresh(keep_position=False)

    def shown():
        return {t["name"]: t["version"] for row in range(page.grid.rowCount())
                for t in (page.grid.data(page.grid.index(row), GridModel.TILES) or [])}
    assert "n0.jpg" not in shown() and shown()["n0_ps.jpg"] == "under"
    assert len(page.grid.members) == 8  # Hidden from the view: a slideshow does not show it twice.
    christmas = next(r for r, row in enumerate(page.grid.rows) if row.kind == "day"
                     and page.grid.days[row.day].title.startswith("Mardi 24"))
    assert page.grid.data(page.grid.index(christmas), GridModel.COUNT) == "2 photos · 1 original sous leur version"

    page.originals.toggle(index(page, "n0_ps.jpg"))  # Its badge: the original beside it.
    assert (shown()["n0.jpg"], shown()["n0_ps.jpg"]) == ("original", "beside")
    assert page.grid.element(page.grid.current).name == "n0_ps.jpg"
    page.originals.toggle(index(page, "n0_ps.jpg"))
    assert "n0.jpg" not in shown()

    page.originals.set_all(True)  # « Montrer · Les originaux des versions ».
    assert (shown()["n0.jpg"], shown()["n0_ps.jpg"]) == ("original", "version")
    assert page.settings.value("display/originals") in (True, "true")


def test_an_unplugged_folder_is_said_and_what_needs_its_files_waits(page, root, tmp_path):
    """Its disk unplugged: the photos stay, marked; its line says « débranché »;
    trashing waits for the disk, rating does not; plugged back, all as before."""
    import shutil

    from PySide6.QtCore import QCoreApplication

    def tiles():
        return [t for row in range(page.grid.rowCount())
                for t in (page.grid.data(page.grid.index(row), page.grid.TILES) or [])]

    count = len(tiles())
    shutil.move(root, tmp_path / "away")
    page.controller.look_for_disks()
    assert len(tiles()) == count and all(t["away"] for t in tiles())
    (line,) = [l for l in page.column.lines if l["key"] == f"folder:{root.resolve()}"]
    assert line["note"] == "débranché"
    page.actions.item("check_all").trigger()
    item = page.actions.item
    assert not item("trash").enabled and item("trash").reason == "le disque de « photos » n'est pas branché"
    assert item("rate").enabled  # The universe only: no need of the files.

    shutil.move(tmp_path / "away", root)
    page.controller.look_for_disks()  # Back: scanned again (here, at once).
    page.controller.pool.waitForDone()
    QCoreApplication.processEvents()  # The scan's result, signalled from the pool.
    assert not any(t["away"] for t in tiles()) and item("trash").enabled


def test_a_folder_read_again_finds_its_moved_photos_and_says_so(page, root):
    from PySide6.QtCore import QCoreApplication
    folder = root.resolve()
    old = folder / "Noël" / "n0.jpg"
    element = page.library.get(old).id
    old.rename(folder / "Vacances" / "n0-renommée.jpg")
    (line,) = [l for l in page.column.lines if l["key"] == f"folder:{folder}"]
    assert line["menu"] and line["menuTip"].startswith("Relire le dossier")
    menu = page.column.lineMenu(f"folder:{folder}")  # Its « … » (or a right click).
    page.menus.run(next(i for i in menu if i["text"] == "Relire le dossier")["id"])
    for _ in range(200):
        page.controller.pool.waitForDone(50)
        QCoreApplication.processEvents()
        if page.asked:
            break
    assert page.library.get(folder / "Vacances" / "n0-renommée.jpg").id == element
    title, text = page.asked[-1][2], page.asked[-1][3]
    assert title == "Dossier relu" and "1 photo déplacée ou renommée" in text


def test_the_sheet_says_what_a_photo_shows_and_lets_it_be_said_or_recognised(face_page):
    page, lib = face_page, face_page.library
    objects = page.recognisers["objects"].recogniser
    passerine = objects.thing("passerine.n.01").classes[0]
    photos = sorted((e for e in lib.elements() if e.kind.value == "photo"), key=lambda e: e.name)
    objects.cache.put([(photos[0], [(passerine, 0.9)])])
    sheet = page.sheet
    sheet.toggle() if not sheet.shown else None
    page.grid.set_current(page.grid.index_of(photos[0].path))

    def section():
        (found,) = [s for s in sheet.sections if s["key"] == "things"]
        return found

    assert section()["add"] == "Ajouter…" and section()["maybe"] == [
        {"id": "thing:passerine.n.01", "text": "Passereaux"}]
    menu = sheet.addMenu("things")  # The bar's « Ce qu'on y voit », on it: what is proposed, and near.
    assert [i["text"] for i in menu] == ["Cette photo", "Chercher ou ajouter une catégorie…", "Ce qu'on y voit", "Passereaux", "Oiseaux"]
    page.menus.run(menu_line(menu, "Passereaux")["id"])
    (link,) = lib.engine.links("tagged", source=photos[0].id)
    assert link.attributes["by"] == objects.provenance  # Confirmed: what proposed it is kept.
    page.undo()
    sheet.settle("thing:passerine.n.01", True)  # « C'est cela ».
    sheet.refresh()
    assert section()["chips"] == [{"id": "passerine.n.01", "text": "Passereaux"}] and section()["maybe"] == []

    page.grid.set_current(page.grid.index_of(photos[1].path))  # Not looked at yet.
    assert "Pas encore regardée" in section()["sub"] and section()["maybe"] == []
    menu = sheet.addMenu("things")
    look = menu_line(menu, "Chercher les objets sur cette photo")
    page.menus.run(look["id"])  # The models first: the question of the download.
    assert page.asked[-1][2] == objects.verb and "télécharger" in page.asked[-1][3]

    page.menus.run(menu_line(find_in(page, sheet.addMenu("things"), "ois"), "Oiseaux")["id"])
    sheet.refresh()
    assert [c["text"] for c in section()["chips"]] == ["Oiseaux"]


def test_the_disk_of_a_folder_says_when_retouches_are_written_beside_its_photos(page, root):
    from photospaces.core import sidecar
    from photospaces.core.paths import within
    folder = root.resolve()
    menu = page.column.lineMenu(f"folder:{folder}")  # A library apart: nothing to choose.
    assert [i["text"] for i in menu if not i["heading"]] == [
        "Relire le dossier", "Jamais", "Aussitôt", "De temps en temps", "Quand je le demande",
        "Retirer de la liste…"]
    assert "pendant cet essai" in menu[2]["text"]
    assert [i["text"] for i in menu if not i["heading"] and i["enabled"]] == [
        "Relire le dossier", "Retirer de la liste…"]

    page.beside.writer = sidecar.SidecarWriter(page.library, within(folder), scope="trial")
    path = page.grid.elements[0].path
    page.open_large(path)
    page.retouch.turn(1)
    page.beside.write()
    assert not sidecar.sidecar_path(path).exists()  # « Jamais »: nothing.
    page.show_as("grid")
    menu = page.column.lineMenu(f"folder:{folder}")
    assert next(i for i in menu if i["text"] == "Jamais")["icon"] == "check"
    page.menus.run(next(i for i in menu if i["text"] == "Quand je le demande")["id"])
    menu = page.column.lineMenu(f"folder:{folder}")
    assert next(i for i in menu if i["text"] == "Quand je le demande")["icon"] == "check"
    assert menu[-2]["text"] == "Écrire maintenant (1)"
    assert not sidecar.sidecar_path(path).exists()  # It waits for the person.
    item = page.actions.item("write_sidecars")
    assert item.enabled
    page.actions.run(Invocation("write_sidecars"))
    assert sidecar.read(path)["recipe"][0]["op"] == "orient"
    assert page.asked[-1][2] == "Retouches écrites" and not page.actions.item("write_sidecars").enabled
    page.undo()  # The policy back to « Jamais ».
    assert page.library.writing_of_root(folder) == "off"


def test_a_retouch_that_differs_beside_a_photo_is_chosen(page):
    from photospaces.core import sidecar
    from photospaces.core.edits import Orient, Recipe
    path = page.grid.elements[0].path
    page.controller.edit([path], lambda r: Recipe((Orient(1, False),)), "Tourner")
    theirs = Recipe((Orient(2, False),))
    sidecar.write(path, {"recipe": theirs.to_list()})
    page.beside._differ([path])
    assert page.asked[-1][2] == "Retouches différentes" and "Garder celle d'ici" in page.asked[-1][-1]
    page.questions.answer(page.asked[-1][0], True, "0")
    asked = len(page.asked)
    page.beside._differ_said.clear()  # The next launch: ours was kept, it is not asked again.
    page.beside._differ([path])
    assert len(page.asked) == asked
    sidecar.write(path, {"recipe": Recipe((Orient(3, False),)).to_list()})  # Changed since: asked.
    page.beside._differ([path])
    page.questions.answer(page.asked[-1][0], True, "1")
    assert page.library.edits.get(path) == Recipe((Orient(3, False),))
    page.undo()
    assert page.library.edits.get(path) == Recipe((Orient(1, False),))


def test_the_folders_title_adds_a_folder(page):
    (title,) = [l for l in page.column.lines if l["kind"] == "section" and l["label"] == "Dossiers"]
    assert title["add"] == "open_folder" and title["tooltip"].startswith("Ajouter des photos")
    asked = []
    page.folders.dialog.connect(asked.append)
    page.column.sectionAdd("open_folder")
    assert not asked and "Sur une carte ou un téléphone" in page.asked[-1][-1]
    page.questions.answer(page.asked[-1][0], True, "0")
    assert asked



def test_a_photo_retouched_keeps_the_grid_s_place(page):
    """Its rows are made again: the grid went back to the top."""
    told = []
    page.gridReset.connect(lambda keep: told.append((keep, page.grid.held())))
    page.controller.edits_changed.emit()
    assert told == [(True, [1, 1, False])]


def test_a_name_made_by_mistake_is_deleted_from_its_line(face_page):
    page, lib = face_page, face_page.library
    found_faces(page)
    page.actions.host.name_faces([m.key for m in page.grid.elements[:4]], "Lucie", new=True)
    lucie, element = lib.people.find("Lucie"), lib.elements()[0]
    with lib.engine.operation("Personne", "test"):
        empty = lib.people.made("Luice")  # Nobody on it.
    DEPICTIVE.not_her(lib, [Tag(element.id, (0.1, 0.1, 0.2, 0.2))], empty)  # Said of her all the same.
    page.column.rebuild()

    def delete(person_id):
        page.menus.run(next(i["id"] for i in page.column.lineMenu(f"faces:{person_id}") if i["text"] == "Supprimer…"))
    delete(empty)
    assert page.asked == [] and lib.people.get(empty) is None
    assert not any(l["key"] == f"faces:{empty}" for l in page.column.lines)
    page.undo()
    assert lib.people.get(empty).name == "Luice"
    page.column.choose(f"faces:{lucie.id}")
    unnamed = lib.faces.counts(lib)["unnamed"]
    delete(lucie.id)
    assert "4 photos" in str(page.asked[-1]) and lib.people.get(lucie.id) is not None  # Asked first.
    page.questions.answer(page.asked[-1][0], True, "")
    assert lib.people.get(lucie.id) is None and page.view.source.key == "faces:unnamed"
    assert lib.faces.counts(lib)["unnamed"] == unnamed + 4
    page.undo()
    assert len(lib.people.tags(lucie.id)) == 4


def test_the_groups_to_name_are_set_again_when_the_view_is_chosen_again(face_page):
    """Not at each gesture: they would move under her hand."""
    page = face_page
    found_faces(page)
    page.column.choose("faces:unnamed")
    source = page.view.source
    page.actions.host.name_faces([page.grid.elements[0].key], "Lucie", new=True)
    assert page.view.source is source
    page.column.choose("faces:unnamed")
    assert page.view.source is not source


def test_a_band_that_looks_like_someone_is_named_by_its_button(face_page):
    from photospaces.core.naming import Beside
    page, lib = face_page, face_page.library
    found_faces(page)
    with lib.engine.operation("Personne", "test"):
        lucie = lib.people.made("Lucie")
    page.column.choose("faces:unnamed")
    source, band = page.view.source, page.grid.days[0]
    keys = {m.key for m in page.grid.elements[band.first:band.last]}
    likeness = page.grid.elements[band.first].likeness
    source._beside["order"][likeness] = Beside(source._beside["order"][likeness].place, lucie)
    page.refresh()
    row = next(i for i, r in enumerate(page.grid.rows) if r.kind == "day")
    assert [v.label for v in page.grid.day_verbs(row)] == ["C'est Lucie", "Non identifiés"]
    page.checks.sayOfDay(row, 0)
    assert {m.key for m in lib.faces.members(lib) if m.person is not None and m.person.id == lucie} == keys
    page.undo()
    assert lib.people.tags(lucie) == []


def test_a_disk_pulled_out_while_its_photos_are_read_notes_nothing_of_them(face_page, root, tmp_path):
    """Noted as unreadable, they would never be looked at again."""
    from PySide6.QtCore import QCoreApplication
    page, lib, c = face_page, face_page.library, face_page.controller
    page.fill_models()
    recogniser = c.recognition.get("faces")
    photos = [e for e in lib.elements() if e.kind.value == "photo"]
    away = root.with_name("elsewhere")

    class Pulled:  # The disk goes at the first photo.
        def find(self, path):
            if root.exists():
                root.rename(away)
            return None
    recogniser.finder = lambda folder: Pulled()
    try:
        assert c.recognise("faces", photos) == len(photos)
        c.recognise_pool.waitForDone()
        c._on_dates([(e.path, None, None, None, None) for e in photos])
        for _ in range(20):
            QCoreApplication.processEvents()
        assert lib.unplugged and not c.recognising("faces")
        assert recogniser.cache.analysed() == 0
        assert all(lib.get(e.path).taken_at == e.taken_at and lib.get(e.path).width == e.width for e in photos)
    finally:
        away.rename(root)
    c.look_for_disks()
    assert len(recogniser.cache.pending(photos)) == len(photos)  # Back: looked at then.
    c._on_dates([(photos[0].path, None, None, None, None)])  # Its disk here: truly unreadable.
    assert lib.get(photos[0].path).width is None


def test_a_reading_that_fails_waits_for_the_disk_to_go(tmp_path, monkeypatch):
    from photospaces.quick import workers
    slept = []
    monkeypatch.setattr(workers.time, "sleep", slept.append)
    broken = tmp_path / "a.jpg"
    broken.write_bytes(b"not a photo")
    workers.unread(broken)
    workers.unread(tmp_path / "gone.jpg")
    assert slept == []

    def failing(*args):
        raise OSError(5, "Input/output error")
    monkeypatch.setattr("builtins.open", failing)
    workers.unread(broken)
    assert slept == [workers.UNMOUNT_S]


def test_a_shot_written_twice_is_looked_at_once(face_page, root):
    from conftest import make_raw
    page, lib, c = face_page, face_page.library, face_page.controller
    page.fill_models()
    jpeg = next(e for e in lib.elements() if e.extension == ".jpg")
    make_raw(jpeg.path.with_suffix(".NEF"))
    make_raw(jpeg.path.with_name("alone.NEF"))
    lib.refresh(root.resolve())
    looked = []

    class Finder:
        def find(self, path):
            looked.append(path.name)
            return []
    c.recognition.get("faces").finder = lambda folder: Finder()
    c.recognise("faces", lib.elements())
    c.recognise_pool.waitForDone()
    assert "alone.NEF" in looked and jpeg.path.name in looked
    assert jpeg.path.with_suffix(".NEF").name not in looked


# -- the targets of the bar (presentation/targets, docs/06) ----------------------------------------

def test_the_bar_acts_on_the_checks_else_on_the_view_only_for_what_changes_nothing(page):
    pdf, trash = core_find("pdf"), core_find("trash")
    assert page.actions.target(pdf).text == "Les 8 photos affichées"
    assert not trash.takes(page.actions.target(pdf))  # Never a whole view to the trash.
    page.actions.run(Invocation("trash"), page.actions.target(pdf))
    assert page.library.trash_count() == 0
    page.controller.check_all(page.grid.day_paths(0), page.library.selection)
    target = page.actions.target(pdf)
    n = len(page.library.selection)
    assert target == page.actions.target(trash) and target.text == f"{n} photos cochées" == page.checks.text
    page.actions.item("clear").trigger()
    assert len(target.paths) == n  # Settled when launched, whatever happens to the checks after.


def test_an_album_shown_is_presented_as_itself_and_the_checks_do_not_reach_the_trash(page):
    from photospaces.core import CollectionSource, TrashSource, View
    from photospaces.presentation.targets import Shown, Subject
    lib, slideshow = page.library, core_find("slideshow")
    paths = [e.path for e in page.grid.members]
    album = page.controller.create_album("Noël", paths[:2])
    page.set_view(View(CollectionSource(album.id, "Noël")))
    target = page.actions.target(slideshow)
    assert (target.title, target.collection_id, len(target.paths)) == ("Noël", album.id, 2)
    page.controller.check_all(paths[:3], lib.selection)
    page.controller.trash([paths[4]])
    page.set_view(View(TrashSource()))
    target = page.actions.target(slideshow)  # What the trash shows, not the three checked elsewhere.
    assert isinstance(target, Shown) and len(target.paths) == 1
    assert isinstance(page.actions.target(core_find("empty_trash")), Subject)


def menu_line(menu, text):
    return next(i for i in menu if i["text"].startswith(text))


def find_in(page, menu, text):
    """What ``text`` finds, typed in the menu's field."""
    return page.menus.find(next(i for i in menu if i["find"])["id"], text)


def test_a_menu_shows_the_last_used_and_its_field_finds_the_others_or_makes_new(page):
    """Two photos checked, the menu was overfull (2026-12-30): five names, the last said
    first; the field finds any other, whatever its topic, or makes a new one."""
    elements = page.library.elements()
    for name in ("Brest", "Cancale", "Dinan", "Étretat", "Fougères", "Granville", "Honfleur", "Brest"):
        place = page.library.places.find(name)
        verb = (lambda: LOCATABLE.locate(page.library, [elements[0].id], place.id)) if place is not None else \
            (lambda: LOCATABLE.locate_new(page.library, [elements[0].id], name))
        verb()
    page.grid.mark(0)
    page.grid.mark(1)
    texts = lambda lines: [i["text"] for i in lines]  # noqa: E731
    menu = page.bar.verb("say").menu()
    found = find_in(page, menu, "etre")  # From any question, accents aside.
    assert texts(found)[:2] == ["Où", "Étretat"]
    where = page.menus.open(menu_line(menu, "Où")["id"])
    names = [t for t in texts(where) if t[0] in "BCDÉFGH" and "Chercher" not in t]
    assert names[0] == "Brest" and len(names) == 5
    assert texts(find_in(page, where, "d")) == ["Dinan", "Ajouter", "Nouveau lieu « d »", "Chercher « d » en ligne"]
    assert texts(find_in(page, where, "dinan")) == ["Dinan"]  # Known: not made twice.
    page.menus.run(find_in(page, where, "dinan")[0]["id"])
    dinan = page.library.places.find("Dinan").id
    assert len(page.library.places.tagged(dinan)) == 2


def test_what_is_recognised_is_typed_whatever_the_recogniser(face_page):
    """« reconnaître les objets » was not known to « Que faire ? » (2026-12-30)."""
    page = face_page
    verbs = lambda text: [t for t, _ in typed(page, text) if t.startswith("Reconnaître")]  # noqa: E731
    assert verbs("reconnaitre") == ["Reconnaître les visages…", "Reconnaître les objets et les lieux…"]
    assert verbs("reconnaitre les objets") == ["Reconnaître les objets et les lieux…"]
    assert verbs("reconnaitre personnes") == ["Reconnaître les visages…"]
    typed(page, "reconnaitre les objets")
    page.suggestions.choose(0)
    assert page.tab == "tags" and page.kind.tags is page.library.things


def test_the_verbs_shown_follow_what_is_designated(page):
    shown = lambda: [v.key for v in page.bar.verbs if v.shown]  # noqa: E731
    page.actions.ensure()
    assert shown() == ["look", "share"] and page.bar.hint.startswith("Cochez des photos")
    page.grid.mark(0)
    page.actions.ensure()
    assert shown() == ["look", "share", "tidy", "say", "edit"] and page.bar.hint == ""
    page.undo()
    page.open_large(page.grid.elements[2].path)  # Alone on the screen: designated.
    page.actions.ensure()
    assert shown() == ["look", "share", "tidy", "say", "edit"] and page.checks.text == "La photo affichée"
    page.menus.run(menu_line(page.bar.verb("tidy").menu(), "3 étoiles")["id"])
    assert page.library.stars(page.viewer.presentation.current_element().path) == 3
    page.actions.item("trash").trigger()
    assert page.library.trash_count() == 1
    page.viewer.close()
    page.column.choose("trash")
    page.actions.ensure()
    assert shown() == [] and page.bar.hint == ""


def test_someone_is_said_to_be_on_the_checked_photos_without_a_face(page):
    page.grid.mark(0)
    page.grid.mark(1)
    say = page.bar.verb("say")
    who = page.menus.open(menu_line(say.menu(), "Qui")["id"])
    new = menu_line(find_in(page, who, "Lucie"), "Nouvelle personne « Lucie »")
    page.controller.set_selection(frozenset(), "Rien")  # Meanwhile: the target is settled.
    page.menus.run(new["id"])
    lucie = page.library.people.find("Lucie")
    assert len(page.library.people.tags(lucie.id)) == 2
    page.grid.mark(3)
    who = page.menus.open(menu_line(say.menu(), "Qui")["id"])
    page.menus.run(menu_line(who, "Lucie")["id"])
    assert len(page.library.people.tags(lucie.id)) == 3
    page.undo()
    assert len(page.library.people.tags(lucie.id)) == 2


def test_the_checked_photos_are_retouched_one_after_the_other_then_back_to_the_grid(page):
    for i in (1, 3):
        page.grid.mark(i)
    paths = [page.grid.elements[i].path for i in (1, 3)]
    page.menus.run(menu_line(page.bar.verb("edit").menu(), "Recadrer")["id"])
    assert page.retouch.shown and [e.path for e in page.viewer.presentation.elements] == paths
    page.retouch.leave()
    assert page.display_kind == "grid"


def test_faces_checked_are_looked_at_and_shared_by_their_photos_never_trashed(face_page):
    page = face_page
    found_faces(page)
    page.checks.toggleDay(0)
    page.actions.ensure()
    assert [v.key for v in page.bar.verbs if v.shown] == ["look", "share", "tidy", "say"]
    assert not page.actions.item("trash").shown
    n = len({m.element.path for m in page.view.source.checked(page.library, page.selection)})
    menu = page.bar.verb("tidy").menu()
    assert menu[0]["text"] == f"{n} photos, des visages cochés"
    page.menus.run(menu_line(menu, "2 étoiles")["id"])
    assert sum(page.library.stars(e.path) == 2 for e in page.library.elements()) == n


def typed(page, text):
    page.actions.typed(text, False)
    return [(s.text, s.detail) for s in page.suggestions.items if s.enabled]


def test_a_name_is_typed_on_the_checked_photos_or_on_the_current_one(page):
    """« nommer Nina », « c'est Nina », her name alone: on what is checked, else on
    the current photo; each line says on what (asked 2026-12-30)."""
    tags = lambda: len(page.library.people.tags(page.library.people.find("Nina").id))  # noqa: E731
    page.grid.set_current(2)
    assert typed(page, "nommer Nina") == [("Nouvelle personne « Nina »", "cette photo")]
    page.suggestions.choose(0)
    nina = page.library.people.find("Nina")
    assert [t.element for t in page.library.people.tags(nina.id)] == [page.grid.elements[2].id]
    page.grid.mark(0)
    page.grid.mark(1)
    for text in ("nommer nin", "c'est nin", "c’est nin", "nin"):
        assert typed(page, text)[0] == ("Nommer : Nina", "2 photos cochées"), text
    page.suggestions.choose(0)
    assert tags() == 3
    page.undo()
    assert tags() == 1
    assert ("Diaporama", "2 photos cochées") in typed(page, "diaporama")
    page.actions.item("clear").trigger()
    assert ("Diaporama", "les 8 photos affichées") in typed(page, "diaporama")  # The view, not the current one.
    assert typed(page, "décocher") == []  # Nothing to uncheck.
    page.column.choose("trash")
    assert not any("Nommer" in text for text, _ in typed(page, "nommer nin"))


def test_a_name_is_typed_on_the_current_face(face_page):
    page = face_page
    found_faces(page)
    page.grid.set_current(0)
    key = page.grid.elements[0].key
    assert typed(page, "c'est Mamie") == [("Nouvelle personne « Mamie »", "ce visage")]
    page.suggestions.choose(0)
    (face,) = page.library.faces.of_keys(page.library, [key])
    assert face.person.name == "Mamie"


def test_a_document_checked_with_photos_is_neither_named_nor_dated(page, root):
    """An action acts on what carries its trait: « Qui » is not offered on a document
    alone, and leaves it out among photos."""
    (root / "Vacances" / "programme.pdf").write_bytes(b"%PDF-1.4")
    page.library.refresh(page.library.roots[0])
    page.refresh()
    paper = next(e for e in page.library.elements() if e.name == "programme.pdf")
    page.selection.check_all([paper.path])
    page.actions.ensure()
    assert [v.key for v in page.bar.verbs if v.shown] == ["look", "share", "tidy", "say"]  # A comment.
    photo = page.library.elements_of([e.id for e in page.library.elements() if e.name == "v0.jpg"])[0]
    page.selection.check_all([paper.path, photo.path])
    page.actions.run(Invocation("person_on_new", "Lucie", ""))
    lucie = page.library.people.find("Lucie")
    assert [t.element for t in page.library.people.tags(lucie.id)] == [photo.id]


def test_the_checked_photos_are_turned_corrected_given_an_effect_in_one_step(page):
    """« Retoucher » acts on all that is checked, without opening the tools (docs/07, step 3)."""
    from PIL import Image, ImageDraw
    lib, edits = page.library, page.library.edits
    paths = [page.grid.elements[i].path for i in (0, 1, 2)]
    for path in paths[:2]:  # Two under a lamp, one already right.
        image = Image.new("RGB", (400, 300), (136, 128, 115))
        ImageDraw.Draw(image).rectangle((0, 0, 130, 300), fill=(249, 235, 212))
        image.save(path, quality=95)
    Image.linear_gradient("L").resize((400, 300)).convert("RGB").save(paths[2])
    for i in (0, 1, 2):
        page.grid.mark(i)
    edit = page.bar.verb("edit")
    texts = [i["text"] for i in edit.menu()]
    assert texts[-1] == "Effet" and "Revenir à l'original" not in texts and len(texts) <= 8
    assert menu_line(edit.menu(), "Éclaircir les ombres")["enabled"]
    page.menus.run(menu_line(edit.menu(), "Corriger automatiquement")["id"])
    assert page.correcting.running and page.progress.stoppable
    page.correcting.batch.pool.waitForDone()
    QCoreApplication.processEvents()  # What was measured comes back.
    assert not page.correcting.running
    assert [edits.get(p).get("balance") is not None for p in paths] == [True, True, False]
    page.menus.run(menu_line(edit.menu(), "Tourner à droite")["id"])
    page.menus.run(menu_line(page.menus.open(menu_line(edit.menu(), "Effet")["id"]), "Noir et blanc")["id"])
    assert all(edits.get(p).get("effect").name == "bw" and edits.get(p).get("orient").turns == 1 for p in paths)
    assert page.checks.count == 3  # Still checked: one goes on.
    page.menus.run(menu_line(edit.menu(), "Revenir à l'original")["id"])
    assert not any(edits.get(p) for p in paths)
    page.undo()  # One step, for all.
    assert all(edits.get(p).get("effect") for p in paths)
    page.undo()
    page.undo()
    page.undo()
    assert not any(edits.get(p) for p in paths)
    page.correcting.start(paths)
    page.stopWork()  # « Arrêter »: nothing is changed.
    page.correcting.batch.pool.waitForDone()
    QCoreApplication.processEvents()
    assert not any(edits.get(p) for p in paths) and not page.correcting.running


def test_what_the_bar_does_to_the_photo_retouched_is_in_its_history(page):
    page.grid.set_current(2)
    path = page.grid.elements[2].path
    page.display.setKind("retouch")
    page.retouch.turn(1)
    page.actions.run(Invocation("effect", "vivid", ""), One((path,)))
    page.retouch.adjust("light", 5)
    assert [h["label"] for h in page.retouch.history] == ["Original", "Tourner à droite", "Éclatant", "Lumière +5"]


def test_an_album_is_renamed_and_deleted_from_its_line_or_by_typing(page):
    """The same registry in the « … » of the line and in « Que faire ? »; nothing offered
    on « Toutes les photos », which is not the person's to rename."""
    lib = page.library
    album = page.controller.create_album("Été", [page.grid.elements[0].path])
    page.column.rebuild()
    line = f"collection:{album.id}"
    page.menus.run(menu_line(page.column.lineMenu(line), "Renommer…")["id"])
    assert page.asked[-1][-1] == "Été"  # Its name now, to change.
    page.questions.answer(page.asked[-1][0], True, "Été 2024")
    assert lib.collections.get(album.id).name == "Été 2024"
    assert not any(s.spec_id in ("rename", "delete") for s in page.actions.suggester().suggest(""))
    page.column.choose(line)
    page.actions.run(Invocation("rename", "Vacances"))  # As typed: « renommer Vacances ».
    assert lib.collections.get(album.id).name == "Vacances" and page.search.tags[0]["label"] == "Album : Vacances"
    page.actions.run(Invocation("delete"))
    assert "l'album « Vacances », dit sur 1 photo" in page.asked[-1][3]
    page.questions.answer(page.asked[-1][0], True, "")
    assert lib.collections.get(album.id) is None and page.view.source.key == "all"
    page.undo()
    assert lib.collections.get(album.id).name == "Vacances"


def test_a_place_shown_then_deleted_leaves_its_photos_to_locate(page):
    lib, element = page.library, page.library.elements()[0]
    place = LOCATABLE.locate_new(lib, [element.id], "Cancale").id
    page.set_tag_kind("places")
    page.setTab("tags")
    page.column.rebuild()
    page.column.choose(f"place:{place}")
    page.menus.run(menu_line(page.column.lineMenu(f"place:{place}"), "Supprimer…")["id"])
    page.questions.answer(page.asked[-1][0], True, "")
    assert page.view.source.key == "places:unlocated" and element.path in [e.path for e in page.grid.members]


def test_a_date_not_understood_is_said_and_nothing_done(page):
    lib = page.library
    event = DATABLE.put_in_new(lib, [lib.elements()[0].id], "Kermesse", None).id
    from photospaces.presentation.targets import Subject
    page.actions.run(Invocation("event_dates", "un jour"), Subject(id=event, name="Kermesse"))
    assert page.asked[-1][1] == "message" and "pas une date comprise" in page.asked[-1][3]
    assert not lib.events.get(event).start


def test_a_comment_from_the_sheet_and_on_the_checked_photos(page):
    from photospaces.core.commented import COMMENTABLE
    lib, sheet = page.library, page.sheet
    first, second = page.grid.elements[:2]
    page.open_large(first.path)

    def section():
        return next(s for s in sheet.sections if s["key"] == "comment")
    assert section()["add"] == "Écrire…" and section()["words"] == ""
    sheet.ask("comment")
    assert page.asked[-1][1] == "text"
    page.questions.answer(page.asked[-1][0], True, "Chez Mamie\n![x](http://ailleurs/i.png) <b>")
    assert section()["add"] == "Modifier…"
    assert section()["words"] == "Chez Mamie  \n[x](http://ailleurs/i.png) &lt;b>"  # Nothing fetched.
    sheet.ask("comment")
    assert page.asked[-1][-1].startswith("Chez Mamie")  # What it says now, to change.
    COMMENTABLE.comment(lib, [second.id], "Autre")
    page.selection.check_all([first.path, second.path])
    page.actions.run(Invocation("comment"))
    assert page.asked[-1][-1] == "" and "2 commentaires différents" in page.asked[-1][4]
    page.questions.answer(page.asked[-1][0], True, "Noël")
    assert COMMENTABLE.said(lib, [first.id, second.id]) == ["Noël"]
    page.undo()
    assert len(COMMENTABLE.said(lib, [first.id, second.id])) == 2
    labels = [s.text for s in page.search.suggester().suggest("mamie")]
    assert "Commentaire : mamie" in labels
    assert "Commentaire : zzz" not in [s.text for s in page.search.suggester().suggest("zzz")]


def test_a_request_shows_its_photos_and_waits_for_a_yes(page):
    from photospaces.core.located import LOCATABLE
    lib, asked = page.library, page.assistant
    some = [e.path for e in page.grid.elements[:3]]
    LOCATABLE.locate_new(lib, lib.ids_of(some), "Granville")
    album = page.controller.create_album("Pour Mamie", [])
    page.actions.typed("! ajoute les photos de Granville à l'album Pour Mamie", False)
    line = page.suggestions.lines[0]
    assert line["text"] == "Montrer Granville, puis : Ajouter à « Pour Mamie »"
    page.suggestions.choose(0)
    assert [t["label"] for t in page.search.tags] == ["Lieu : Granville"]
    assert asked.shown and asked.yes == "Oui, sur ces 3 photos"
    assert lib.collections.get(album.id).members == ()  # Nothing done yet.
    asked.accept()
    assert set(lib.collections.get(album.id).members) == set(lib.ids_of(some)) and not asked.shown
    page.undo()
    assert lib.collections.get(album.id).members == ()

    page.actions.typed("! combien de photos à Granville", False)
    page.suggestions.choose(0)
    assert (asked.text, asked.yes) == ("3 photos : Granville", "")
    page.search.clear()  # Nothing it is about any more.
    assert not asked.shown


def test_a_request_on_the_checked_photos_and_what_is_not_understood(page):
    lib = page.library
    page.grid.mark(0)
    page.actions.typed("! donne deux étoiles", False)
    line = page.suggestions.lines[0]
    assert (line["text"], line["detail"]) == ("Noter : 2 étoiles", "1 photo cochée")
    page.suggestions.choose(0)
    assert lib.stars(page.grid.elements[0].path) == 2 and not page.assistant.shown
    page.actions.typed("! supprime tout", False)
    line = page.suggestions.lines[0]
    assert not line["enabled"] and "Je ne jette rien" in line["text"]
    assert page.suggestions.choose(0) == "! supprime tout"  # Her words stay.
    page.actions.typed("! abracadabra", False)
    assert [l["enabled"] for l in page.suggestions.lines] == [False, False]
    assert page.suggestions.lines[1]["text"] == "Pas compris : « abracadabra »"


def test_an_outside_assistant_is_allowed_by_the_person(app, root, tmp_path):
    from photospaces.core.photolibrary import open_universe
    from photospaces.mcp.session import FOLDERS
    engine = open_universe(tmp_path / "data", tmp_path / "cache")
    settings = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
    page = MainPage(Library(engine=engine), settings=settings, outputs=tmp_path / "Sorties")
    asked = []
    page.questions.ask.connect(lambda *args: asked.append(args))
    page.folders.open(root)
    assert json.loads(engine.meta(FOLDERS)) == [str(root)]
    page.actions.run(Invocation("outside_assistant"))
    assert asked[-1][1] == "choose" and "(choix actuel)" in asked[-1][-1].split("\n")[0]
    page.questions.answer(asked[-1][0], True, "1")
    assert engine.meta("mcp/permission") == "count"
    started = json.loads(page.outside.configuration())["mcpServers"]["photospaces"]
    assert started["args"][started["args"].index("--data") + 1] == str(tmp_path / "data")
    page.actions.run(Invocation("outside_assistant"))
    page.questions.answer(asked[-1][0], True, "0")
    assert engine.meta("mcp/permission") == "none"
    page.stop()
    engine.close()


def test_what_an_outside_assistant_proposes_waits_for_a_yes(app, root, tmp_path):
    from photospaces.core.photolibrary import open_universe
    from photospaces.mcp.mailbox import CLOSED, DONE, FAILED, NOTHING, REFUSED, Mailbox
    engine = open_universe(tmp_path / "data", tmp_path / "cache")
    library = Library(engine=engine)
    library.open_folder(root)
    library.ensure_identities(e.path for e in library.elements())
    settings = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
    engine.set_meta("mcp/permission", "propose")
    page = MainPage(library, settings=settings, outputs=tmp_path / "Sorties")
    box, card, photos = Mailbox(tmp_path / "data"), page.proposals, library.elements()[:2]
    ids = [e.id for e in photos]

    def ask(gesture="Rateable.rate", given=None, objects=ids):
        asked = box.ask(gesture, {"stars": "2"} if given is None else given, objects, "Granville")
        card.look()
        return asked

    first = ask()
    assert card.shown and "Noter « 2 étoiles »" in card.text and "Sur 2 photos : Granville" in card.detail
    assert [library.stars(e.path) for e in photos] == [0, 0]  # Nothing yet.
    card.see()
    assert {e.id for e in page.grid.members} == set(ids)
    card.accept()
    assert not card.shown and box.state(first) == DONE
    assert [library.stars(e.path) for e in photos] == [2, 2]
    kind = engine.db.execute("SELECT author_kind FROM operation ORDER BY id DESC LIMIT 1").fetchone()[0]
    assert kind == "agent"
    page.controller.undo_stack.undo()  # One step.
    assert [library.stars(e.path) for e in photos] == [0, 0]

    second = ask()
    card.dismiss()
    assert box.state(second) == REFUSED and library.stars(photos[0].path) == 0
    third = ask(given={"stars": "0"})
    card.accept()
    assert box.state(third) == NOTHING
    # Checked here again, whatever is in the file: neither another gesture, nor another value, nor no photo.
    for wrong in (dict(gesture="Editable.restore", given={}), dict(gesture="Removable.delete", given={}),
                  dict(gesture="Locatable.locate", given={"place": "nowhere"}), dict(given={"stars": "x"}),
                  dict(objects=["nobody"])):
        assert box.state(ask(**wrong)) == FAILED and not card.shown
    engine.set_meta("mcp/permission", "read")  # Taken back while it waits.
    fourth = ask()
    card.accept()
    assert library.stars(photos[0].path) == 0
    card.follow_permission()
    assert box.state(fourth) == REFUSED and not card.shown
    fifth = ask()
    page.stop()
    assert box.state(fifth) == CLOSED
    engine.close()


def test_a_photo_written_on_is_turned_over(page):
    """In the box of old photos: its corner folded once something is said of it, and its back read."""
    library = page.library
    first = page.grid.elements[0]
    written = lambda: page.grid.mode.tile(0, 200, 150)["back"]  # noqa: E731
    page.theme.choose("souvenirs")
    assert not written()
    page.controller.do(LOCATABLE.locate_new, [first.path], "Cancale")
    page.controller.do(COMMENTABLE.comment, [first.path], "Chez **Mamie**.")
    assert written()
    lines = page.backs.lines(0)
    assert lines[0].startswith("Mardi 24 décembre 2019" if first.date.month == 12 else "Lundi 1") and "Cancale" in lines
    assert "« Chez Mamie. »" in lines
    page.backs.turn(0)
    assert page.backs.turned == 0
    page.backs.turn(0)
    assert page.backs.turned == -1
    page.theme.choose("old-book")
    assert not written()
