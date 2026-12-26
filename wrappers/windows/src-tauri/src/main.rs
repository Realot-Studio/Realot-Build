// Windows shell for an exported Realot game, using the system's WebView2.
//
// The game files are compiled into the exe and served from
// http://game.localhost/ so ES modules, fetch(), saves and audio work as on a
// web server. Keep that address: players' saves are tied to it.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use include_dir::{include_dir, Dir};
use std::sync::Mutex;
use tauri::http::{Request, Response};
use tauri::{Manager, WebviewUrl, WebviewWindowBuilder};

static GAME: Dir<'static> = include_dir!("$CARGO_MANIFEST_DIR/../game");
static MISSING: Mutex<Vec<String>> = Mutex::new(Vec::new());

// F11 / Alt+Enter toggle full screen; links open in the player's browser.
const PAGE_SCRIPT: &str = r#"
addEventListener("keydown", function (e) {
  if (e.key === "F11" || (e.altKey && e.key === "Enter")) { e.preventDefault(); fetch("/__fullscreen"); }
}, true);
window.open = function (url) { if (url) location.href = url; return null; };
"#;

// Added only for the build's start-up test (--smoke-test).
const SMOKE_SCRIPT: &str = r#"
(function () {
  var timer = setInterval(function () {
    var error = window.__realotBootError;
    if (!error && !window.__realotGame) return;
    clearInterval(timer);
    // give background loading a moment before reporting
    setTimeout(function () { fetch("/__smoke?" + encodeURIComponent(error ? String(error) : "")); }, error ? 0 : 3000);
  }, 500);
})();
"#;

fn smoke_finish(code: i32, message: &str) -> ! {
    if let Ok(path) = std::env::var("SMOKE_LOG") {
        let _ = std::fs::write(path, message);
    }
    std::process::exit(code);
}

fn missing_list() -> String {
    MISSING.lock().map(|m| m.join(", ")).unwrap_or_default()
}

fn smoke_report(boot_error: &str) -> ! {
    let missing = missing_list();
    if !boot_error.is_empty() {
        // no WebGL on the build machine says nothing about the player's PC
        if boot_error.to_lowercase().contains("webgl") && missing.is_empty() {
            smoke_finish(0, &format!("SKIPPED (no WebGL here): {boot_error}"));
        }
        smoke_finish(1, &format!("Boot failed: {boot_error}"));
    }
    if !missing.is_empty() {
        smoke_finish(1, &format!("Missing files: {missing}"));
    }
    smoke_finish(0, "Game booted.");
}

fn decode(text: &str) -> String {
    let bytes = text.as_bytes();
    let mut out = Vec::with_capacity(bytes.len());
    let mut i = 0;
    while i < bytes.len() {
        if bytes[i] == b'%' && i + 2 < bytes.len() {
            let pair = std::str::from_utf8(&bytes[i + 1..i + 3]).ok();
            if let Some(value) = pair.and_then(|h| u8::from_str_radix(h, 16).ok()) {
                out.push(value);
                i += 3;
                continue;
            }
        }
        out.push(bytes[i]);
        i += 1;
    }
    String::from_utf8_lossy(&out).into_owned()
}

fn mime(path: &str) -> &'static str {
    match path.rsplit('.').next().unwrap_or("").to_ascii_lowercase().as_str() {
        "html" | "htm" => "text/html; charset=utf-8",
        "js" | "mjs" => "text/javascript; charset=utf-8",
        "json" => "application/json; charset=utf-8",
        "webmanifest" => "application/manifest+json",
        "css" => "text/css; charset=utf-8",
        "txt" => "text/plain; charset=utf-8",
        "wasm" => "application/wasm",
        "png" => "image/png",
        "jpg" | "jpeg" => "image/jpeg",
        "gif" => "image/gif",
        "webp" => "image/webp",
        "avif" => "image/avif",
        "svg" => "image/svg+xml",
        "bmp" => "image/bmp",
        "mp3" => "audio/mpeg",
        "wav" => "audio/wav",
        "ogg" | "opus" => "audio/ogg",
        "webm" => "audio/webm",
        "m4a" => "audio/mp4",
        "aac" => "audio/aac",
        "flac" => "audio/flac",
        "mp4" => "video/mp4",
        "ttf" => "font/ttf",
        "woff" => "font/woff",
        "woff2" => "font/woff2",
        _ => "application/octet-stream",
    }
}

/// "bytes=a-b" -> inclusive (start, end). <audio> needs this to seek and loop.
fn byte_range(header: &str, size: usize) -> Option<(usize, usize)> {
    let (from, to) = header.strip_prefix("bytes=")?.split_once('-')?;
    if size == 0 {
        return None;
    }
    let (start, end) = if from.is_empty() {
        (size.saturating_sub(to.parse().ok()?), size - 1)
    } else {
        let end = if to.is_empty() { size - 1 } else { to.parse::<usize>().ok()?.min(size - 1) };
        (from.parse().ok()?, end)
    };
    (start <= end && start < size).then_some((start, end))
}

fn reply(status: u16, content_type: &str, body: Vec<u8>) -> Response<Vec<u8>> {
    Response::builder()
        .status(status)
        .header("Content-Type", content_type)
        .header("Accept-Ranges", "bytes")
        .body(body)
        .expect("valid response")
}

fn serve(path: &str, request: &Request<Vec<u8>>) -> Response<Vec<u8>> {
    let Some(file) = GAME.get_file(path) else {
        if path != "favicon.ico" && path != "sw.js" {
            if let Ok(mut missing) = MISSING.lock() {
                missing.push(path.to_string());
            }
        }
        return reply(404, "text/plain", b"Not found".to_vec());
    };
    let data = file.contents();
    let range = request.headers().get("range").and_then(|v| v.to_str().ok());
    if let Some((start, end)) = range.and_then(|r| byte_range(r, data.len())) {
        let mut response = reply(206, mime(path), data[start..=end].to_vec());
        if let Ok(value) = format!("bytes {start}-{end}/{}", data.len()).parse::<tauri::http::HeaderValue>() {
            response.headers_mut().insert("Content-Range", value);
        }
        return response;
    }
    reply(200, mime(path), data.to_vec())
}

fn main() {
    let smoke = std::env::args().any(|a| a == "--smoke-test");
    if smoke {
        std::thread::spawn(|| {
            std::thread::sleep(std::time::Duration::from_secs(90));
            smoke_finish(1, &format!("The game did not start in 90 s. Missing files: {}", missing_list()));
        });
    }

    tauri::Builder::default()
        .register_uri_scheme_protocol("game", |ctx, request| {
            let mut path = decode(request.uri().path().trim_start_matches('/'));
            if path.is_empty() || path.ends_with('/') {
                path.push_str("index.html");
            }
            match path.as_str() {
                "__fullscreen" => {
                    if let Some(window) = ctx.app_handle().get_webview_window("main") {
                        let full = window.is_fullscreen().unwrap_or(false);
                        let _ = window.set_fullscreen(!full);
                    }
                    reply(204, "text/plain", Vec::new())
                }
                "__smoke" if std::env::args().any(|a| a == "--smoke-test") => {
                    smoke_report(&decode(request.uri().query().unwrap_or("")))
                }
                _ => serve(&path, &request),
            }
        })
        .setup(move |app| {
            let title = app.config().product_name.clone().unwrap_or_else(|| "Game".into());
            // the first flag keeps the library's own defaults
            let mut args = String::from(
                "--disable-features=msWebOOUI,msPdfOOUI,msSmartScreenProtection \
                 --autoplay-policy=no-user-gesture-required --ignore-gpu-blocklist",
            );
            let mut script = String::from(PAGE_SCRIPT);
            if smoke {
                args.push_str(" --use-angle=swiftshader --enable-unsafe-swiftshader");
                script.push_str(SMOKE_SCRIPT);
            }
            let url = WebviewUrl::CustomProtocol("game://localhost/index.html".parse()?);
            WebviewWindowBuilder::new(app, "main", url)
                .title(title)
                .inner_size(1280.0, 720.0)
                .center()
                .additional_browser_args(&args)
                .initialization_script(script)
                .on_navigation(|url| {
                    if url.scheme() == "game" || url.host_str() == Some("game.localhost") {
                        return true;
                    }
                    if url.scheme() == "http" || url.scheme() == "https" {
                        let _ = std::process::Command::new("rundll32")
                            .args(["url.dll,FileProtocolHandler", url.as_str()])
                            .spawn();
                    }
                    false
                })
                .build()?;
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("could not start the game window");
}
