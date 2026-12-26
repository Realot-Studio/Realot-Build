# Realot build repo (GitHub Actions)

This repo turns an exported Realot game (HTML5 ZIP) into:

- an **Android APK** (a full-screen WebView app, no Android Studio needed),
- a **Linux AppImage** (Electron, runs on most Linux desktops), or
- a **Windows `.exe`** installer (a small Tauri app using Windows' WebView2; no admin).

You never run anything here by hand. The Cloudflare Worker uploads the game as a
*draft release*, starts the **Build game** workflow, the workflow builds the file
and attaches it to the same draft release, the Worker streams it to the editor
and then **deletes the release** (game ZIP, APK/AppImage and the workflow run).
Anything left behind is swept by the Worker every 15 minutes.

## One-time setup

1. Create a new **private** GitHub repo (e.g. `realot-builds`), and push the
   contents of this folder to its `main` branch (the `.github` folder must be
   included).
2. Repo → **Settings → Actions → General → Workflow permissions** → choose
   *Read and write permissions* → Save.
3. Create the token the Worker will use:
   GitHub → Settings → Developer settings → **Fine-grained personal access tokens → Generate new token**
   - Repository access: *Only select repositories* → your build repo
   - Repository permissions: **Contents: Read and write**, **Actions: Read and write**, Metadata: Read-only
   - Set the longest expiry you are comfortable with and note the date to renew it.
   Keep the token for the Cloudflare step (see the Worker's README).
4. **Recommended — stable Android signature (optional but advised).**
   Without it every APK is signed with a throw-away debug key, so you must
   uninstall the old version before installing a new build. To fix that, make a
   key once on any computer with Java:

   ```
   keytool -genkeypair -v -keystore release.keystore -alias game -keyalg RSA -keysize 2048 -validity 10000
   base64 -w0 release.keystore      # (macOS: base64 -i release.keystore)
   ```
   Then add these repo secrets (Settings → Secrets and variables → Actions):
   `ANDROID_KEYSTORE_BASE64` (the base64 text), `ANDROID_KEYSTORE_PASSWORD`,
   `ANDROID_KEY_ALIAS` (`game`), `ANDROID_KEY_PASSWORD`. **Back the keystore file up** — lose it and you can't update installed apps.

## Windows

No new secrets or Worker changes. The editor adds `realot-target.txt` (containing
`windows`) to the game zip and sends it as an `android` job; the `route` job sees
the marker and builds on a Windows runner instead. The installer is delivered
under the Worker's APK asset name and the editor saves it as `.exe`.

The app is in `wrappers/windows` (Tauri 2). The game is compiled into the exe and
uses the WebView2 runtime that Windows 10/11 already include, so installers are
small. The first build compiles Rust libraries and is the slowest; later ones use
the cache. The build starts the game once and fails if it does not boot or a file
is missing.

The `.exe` is not code-signed, so Windows SmartScreen warns players the first
time (More info -> Run anyway). Windows runner minutes use up a private repo's
free allowance faster than Linux ones.

## Notes

- **Cost:** a private repo gets 2,000 free Actions minutes/month; a build takes
  roughly 3–8 minutes, so ~250+ builds/month. Public repos are free and
  unlimited, but the game titles would show on the public run pages.
- **Linux:** the AppImage needs `libfuse2` on the user's machine
  (`sudo apt install libfuse2`; on Ubuntu 24.04 `libfuse2t64`), then
  `chmod +x game.AppImage && ./game.AppImage`.
- **Versions** you can bump later: Android Gradle Plugin / compileSdk in
  `wrappers/android`, Gradle in `.github/workflows/build.yml`, Electron in
  `wrappers/linux/package.json`.
- First run of each workflow downloads the Android SDK parts / Electron, so it
  is slower; later runs reuse Gradle's cache.
