# WordierWeb

A Django website for vocabulary, reading and word games. Learn includes complete Elementary, Junior and Stage 2 courses with browser-based progress and backups.

## Run locally

Use Python 3.10, as used for the project's current checks. From a fresh checkout in PowerShell:

```powershell
py -3.10 -m venv Wordierenv
.\Wordierenv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item dictionary/config.example.py dictionary/config.py
python manage.py migrate
python manage.py runserver
```

If the environment and local configuration already exist, start the site directly:

```powershell
.\Wordierenv\Scripts\python.exe manage.py runserver
```

Open [Learn](http://127.0.0.1:8000/learn/) or the [Word library](http://127.0.0.1:8000/dictionary/vocabulary). The local config reads `WORDIER_GOOGLE_API_KEY` for features that use the Google API; Learn does not need an API key. Keep your own existing `dictionary/config.py` when updating a working checkout.

## Checks

JavaScript tests live in `tests/learn/`. They check lesson behaviour, saved progress, backups, course isolation, navigation and reviews. They are development checks and are not included in pages served to learners. Run all of them with Node.js; no npm dependencies are required:

```powershell
node tests/run.js
```

Run Django and content-audit tests with the project environment active:

```powershell
python manage.py test dictionary --noinput
python -m unittest discover -s Scripts -p "test_audit*.py"
```

The `Scripts/audit_*.py` tools and `docs/learning/` reports document and verify course content. Keep these alongside the tests. Generated reports must be refreshed through the corresponding audit tool when their inputs change.

## Repository contents

Commit application code, lesson data, static assets, tests, audit tools and documentation. `.gitignore` excludes local Python environments, caches, editor preferences, the local SQLite database and private configuration. Install Python packages using `requirements.txt` rather than committing an installed environment.

Learn progress is held in each learner's browser; the repository cleanup does not modify those records.
