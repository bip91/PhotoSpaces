"""« Aide » and « À propos » (presentation/manual, presentation/about, quick/help)."""

import re

from PySide6.QtCore import QCoreApplication, QtMsgType, qInstallMessageHandler
from test_quick import app, page, root  # noqa: F401 (fixtures)

from photospaces import __version__
from photospaces.core import ThumbnailCache
from photospaces.presentation.manual import FOLDER, LINK, Manual, blocks_of


def test_the_manual_is_whole():
    """Every page read, every image there, every link leads to a page."""
    manual = Manual()
    assert len(manual.pages) == len(list(FOLDER.glob("*.md"))) and manual.pages[0].title == "Bienvenue"
    for chapter in manual.pages:
        assert chapter.sections, chapter.key
        for section in chapter.sections:
            for block in section.blocks:
                assert block.kind != "image" or block.image.exists(), block
                assert block.kind != "table" or len({len(r) for r in block.rows}) == 1, block
                for _, link in LINK.findall(block.words):
                    assert manual.get(link) or link.startswith("https://"), (chapter.key, link)
                assert "[Sommaire]" not in block.text


def test_what_a_page_is_made_of(tmp_path):
    said = "Un mot.\n\n- un\n- deux\n\n> Attention\n> ici\n\n![Vue](images/a.png)\n### Plus\n| A | B |\n| --- | --- |\n| 1 | 2 |\nFin."
    blocks = list(blocks_of(said.split("\n"), tmp_path))
    assert [b.kind for b in blocks] == ["text", "text", "note", "image", "title", "table", "text"]
    assert [b.text for b in blocks[:3]] == ["Un mot.", "- un\n- deux", "Attention\nici"]
    assert blocks[3].image == tmp_path / "images" / "a.png" and blocks[5].rows == (("A", "B"), ("1", "2"))


def test_a_word_finds_its_sections_the_title_first():
    manual = Manual()
    assert manual.search("corbeille")[0].title == "Jeter, et reprendre" and manual.search("album")[0].title == "Faire un album"
    assert manual.search("telephone")  # Without its accents.
    assert not manual.search("zzz") and not manual.search("  ")


def test_the_help_opens_where_one_is_and_follows_links(page):  # noqa: F811
    view = page.help
    page.column.choose("help")
    assert view.shown and page.aside and view.title == "Bienvenue"
    view.follow("3-ranger.md")
    assert view.currentKey == "3-ranger.md" and view.content[0]["title"] == "Faire un album"
    went = []
    view.opener = went.append
    view.follow("https://exemple.org/")
    view.follow("file:///etc/passwd")
    assert [u.toString() for u in went] == ["https://exemple.org/"]
    view.search("panneau solaire")
    assert view.title == "L'aide n'en parle pas" and view.currentKey == ""
    view.search("diaporama")
    assert view.content and " · " in view.content[0]["title"]
    page.preferences.open()
    assert page.preferences.shown and not view.shown  # One at a time.
    view.openHere()
    assert view.shown and not page.preferences.shown and view.currentKey == "9-regler.md"
    view.close()
    assert not page.aside


def test_about_says_the_version_and_the_licences(page):  # noqa: F811
    page.actions.typed("a propos", False)
    page.help.open("about")
    said = " ".join(b["text"] + str(b["rows"]) for s in page.help.content for b in s["blocks"])
    assert re.search(rf"version {re.escape(__version__)}\b", said) and "GPL" in said and "Qt" in said


def test_every_page_is_drawn_without_a_warning(page, tmp_path):  # noqa: F811
    from photospaces.quick.__main__ import load
    said = []
    previous = qInstallMessageHandler(lambda kind, context, message: said.append(message)
                                      if kind != QtMsgType.QtDebugMsg and ".qml" in (context.file or "") + message else None)
    try:
        engine = load(page, page.keys, ThumbnailCache(tmp_path / "cache"), False)
        for chapter in page.help.manual.chapters:
            page.help.open(chapter.key)
            for _ in range(5):
                QCoreApplication.processEvents()
        page.help.search("photo")
        QCoreApplication.processEvents()
        page.help.close()
        QCoreApplication.processEvents()
        assert engine.rootObjects() and not said
    finally:
        qInstallMessageHandler(previous)
