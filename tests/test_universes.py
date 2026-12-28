"""Another universe than the person's own, beside it (core/universes)."""

import sys

import pytest

from photospaces.core import universes
from photospaces.core.collections import default_data_dir
from photospaces.core.thumbnails import default_cache_dir


@pytest.fixture
def home(tmp_path, monkeypatch):
    for name in ("PHOTOSPACES_DATA_DIR", "PHOTOSPACES_CACHE_DIR"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv(universes.VARIABLE, "")  # Recorded, so that ``choose`` is undone after the test.
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    return tmp_path


@pytest.mark.skipif(sys.platform != "linux", reason="the folders of Linux")
def test_the_persons_own_then_another_beside_it_with_its_own_folders(home, monkeypatch):
    assert default_data_dir() == home / "share" / "photospaces"
    assert default_cache_dir() == home / "cache" / "photospaces"
    universes.choose("tempo")
    assert universes.chosen() == "tempo"
    assert default_data_dir() == home / "share" / "photospaces-tempo"
    assert default_cache_dir() == home / "cache" / "photospaces-tempo"
    monkeypatch.setenv("PHOTOSPACES_DATA_DIR", str(home / "exact"))  # Still above all.
    assert default_data_dir() == home / "exact"


@pytest.mark.parametrize("name", ["Tempo", "../x", "a b", "", "-x", "x" * 41])
def test_a_universe_name_names_folders_only_plainly(home, name):
    with pytest.raises(universes.UniverseNameError):
        universes.choose(name)
    assert universes.chosen() == ""
