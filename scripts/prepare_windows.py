#!/usr/bin/env python3
"""Turn the unpacked game (./_game) into a Tauri project in wrappers/windows.

Names and the 512px icon are worked out by prepare_linux.py, so both desktop
builds agree; this adds the Windows parts.
"""
import json
import os
import re
import runpy
import shutil
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parent
runpy.run_path(str(here / "prepare_linux.py"), run_name="__main__")

linux = root / "wrappers" / "linux"
windows = root / "wrappers" / "windows"
pkg = json.loads((linux / "package.json").read_text(encoding="utf-8"))
build = pkg["build"]
product, exe = build["productName"], build["executableName"]

# Titles with no latin letters all become "Game"; keep their installs and saves apart.
# Device names (CON, NUL, COM1...) are not legal file names on Windows.
if product == "Game" or re.fullmatch(r"(?i)con|prn|aux|nul|com\d|lpt\d", product):
    product = f"{product} {build['appId'][-6:]}"
    exe = re.sub(r"[^a-z0-9]+", "-", product.lower())

game = windows / "game"
shutil.rmtree(game, ignore_errors=True)
shutil.copytree(linux / "game", game)
# offline cache and the job marker have no use inside an installed game
for name in ("sw.js", "realot-target.txt"):
    (game / name).unlink(missing_ok=True)
shutil.copyfile(linux / "build" / "icon.png", windows / "icon.png")

config = {
    "productName": product,
    "mainBinaryName": exe,
    "version": pkg["version"],
    "identifier": build["appId"],
    "build": {"frontendDist": "../stub"},
    "app": {"windows": [], "security": {"csp": None}},
    "bundle": {
        "active": True,
        "targets": ["nsis"],
        "icon": ["icons/32x32.png", "icons/128x128.png", "icons/icon.ico"],
        "windows": {
            # per user, no admin prompt
            "nsis": {"installMode": "currentUser", "installerIcon": "icons/icon.ico"},
            # Windows 10/11 already have WebView2; fetch it on PCs that do not
            "webviewInstallMode": {"type": "downloadBootstrapper"},
        },
    },
}
(windows / "src-tauri" / "tauri.conf.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
print(f"windows: product={product!r} exe={exe!r}")
