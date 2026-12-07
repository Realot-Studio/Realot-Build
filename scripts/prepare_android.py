#!/usr/bin/env python3
"""Turn the unpacked game (./_game) into a ready-to-build Android project.

Reads (environment): TITLE, JOB_ID, GITHUB_RUN_NUMBER
Writes into wrappers/android: game files, strings.xml, launcher icons, gradle.properties
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / "_game"
PROJECT = ROOT / "wrappers" / "android"
ASSETS_WWW = PROJECT / "app" / "src" / "main" / "assets" / "www"
RES = PROJECT / "app" / "src" / "main" / "res"
DEFAULT_ICON = ROOT / "assets" / "default-icon.png"

title = re.sub(r"\s+", " ", os.environ.get("TITLE", "")).strip()[:60] or "Game"
run_number = os.environ.get("GITHUB_RUN_NUMBER", "1")
run_number = int(run_number) if run_number.isdigit() else 1

# Stable application id per title, so a newer build of the same game installs
# over the older one (as long as it is signed with the same key).
digest = hashlib.sha1(title.lower().encode("utf-8")).hexdigest()[:12]
app_id = f"com.realot.game.g{digest}"

# --- orientation: honour the PWA manifest if the export has one -----------
orientation = "unspecified"
manifest = GAME / "manifest.webmanifest"
if manifest.is_file():
    try:
        value = str(json.loads(manifest.read_text(encoding="utf-8")).get("orientation", "")).lower()
        if value.startswith("portrait"):
            orientation = "portrait" if value in ("portrait", "portrait-primary") else "sensorPortrait"
        elif value.startswith("landscape"):
            orientation = "landscape" if value in ("landscape", "landscape-primary") else "sensorLandscape"
    except Exception as exc:  # a bad manifest must never fail the build
        print("manifest orientation ignored:", exc)

# --- game files ----------------------------------------------------------
if ASSETS_WWW.exists():
    shutil.rmtree(ASSETS_WWW)
shutil.copytree(GAME, ASSETS_WWW, ignore=shutil.ignore_patterns(".DS_Store", "Thumbs.db"))
print("game files:", sum(1 for p in ASSETS_WWW.rglob("*") if p.is_file()))

# --- app name ------------------------------------------------------------
values = RES / "values"
values.mkdir(parents=True, exist_ok=True)
(values / "strings.xml").write_text(
    '<?xml version="1.0" encoding="utf-8"?>\n<resources>\n'
    f'    <string name="app_name">{escape(title)}</string>\n</resources>\n',
    encoding="utf-8",
)

# --- launcher icons ------------------------------------------------------
def pick_icon() -> Path:
    for rel in ("icons/icon-512.png", "icons/icon-192.png", "icons/favicon.png"):
        p = GAME / rel
        if p.is_file():
            return p
    return DEFAULT_ICON

magick = shutil.which("magick") or shutil.which("convert")
icon = pick_icon()
print("icon:", icon.name)
for folder, size in (("mdpi", 48), ("hdpi", 72), ("xhdpi", 96), ("xxhdpi", 144), ("xxxhdpi", 192)):
    out_dir = RES / f"mipmap-{folder}"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "ic_launcher.png"
    ok = False
    if magick:
        cmd = [magick, str(icon), "-resize", f"{size}x{size}", "-background", "none",
               "-gravity", "center", "-extent", f"{size}x{size}", f"PNG32:{out}"]
        ok = subprocess.run(cmd, capture_output=True).returncode == 0
    if not ok:
        shutil.copyfile(icon, out)  # any PNG works; the launcher scales it

# --- gradle settings -----------------------------------------------------
props = PROJECT / "gradle.properties"
base = props.read_text(encoding="utf-8") if props.exists() else ""
base = "\n".join(l for l in base.splitlines() if not re.match(r"^(appId|appVersionCode|appVersionName|appOrientation)=", l))
props.write_text(
    base.rstrip() + "\n"
    f"appId={app_id}\n"
    f"appVersionCode={run_number}\n"
    f"appVersionName=1.0.{run_number}\n"
    f"appOrientation={orientation}\n",
    encoding="utf-8",
)
print(f"title={title!r} appId={app_id} orientation={orientation} versionCode={run_number}")
