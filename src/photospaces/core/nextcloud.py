"""A Nextcloud (the person's own, or an association's): an account on it, and folders of
photos put there with a link to see them (docs/08). The same account will be read as a disk
(``core/access``, to come).

The application never sees her password: she says yes in her browser, and the server gives a
password for this application alone (« Login flow v2 »), which she can take back there.

Only by https (but for a server on this computer), never following a redirection with the
password. ``web(method, url, headers, body) -> Answer`` reaches the network (tests may give
their own). No Qt.
"""

from __future__ import annotations

import base64
import json
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date

from .packaging import PARTIAL, Package, clean_name

AGENT = "PhotoSpaces"  # What the person sees in the list of what may enter her account.
FOLDER = "PhotoSpaces"  # Where we put things there.
MOST = 64_000_000  # We read no longer answer.


class CloudError(Exception):
    """In the person's words."""


class CloudSilent(CloudError):
    """The server cannot be reached now."""


class CloudRefused(CloudError):
    """The server no longer accepts us: not to be asked again until linked again."""


@dataclass(frozen=True)
class Answer:
    status: int
    body: bytes = b""
    headers: dict = field(default_factory=dict)

    def json(self) -> dict:
        try:
            found = json.loads(self.body)
        except ValueError:
            found = None
        return found if isinstance(found, dict) else {}


Web = Callable[[str, str, dict, bytes | None], Answer]


class _Stay(urllib.request.HTTPRedirectHandler):
    """A redirection would carry the password elsewhere."""

    def redirect_request(self, *args):
        return None


_OPENER = urllib.request.build_opener(_Stay)


def web(method: str, url: str, headers: dict, body: bytes | None = None, timeout: float = 30) -> Answer:
    request = urllib.request.Request(_safe(url), data=body, method=method, headers={"User-Agent": AGENT, **headers})
    try:
        with _OPENER.open(request, timeout=timeout) as response:
            return Answer(response.status, response.read(MOST), dict(response.headers))
    except urllib.error.HTTPError as error:
        with error:
            return Answer(error.code, error.read(MOST), dict(error.headers))
    except (OSError, ValueError) as error:  # No network, no such server, too long, not itself.
        raise CloudSilent(f"« {urllib.parse.urlsplit(url).hostname} » ne répond pas.") from error


def _safe(url: str) -> str:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" and not (parts.scheme == "http" and parts.hostname in ("127.0.0.1", "localhost")):
        raise CloudError("Cette adresse n'est pas protégée (https) : rien n'y est envoyé.")
    return url


def base_of(address: str) -> str:
    """The server's own address, from what the browser shows while one is there."""
    address = address.strip()
    if "://" not in address:
        address = "https://" + address
    parts = urllib.parse.urlsplit(address)
    if not parts.hostname:
        raise CloudError("Cette adresse n'est pas complète.")
    path = parts.path
    for inside in ("/index.php", "/apps/", "/login", "/status.php", "/remote.php", "/s/"):
        path = path.split(inside)[0]
    port = f":{parts.port}" if parts.port else ""
    return _safe(f"{parts.scheme}://{parts.hostname}{port}{path.rstrip('/')}")


@dataclass(frozen=True)
class Login:
    """Waiting for the person's yes, in her browser at ``url``."""

    url: str
    endpoint: str
    token: str

    def answer(self, web: Web = web) -> tuple[Nextcloud, str] | None:
        """The account and what opens it; None: not yet. Given once."""
        said = web("POST", self.endpoint, {"Content-Type": "application/x-www-form-urlencoded"},
                   urllib.parse.urlencode({"token": self.token}).encode())
        given = said.json()
        if said.status != 200 or not given.get("appPassword"):
            return None
        server, login, secret = base_of(given["server"]), given["loginName"], given["appPassword"]
        cloud = Nextcloud(server, login, login, lambda: secret, web)
        return Nextcloud(server, login, cloud.user_id(), lambda: secret, web), secret


def ask(address: str, web: Web = web) -> Login:
    """Begin: is it a Nextcloud, and where does she say yes?"""
    base = base_of(address)
    for _ in range(5):  # Sent on to where it really is: nothing secret yet.
        said = web("GET", base + "/status.php", {}, None)
        where = next((v for k, v in said.headers.items() if k.lower() == "location"), "")
        if said.status not in (301, 302, 303, 307, 308) or not where:
            break
        base = base_of(urllib.parse.urljoin(base + "/status.php", where))
    if "installed" not in said.json():
        raise CloudError(f"« {urllib.parse.urlsplit(base).hostname} » n'est pas un Nextcloud. "
                         "Ouvrez le vôtre dans votre navigateur, et copiez l'adresse qu'il montre.")
    given = web("POST", base + "/index.php/login/v2", {}, b"").json()
    try:
        return Login(_safe(given["login"]), _safe(given["poll"]["endpoint"]), given["poll"]["token"])
    except (KeyError, TypeError) as error:
        raise CloudError("Ce Nextcloud ne permet pas de relier une application.") from error


class Nextcloud:
    """An account. ``login``: what opens it, with ``secret()`` (asked for in a worker thread);
    ``user``: its name in addresses."""

    def __init__(self, server: str, login: str, user: str, secret: Callable[[], str], web: Web = web) -> None:
        self.server, self.login, self.user, self.secret, self.web = server, login, user, secret, web

    @property
    def key(self) -> str:
        return f"{self.login}@{self.server}"

    @property
    def host(self) -> str:
        return urllib.parse.urlsplit(self.server).hostname or self.server

    def call(self, method: str, path: str, headers: dict | None = None, body: bytes | None = None,
             fine: tuple[int, ...] = ()) -> Answer:
        """``fine``: the answers that are no failure, besides success."""
        secret = self.secret()
        if not secret:
            raise CloudError(f"L'accès à {self.host} n'est plus dans votre trousseau : reliez-le de nouveau.")
        opens = base64.b64encode(f"{self.login}:{secret}".encode()).decode()
        said = self.web(method, self.server + path, {"Authorization": f"Basic {opens}", "OCS-APIRequest": "true", "Accept-Language": "fr",
                                                     **(headers or {})}, body)
        if said.status // 100 == 2 or said.status in fine:
            return said
        why = {401: "n'accepte plus la photothèque : reliez-le de nouveau",
               507: "n'a plus assez de place pour ces photos",
               413: "trouve une photo trop lourde : choisissez une taille plus petite"}.get(said.status)
        told = ((said.json().get("ocs") or {}).get("meta") or {}).get("message")
        kind = CloudRefused if said.status == 401 else CloudError
        raise kind(f"{self.host} {why}." if why else f"{self.host} a refusé : {told or said.status}")

    def user_id(self) -> str:
        """Its name in addresses, not always the one typed to come in."""
        data = (self.call("GET", "/ocs/v2.php/cloud/user?format=json").json().get("ocs") or {}).get("data") or {}
        return str(data.get("id") or self.login)

    def dav(self, *names: str) -> str:
        return "/remote.php/dav/" + "/".join(urllib.parse.quote(n, safe="") for n in names)

    def file(self, *names: str) -> str:
        return self.dav("files", self.user, *names)

    def leave(self) -> None:
        """The password given to us no longer opens anything."""
        self.call("DELETE", "/ocs/v2.php/core/apppassword", fine=(401,))

    def share(self, *names: str, until: date | None = None, password: str = "") -> str:
        """The link to see it; whoever has it, and the password if any, does."""
        asked = {"path": "/" + "/".join(names), "shareType": 3, "permissions": 1}
        if until is not None:
            asked["expireDate"] = until.isoformat()
        if password:
            asked["password"] = password
        said = self.call("POST", "/ocs/v2.php/apps/files_sharing/api/v1/shares?format=json",
                         {"Content-Type": "application/x-www-form-urlencoded"},
                         urllib.parse.urlencode(asked).encode()).json()
        link = ((said.get("ocs") or {}).get("data") or {}).get("url")
        if not link:
            raise CloudError(f"{self.host} n'a pas donné de lien.")
        return link


class CloudFolder(Package):
    """Photos in a folder there, seen by a link: « PhotoSpaces/Été », made whole before it has
    its name and its link; never over another. All of it reaches the network: in worker threads."""

    def __init__(self, cloud: Nextcloud, name: str, until: date | None = None, password: str = "") -> None:
        super().__init__()
        self.cloud, self.until, self.password = cloud, until, password
        self.name = clean_name(name)
        self.link = ""
        self._at = ""  # Where it is now.

    def _put(self, name, data) -> None:
        if not self._at:
            self.cloud.call("MKCOL", self.cloud.file(FOLDER), fine=(405,))  # 405: there already.
            at = f"{uuid.uuid4().hex[:12]}{PARTIAL}"
            self.cloud.call("MKCOL", self.cloud.file(FOLDER, at))
            self._at = at
            # The link first: what the server refuses (a password too simple) is known before
            # the photos go. It follows the folder when it takes its name; nobody has it yet.
            self.link = self.cloud.share(FOLDER, at, until=self.until, password=self.password)
        self.cloud.call("PUT", self.cloud.file(FOLDER, self._at, name), {"Content-Type": "image/jpeg"}, data)

    def _end(self) -> None:
        for n in range(1, 100):
            name = self.name if n == 1 else f"{self.name} ({n})"
            moved = self.cloud.call("MOVE", self.cloud.file(FOLDER, self._at), {
                "Destination": self.cloud.server + self.cloud.file(FOLDER, name), "Overwrite": "F"}, fine=(412,))
            if moved.status != 412:  # 412: that name is taken.
                self.name = self._at = name
                break
        else:
            raise CloudError(f"« {self.name} » existe déjà : donnez un autre nom.")

    def _drop(self) -> None:
        if self._at:
            self.cloud.call("DELETE", self.cloud.file(FOLDER, self._at), fine=(404,))


__all__ = ["Answer", "CloudError", "CloudFolder", "CloudRefused", "CloudSilent", "Login", "Nextcloud", "ask", "base_of", "web"]
