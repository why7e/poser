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

## Setup
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Usage

Run the app:

```bash
python3 -m app
```

Build frontend:

```bash
cd frontend
npm run build
```

Run frontend in dev mode:

```bash
cd frontend
npm run dev
```

Then open http://localhost:5173

## Running Tests

Activate the venv and install dependencies first (see Setup above), then run:

```bash
python -m pytest tests/ -v
```

Note the `-m` flag matters here. Running `pytest` directly can fail to resolve the `app` package imports, so stick to `python -m pytest`.