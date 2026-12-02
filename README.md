<p align="center">
  <img src="assets/poser-icon.png" alt="Poser icon" width="96" />
</p>

<h1 align="center">Poser</h1>

<p align="center">
  Turn full-body movement into keyboard input, so rehabilitation exercises can drive ordinary PC games.
</p>

<p align="center">
  <img alt="Python 3.13" src="https://img.shields.io/badge/python-3.13-3776AB?logo=python&logoColor=white" />
  <img alt="React 19" src="https://img.shields.io/badge/react-19-61DAFB?logo=react&logoColor=black" />
  <img alt="MediaPipe" src="https://img.shields.io/badge/mediapipe-pose-0097A7" />
  <img alt="Platforms" src="https://img.shields.io/badge/platform-macOS%20%7C%20Windows-lightgrey" />
</p>

<p align="center">
  <img src="frontend/src/public/screenshots/pinned-over-game.png" alt="Poser's pose preview pinned over a game of 2048" width="720" />
</p>

## Overview

Poser is a desktop app that watches a patient through a standard 30 FPS webcam and recognises the exercises a clinician has set for them. Each recognised exercise presses a key, so a lateral raise can become "up" in any unmodified game. Physiotherapy turns into something patients actually want to repeat.

Clinicians set everything up from a dashboard. They create a patient, capture a start pose and a target pose for each exercise, pick which joints to track, and tune how strict the matching is. During a session, a live skeleton overlay shows what the camera sees, and an Excel report summarises the patient's performance afterwards.

Poser was built by a team of six for UNSW's COMP3900 Computer Science capstone in Term 2, 2026.

## Features

- **Webcam pose tracking.** MediaPipe pose landmarks drawn as a skeleton overlay at 30+ FPS. No special hardware needed.
- **Per-patient exercise mappings.** Capture start and target poses from the live feed and bind each exercise to a key.
- **Tunable matching.** Choose the joints to track per limb, and set the joint-angle tolerance, match ratio and hold duration.
- **Works with any game.** Keystrokes go to whichever window has focus. A pinnable preview window floats above the game.
- **Session reports.** Match statistics are recorded during each session and exported to Excel.
- **Built-in user guide.** A step-by-step walkthrough is available from inside the app.
- **Standalone builds.** A double-clickable `Poser.app` for macOS and `Poser.exe` for Windows, built in CI.

<table>
  <tr>
    <td><img src="frontend/src/public/screenshots/session-active-state.png" alt="Session in progress with live skeleton overlay and active exercises" /></td>
    <td><img src="frontend/src/public/screenshots/edit-exercise-mapping-form.png" alt="Exercise mapping editor with calibration poses, joint selection and sensitivity sliders" /></td>
  </tr>
  <tr>
    <td align="center"><sub>Live session with skeleton overlay</sub></td>
    <td align="center"><sub>Configuring an exercise mapping</sub></td>
  </tr>
</table>

## How it works

```
webcam ─▶ CameraStream ─▶ PoseTracker (MediaPipe) ─▶ PoseMatcher ─▶ PoseSequencer ─▶ InputController ─▶ keypress
                                   │                                                         │
                                   └──────────▶ SkeletonRenderer ─▶ live preview      SessionStats ─▶ Excel report
```

1. **Capture.** `CameraStream` reads frames on a background thread, and `PoseTracker` runs MediaPipe's pose landmarker on each one.
2. **Match.** `PoseMatcher` compares the live pose with each saved pose by the direction of every tracked bone, rather than raw coordinates. This makes matching independent of where the patient stands, how far they are from the camera and which way they face. A pose matches only if enough bones fall within the angle tolerance (the *match ratio*).
3. **Sequence.** `PoseSequencer` turns per-frame matches into repetitions. It requires the start pose and then the target pose in order, held for the configured duration, which filters out jitter and accidental matches.
4. **Act.** `InputController` sends the bound keystroke with `pynput`, and releases all held keys when a session ends or the app closes.

The backend is a FastAPI server that streams video and exposes patient, exercise and session APIs. The React and Vite frontend runs inside a native window via PyWebView, and patient data is stored in a local SQLite database.

## Tech stack

| Area | Tools |
| --- | --- |
| Computer vision | MediaPipe Pose, OpenCV, NumPy |
| Backend | Python 3.13, FastAPI, Uvicorn, SQLite |
| Frontend | React 19, React Router, Vite |
| Desktop | PyWebView, PyInstaller, pynput |
| Testing | pytest, pytest-cov, Vitest, React Testing Library, Cypress |
| CI | GitHub Actions (tests, plus macOS and Windows builds) |

## Getting started

Download the latest build for macOS or Windows from the [Releases page](https://github.com/why7e/poser/releases/latest).

Builds are unsigned, so you need to approve the app the first time you run it:

- **macOS.** Extract the archive and open Poser. Then go to **System Settings → Privacy & Security**, scroll down and click **Open Anyway** next to Poser. See [Apple's guide](https://support.apple.com/guide/mac-help/MCHLEAB3A043/26/mac/26.5.2).
- **Windows.** Before extracting, right-click the archive, choose **Properties** and tick **Unblock**. Then extract it and run `Poser.exe`.

Allow camera access when prompted. If the camera feed doesn't appear, restart the app after granting permission. On macOS, keystroke injection also needs **Accessibility** permission (**Privacy & Security → Accessibility**).

To learn how to use the app, open the user guide from the information icon on the main page.

## Development

**Backend** (Python 3.13)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Frontend** (Node 22.22+)

```bash
cd frontend
nvm install 22.22.0 && nvm use 22.22.0
npm ci
```

**Run the desktop app** (builds the frontend, then opens the PyWebView window)

```bash
cd frontend && npm run build && cd ..
python3 -m app
```

**Frontend with hot reload**

```bash
python3 -m uvicorn app.api.server:app --host 127.0.0.1 --port 8000   # terminal 1: API
cd frontend && npm run dev                                           # terminal 2: http://localhost:5173
```

**Lint**

```bash
cd frontend && npm run lint
```

### Packaging

Poser bundles into a standalone app with [PyInstaller](https://pyinstaller.org). The same `Poser.spec` is used on every OS.

```bash
pip install -r requirements.txt -r requirements-build.txt
python3 -m app      # run once so the pose model is downloaded, then quit

./build.sh          # macOS/Linux: dist/Poser.app or dist/Poser/
./build.ps1         # Windows:     dist\Poser\Poser.exe
```

Packaged builds store the patient database and captured images in a per-user directory: `~/Library/Application Support/Poser` on macOS, or `%LOCALAPPDATA%\Poser` on Windows. When you run from source, data goes to `data/` in the project root instead. Windows builds need the Edge WebView2 runtime, which comes with current versions of Windows 10 and 11.

## Testing

```bash
python -m pytest tests/ -v                                     # backend unit tests
python -m pytest tests/ --cov=app --cov-report=term-missing    # with coverage
```

Most backend modules have 90–100% test coverage. Code that depends on hardware (the camera, MediaPipe model loading and live rendering) is covered by documented manual tests instead. Frontend components are tested with Vitest, and the main user flows have Cypress end-to-end tests.

See [docs/TESTING.md](docs/TESTING.md) for the full coverage table, the manual test plan and instructions for running Cypress. The original installation manual and testing guide is in [`Installation Manual & Testing Guide.pdf`](Installation%20Manual%20%26%20Testing%20Guide.pdf).

## Team

Poser was built by:

- Gabriel Phua ([@why7e](https://github.com/why7e))
- Tiffany Lin ([@tlin75](https://github.com/tlin75))
- Andrew ([@Rendreww](https://github.com/Rendreww))
- Mary Shen ([@zawaurudo](https://github.com/zawaurudo))
- Vanessa Huang ([@VanessaBao](https://github.com/VanessaBao))
- Jason Chen ([@Zabicon](https://github.com/Zabicon))

## Acknowledgements

Poser was developed for COMP3900 at UNSW Sydney. Pose estimation uses Google's [MediaPipe](https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker).
