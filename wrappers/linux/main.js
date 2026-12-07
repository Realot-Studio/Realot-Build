// Electron shell for an exported Realot game. The game is served from a
// private game:// origin so ES modules, fetch(), WebAssembly, IndexedDB and
// audio behave exactly as on a web server (file:// would break module loading).
const { app, BrowserWindow, Menu, protocol, net, shell } = require("electron");
const path = require("path");
const fs = require("fs");
const { pathToFileURL } = require("url");

// AppImages can't ship a root-owned chrome-sandbox helper, and Ubuntu 24.04+
// blocks the user-namespace fallback, so the Chromium sandbox is switched off.
// That is acceptable here: the app only ever loads the game's own bundled files
// and never navigates to remote pages (see the handlers below).
app.commandLine.appendSwitch("no-sandbox");
app.commandLine.appendSwitch("autoplay-policy", "no-user-gesture-required");
app.commandLine.appendSwitch("ignore-gpu-blocklist");

protocol.registerSchemesAsPrivileged([
  { scheme: "game", privileges: { standard: true, secure: true, supportFetchAPI: true, stream: true, corsEnabled: true } },
]);

const GAME_ROOT = app.isPackaged ? path.join(process.resourcesPath, "game") : path.join(__dirname, "game");

// Chromium's file loader can miss .mjs / .wasm / .webmanifest on some systems.
const MIME = {
  ".html": "text/html", ".htm": "text/html", ".js": "text/javascript", ".mjs": "text/javascript",
  ".css": "text/css", ".json": "application/json", ".webmanifest": "application/manifest+json",
  ".wasm": "application/wasm", ".svg": "image/svg+xml", ".txt": "text/plain",
};

function registerGameProtocol() {
  protocol.handle("game", async (request) => {
    try {
      const url = new URL(request.url);
      let rel = decodeURIComponent(url.pathname);
      if (rel === "" || rel.endsWith("/")) rel += "index.html";
      const full = path.normalize(path.join(GAME_ROOT, rel));
      if (full !== GAME_ROOT && !full.startsWith(GAME_ROOT + path.sep)) {
        return new Response("Forbidden", { status: 403 });
      }
      if (!fs.existsSync(full) || fs.statSync(full).isDirectory()) {
        return new Response("Not found", { status: 404 });
      }
      const init = {};
      const range = request.headers.get("range");
      if (range) init.headers = { Range: range };
      const res = await net.fetch(pathToFileURL(full).toString(), init);
      const type = MIME[path.extname(full).toLowerCase()];
      if (!type) return res;
      const headers = new Headers(res.headers);
      headers.set("Content-Type", type);
      return new Response(res.body, { status: res.status, statusText: res.statusText, headers });
    } catch (err) {
      return new Response("Error: " + err.message, { status: 500 });
    }
  });
}

function createWindow() {
  const win = new BrowserWindow({
    width: 1280,
    height: 720,
    minWidth: 320,
    minHeight: 240,
    show: false,
    backgroundColor: "#000000",
    autoHideMenuBar: true,
    title: app.getName(),
    webPreferences: { contextIsolation: true, nodeIntegration: false, backgroundThrottling: false, spellcheck: false },
  });
  Menu.setApplicationMenu(null);

  win.once("ready-to-show", () => win.show());

  // F11 = fullscreen toggle, Esc leaves fullscreen.
  win.webContents.on("before-input-event", (event, input) => {
    if (input.type !== "keyDown") return;
    if (input.key === "F11") {
      win.setFullScreen(!win.isFullScreen());
      event.preventDefault();
    } else if (input.key === "Escape" && win.isFullScreen()) {
      win.setFullScreen(false);
    }
  });

  // Never leave the game: external links open in the normal browser.
  win.webContents.setWindowOpenHandler(({ url }) => {
    if (/^https?:\/\//i.test(url)) shell.openExternal(url);
    return { action: "deny" };
  });
  win.webContents.on("will-navigate", (event, url) => {
    if (!url.startsWith("game://")) {
      event.preventDefault();
      if (/^https?:\/\//i.test(url)) shell.openExternal(url);
    }
  });

  win.loadURL("game://app/index.html");
}

app.whenReady().then(() => {
  registerGameProtocol();
  createWindow();
  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

app.on("window-all-closed", () => app.quit());
