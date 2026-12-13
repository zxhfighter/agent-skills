# macOS `screencapture` Fallback & Multi-Target Pitfalls

Use this fallback only when `Page.startScreencast` cannot capture **OS-native dialogs** (system file picker, print modal) or **system IME candidate popups**.

## 1. Tested `screencapture -v` Rules on macOS

1. **Do NOT pass `-k` (show clicks)**: On macOS 15.x, `-k` causes `screencapture: capture error 这项操作无法完成` (exit code 1). Use `-v -C -x -V <seconds> -R<x,y,w,h> <out.mov>`.
2. **Do NOT kill `-V` with `SIGINT` in non-TTY `spawn`**: Sending `SIGINT` before `-V` expires exits before finalizing `.mov` headers. Compute expected scenario duration upfront (e.g. `-V 10`) and await natural process exit (`close` event with `code === 0`), then transcode `.mov` -> `.mp4` with `ffmpeg`.
3. **Bring the window physically frontmost first**: Call `cdp.send('Page.bringToFront')` AND `osascript -e 'tell application "<AppName>" to activate'`, then compute screen rect via `cdp.evaluate('({ x: Math.round(window.screenX), y: Math.round(window.screenY), w: Math.round(window.outerWidth), h: Math.round(window.outerHeight) })')`.
4. **Always enforce even dimensions for H.264**: Pass `-vf "scale=trunc(iw/2)*2:trunc(ih/2)*2"` in `ffmpeg`.

## 2. Multi-Target & DOM Pitfalls in Desktop Chromium Apps

- **Launcher vs Main Window**: `/json/list` often exposes both a launcher shell and the active main window. Inspect target URLs and page content before attaching.
- **Hidden cached tabs / 0x0 SSR placeholders**: `document.querySelector()` matches inactive tabs still mounted in the DOM. Always select elements with `getBoundingClientRect().width > 0 && height > 0`.
- **Embedded `<webview>` / `<iframe>`**: Host `Runtime.evaluate('document.title')` reads only the shell title; look up the `<webview>` or `<iframe>` target in `/json/list` and attach a separate WebSocket to inspect inside it.
- **`beforeUnload` cleanup deadlocks**: Closing tabs with unsaved source edits pops a confirmation modal that blocks `close()` Promises indefinitely. Wrap cleanup `close()` calls in `Promise.race(..., sleep(2500))`.
