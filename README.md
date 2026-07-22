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
```bash
python3 -m app
```
Build frontend:
cd frontend
npm run build

Frontend on webpage:
cd frontend
npm run dev
http://localhost:5173

## Patient data and API

Patient records and exercises are now stored in `data/patients.json` (schema V2). `poses.json` and exercise-only files are not modified or migrated since they do not contain stable patient identities.
