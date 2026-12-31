#!/bin/bash
# A version, from the number in src/photospaces/__init__.py: checked, made, tagged, pushed.
# The page on GitHub is then a draft to finish by hand: nobody is offered it before (docs/10-publier.md).
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION=$(sed -n 's/^__version__ = "\([^"]*\)".*/\1/p' src/photospaces/__init__.py)
TAG=v$VERSION
NOTES=docs/versions/$VERSION.md
FILE=dist/PhotoSpaces-x86_64.AppImage
SITE=$(sed -n 's/^SITE = "\([^"]*\)".*/\1/p' src/photospaces/__init__.py)

stop() { echo "$1" >&2; exit 1; }
[ "$(git branch --show-current)" = main ] || stop "Pas sur main."
[ -z "$(git status --porcelain)" ] || stop "Des changements ne sont pas enregistrés."
git fetch -q origin --tags
[ -z "$(git tag -l "$TAG")" ] || stop "$TAG existe déjà : changez __version__."
[ -f "$NOTES" ] || stop "Écrivez ce qui change dans $NOTES."
.venv/bin/python -m pytest -q
packaging/appimage.sh
[ "$("$FILE" --version)" = "$VERSION" ] || stop "L'AppImage ne dit pas $VERSION."
"$FILE" --check || stop "Il manque quelque chose dans l'AppImage."

read -r -p "Publier l'étiquette $TAG sur $SITE ? (oui/non) " answer
[ "$answer" = oui ] || stop "Rien n'est publié."
git tag -a "$TAG" -m "PhotoSpaces $VERSION"
git push origin main "$TAG"
if command -v gh > /dev/null; then
    gh release create "$TAG" "$FILE" --draft --title "PhotoSpaces $VERSION" --notes-file "$NOTES" --verify-tag
    echo "Brouillon fait : relisez, puis publiez."
else
    echo "Ouvrez $SITE/releases/new?tag=$TAG"
    echo "déposez-y $PWD/$FILE, collez le texte de $NOTES, puis publiez."
fi
