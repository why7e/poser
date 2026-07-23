# H15A-Banana

## Project Statement
The project will deliver a desktop middleware application for Windows and macOS 
that translates full-body movement captured through a standard 30FPS webcam into
keyboard inputs for unmodified PC games. The application provides clinicians 
with a dashboard to configure and personalise movement-to-input mappings for
individual patients, including a live skeleton overlay to provide real-time
feedback and minimise setup time. A deployment guide and developer documentation
will also be delivered alongside the application. Currently out of scope are
developing/modifying video games themselves, finger tracking, and action
logging.


## Development Guide
### Setup

Backend (Python 3.13):
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Frontend (Node 20.19+ or 22+):
```bash
cd frontend
npm install
```

### Usage

#### Run the full app (desktop window)

Opens the PyWebView window, which serves the **built** frontend. These commands
build the frontend, then launch using PyWebView.

```bash
source .venv/bin/activate
cd frontend && npm run build && cd ..
python3 -m app
```

#### Frontend development (Access via browser + hot reload)

For fast UI work, run the Vite dev server (with hot-module reload) and the
backend separately.

```bash
# terminal 1 — backend API
python3 -m uvicorn app.server:app --host 127.0.0.1 --port 8000

# terminal 2 —  dev server
cd frontend && npm run dev        # http://localhost:5173
```

Edit files in `frontend/src/` and changes appear immediately at
http://localhost:5173.

## Packaging (standalone executable)

The app bundles into a single double-clickable artifact with
[PyInstaller](https://pyinstaller.org): `Poser.app` on macOS, `Poser/Poser.exe`
on Windows.

### Build

```bash
# one-time: install runtime + build dependencies into your venv
pip install -r requirements.txt -r requirements-build.txt

# ensure the pose model exists (downloaded on first run of the app)
python3 -m app        # launch once, then quit

# macOS / Linux
./build.sh            # -> dist/Poser.app  (macOS) or dist/Poser/ (Linux)

# Windows (PowerShell)
./build.ps1           # -> dist\Poser\Poser.exe
```

Both scripts build the frontend (`npm run build`) then run
`python -m PyInstaller Poser.spec`. The same `Poser.spec` is used on every OS.

### Notes

- **User data.** When packaged, the pose library and captured images are written to
  a per-user directory (`~/Library/Application Support/Poser` on macOS,
  `%LOCALAPPDATA%\Poser` on Windows), not inside the app bundle. Running from source
  keeps writing `poses.json` / `data/` in the project root as before.
- **macOS permissions.** The app needs **Camera** access (declared in the bundle)
  and, for key injection via `pynput`, **Accessibility** access
  (System Settings → Privacy & Security → Accessibility). Unsigned builds also trip
  Gatekeeper (Known issue, need developer certificate)
- **Windows prerequisite.** The webview uses the Edge **WebView2** runtime, present
  on current Windows 10/11.

## Patient data and API

Patient records and exercises are stored in `data/patients.json` (schema V2). When
packaged, this lives in the per-user data directory (see **User data** above), not
the project tree. `poses.json` and exercise-only files are not modified or migrated
since they do not contain stable patient identities.
