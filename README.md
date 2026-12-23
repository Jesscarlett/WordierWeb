# WordierWeb

A Django website for vocabulary, reading and word games. Learn includes complete Elementary, Junior, Stage 2, Primary Writing, Advanced Writing and Adjectives courses with browser-based progress and backups.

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

Open [Learn](http://127.0.0.1:8000/learn/) or the [Word library](http://127.0.0.1:8000/dictionary/vocabulary). Google API features read `WORDIER_GOOGLE_API_KEY` first and otherwise use an existing private `dictionary/config.py`. The file is optional for the website to start. Learn and the Word library do not need an API key. Keep your own existing `dictionary/config.py` when updating a working checkout.

## PythonAnywhere updates

Before pulling a change that removes a previously tracked local configuration or database, back up those files outside the checkout. The server's virtualenv should remain separate from the repository; the existing environment is `/home/Jesscarlett/.virtualenvs/wordierweb-virtualenv`.

If the cleanup commit has removed `dictionary/config.py`, recover the previous version without printing its contents:

```bash
cd /home/Jesscarlett/WordierWeb
git restore --source=6a71e974^ --worktree -- dictionary/config.py
workon wordierweb-virtualenv
python manage.py check
```

Then reload the site from PythonAnywhere's Web page. The restored config remains ignored by Git. With the optional-config loader, ordinary pages also start when no API key is configured; Google API features still need a valid key. The recovery command changes only the config file and does not restore or overwrite a database.

## Checks

The writing courses use five entries and five questions per exercise: 100 Primary Writing lessons and 120 Advanced Writing lessons. Each course has descriptive and persuasive sections, mixed reviews and separate saved progress. The source collections contain repeated terms, so 500/600 count source entries rather than distinct spellings. See [the writing-course content report](docs/learning/writing-courses.md).

```powershell
python Scripts/build_writing_courses.py --check
```

The historical “1000 Adjectives” source contains 1,150 descriptive entries. Its complete Learn course has 230 five-word exercises and 46 mixed-review sets. The [adjective content and coverage report](docs/learning/adjective-course.md) records source corrections and word-form notes. Verify its generated content with:

```powershell
python Scripts/build_adjective_course.py --check
```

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
