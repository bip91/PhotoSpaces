"""The person's mail program, found and asked (quick/mailers.py)."""

from pathlib import Path

import pytest

pytest.importorskip("PySide6.QtCore")

from photospaces.quick.mailers import Gmail, OutlookCom, Thunderbird, program_of  # noqa: E402


def entry(folder, name, text):
    folder.mkdir(exist_ok=True)
    (folder / name).write_text("[Desktop Entry]\nName=Mail\n" + text + "\n[Desktop Action new]\nExec=other\n")


def test_a_program_is_known_by_its_entry_and_whether_it_is_kept_apart(tmp_path):
    apps = tmp_path / "applications"
    entry(apps, "thunderbird.desktop", "Exec=thunderbird %u")
    entry(apps, "thunderbird_thunderbird.desktop", "X-SnapInstanceName=thunderbird\nExec=/snap/bin/thunderbird %u")
    entry(apps, "org.mozilla.Thunderbird.desktop",
          "X-Flatpak=org.mozilla.Thunderbird\nExec=/usr/bin/flatpak run --file-forwarding org.mozilla.Thunderbird @@u %u @@")
    entry(apps, "org.gnome.Geary.desktop", "Exec=geary %U")
    entry(apps, "thunderbird-broken.desktop", "Icon=x")
    found = {n: program_of(n, [tmp_path / "none", apps]) for n in (f.name for f in apps.iterdir())}
    assert found["thunderbird.desktop"].command == ["thunderbird"] and not found["thunderbird.desktop"].kept_apart
    assert found["thunderbird_thunderbird.desktop"].kept_apart == "snap.thunderbird"
    flatpak = found["org.mozilla.Thunderbird.desktop"]
    assert flatpak.command[-1] == flatpak.kept_apart == "org.mozilla.Thunderbird"
    assert found["org.gnome.Geary.desktop"] is None and found["thunderbird-broken.desktop"] is None
    assert program_of("", [apps]) is None and program_of("thunderbird-gone.desktop", [apps]) is None


def test_an_address_says_nothing_of_the_photos():
    assert all(m.address.startswith("https://") and m.most for m in (Gmail(), OutlookCom()))


def test_names_with_commas_quotes_and_accents_stay_whole():
    flag, said = Thunderbird(["t"]).arguments([Path("/a/Été, l'an 1.jpg"), Path("/a/b.jpg")])
    assert flag == "-compose"
    assert said == "attachment='file:///a/%C3%89t%C3%A9%2C%20l%27an%201.jpg,file:///a/b.jpg'"
