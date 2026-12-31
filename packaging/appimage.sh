#!/bin/bash
# The AppImage (docs/10-publier.md): the application gathered in an Ubuntu 24.04, then one file.
#   packaging/appimage.sh        → dist/PhotoSpaces-x86_64.AppImage
# Needs docker, curl, mksquashfs. COMPRESSION: what mksquashfs is told (to measure others).
set -euo pipefail
cd "$(dirname "$0")/.."
RUNTIME=https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64
RUNTIME_SHA=2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d
COMPRESSION=${COMPRESSION:--comp zstd -Xcompression-level 19 -b 256K}
VERSION=$(sed -n 's/^__version__ = "\([^"]*\)".*/\1/p' src/photospaces/__init__.py)
OUT=dist/PhotoSpaces-x86_64.AppImage  # Always this name: it replaces itself (core/releases).
mkdir -p build dist

if [ -z "${ONLY_PACK:-}" ]; then
    docker build -q -t photospaces-build packaging
    docker run --rm -u "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD:/src" -w /src photospaces-build \
        pyinstaller --noconfirm --distpath build/dist --workpath build/work packaging/photospaces.spec
fi

APP=build/AppDir
rm -rf "$APP"; mkdir -p "$APP"
cp -a build/dist/photospaces "$APP/app"
ln -s app/photospaces "$APP/AppRun"
cp src/photospaces/quick/icons/photospaces.svg "$APP/photospaces.svg"
ln -s photospaces.svg "$APP/.DirIcon"
sed "s|{exec}|photospaces|" src/photospaces/quick/photospaces.desktop > "$APP/photospaces.desktop"

[ -f build/runtime ] || curl -fsSL -o build/runtime "$RUNTIME"
echo "$RUNTIME_SHA  build/runtime" | sha256sum -c --quiet
rm -f build/app.squashfs
# shellcheck disable=SC2086
mksquashfs "$APP" build/app.squashfs -root-owned -noappend -quiet -no-progress $COMPRESSION
# Made aside, then put in place: the one before may be open, and goes on as it was.
cat build/runtime build/app.squashfs > "$OUT.new"
chmod +x "$OUT.new"
mv -f "$OUT.new" "$OUT"
rm -rf "$APP" build/app.squashfs
echo "version $VERSION"; sha256sum "$OUT"; du -h "$OUT"
