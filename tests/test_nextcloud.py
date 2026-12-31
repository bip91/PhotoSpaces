"""An account on a Nextcloud (core/nextcloud.py), on a server in memory that answers as the
real one does (tried on Nextcloud, 2026-12-31: tools/try_nextcloud.py)."""

import json
import urllib.parse
from datetime import date

import pytest

from photospaces.core.nextcloud import Answer, CloudError, CloudFolder, Nextcloud, ask, base_of


class Server:
    BASE = "https://cloud.exemple.org"

    def __init__(self):
        self.tree, self.shares, self.asked, self.agreed, self.full = {"": {}}, [], [], False, False

    def web(self, method, url, headers, body=None):
        self.asked.append((method, url, headers))
        path = urllib.parse.unquote(url.removeprefix(self.BASE).split("?")[0])
        if path == "/status.php":
            return Answer(200, b'{"installed": true}')
        if path == "/index.php/login/v2":
            return Answer(200, json.dumps({"login": self.BASE + "/ok", "poll": {
                "token": "t", "endpoint": self.BASE + "/poll"}}).encode())
        if path == "/poll":
            return Answer(200, json.dumps({"server": self.BASE, "loginName": "nina@exemple.org",
                                           "appPassword": "secret"}).encode()) if self.agreed else Answer(404, b"[]")
        if headers.get("Authorization") != "Basic bmluYUBleGVtcGxlLm9yZzpzZWNyZXQ=":
            return Answer(401)
        if path == "/ocs/v2.php/cloud/user":
            return Answer(200, b'{"ocs": {"data": {"id": "nina"}}}')
        if path.endswith("/shares"):
            asked = dict(urllib.parse.parse_qsl(body.decode()))
            if asked.get("password") == "123":
                return Answer(400, json.dumps({"ocs": {"meta": {"message": "Mot de passe trop court"}}}).encode())
            self.shares.append(asked)
            return Answer(200, json.dumps({"ocs": {"data": {"url": self.BASE + "/s/abc"}}}).encode())
        if path.endswith("/apppassword"):
            return Answer(200)
        folder, _, name = path.removeprefix("/remote.php/dav/files/nina/").rpartition("/")
        full = f"{folder}/{name}".strip("/")
        if method == "MKCOL":
            if full in self.tree:
                return Answer(405)
            self.tree[full] = {}
        elif method == "PUT":
            if self.full:
                return Answer(507)
            self.tree[folder][name] = body
        elif method == "MOVE":
            to = urllib.parse.unquote(headers["Destination"]).split("/files/nina/")[1]
            assert headers["Overwrite"] == "F"
            if to in self.tree:
                return Answer(412)
            self.tree[to] = self.tree.pop(full)
        elif method == "DELETE":
            return Answer(204 if self.tree.pop(full, None) is not None else 404)
        return Answer(201)


@pytest.fixture
def server():
    return Server()


def cloud(server, secret="secret"):
    return Nextcloud(server.BASE, "nina@exemple.org", "nina", lambda: secret, server.web)


def test_an_account_is_linked_once_the_person_said_yes(server):
    login = ask("cloud.exemple.org/apps/files/?dir=/", server.web)
    assert login.url == server.BASE + "/ok" and login.answer(server.web) is None
    server.agreed = True
    found, secret = login.answer(server.web)
    assert (found.user, found.login, secret) == ("nina", "nina@exemple.org", "secret")


def test_an_address_is_the_servers_and_safe():
    assert base_of(" https://a.org/nuage/index.php/apps/files?x=1 ") == "https://a.org/nuage"
    assert base_of("a.org:8443/login") == "https://a.org:8443"
    for wrong in ("http://a.org", "", "file:///etc/passwd"):
        with pytest.raises(CloudError):
            base_of(wrong)
    with pytest.raises(CloudError, match="n'est pas un Nextcloud"):
        ask("a.org", lambda *a: Answer(200, b"<html>"))
    away = lambda m, url, h, b: Answer(302, headers={"Location": "http://b.org/status.php"})
    with pytest.raises(CloudError, match="protégée"):
        ask("a.org", away)


def test_a_folder_has_its_name_and_its_link_once_whole(server):
    for name in ("Été", "Été (2)"):
        folder = CloudFolder(cloud(server), "Été", date(2027, 1, 30), "bonjour")
        folder.add("Été 001.jpg", b"one")
        folder.close()
        assert folder.name == name and folder.link == server.BASE + "/s/abc"
        assert server.tree[f"PhotoSpaces/{name}"] == {"Été 001.jpg": b"one"}
    assert server.shares[-1].pop("path").endswith(".partiel")  # Follows the folder when it takes its name.
    assert server.shares[-1] == {"shareType": "3", "permissions": "1",
                                 "expireDate": "2027-01-30", "password": "bonjour"}


def test_nothing_is_left_of_what_did_not_go(server):
    given_up = CloudFolder(cloud(server), "Été")
    given_up.add("a.jpg", b"one")
    given_up.discard()
    refused = CloudFolder(cloud(server), "Été", password="123")  # The server's own rule, in its words.
    with pytest.raises(CloudError, match="trop court"):  # Before any photo goes.
        refused.add("a.jpg", b"one")
    refused.discard()
    server.full = True
    full = CloudFolder(cloud(server), "Été")
    with pytest.raises(CloudError, match="assez de place"):
        full.add("a.jpg", b"one")
    asked = len(server.asked)
    with pytest.raises(CloudError):  # Not tried again for each photo.
        full.add("b.jpg", b"two")
    assert len(server.asked) == asked
    full.discard()
    assert set(server.tree) == {"", "PhotoSpaces"}


def test_a_password_no_longer_good_is_said(server):
    with pytest.raises(CloudError, match="de nouveau"):
        cloud(server, "old").user_id()
    with pytest.raises(CloudError, match="trousseau"):
        cloud(server, "").user_id()
