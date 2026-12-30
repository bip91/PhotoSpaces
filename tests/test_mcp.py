"""The outside assistant (photospaces.mcp): what it is told, what it is refused, the protocol."""

import io
import json
import subprocess
import sys

import pytest
from conftest import snapshot_tree

from photospaces.core import Library
from photospaces.core.commented import COMMENTABLE
from photospaces.core.depicted import DEPICTIVE
from photospaces.core.located import LOCATABLE
from photospaces.core.photolibrary import open_universe
from photospaces.core.rated import RATEABLE
from photospaces.mcp.permission import COUNT, KEY, READ
from photospaces.mcp.server import META, Server
from photospaces.mcp.session import FOLDERS, Session


@pytest.fixture
def data(tmp_path):
    return tmp_path / "data"


@pytest.fixture
def library(photos, data, tmp_path):
    engine = open_universe(data, tmp_path / "cache")
    library = Library(engine=engine)
    library.add_folder(photos)
    library.refresh(photos)
    library.ensure_identities(e.path for e in library.elements())
    engine.set_meta(FOLDERS, json.dumps([str(photos)]))
    first = [e.id for e in library.elements()[:2]]
    LOCATABLE.locate_new(library, first, "Granville")
    DEPICTIVE.identify_new(library, first[:1], "Lucie")
    COMMENTABLE.comment(library, first[:1], "Chez **Mamie**")
    RATEABLE.rate(library, first[:1], 2)
    yield library
    engine.close()


@pytest.fixture
def server(library, data):
    return Server(Session(data))


def call(server, name, **given):
    response = server.answer({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                              "params": {"name": name, "arguments": given}})
    result = response["result"]
    return result["content"][0]["text"], result["isError"]


def test_nothing_is_told_until_it_is_allowed(library, server):
    for name, given in (("chercher", {"demande": "Lucie"}), ("noms", {"sorte": "personnes"})):
        text, wrong = call(server, name, **given)
        assert wrong and "n'est pas ouverte" in text and "Lucie" not in text
    library.engine.set_meta(KEY, READ.key)
    assert call(server, "noms", sorte="personnes") == ("Lucie", False)
    library.engine.set_meta(KEY, "none")  # Taken back: at once.
    assert call(server, "noms", sorte="personnes")[1]


def test_counting_names_nothing(library, server):
    library.engine.set_meta(KEY, COUNT.key)
    assert call(server, "chercher", demande="les photos de Granville") == ("Granville : 2 photos, résultat r1.", False)
    assert call(server, "repartir", resultat="r1", par="note") == ("2 étoiles : 1\nsans étoile : 1", False)
    for name, given in (("repartir", {"resultat": "r1", "par": "personne"}), ("repartir", {"resultat": "r1", "par": "annee"}),
                        ("decrire", {"resultat": "r1"}), ("noms", {"sorte": "lieux"})):
        text, wrong = call(server, name, **given)
        assert wrong and "que de compter" in text and "Lucie" not in text


def test_reading(library, server):
    library.engine.set_meta(KEY, READ.key)
    call(server, "chercher", demande="les photos de Granville")
    assert call(server, "chercher", demande="avec Lucie", dans="r1") == ("Lucie : 1 photo, résultat r2.", False)
    text, _ = call(server, "decrire", resultat="r2")
    element = library.elements()[0]
    assert element.name in text and "Granville · Lucie · ★★ · « Chez Mamie »" in text
    assert str(element.folder) not in text  # Never where it is.
    assert call(server, "repartir", resultat="r1", par="personne")[0] == "Lucie : 1"
    assert call(server, "repartir", resultat="r1", par="lieu")[0] == "Granville : 2"
    # What is not understood is said, never passed over.
    text, _ = call(server, "chercher", demande="les photos floues de Lucie")
    assert "1 photo" in text and "Pas compris : « floues »" in text
    text, _ = call(server, "chercher", demande="abracadabra")
    assert text.startswith("Rien de compris") and "résultat" not in text
    assert f"{len(library.elements())} photos" in call(server, "chercher", demande="toutes les photos")[0]


def test_it_sees_what_changes_and_changes_nothing(library, server, photos):
    library.engine.set_meta(KEY, READ.key)
    before, seq = snapshot_tree(photos), library.engine.event_seq()
    assert "2 photos" in call(server, "chercher", demande="Granville")[0]
    assert library.engine.event_seq() == seq and snapshot_tree(photos) == before
    LOCATABLE.locate_new(library, [library.elements()[2].id], "Cancale")
    assert "1 photo" in call(server, "chercher", demande="Cancale")[0]


def test_what_is_badly_asked_is_refused(library, server):
    library.engine.set_meta(KEY, READ.key)
    for name, given in (("chercher", {}), ("chercher", {"demande": 3}), ("chercher", {"demande": "Lucie", "x": "y"}),
                        ("decrire", {"resultat": "r9"}), ("decrire", {"resultat": "../r1"}),
                        ("repartir", {"resultat": "r1", "par": "dossier"})):
        assert call(server, name, **given)[1], (name, given)


def test_the_protocol_of_today(server):
    meta = {f"{META}protocolVersion": "2026-07-28", f"{META}clientCapabilities": {}}

    def ask(method, version=None, **params):
        said = meta if version is None else {**meta, f"{META}protocolVersion": version}
        return server.answer({"jsonrpc": "2.0", "id": "a", "method": method, "params": {"_meta": said, **params}})
    found = ask("server/discover")["result"]
    assert found["supportedVersions"] == ["2026-07-28"] and found["resultType"] == "complete"
    tools = ask("tools/list")["result"]
    assert tools["resultType"] == "complete" and all(t["annotations"]["readOnlyHint"] for t in tools["tools"])
    assert ask("tools/call", name="chercher", arguments={"demande": "Lucie"})["result"]["isError"]
    assert ask("tools/list", "1900-01-01")["error"]["code"] == -32022
    assert ask("tools/call", name="vider")["error"]["code"] == -32602
    assert ask("resources/list")["error"]["code"] == -32601


def test_the_protocol_of_before(server):
    lines = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
             {"jsonrpc": "2.0", "method": "notifications/initialized"},
             {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, {"jsonrpc": "2.0", "id": 3, "method": "ping"}]
    out = io.StringIO()
    server.serve(io.StringIO("\n".join(map(json.dumps, lines)) + "\npas du json\n"), out)
    first, tools, ping, wrong = map(json.loads, out.getvalue().splitlines())
    assert first["result"]["protocolVersion"] == "2025-06-18" and "tools" in first["result"]["capabilities"]
    assert [t["name"] for t in tools["result"]["tools"]] == ["chercher", "repartir", "decrire", "noms"]
    assert ping["result"] == {} and wrong["error"]["code"] == -32700


def test_as_a_program_without_qt(library, data):
    """As the assistant starts it, the application closed or not."""
    library.engine.set_meta(KEY, COUNT.key)
    asked = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                        "params": {"name": "chercher", "arguments": {"demande": "Granville à l'été"}}})
    code = ("import sys; from photospaces.mcp.__main__ import main; "
            f"main(['--data', {str(data)!r}]); assert not any(m.startswith('PySide6') for m in sys.modules)")
    done = subprocess.run([sys.executable, "-c", code], input=asked + "\n", capture_output=True, encoding="utf-8",
                          timeout=60)
    assert done.returncode == 0, done.stderr
    assert "2 photos" in json.loads(done.stdout)["result"]["content"][0]["text"]
