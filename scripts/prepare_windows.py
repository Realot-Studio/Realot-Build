#!/usr/bin/env python3
"""Same Electron app as Linux, with Windows installer settings added."""
import json
import re
import runpy
from pathlib import Path

here = Path(__file__).resolve().parent
runpy.run_path(str(here / "prepare_linux.py"), run_name="__main__")

app = here.parent / "wrappers" / "linux"
pkg_path = app / "package.json"
pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
build = pkg["build"]

# Titles with no latin letters all become "Game"; keep their installs and saves apart.
# Device names (CON, NUL, COM1...) are not legal file names on Windows.
product = build["productName"]
if product == "Game" or re.fullmatch(r"(?i)con|prn|aux|nul|com\d|lpt\d", product):
    product = f"{product} {build['appId'][-6:]}"
    exe = re.sub(r"[^a-z0-9]+", "-", product.lower())
    build["productName"] = product
    build["executableName"] = exe
    pkg["name"] = exe

pkg["productName"] = build["productName"]
build["win"] = {"target": [{"target": "nsis", "arch": ["x64"]}], "icon": "build/icon.png"}
# One click, per user, no admin prompt. Installs once, so later launches are fast.
build["nsis"] = {
    "oneClick": True,
    "perMachine": False,
    "runAfterFinish": True,
    "deleteAppDataOnUninstall": False,
    "artifactName": "setup.exe",
    # electron-builder's installer script can raise harmless NSIS warnings on the
    # runner; by default those abort the whole build.
    "warningsAsErrors": False,
}
pkg_path.write_text(json.dumps(pkg, indent=2), encoding="utf-8")
