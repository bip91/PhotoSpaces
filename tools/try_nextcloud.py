"""Try core/nextcloud.py on a real server, on this computer only and thrown away after:

    docker run -d --name essai -p 127.0.0.1:8970:80 -e SQLITE_DATABASE=nc \\
        -e NEXTCLOUD_ADMIN_USER=nina -e NEXTCLOUD_ADMIN_PASSWORD=essai-local-1 nextcloud:apache
    python tools/try_nextcloud.py http://127.0.0.1:8970 nina essai-local-1
    docker rm -fv essai

The person's yes, given in her browser, is played here.
"""

import base64
import html
import http.cookiejar
import io
import re
import sys
import urllib.parse
import urllib.request
import zipfile
from datetime import date, timedelta

from photospaces.core.nextcloud import FOLDER, CloudError, CloudFolder, ask


def say_yes(url: str, user: str, password: str) -> None:
    browser = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    base = url.split("/index.php")[0].split("/login/")[0]

    def read(where: str, **form) -> str:
        body = urllib.parse.urlencode(form).encode() if form else None
        with browser.open(urllib.request.Request(where, body, {"Origin": base})) as page:
            return page.read().decode()

    def asks(page: str) -> str:
        return html.unescape(re.search(r'data-requesttoken="([^"]+)"', page).group(1))
    read(base + "/index.php/login", user=user, password=password, requesttoken=asks(read(base + "/index.php/login")))
    read(url)
    page = read(base + "/index.php/login/v2/grant?" + urllib.parse.urlencode({"stateToken": state_of(read(url))}))
    read(base + "/index.php/login/v2/grant", stateToken=state_of(page), requesttoken=asks(page))


def state_of(page: str) -> str:
    """Kept in the page for its script: base64 of JSON."""
    for value in re.findall(r'id="initial-state-core-[^"]*" value="([^"]+)"', page):
        said = base64.b64decode(value).decode()
        if "stateToken" in said or "StateToken" in said:
            return re.search(r'[sS]tateToken"\s*:\s*"([^"]+)"', said).group(1)
    named = re.search(r'initial-state-core-\w*[sS]tateToken" value="([^"]+)"', page)
    if named is None:
        raise SystemExit("no state token: " + str(re.findall(r'id="(initial-state-core-[^"]*)"', page)))
    return base64.b64decode(named.group(1)).decode().strip('"')


def main(server: str, user: str, password: str) -> None:
    login = ask(server)
    assert login.answer() is None
    say_yes(login.url, user, password)
    cloud, _ = login.answer()
    print("linked:", cloud.key, cloud.user)
    names = []
    for _ in range(2):
        folder = CloudFolder(cloud, "Été à Cancale & co", date.today() + timedelta(days=30), "Un-mot-2-passe-long!")
        for i in range(3):
            folder.add(f"Été {i:03}.jpg", b"picture %d" % i)
        folder.close()
        names.append(folder.name)
        print("shared:", folder.name, folder.link)
    assert names[1] != names[0]  # Never over another.
    opened = CloudFolder(cloud, "Ouvert", date.today() + timedelta(days=7))
    opened.add("Ouvert 001.jpg", b"picture")
    opened.close()
    page = urllib.request.urlopen(opened.link)  # As who has the link.
    print("seen by link:", page.status)
    archive = urllib.request.urlopen(opened.link + "/download").read()
    print("taken by link:", zipfile.ZipFile(io.BytesIO(archive)).namelist() if archive[:2] == b"PK" else archive[:40])
    weak = CloudFolder(cloud, "Faible", password="a")
    try:
        weak.add("a.jpg", b"x")
        print("weak password taken")
    except CloudError as error:
        print("weak password:", error)
    weak.discard()
    listing = cloud.call("PROPFIND", cloud.file(FOLDER), {"Depth": "1"}).body.decode()
    print("there:", [urllib.parse.unquote(h).split(FOLDER)[1] for h in re.findall(r"<d:href>([^<]+)", listing)])
    cloud.leave()
    try:
        cloud.user_id()
    except CloudError as error:
        print("left:", error)


if __name__ == "__main__":
    main(*sys.argv[1:])
