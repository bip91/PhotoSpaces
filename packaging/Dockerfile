# Where the AppImage is made: the oldest system it runs on (decided 2026-12-31), and so on newer ones.
FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends \
    binutils ca-certificates curl squashfs-tools file \
    libgl1 libegl1 libglib2.0-0t64 libfontconfig1 libdbus-1-3 libxkbcommon0 libxkbcommon-x11-0 libcups2t64 \
    libxcb1 libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-randr0 libxcb-render-util0 \
    libxcb-shape0 libxcb-xinerama0 libxcb-xkb1 libwayland-client0 libwayland-cursor0 libwayland-egl1 \
    libgtk-3-0t64 libopengl0 && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
ENV UV_PYTHON_INSTALL_DIR=/opt/python VIRTUAL_ENV=/opt/venv PATH=/opt/venv/bin:$PATH
RUN uv venv --python 3.12 /opt/venv && uv pip install PySide6_Essentials PySide6_Addons \
    Pillow pillow-heif rawpy holidays keyring numpy opencv-python-headless pyinstaller
