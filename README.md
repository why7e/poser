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

Patient records and their exercises, poses, and landmarks are stored only in
`data/patients.db`, using SQLite's built-in transactions and foreign keys. The
application does not read or write the legacy `exercises.json` or
`patients.json` libraries at runtime.

To import an existing version-2 `data/patients.json` library, run the migration
helper explicitly:

```bash
python -m app.migrate_json_to_sqlite \
  --json data/patients.json \
  --database data/patients.db
```

The default source and destination paths are `data/patients.json` and
`data/patients.db`, so this is equivalent:

```bash
python -m app.migrate_json_to_sqlite
```

The helper only writes to an empty database and leaves the source JSON
unchanged. It is retained solely for manual migration; `exercises.json` files
are not supported because they do not contain stable patient identities.
