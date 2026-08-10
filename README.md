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

## User Installation & Setup

- To begin, install the latest binary available on [Releases page](https://github.com/unsw-cse-comp99-3900/capstone-project-26t2-3900-h15a-banana/releases/latest). Binaries are available for both Windows and MacOS.
- Due to the lack of a signing certificate, it is necessary for the first launch to manually approve the software to run on your machine.
  - For **MacOS**, extract the file and run Poser. You then need to open **Privacy & Security** > Scroll to the bottom > Find Poser > Click "Open Anyway". See the [Apple Support documentation](https://support.apple.com/guide/mac-help/MCHLEAB3A043/26/mac/26.5.2) for more information.
  - For **Windows**, before extracting, you will need to right click on the archive > Properties > Click Unblock. You will then be able to extract the folder and run the application.
- After the application has been provided with sufficient launch permissions, you may be prompted for camera access. Approve these prompts and proceed.
- If the camera feed does not appear on launch, you may need to restart the application after approving camera access.
- Further usage instructions can be found on the User Guide accessible on the main page of the app (Click the information icon!)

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
python3 -m uvicorn app.api.server:app --host 127.0.0.1 --port 8000

# terminal 2 —  dev server
cd frontend && npm run dev        # http://localhost:5173
```

Edit files in `frontend/src/` and changes appear immediately at
http://localhost:5173.

### Backend layout

- `app/api/` owns the FastAPI application and patient, exercise, session, and
  video routers.
- `app/domain/` contains the patient, exercise, and landmark models.
- `app/pose/` contains camera capture, MediaPipe tracking, matching,
  sequencing, and rendering.
- `app/services/` coordinates calibration drafts, live sessions, and keyboard
  input.
- `app/persistence/` owns SQLite access, while `app/reports/` owns session
  statistics and spreadsheet export.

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

- **User data.** When packaged, the patient database and captured images are written to
  a per-user directory (`~/Library/Application Support/Poser` on macOS,
  `%LOCALAPPDATA%\Poser` on Windows), not inside the app bundle. Running from source
  keeps writing to `data/` in the project root as before.
- **macOS permissions.** The app needs **Camera** access (declared in the bundle)
  and, for key injection via `pynput`, **Accessibility** access
  (System Settings → Privacy & Security → Accessibility). Unsigned builds also trip
  Gatekeeper (Known issue, need developer certificate)
- **Windows prerequisite.** The webview uses the Edge **WebView2** runtime, present
  on current Windows 10/11.

## Testing
### Running Tests

Activate the venv and install dependencies first (see Setup above), then run:

```bash
python -m pytest tests/ -v
```

Note the `-m` flag matters here. Running `pytest` directly can fail to resolve the `app` package imports, so stick to `python -m pytest`.

### Approach

Backend tests are written using `pytest` with `pytest-cov` for coverage reporting. Tests are organised by module and cover both happy and sad paths, including validation errors, edge cases, and error handling.

Frontend component tests will use Vitest and React Testing Library. End-to-end tests use Cypress to test key user flows against the running application.

### Coverage Summary

Coverage Summary will be updated as tests are written for new updates.

| Module | Coverage | Notes |
|--------|----------|-------|
| `pose/pose_matcher.py` | 100% | Full unit test coverage |
| `services/input_controller.py` | 100% | Full unit test coverage |
| `api/server.py` | 79% | API endpoint coverage; see limitations below |
| `landmarks.py` | 100% | Full unit test coverage |
| `config.py` | 100% | Full unit test coverage |
| `camera.py` | 40% | See limitations below |
| `pose/pipeline.py` | 59% | See limitations below |
| `renderer.py` | 30% | See limitations below |
| `pose_tracker.py` | 55% | See limitations below |
| `model_downloader.py` | 45% | See limitations below |

### Why some files have low or incomplete coverage

Several files cannot be meaningfully or fully unit tested without real hardware or external dependencies:

- **`camera.py`** — depends on `cv2.VideoCapture` which requires a physical webcam. The camera only opens inside `CameraStream.start()`, which is never called in tests. The safe constructor and threading logic are covered indirectly.
- **`pose/pipeline.py`** — wraps `CameraStream` and the MediaPipe pose estimator. `PosePipeline.stream()` is patched in all server tests to prevent the real camera loop from starting.
- **`pose_tracker.py`** — directly wraps MediaPipe's `PoseLandmarker` model, which requires downloading and loading a `.task` model file at runtime. This cannot be run in a standard CI environment.
- **`renderer.py`** — uses OpenCV drawing functions (`cv2.putText`, `cv2.circle`, etc.) that operate on real numpy image arrays. Meaningful testing would require generating real frames or mocking the entire OpenCV API surface.
- **`model_downloader.py`** — makes real network requests to download model files. Network-dependent tests are excluded from the unit test suite.
- **`api/server.py`** — unable to reach full coverage because several code paths are impossible to exercise in a test environment. These lines would either create infinite loops, require specific hardware, or import-time side effects that cannot be isolated.

For these files, the application has been manually tested end-to-end with a real webcam to verify correctness. Additionally, using the model_downloader to switch models has been confirmed to work manually. Methods are detailed below.

### Methods for testing files without full coverage

For these files, the following manual testing was performed to verify correctness:

| File(s) | Function(s) | Test Case | Expected Result | Pass/Fail | Notes |
| :--- | :--- | :--- | :--- | :---: | :--- |
| `camera.py` | `CameraStream.start()`, `CameraStream.read()`, `CameraStream.stop()` | Launch app with webcam connected, then close app | Video feed appears in browser at `/video` on launch, updates per frame while open, and stops cleanly without hanging when closed | ✓ | Requires physical hardware; mocking a live camera stream and its hardware-level dependencies is highly impractical for unit tests. |
| `pose/pipeline.py`, `renderer.py` | `PosePipeline.stream()`, `SkeletonRenderer.draw()` | Stand in front of webcam while on a page with a live feed | Skeleton overlay renders on top of live feed | ✓ | Requires physical presence and real-time visual verification; unit tests cannot render or visually validate UI overlays on a live video feed. |
| `pose/pipeline.py`, `renderer.py` | `PosePipeline.stream()`, `SkeletonRenderer.draw()` | Stand off-camera while on a page with a live feed | No skeleton overlay rendered | ✓ | Requires physical presence and real-time visual verification; unit tests cannot render or visually validate UI overlays on a live video feed. |
| `pose_tracker.py`, `renderer.py` | `PoseTracker.process()`, `SkeletonRenderer.draw()` | Move body and limbs | Skeleton tracks movement in real time | ✓ | Requires physical movement and real-time latency verification; unit tests cannot simulate physical dynamics or validate continuous real-time frame processing. |
| `api/server.py` | `add_pose()` | Save a pose while detected | Pose saved and appears in settings page | ✓ | Unit tests must be self-contained and avoid side effects; modifying persistent settings or verifying UI state changes violates test isolation and requires integration testing. |
| `api/server.py` | `add_pose()` | Save a pose while not detected | Error shown, no pose saved | ✓ | Unit tests must be self-contained and avoid side effects; modifying persistent settings or verifying UI state changes violates test isolation and requires integration testing. |
| `pose/pose_matcher.py`, `services/input_controller.py` | `PoseMatcher.match()`, `InputController.update()` | Match a saved pose | Correct keystroke triggered in active game | ✓ | Requires physical execution of a pose to verify actual OS-level keystroke injection; unit tests cannot safely simulate physical human poses and actual keyboard inputs. |
| `api/server.py`, `pose/pose_matcher.py` | `toggle_pose()`, `PoseMatcher.rank()` | Toggle pose enabled/disabled | Disabled pose no longer triggers keystrokes | ✓ | Requires live pose matching to verify that toggling the setting immediately stops physical keystroke injection; unit tests cannot validate end-to-end hardware input blocking. |
| `api/server.py` | `update_pose_settings()` | Rename a pose in settings | Pose name updates across UI | ✓ | Requires end-to-end UI verification across the browser; unit tests only validate backend logic, not actual frontend rendering and state synchronization. |
| `api/server.py`, `services/input_controller.py` | `end_session()`, `InputController.release_all()` | Close app while session active | All held keys released, no stuck inputs | ✓ | Requires verifying actual OS-level key release behavior upon termination; unit tests cannot safely simulate app closure or verify that the physical keyboard state is cleared on the host machine. |
| `model_downloader.py` | `ensure_model()` | Delete model and launch app while connected to Wi-Fi | Application automatically downloads the model selected as default when opened | ✓ | Unit tests must be self-contained and avoid side effects; modifying persistent settings or verifying UI state changes violates test isolation and requires integration testing. |
| `model_downloader.py` | `ensure_model()` | Delete model and launch app while not connected to Wi-Fi | Application does not launch and returns an error message | ✓ | Unit tests must be self-contained and avoid side effects; modifying persistent settings or verifying UI state changes violates test isolation and requires integration testing. |

### Running Coverage Report

```bash
python -m pytest --ignore=tests/legacy --cov=app --cov-report=term-missing
```

## Running Frontend Tests
### Step 1: Start the Backend
Open a new terminal in the project root and run:
```bash
python3 -m app
```

### Step 2: Start the Frontend Development Server

Open another terminal and run:
```bash
cd frontend
npm run dev
```
The frontend will be available at:
```
http://localhost:5173
```

### Step 3: Launch Cypress
Open a third terminal and run:
```bash
cd frontend
npx cypress open
```

### Step 4: Configure Cypress (First Run Only):
If this is your first time launching Cypress
1. Select **E2E Testing (End-to-End)** as testing type
2. Click **Continue** to allow Cypress to generate the required configuration files.
3. Choose your preferred browser (eg. Chrome)
4. Click **Start E2E Testing** (or **Open E2E Testing**, depending on your Cypress version).

### Step 5: Select a Test Suite
Two end-to-end test suites are provided.

#### `happy-path.cy.js`
Tests the successful user workflows, including:

- Patient creation
- Patient editing
- Patient deletion
- List view and grid view functionality
- Patient Details page layout
- Creating a new exercise
- Editing an existing exercise
- Deleting an exercise

#### `sad-path.cy.js`
Tests validation and error handling, including:

- Patient creation validation
- Patient editing validation
- Exercise creation validation
- Exercise editing validation

#### `user-guide-happy-path.cy.js`
Tests:
- Basic user guide navigation and accessibility
- Sidebar interactions
- Correct content rendering for each guide section

#### Helper Functions

Shared helper functions are located in:
```
frontend/cypress/support/helpers.js
```
These functions are used to keep the test suites modular and reduce duplicated code.

## ⚠️ Important Notes For Frontend Tests
### Database Reset

The Cypress test suite uses the `clearPatientDatabase()` helper function to reset patient data before running tests. This function deletes existing patient records to ensure that each test starts from a clean and predictable state.

> **Warning:** Only run the tests against a development or test database. Do **not** run them against a production database.

### Camera Requirement
Some tests require pose calibration functionality.

Please ensure:
- The testing device has a working camera.
- Camera permission has been granted to the browser.
- A person remains visible in front of the camera throughout the entire test execution.