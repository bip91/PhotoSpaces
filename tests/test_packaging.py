"""What goes out, put together (core/packaging.py): whole under its name, or nothing."""

import zipfile

import pytest

from photospaces.core.packaging import FolderPackage, ZipPackage, clean_name


@pytest.mark.parametrize("kind", [FolderPackage, ZipPackage])
def test_it_takes_its_name_once_whole_and_never_one_taken(tmp_path, kind):
    first = kind(tmp_path, "Été")
    second = kind(tmp_path, "Été")  # At the same time.
    for package in (first, second):
        package.add("a.jpg", b"one")
        assert not package.target.exists()
    assert first.weight == 3
    first.target.mkdir()  # Someone took it meanwhile.
    first.close()
    second.close()
    made = {first.target.name, second.target.name}
    assert len(made) == 2 and not list(tmp_path.glob("*.partiel"))
    given_up = kind(tmp_path, "Noël")
    given_up.add("a.jpg", b"one")
    given_up.discard()
    with pytest.raises(ValueError):
        given_up.add("b.jpg", b"late")
    assert not list(tmp_path.glob("Noël*"))


def test_a_zip_reads_back(tmp_path):
    package = ZipPackage(tmp_path, "Été")
    package.add("Été 001.jpg", b"one")
    package.close()
    with zipfile.ZipFile(package.target) as z:
        assert z.read("Été 001.jpg") == b"one"


def test_a_name_any_disk_takes():
    assert clean_name(' ..a/b:c?\n. ') == "abc" and clean_name("///") == "Photos"
