fn main() {
    // the game is compiled into the exe, so rebuild when it changes
    println!("cargo:rerun-if-changed=../game");
    tauri_build::build()
}
