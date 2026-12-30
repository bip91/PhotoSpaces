"""External effects of operations: intention first, then the outside, then
the outcome; undo puts the outside back first, all or nothing; an effect
left pending by an interruption is settled at start-up."""

import pytest

from photospaces.core.photolibrary import memory_universe, open_universe
from photospaces.engine import EffectError, IrreversibleError


class Shelf:
    """A fake outside: items on a shelf or in a box. ``refuse`` makes a move fail."""

    reversible = True

    def __init__(self):
        self.shelf, self.box, self.refuse, self.plugged = {"a", "b", "c"}, set(), set(), True

    def apply(self, data):
        item = data["item"]
        if item in self.refuse or item not in self.shelf:
            raise EffectError(f"{item} ne bouge pas")
        self.shelf.remove(item)
        self.box.add(item)
        return {"item": item, "slot": f"box-{item}"}

    def compensate(self, data):
        item = data["item"]
        if item in self.refuse or item not in self.box:
            raise EffectError(f"{item} ne revient pas")
        self.box.remove(item)
        self.shelf.add(item)
        return {"item": item}

    def check(self, action, data):
        item = data["item"]
        moved = item in self.box if action == "apply" else item in self.shelf
        if not moved:
            return None
        return {"item": item, "slot": f"box-{item}"} if action == "apply" else {"item": item}

    def ready(self, data):
        return self.plugged


class Shredder(Shelf):
    reversible = False


@pytest.fixture
def setup():
    engine = memory_universe()
    shelf = Shelf()
    engine.register_effect("box", shelf)
    yield engine, shelf
    engine.close()


def box(engine, items, record=None, **kw):
    return engine.perform("Ranger", "bruno", "human", [("box", "apply", {"item": i}) for i in items],
                          record or (lambda done: None), **kw)


def test_effects_and_events_in_one_operation(setup):
    engine, shelf = setup
    seen = []

    def record(done):
        album = engine.create("Album", {"name": "Boîte"})
        seen.extend(o.result["slot"] for o in done)
        assert engine.get(album)

    op, outcomes = box(engine, ["a", "b"], record)
    assert shelf.box == {"a", "b"} and seen == ["box-a", "box-b"]
    assert [o.ok for o in outcomes] == [True, True]
    assert engine.effects(op) == [("box", "apply", "done", None)] * 2
    assert engine.db.execute("SELECT count(*) FROM event WHERE op = ?", (op,)).fetchone()[0] == 1


def test_partial_success_keeps_what_was_done(setup):
    engine, shelf = setup
    shelf.refuse = {"b"}
    op, outcomes = box(engine, ["a", "b", "c"])
    assert shelf.box == {"a", "c"}
    assert [o.reason for o in outcomes] == [None, "b ne bouge pas", None]
    assert [state for _, _, state, _ in engine.effects(op)] == ["done", "failed", "done"]


def test_undo_puts_the_outside_back_then_the_events(setup):
    engine, shelf = setup
    op, _ = box(engine, ["a", "b"], lambda done: engine.create("Album", {"name": "Boîte"}))
    undo = engine.undo(op, "bruno")
    assert shelf.box == set() and shelf.shelf == {"a", "b", "c"}
    assert engine.find("Album") == []
    assert [(a, s) for _, a, s, _ in engine.effects(undo)] == [("compensate", "done")] * 2
    redo = engine.undo(undo, "bruno")  # Redo: the undo of the undo.
    assert shelf.box == {"a", "b"} and len(engine.find("Album")) == 1
    assert [a for _, a, _, _ in engine.effects(redo)] == ["apply", "apply"]


def test_an_undo_that_cannot_be_done_changes_nothing(setup):
    engine, shelf = setup
    op, _ = box(engine, ["a", "b"], lambda done: engine.create("Album", {"name": "Boîte"}))
    shelf.refuse = {"a"}  # Undone newest first: b comes back, then a refuses.
    with pytest.raises(EffectError, match="a ne revient pas"):
        engine.undo(op, "bruno")
    assert shelf.box == {"a", "b"}  # b was put back in the box.
    assert len(engine.find("Album")) == 1
    assert engine.db.execute("SELECT undone_by FROM operation WHERE id = ?", (op,)).fetchone()[0] is None
    shelf.refuse = set()
    engine.undo(op, "bruno")  # Possible again later.
    assert shelf.box == set()


def test_a_failure_of_the_base_puts_the_outside_back(setup):
    engine, shelf = setup

    def record(done):
        raise RuntimeError("disque plein")

    with pytest.raises(RuntimeError):
        box(engine, ["a"], record)
    assert shelf.box == set()
    assert [s for _, _, s, _ in engine.db.execute("SELECT type, action, state, reason FROM effect")] \
        == ["abandoned"]


def test_irreversible_effects_refuse_undo(setup):
    engine, _ = setup
    engine.register_effect("shred", Shredder())
    op, _ = engine.perform("Détruire", "bruno", "human", [("shred", "apply", {"item": "a"})],
                           lambda done: None)
    with pytest.raises(IrreversibleError):
        engine.undo(op, "bruno")


def test_an_interrupted_operation_is_put_back_at_start(tmp_path):
    """The application stops between the outside and the outcome."""
    data, cache = tmp_path / "data", tmp_path / "cache"
    engine = open_universe(data, cache)
    shelf = Shelf()
    engine.register_effect("box", shelf)

    def crash(done):
        raise SystemExit  # Not caught as a failure of the base: the process dies.

    original = engine._put_back
    engine._put_back = lambda *args: None  # Dying: nothing is put back.
    with pytest.raises(SystemExit):
        box(engine, ["a", "b"], crash)
    engine._put_back = original
    engine.close()
    assert shelf.box == {"a", "b"}  # Moved, without any trace in the universe but the intention.

    again = open_universe(data, cache)
    again.register_effect("box", shelf)
    shelf.plugged = False
    assert again.recover() == 0  # Its disk is not there: it waits.
    shelf.plugged = True
    assert again.recover() == 2
    assert shelf.box == set()
    assert [s for (s,) in again.db.execute("SELECT state FROM effect")] == ["abandoned", "abandoned"]
    assert again.recover() == 0
    again.close()


def test_an_effect_needs_its_handler(setup):
    engine, _ = setup
    from photospaces.engine import EngineError
    with pytest.raises(EngineError):
        engine.perform("X", "bruno", "human", [("unknown", "apply", {})], lambda done: None)
