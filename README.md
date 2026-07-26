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

Patient records and their exercises, poses, and landmarks are stored in
`data/patients.db`, using SQLite's built-in transactions and foreign keys.

On the first run, an existing version-2 `data/patients.json` is imported
automatically if the database does not exist. The JSON file is left unchanged
as a backup. The same migration can be run explicitly:

```bash
python -m app.migrate_json_to_sqlite \
  --json data/patients.json \
  --database data/patients.db
```

Or simply,

```bash
python -m app.migrate_json_to_sqlite
```

(I have no idea how to run it on mac but it should be the same idea)

The explicit importer only writes to an empty database. Legacy `poses.json` and
exercise-only files are still left untouched because they do not contain stable
patient identities.

Once the old JSON library has been migrated to SQLite, `patients.json` and the helper file `migrate_json_to_sqlite.py` can be deleted safely.


