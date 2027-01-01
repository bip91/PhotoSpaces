"""Each setting of the application (presentation/preferences.Preference), on the zone of the
page that keeps it: nothing is kept twice, the page's own buttons and these change the same."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from photospaces import __version__
from photospaces.core.releases import written
from photospaces.core.sidecar import POLICIES
from photospaces.engine import backups
from photospaces.mcp.permission import KEY, permission
from photospaces.presentation.links import BRINGS, FILE, MESSAGE, Link
from photospaces.presentation.preferences import (
    ASSISTANT,
    BACKUPS,
    DESTINATIONS,
    DISPLAY,
    FOLDERS,
    INTERNET,
    RECOGNITION,
    SHOWS,
    STARTING,
    Button,
    Field,
    Form,
    Options,
    Preference,
    Row,
)
from photospaces.quick.display import FONT_SIZES
from photospaces.quick.mailers import name_of
from photospaces.quick.safekeeping import when
from photospaces.quick.sendwindow import ToSite, ToZip
from photospaces.quick.text import number


class OnPage(Preference):
    def __init__(self, page) -> None:
        self.page = page


class TextSize(OnPage):
    key, label, category = "text-size", "Taille du texte", DISPLAY
    words = ("police", "lettres", "grand", "agrandir", "lire")

    def rows(self):
        display = self.page.display
        return [Row("Taille du texte", "", "Dans toute l'application ; aussi par A− et A+, en haut.", (Options(
            [(str(s), str(s)) for s in FONT_SIZES], str(display.fontSize), lambda s: display.setFontSize(int(s))),))]


class Look(OnPage):
    key, label, category = "theme", "Thème", DISPLAY
    words = ("apparence", "couleurs", "style", "aspect", "livre", "ancien", "cuir", "boite", "souvenirs", "carnet", "voyage", "soleil", "planche", "film", "studio", "atelier", "simple")

    def rows(self):
        theme = self.page.theme
        return [Row("L'allure de PhotoSpaces", "", theme.now.told, (Options(theme.choices, theme.now.key, theme.choose),))]


class Underneath(OnPage):
    key, label, category = "underneath", "Photos en double", DISPLAY
    words = ("originaux", "versions", "raw", "copies", "doubles", "montrer", "cacher")

    def rows(self):
        shown = self.page.originals
        return [Row("Originaux et RAW", "", "Quand leur version, ou leur image, est dans la même vue.",
                    (Options.yes_no("Montrés", "Rangés dessous", shown.all, shown.set_all),)),
                Row("Copies d'une même photo", "", "Quand le même fichier est à plusieurs endroits.",
                    (Options.yes_no("Montrées", "Rangées dessous", shown.all_copies, shown.set_all_copies),))]


class InMenu(OnPage):
    key, label, category = "in-menu", "Menu des applications", STARTING
    words = ("icone", "raccourci", "lancer", "ouvrir", "installer", "bureau")

    def rows(self):
        welcome = self.page.welcome
        entry = welcome.entry
        if not entry.possible:
            return []
        if entry.is_ours:
            return [Row("PhotoSpaces y est", "", "Laissez son fichier où il est. Si vous le déplacez, ouvrez-le une fois de là : le menu suivra.",
                        (Button("Retirer du menu", welcome.remove),))]
        other = entry.program
        return [Row("Une autre copie y est" if other else "PhotoSpaces n'y est pas", "",
                    f"Le menu ouvre {other}" if other else "Vous l'ouvrirez de là, sans rechercher son fichier.",
                    (Button("Y mettre celle-ci" if other else "Ajouter au menu", welcome.add),))]


class FirstSteps(OnPage):
    key, label, category = "first-steps", "Premiers gestes", STARTING
    words = ("didacticiel", "apprendre", "guide", "aide", "debuter")

    def rows(self):
        return [Row("Pas à pas", "", "Cocher, ranger, chercher, annuler : sur vos propres photos.",
                    (Button("Commencer", self.page.tutorial.start),))]


class Seconds(OnPage):
    key, label, category = "seconds", "Durée d'une photo", SHOWS
    words = ("diaporama", "vitesse", "secondes", "lent", "rapide")

    def rows(self):
        show = self.page.slideshow
        return [Row("Chaque photo reste", "", "Au prochain diaporama ; se change aussi pendant qu'il passe.", (Options(
            [(str(s), f"{s} s") for s in show.durations], str(show.seconds), lambda s: show.setSeconds(int(s))),))]


class OpenedFolders(OnPage):
    key, label, category = "opened-folders", "Dossiers ouverts", FOLDERS
    words = ("ajouter", "retirer", "relire", "photos")

    def rows(self):
        page, library = self.page, self.page.library
        return [Row(root.name, library.accesses[root].note if root in library.unplugged else "",
                    library.accesses[root].said_wrong or library.accesses[root].address,
                    (Button("Relire", lambda root=root: page.controller.reindex(root), enabled=root not in library.unplugged),
                     Button("Retirer de la liste…", lambda root=root: page.column.close_folder(root))))
                for root in library.roots] + [
            Row("", "", "Vos photos restent où elles sont : rien n'est copié ni modifié.",
                (Button("Ouvrir un dossier…", page.folders.ask),))]


class Import(OnPage):
    key, label, category = "import", "Photos importées", FOLDERS
    words = ("carte", "telephone", "iphone", "importer", "appareil", "copier")

    def rows(self):
        importing = self.page.importing
        return [Row("Elles vont dans", str(importing.folder), "Un nouveau dossier à chaque import. Rien n'y est remplacé.",
                    (Button("Changer…", importing.choose_folder), Button("Importer des photos…", importing.ask))),
                Row("Quand une carte, un téléphone ou une clé est branché", "", "Seulement s'il y a de nouvelles photos ; une clé, seulement si vous êtes dans PhotoSpaces.",
                    (Options.yes_no("Me proposer", "Ne rien dire", importing.offers, importing.set_offers),))]


class Beside(OnPage):
    key, label, category = "beside", "Retouches écrites à côté des photos", FOLDERS
    words = ("xmp", "darktable", "disque", "ecrire", "retouche")

    def rows(self):
        page, library, seen, rows = self.page, self.page.library, set(), []
        for root in library.roots:
            volume = library.volume_of(root)
            if volume in seen or library.accesses[root].read_only:
                continue
            seen.add(volume)
            writer = page.beside.writer
            allowed = writer is not None and writer.allowed(root / "x")
            now = library.writing_of_root(root)
            rows.append(Row(
                library.engine.get(volume).attributes.get("name", "") or root.name, "" if allowed else POLICIES[now],
                "Un petit fichier par photo retouchée, que d'autres logiciels lisent. La photo elle-même ne change jamais." if allowed else
                "Rien n'est écrit à côté de ces photos pendant cet essai.",
                (Options(tuple(POLICIES.items()), now, lambda key, root=root: page.controller.set_writing(root, key),
                         undoes=True),) if allowed else ()))
        return rows


class Recognisers(OnPage):
    key, label, category = "recognisers", "Reconnaissance", RECOGNITION
    words = ("visages", "objets", "personnes", "modele", "analyse")

    def rows(self):
        return [Row(r.recogniser.label, "en cours" if r.running else "" if r.offered else "pas installée",
                    "Tout se fait sur cet ordinateur : aucune photo n'en sort.",
                    (Button(f"{r.recogniser.verb}…", r.start, enabled=r.offered and not r.running),))
                for r in self.page.recognisers.values()] or [
            Row("Pas installée", "", "Reconnaître les visages et les objets demande un complément, à installer à part.")]


class Accounts(OnPage):
    key, label, category = "accounts", "Comptes en ligne", DESTINATIONS
    words = ("nextcloud", "zaclys", "lien", "relier", "cloud", "hebergeur")

    def rows(self):
        accounts = self.page.accounts
        return [Row(c.host, "Nextcloud", f"Relié au nom de {c.login}. L'accès est gardé dans le trousseau de l'ordinateur.",
                    (Button("Ouvrir ses photos…", lambda c=c: self.page.folders.browse(c)),
                     Button("Essayer", lambda c=c: accounts.try_out(c.key)),
                     Button("Oublier…", lambda c=c: accounts.forget(c.key), danger=True)))
                for c in accounts.clouds] + [
            Row("", "", "Votre Nextcloud, ou celui d'un hébergeur : les photos s'y voient par un lien.",
                (Button("Relier un Nextcloud…", lambda: accounts.link(lambda cloud: None)),))]


class Mail(OnPage):
    key, label, category = "mail", "Courriel", DESTINATIONS
    words = ("messagerie", "gmail", "outlook", "thunderbird", "mail", "joindre")

    def rows(self):
        mail = self.page.sending.destinations["mail"]
        name = name_of(mail.kept, self.page.links)
        return [Row("Vos courriels s'écrivent dans" if name else "Pas encore choisi", name,
                    "« Joindre à un courriel » y ouvre un nouveau message.", (Button("Changer…", mail.choose),))]


class LinksBringing(OnPage):
    """The pages that take what ``brings`` says: shown or not, changed, added."""

    category, brings, adds, gives = DESTINATIONS, "", "", ""

    def rows(self):
        links = self.page.links
        return [Row(link.name, "", link.address, (
            Options.yes_no("Proposé", "Masqué", not links.is_hidden(link), lambda on, link=link: self._show(link, on)),
            Button("Modifier…", lambda link=link: self._edit(link)),
            *self._gone(link))) for link in links if link.brings == self.brings] + [
            Row("", "", self.gives, (Button(self.adds, lambda: self._edit(Link("", "", "", self.brings))),))]

    def _show(self, link, on: bool) -> None:
        self.page.links.show(link, on)
        self.page.actions.refresh()

    def _gone(self, link) -> tuple[Button, ...]:
        says = {"added": "Supprimer", "changed": "Comme à l'origine"}.get(self.page.links.origin(link))
        return (Button(says, lambda: self._change(f"{says} « {link.name} »", lambda: self.page.links.drop(link)),
                       danger=says == "Supprimer"),) if says else ()

    def _change(self, text: str, change) -> None:
        """One step to undo."""
        links = self.page.links
        before = links.dump()
        change()
        after = links.dump()

        def put(said: str) -> None:
            links.load(said)
            self.page.actions.refresh()
        self.page.preferences.undoable(text, lambda: put(after), lambda: put(before))

    def _edit(self, link) -> None:
        fields = [
            Field("name", "Nom", link.name, "Comme il apparaîtra dans le menu."),
            Field("address", "Adresse de la page", link.address, "Copiez celle que montre votre navigateur, une fois sur "
                  "la bonne page. {titre} y est remplacé par le nom que vous donnez aux photos ; sans lui, le site ne "
                  "l'apprend pas."),
            Field("brings", "Ce qu'on y apporte", link.brings, "", tuple(BRINGS.items()))]
        if self.brings == FILE:
            fields += [
                Field("steps", "Ce qu'il faut y faire", link.steps, "Facultatif, montré quand le fichier est prêt. "
                      "{fichier} est remplacé par son nom."),
                Field("most", "Taille la plus grande, en Mo", str(link.most or ""), "Facultatif : au-delà, vous êtes prévenu.")]

        def done(values: dict[str, str]) -> str:
            most = values.get("most", "").strip()
            if most and not most.isdigit():
                return "La taille est un nombre de Mo, par exemple 200."
            address = values["address"].strip()
            hers = replace(link, name=values["name"].strip(), brings=values["brings"], most=int(most or 0),
                           address=address if "://" in address or not address else f"https://{address}",
                           steps=values.get("steps", "").strip())
            wrong = hers.wrong()
            if not wrong and hers != link:
                self._change(f"Lien « {hers.name} »", lambda: self.page.links.put(hers))
            return wrong
        self.page.preferences.fill(Form(f"Modifier « {link.name} »" if link.key else self.adds.rstrip("…"), fields,
                                        "Enregistrer", done))


class Sites(LinksBringing):
    key, label = "sites", "Sites où déposer un fichier"
    words = ("lien", "url", "adresse", "formulaire", "envoi", "album", "ajouter", "masquer", "navigateur")
    brings, adds = FILE, "Ajouter un site…"
    gives = "N'importe quelle page où l'on dépose un fichier : l'application le prépare et ouvre la page."


class Webmails(LinksBringing):
    key, label = "webmails", "Messageries dans votre navigateur"
    words = ("lien", "url", "adresse", "gmail", "outlook", "courriel", "webmail", "zmail", "ajouter", "masquer")
    brings, adds = MESSAGE, "Ajouter une messagerie…"
    gives = "L'adresse qui ouvre un nouveau message : les photos y sont collées par Ctrl+V."


class ZipFolders(OnPage):
    key, label, category = "zip-folders", "Dossiers et fichiers", DESTINATIONS
    words = ("zip", "sorties", "telechargements", "cle", "emplacement")

    def rows(self):
        sending = self.page.sending
        rows = [Row(title, self._said(kind.kept_folder(self.page)), "",
                    (Button("Changer…", lambda kind=kind: self.page.preferences.choose_folder(
                        lambda folder: kind.keep_folder(self.page, folder))),))
                for title, kind in (("Les fichiers zip vont dans", ToZip), ("Ceux pour un site, dans", ToSite))]
        if sending.folders:
            rows.append(Row("Derniers dossiers", ", ".join(Path(f).name for f in sending.folders[:4]),
                            "Proposés dans « Partager ».", (Button("Vider la liste", sending.forget_folders),)))
        return rows

    def _said(self, folder: Path) -> str:
        return "Sorties" if folder == self.page.outputs.folder else str(folder)


class Warnings(OnPage):
    key, label, category = "warnings", "Avant d'aller sur Internet", INTERNET
    words = ("prevenir", "avertissement", "carte", "wikipedia", "openstreetmap", "reseau")

    def rows(self):
        online = self.page.online
        return [Row(s.name, "", s.sends, (Options.yes_no(
            "Me prévenir", "Ne pas me prévenir", not online.quiet(s),
            lambda on, s=s: online.set_quiet(s, not on)),)) for s in online.services]


class NewVersions(OnPage):
    key, label, category = "updates", "Nouvelles versions", INTERNET
    words = ("mise a jour", "maj", "version", "upgrade", "ancienne", "telecharger")

    def rows(self):
        updates = self.page.updates
        previous = updates.installation.previous
        rows = [Row("Version", __version__, "Regarder ne dit rien de vous ni de vos photos. Rien ne s'installe sans votre accord.",
                    (Options.yes_no("Regarder chaque jour", "Jamais", updates.daily, updates.set_daily),
                     Button("Regarder maintenant", lambda: updates.look(asked=True))))]
        if previous is not None:
            rows.append(Row("Version d'avant", written(previous), "Gardée au cas où la nouvelle ne vous conviendrait pas.",
                            (Button("Y revenir…", updates.go_back),)))
        return rows


class Outside(OnPage):
    key, label, category = "outside", "Assistant extérieur", ASSISTANT
    words = ("mcp", "claude", "ia", "acces")

    def rows(self):
        now = permission(self.page.library.engine.meta(KEY))
        return [Row("Ce qu'il peut savoir", now.label, "Un assistant installé sur cet ordinateur, comme Claude. "
                    "Il ne change rien lui-même.", (Button("Changer…", self.page.outside.ask),))]


class Backups(OnPage):
    key, label, category = "backups", "Copie de vos noms, albums et retouches", BACKUPS
    words = ("copie", "sauvegarde", "sauvegarder", "restaurer", "disque", "panne", "reprendre")

    def rows(self):
        universe = str(self.page.library.engine.universe_path)
        if universe == ":memory:":
            return [Row("Aucune", "", "Cette photothèque d'essai n'est pas enregistrée.")]
        kept = self.page.safekeeping
        last = backups(kept.policy.folder)
        disk, how = kept.says()
        chosen = kept.second.chosen is not None
        return [Row("Dernière copie :", f"le {when(last[-1])}" if last else "aucune",
                    f"Une par jour, {kept.kept()}. Ce que vous avez dit de vos photos ; pas les photos elles-mêmes.",
                    (Button("Voir le dossier", lambda: self.page.sendWindow.opener(str(kept.policy.folder)), enabled=bool(last)),
                     Button("Faire une copie maintenant", kept.now))),
                Row("Aussi sur un autre disque :", disk, how, (
                    Button("Changer…" if chosen else "Choisir…", kept.choose),
                    *((Button("Ne plus y copier", kept.forget),) if chosen else ()))),
                Row("", "", "Après une panne, sur un nouvel ordinateur, ou pour revenir en arrière.",
                    (Button("Reprendre une copie…", kept.take_back),))]


ALL = (Look, TextSize, Underneath, InMenu, FirstSteps, Seconds, OpenedFolders, Import, Beside, Recognisers, Accounts, Sites, Mail, Webmails, ZipFolders, Warnings, NewVersions,
       Outside, Backups)

__all__ = ["ALL"]
