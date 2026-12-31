"""« Premiers gestes » (presentation/lessons, quick/tutorial)."""

from PySide6.QtCore import QCoreApplication, QSettings, QtMsgType, qInstallMessageHandler
from PySide6.QtTest import QTest
from test_quick import app, page, root  # noqa: F401 (fixtures)

from photospaces.core import Library, ThumbnailCache
from photospaces.core.attributes import parse_term
from photospaces.quick.page import MainPage


def after_done(tutorial):
    assert tutorial.done
    tutorial.forward()  # What its timer does.


def test_each_goes_on_once_it_is_done(page):  # noqa: F811
    t, paths = page.tutorial, [e.path for e in page.library.elements()]
    t.start()
    assert t.shown and t.title == "Cocher des photos" and t.step == "Geste 1 sur 4"  # A folder is open already.
    page.controller.check_all(paths[:1])
    assert not t.done
    page.controller.check_all(paths[:2])
    after_done(t)
    assert t.where == "tidy"
    page.controller.create_album("Essai", paths[:2])
    after_done(t)
    assert t.where == "search"
    page.set_query(page.query.add(parse_term("2019")))
    after_done(t)
    assert t.where == "undo" and t.step == "Geste 4 sur 4"
    page.undo()
    assert not page.library.collections.albums()
    after_done(t)
    assert t.ended and t.where == "" and t.step == ""
    t.close()
    assert not t.shown


def test_passed_over_or_left_nothing_is_asked_that_cannot_be_done(page):  # noqa: F811
    t = page.tutorial
    page.help.open()
    page.help.choose("tutorial")
    assert t.shown and not page.aside
    t.forward()  # Nothing checked: no album to make.
    assert t.title == "Retrouver des photos"
    t.forward()  # Nothing to undo.
    assert t.ended
    t.close()
    page.controller.check_all([e.path for e in page.library.elements()])
    assert not t.shown and not t.done


def test_offered_by_itself_the_first_time_only(app, root, tmp_path):  # noqa: F811
    settings = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
    page = MainPage(Library(), settings=settings, outputs=tmp_path / "o")
    page.tutorial.offer()
    assert page.tutorial.title == "Ouvrir un dossier" and page.tutorial.step == "Geste 1 sur 5"
    page.folders.open(root)
    for _ in range(200):
        if page.tutorial.done:
            break
        QTest.qWait(10)
    assert page.tutorial.done
    page.tutorial.close()
    page.tutorial.offer()
    assert not page.tutorial.shown
    page.stop()


def test_it_is_drawn_without_a_warning(page, tmp_path):  # noqa: F811
    from photospaces.quick.__main__ import load
    said = []
    previous = qInstallMessageHandler(lambda kind, context, message: said.append(message)
                                      if kind != QtMsgType.QtDebugMsg and ".qml" in (context.file or "") + message else None)
    try:
        engine = load(page, page.keys, ThumbnailCache(tmp_path / "cache"), False)
        page.controller.check_all([e.path for e in page.library.elements()][:1])
        page.tutorial.start()
        while not page.tutorial.ended:
            for _ in range(5):
                QCoreApplication.processEvents()
            page.tutorial.forward()
        QCoreApplication.processEvents()
        page.tutorial.close()
        assert engine.rootObjects() and not said
    finally:
        qInstallMessageHandler(previous)
