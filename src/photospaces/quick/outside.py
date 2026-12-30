"""« Assistant extérieur… »: what a program like Claude may know of the photo library
(photospaces.mcp). Nothing until the person says so; it changes nothing, it may propose (quick/proposals)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from PySide6.QtCore import QObject
from PySide6.QtGui import QGuiApplication

import photospaces
from photospaces.core.thumbnails import default_cache_dir
from photospaces.mcp.permission import KEY, NONE, PERMISSIONS, permission

TITLE = "Assistant extérieur"


class OutsideAssistant(QObject):
    def __init__(self, page) -> None:
        super().__init__(page)
        self.page = page

    def ask(self) -> None:
        engine, questions = self.page.library.engine, self.page.questions
        if str(engine.universe_path) == ":memory:":
            questions.tell(TITLE, "Cette photothèque d'essai n'est pas enregistrée : aucun assistant ne peut la lire.")
            return
        now = permission(engine.meta(KEY))

        def chosen(i: int) -> None:
            engine.set_meta(KEY, PERMISSIONS[i].key)
            self.page.proposals.follow_permission()
            if PERMISSIONS[i] is NONE:
                questions.tell(TITLE, "Aucun assistant ne peut plus interroger la photothèque.",
                               "Ce qui a déjà été lu ne peut pas être repris.")
            else:
                QGuiApplication.clipboard().setText(self.configuration())
                questions.tell(TITLE, "C'est permis. Il reste à le dire à l'assistant.",
                               "Le texte à coller dans sa configuration (« mcpServers ») est copié : "
                               "collez-le, puis relancez l'assistant.")
        questions.choose(
            TITLE, "Un assistant installé sur cet ordinateur, comme Claude, peut répondre à des questions sur vos "
                   "photos. Il ne peut rien changer lui-même. Ce qu'il lit part chez l'entreprise qui le fournit.",
            [p.label + ("  (choix actuel)" if p is now else "") for p in PERMISSIONS], "Choisir", chosen)

    def configuration(self) -> str:
        """What the assistant needs to start ours, on this universe."""
        return json.dumps({"mcpServers": {"photospaces": {
            "command": sys.executable,
            "args": ["-m", "photospaces.mcp", "--data", str(Path(self.page.library.engine.universe_path).parent),
                     "--cache", str(default_cache_dir())],
            "env": {"PYTHONPATH": str(Path(photospaces.__file__).resolve().parents[1])}}}},
            ensure_ascii=False, indent=2)
