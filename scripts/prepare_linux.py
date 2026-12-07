#!/usr/bin/env python3
"""Turn the unpacked game (./_game) into a ready-to-package Electron app.

Reads (environment): TITLE, JOB_ID, GITHUB_RUN_NUMBER
Writes into wrappers/linux: game files, package.json fields, build/icon.png
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / "_game"
APP = ROOT / "wrappers" / "linux"
DEFAULT_ICON = ROOT / "assets" / "default-icon.png"

title = re.sub(r"\s+", " ", os.environ.get("TITLE", "")).strip()[:60] or "Game"
run_number = os.environ.get("GITHUB_RUN_NUMBER", "1")
run_number = int(run_number) if run_number.isdigit() else 1

# Product name becomes a file/folder name inside the AppImage, so keep it plain.
ascii_name = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
product = re.sub(r"\s+", " ", re.sub(r"[^A-Za-z0-9 _-]", "", ascii_name)).strip() or "Game"
exe = re.sub(r"[^a-z0-9]+", "-", product.lower()).strip("-") or "game"
digest = hashlib.sha1(title.lower().encode("utf-8")).hexdigest()[:12]

# --- game files ----------------------------------------------------------
game_dst = APP / "game"
if game_dst.exists():
    shutil.rmtree(game_dst)
shutil.copytree(GAME, game_dst, ignore=shutil.ignore_patterns(".DS_Store", "Thumbs.db"))
print("game files:", sum(1 for p in game_dst.rglob("*") if p.is_file()))

# --- icon (electron-builder wants a square PNG, 512x512 is safest) --------
build_dir = APP / "build"
build_dir.mkdir(exist_ok=True)
icon_src = next((GAME / r for r in ("icons/icon-512.png", "icons/icon-192.png", "icons/favicon.png") if (GAME / r).is_file()), DEFAULT_ICON)
magick = shutil.which("magick") or shutil.which("convert")
done = False
if magick:
    cmd = [magick, str(icon_src), "-resize", "512x512", "-background", "none", "-gravity", "center", "-extent", "512x512", f"PNG32:{build_dir / 'icon.png'}"]
    done = subprocess.run(cmd, capture_output=True).returncode == 0
if not done:
    shutil.copyfile(DEFAULT_ICON, build_dir / "icon.png")
print("icon:", icon_src.name)

# --- package.json ----------------------------------------------------------
pkg_path = APP / "package.json"
pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
pkg["name"] = exe
pkg["version"] = f"1.0.{run_number}"
pkg["description"] = product
b = pkg["build"]
b["appId"] = f"com.realot.game.g{digest}"
b["productName"] = product
b["executableName"] = exe
b["linux"]["synopsis"] = product
pkg_path.write_text(json.dumps(pkg, indent=2), encoding="utf-8")
print(f"title={title!r} product={product!r} exe={exe!r}")
