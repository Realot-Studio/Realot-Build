#!/usr/bin/env python3
"""Windows version of fetch-input.sh: download the game zip, check it, unpack to ./_game.

The shell tools (unzip) behave differently on Windows runners, so this uses
Python's zipfile instead.
"""
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

temp = Path(os.environ["RUNNER_TEMP"])
archive = temp / "game.zip"


def fail(message):
    (temp / "error.txt").write_text(message, encoding="utf-8")
    print(f"::error::{message}")
    sys.exit(1)


# curl (not urllib) because it drops the token when GitHub redirects to storage.
download = subprocess.run([
    "curl", "-fsSL",
    "-H", f"Authorization: Bearer {os.environ['GH_TOKEN']}",
    "-H", "Accept: application/octet-stream",
    f"https://api.github.com/repos/{os.environ['REPO']}/releases/assets/{os.environ['INPUT_ASSET_ID']}",
    "-o", str(archive),
])
if download.returncode != 0 or not archive.is_file():
    fail("Could not download the game from GitHub.")

try:
    with zipfile.ZipFile(archive) as zf:
        names = zf.namelist()
        if any(n.startswith(("/", "\\")) or ":" in n or ".." in n.replace("\\", "/").split("/") for n in names):
            fail("The ZIP contains unsafe file paths.")
        if "index.html" not in names:
            fail("The ZIP has no index.html at its root.")
        if sum(i.file_size for i in zf.infolist()) > 800 * 1024 * 1024:
            fail("The game is too large once unpacked (limit 800 MB).")
        shutil.rmtree("_game", ignore_errors=True)
        zf.extractall("_game")
except (zipfile.BadZipFile, OSError) as err:
    fail(f"Could not unpack the game ({archive.stat().st_size} bytes): {err}")

archive.unlink()
print(f"Unpacked {sum(1 for p in Path('_game').rglob('*') if p.is_file())} files.")
