"""« Réglages » (presentation/preferences.py, quick/preferences.py)."""

import json
from pathlib import Path

from PySide6.QtCore import QUrl
from test_quick import answer_last, app, index, page, root  # noqa: F401 (fixtures)

from photospaces.presentation.preferences import Options, Preference
from photospaces.quick.settingslist import ALL


def card(page, title):
    return next(c for c in page.preferences._content if c["title"].endswith(title))


def control(page, title, row=0, n=0):
    return card(page, title)["rows"][row]["controls"][n]


def test_every_setting_is_in_a_category_found_by_its_name_and_drawn(page):
    p = page.preferences
    assert len({k.key for k in ALL}) == len(ALL)
    p.open()
    seen = []
    for category in p.preferences.categories:
        p.choose(category.key)
        assert p.title == category.label and p.currentKey == category.key
        seen += [c["title"] for c in p._content]
    assert {"Taille du texte", "Courriel", "Comptes en ligne", "Copie de vos noms, albums et retouches"} <= set(seen)
    for preference in p.preferences:
        if preference.rows():
            assert preference in p.preferences.search(preference.label)


def test_a_setting_changed_is_undone_and_the_page_s_own_button_says_the_same(page):
    p, before = page.preferences, page.display.fontSize
    p.open("text-size")
    p.pick(control(page, "Taille du texte")["id"], "22")
    assert page.display.fontSize == 22 and control(page, "Taille du texte")["current"] == "22"
    page.undo()
    assert page.display.fontSize == before and control(page, "Taille du texte")["current"] == str(before)
    page.redo()
    page.display.changeFontSize(-1)  # A−, above the photos.
    assert control(page, "Taille du texte")["current"] == "20"


def test_a_setting_is_searched_from_there_and_from_the_action_line(page):
    p = page.preferences
    p.open()
    p.search("gmail")
    assert [c["title"] for c in p._content] == ["Destinations · Courriel",
                                              "Destinations · Messageries dans votre navigateur"] and p.currentKey == ""
    p.search("zzz")
    assert p.title == "Aucun réglage ne correspond"
    p.close()
    page.actions.typed("réglages courriel", False)
    i = next(i for i, s in enumerate(page.suggestions.items) if s.text == "Réglages : Courriel")
    page.suggestions.choose(i)
    assert p.shown and p.title == "Destinations"


def test_no_photo_is_acted_on_from_the_settings(page):
    page.grid.mark(index(page, "v0.jpg"))
    page.preferences.open()
    page.actions.typed("corbeille", False)
    assert not any("corbeille" in s.text.lower() and "Mettre" in s.text for s in page.suggestions.items)
    page.actions.typed("", True)
    from photospaces.presentation.actions import find
    assert page.suggestions.items and not any(find(s.spec_id).targets for s in page.suggestions.items
                                              if hasattr(s, "spec_id"))
    page.preferences.close()
    page.actions.typed("corbeille", False)
    assert any("corbeille" in s.text.lower() for s in page.suggestions.items)


def test_a_site_hidden_leaves_the_menu_and_a_zip_goes_where_said(page, root, tmp_path):
    p = page.preferences
    page.grid.mark(index(page, "v0.jpg"))
    lines = lambda: [m["text"] for m in page.bar.verb("share").menu()]
    assert "SwissTransfer" in lines()
    p.open("sites")
    p.pick(control(page, "Sites où déposer un fichier", row=2)["id"], "no")
    p.close()
    assert "SwissTransfer" not in lines() and "Zaclys, album" in lines()
    page.undo()
    assert "SwissTransfer" in lines()

    p.open("zip-folders")
    p.press(control(page, "Dossiers et fichiers")["id"])
    p.toFolder(QUrl.fromLocalFile(str(root)))
    assert "n'y écrit rien" in page.asked[-1][4]
    there = tmp_path / "Envois"
    there.mkdir()
    p.toFolder(QUrl.fromLocalFile(str(there)))
    assert card(page, "Dossiers et fichiers")["rows"][0]["value"] == str(there)
    page.sendWindow.open("zip", [page.grid.elements[0].path], "Été")
    assert page.sendWindow.place == str(there)


def test_a_link_is_added_changed_and_undone_without_code(page):
    p = page.preferences
    lines = lambda: [link.name for link in page.links.shown("file")]
    p.open("sites")
    p.press(card(page, "Sites où déposer un fichier")["rows"][-1]["controls"][0]["id"])
    assert p.form["title"] == "Ajouter un site" and [f["key"] for f in p.form["fields"]][:3] == ["name", "address", "brings"]
    asked = {"name": "Mon club", "address": "ftp://x", "brings": "file", "steps": "", "most": ""}
    assert "https" in p.submit(asked)
    assert "nombre" in p.submit(asked | {"address": "photos.exemple.org", "most": "beaucoup"})
    assert p.submit(asked | {"address": "photos.exemple.org/envoi?sujet={titre}", "most": "10"}) == ""
    assert "Mon club" in lines()
    (mine,) = [link for link in page.links if link.name == "Mon club"]
    assert mine.url("Été à 2") == "https://photos.exemple.org/envoi?sujet=%C3%89t%C3%A9%20%C3%A0%202" and mine.most == 10
    page.undo()
    assert "Mon club" not in lines()
    page.redo()
    assert "Mon club" in lines()
    p.close()
    page.grid.mark(index(page, "v0.jpg"))
    assert "Mon club" in [m["text"] for m in page.bar.verb("share").menu()]
    p.open("sites")

    p.press(control(page, "Sites où déposer un fichier", row=2, n=1)["id"])  # One given, changed, then as it was.
    given = {f["key"]: f["value"] for f in p.form["fields"]}
    assert p.submit(given | {"name": "Suisse"}) == "" and "Suisse" in lines()
    p.press(control(page, "Sites où déposer un fichier", row=2, n=2)["id"])
    assert "SwissTransfer" in lines() and "Suisse" not in lines()


def test_any_webmail_added_is_one_to_write_with(page):
    p, mail = page.preferences, page.sending.destinations["mail"]
    p.open("webmails")
    p.press(card(page, "Messageries dans votre navigateur")["rows"][-1]["controls"][0]["id"])
    assert p.submit({"name": "Zmail", "address": "https://mail.exemple.org/?neuf", "brings": "message"}) == ""
    zmail = next(m for m in mail.find() if m.name == "Zmail")
    assert "Zmail" in zmail.before(2) and "Gmail" in [m.name for m in mail.find()]
    page.settings.setValue(mail.SETTING, zmail.key)
    p.choose("destinations")
    assert card(page, "Courriel")["rows"][0]["value"] == "Zmail"


def test_a_folder_an_account_a_service_are_kept_from_there(page):
    p = page.preferences
    page.settings.setValue("accounts/nextcloud", json.dumps([]))
    p.open("opened-folders")
    folder = page.library.roots[0]
    p.press(control(page, "Dossiers ouverts", n=1)["id"])  # « Retirer de la liste… »: asked.
    assert "Retirer" in page.asked[-1][3] and folder in page.library.roots
    answer_last(page)
    assert folder not in page.library.roots
    assert folder.name not in [r["title"] for r in card(page, "Dossiers ouverts")["rows"]]
    assert Path(folder).is_dir()


def test_the_settings_are_drawn_without_a_warning(page, tmp_path):
    from PySide6.QtCore import QCoreApplication, QtMsgType, qInstallMessageHandler

    from photospaces.core import ThumbnailCache
    from photospaces.quick.__main__ import load
    said = []
    previous = qInstallMessageHandler(lambda kind, context, message: said.append(message)
                                      if kind != QtMsgType.QtDebugMsg and ".qml" in (context.file or "") + message else None)
    try:
        engine = load(page, page.keys, ThumbnailCache(tmp_path / "cache"), False)
        page.preferences.open()
        for category in page.preferences.preferences.categories:
            page.preferences.choose(category.key)
            for _ in range(5):
                QCoreApplication.processEvents()
        page.preferences.close()
        QCoreApplication.processEvents()
        assert engine.rootObjects() and not said
    finally:
        qInstallMessageHandler(previous)


def test_a_new_setting_is_a_class_and_no_more(page):
    chosen = []

    class Mine(Preference):
        key, label = "mine", "Le mien"
        category = page.preferences.preferences.categories[0]

        def rows(self):
            from photospaces.presentation.preferences import Row
            return [Row("Le mien", controls=(Options((("a", "A"), ("b", "B")), "a", chosen.append),))]
    page.preferences.preferences.all += (Mine(),)
    page.preferences.open("mine")
    page.preferences.pick(control(page, "Le mien")["id"], "b")
    assert chosen == ["b"]
    page.actions.refresh()
    page.actions.typed("mien", False)
    assert any(s.text == "Réglages : Le mien" for s in page.suggestions.items)
