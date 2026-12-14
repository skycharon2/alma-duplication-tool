# ALMA Duplication Check Tool

The ALMA Duplication Check Tool compares proposed observations with observations
in the ALMA Science Archive and projects listed in the Queue CSV. Each result
shows which duplication criteria were met and which could not be evaluated.
The final decision rests with ALMA reviewers.

| Reader | Guide | Reference |
| --- | --- | --- |
| Astronomer | [Check an observation](docs/user-guide.md) | [Scope and limitations](docs/user-guide.md#scope-and-limitations) |
| Scientific reviewer | [Scientific methods](docs/scientific-methods.md) | [Validation results](docs/status.md#verification-register) |
| Developer or administrator | [Deployment and maintenance](docs/deployment-guide.md) | [Architecture](docs/architecture.md) · [Cycle updates](docs/deployment-guide.md#annual-cycle-update) |

## Project status

The browser accepts fixed ICRS targets as a Single Pointing, a Multi-source
list or a Mosaic with imported OT pointings. Continuum and Spectral line can
be assessed separately or together. Archive and Queue results are reported
independently. The Queue assessment covers supported Single Field, Custom
Pointing and Rectangular Mosaic candidates.

A match refers to one comparison. An empty result does not rule out duplication
outside the search coverage.

The browser provides linked sky and frequency views, PDF and JSON exports,
batch retries and settings reuse. Local mode defaults to temporary storage.
The trial below uses optional PostgreSQL and a private artifact directory
to retain completed reports for seven days within the same browser profile.
Running jobs remain process-local. OIDC workspace access is a separate mode.

The [validation report](docs/status.md#verification-register) lists the tests run and
their scope. Independent review of real proposals remains open. See
[current capabilities](docs/status.md) and [remaining work](docs/roadmap.md).

## Run locally from GitHub

For a local browser test, follow the steps below. **You do not need a copy of
this project's local `data` folder:** the Queue downloader can acquire the
official CSV on your computer. Operational CSV snapshots are not committed to
Git. The small CSV fixtures included in the repository are synthetic or reduced
engineering datasets, not the full current Queue.

Run the command blocks in order in the same **Bash or Zsh terminal** on macOS
or Linux. On Windows, run them inside WSL with Linux Python and PostgreSQL
tools. Managed Queue commands use POSIX file locking. If your prompt looks
like `alma_reuse_trial=#`, enter `\q` to return to the shell first.
Internet access is needed to install dependencies, download Queue data and query
live Archive services.

### 1. Clone and install

Run these commands in a directory you can write to on your computer or
university server. Use Python 3.11 or newer with `venv` and `pip` available.
Check the interpreter with `python3 --version` before creating the environment.

```bash
git clone https://github.com/skycharon2/alma-duplication-tool.git
cd alma-duplication-tool
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[ui,persistence]'
```

To enable **Download report (PDF)** on Single Pointing, Mosaic and batch results, install Google Chrome
or Chromium on the machine running the web application.

If Git is unavailable, use GitHub's **Code → Download ZIP**, extract it,
and run the Python commands from the extracted project folder.

### 2. Set up PostgreSQL

On a university server with Conda and permission to run user processes, run
this block once to install PostgreSQL in your home directory and create the
application database. If you already have a dedicated PostgreSQL database,
export its `postgresql+psycopg://` URL as `ALMA_DATABASE_URL` and skip to
**Configure the application**.

```bash
pg_dir="$HOME/.alma-pg"
mkdir -p "$pg_dir"
chmod 700 "$pg_dir"
mkdir -p "$pg_dir/socket"
conda create -y -p "$pg_dir/tools" --override-channels -c conda-forge postgresql=16 &&
conda run -p "$pg_dir/tools" initdb -D "$pg_dir/data" --encoding=UTF8 --no-locale --auth-local=peer --auth-host=scram-sha-256 &&
conda run -p "$pg_dir/tools" pg_ctl -D "$pg_dir/data" -l "$pg_dir/postgresql.log" \
  -o "-c listen_addresses='' -k '$pg_dir/socket' -p 55432" -w start &&
conda run -p "$pg_dir/tools" createdb -h "$pg_dir/socket" -p 55432 alma_reuse_trial &&
export ALMA_DATABASE_URL="postgresql+psycopg:///alma_reuse_trial?host=$pg_dir/socket&port=55432"
```

If the server stops, set `pg_dir="$HOME/.alma-pg"` and restart it with
`conda run -p "$pg_dir/tools" pg_ctl -D "$pg_dir/data" -l "$pg_dir/postgresql.log" -o "-c listen_addresses='' -k '$pg_dir/socket' -p 55432" -w start`.

#### Configure the application

Run the following in the same terminal. In a new shell, first activate
`.venv` and restore your `ALMA_DATABASE_URL` (for the setup above, repeat
the `pg_dir` and `export ALMA_DATABASE_URL` lines).

```bash
export ALMA_AUTH_MODE=local ALMA_REPORT_STORAGE=database ALMA_BROWSER_COOKIE_SECURE=0

trial_dir="$HOME/.local/share/alma-reuse-trial"
mkdir -p "$trial_dir/artifacts"
if [ ! -s "$trial_dir/session-key" ]; then
  (umask 077 && python -c 'import secrets; print(secrets.token_hex(32))' > "$trial_dir/session-key")
fi
export ALMA_ARTIFACT_ROOT="$trial_dir/artifacts"
export ALMA_BROWSER_SESSION_SECRET="$(cat "$trial_dir/session-key")"

python -m alembic upgrade head && python -m alembic current
```

Continue once Alembic shows `(head)`. Keep the same database, artifact
directory, session key and browser profile to reopen your reports after a
restart.

#### Enable automatic report cleanup on the university server

For database deployments, follow the [scheduled cleanup instructions](docs/browser_report_storage.md#scheduled-cleanup).
Run the hourly job with the same release, service account, database and artifact
settings as the web app. Protect the environment file with mode `0600`.
The supplied unit uses `ProtectHome=true`. Adapt it for a home installation
or ask the administrator to schedule [the cleanup script](deploy/systemd/run-browser-cleanup.sh)
with the application’s Python interpreter.

**Before upgrading**, download older reports you need to keep. Existing
reports retain their creation dates. Reports older than seven days are
already expired at upgrade and eligible for deletion on the first cleanup.

### 3. Start the website

In the same terminal, run:

```bash
export ALMA_UI_LIVE_ARCHIVE=1
export ALMA_UI_LIVE_ARCHIVE_AQ=1
export ALMA_UI_BATCH_WORKERS=4
export ALMA_UI_BATCH_TAP_WORKERS=5
python -m flask --app alma_duplicate.ui.app:create_app run \
  --host 127.0.0.1 --port 5051
```

When Flask prints `Running on http://127.0.0.1:5051`, the site is ready.
If Flask runs on a university server, forward port 5051 to your computer
(for example, using VS Code's **Ports** panel) and open the forwarded address.

The Archive exports enable live TAP and AQ queries. Multi-source batches can
run up to five Archive TAP searches at once, with up to four targets in local
assessment and report saving. Queue works by default.
At startup the website downloads the official Queue CSV, validates it, and
activates the verified snapshot in `data/cache/queue-snapshots`. The first
launch may take a little longer while the file downloads and is parsed.

Open the [observation form](http://127.0.0.1:5051/proposed) and select the
source for your assessment. Under **Queue**, **Data as of** shows the date of
the active ALMA dataset. Single Pointing and fixed ICRS Mosaic assessments
use the same pinned snapshot for their supported Queue geometry comparisons.
Keep the terminal open while using the website.

To check for a newer CSV, press **Ctrl+C** and run the Flask command again.
Assessments use the local snapshot between restarts. If a refresh fails, the
website keeps the previous active snapshot. If the first download fails,
Queue is unavailable until a successful startup check.

### 4. Try saved reports and settings reuse

1. Run a Single Pointing, Multi-source, or Mosaic assessment.
2. Open **Existing reports** and choose **Reuse settings** beside the saved assessment.
3. Change a scientific input, choose **Validate input**, then **Run assessment**.
4. Open both results from **Existing reports** to confirm the original is still
   available and the new assessment has its own report or batch link.

Saved reports are scoped to the browser profile. Keep using the same profile
for the trial. Reports without a saved input snapshot remain available through
**View report**.

To manage saved assessments, choose **Move to trash** in **Existing reports**.
Under **Trash**, use **Restore** or review and confirm **Delete permanently**.
Moving a batch applies to all its target reports. Trashed files stay on disk
until permanent deletion and file cleanup complete.
Use **Rename** to change a history label. Search saved assessments by name
or filter by assessment type. Select several rows to move them to Trash
together, or review **Empty trash** to permanently delete all trashed
assessments for this browser. **Storage usage** shows saved file sizes and
the retention policy. Reports expire 7 days after creation. Moving a report to Trash
shortens its remaining lifetime to at most 24 hours. Restoring it keeps the original creation date.
See the [report management and cleanup guide](docs/browser_report_storage.md#report-management-storage)
for retention and deployment setup.

### Optional source configurations

For the following alternatives, set the variables in the same terminal **after**
the quick-start environment commands and **before** running Flask.

| Desired setup | Environment setting |
| --- | --- |
| Queue only | `unset ALMA_UI_LIVE_ARCHIVE ALMA_UI_LIVE_ARCHIVE_AQ` |
| Archive only | `export ALMA_UI_AUTO_QUEUE=0` |
| Form validation only | `export ALMA_UI_AUTO_QUEUE=0` and `unset ALMA_UI_LIVE_ARCHIVE ALMA_UI_LIVE_ARCHIVE_AQ` |
| Use a specific local CSV | `export ALMA_UI_QUEUE_CSV="/absolute/path/to/queue.csv"` |
| Use a manually managed snapshot | `export ALMA_UI_QUEUE_SNAPSHOT_ROOT="$PWD/data/cache/queue-snapshots"` |

An explicit CSV or snapshot root takes precedence over automatic acquisition.
For a manually managed root, download with `queue_update --once`, then activate
the validated source and run IDs. See the [snapshot activation guide](docs/queue_active_snapshot.md)
for commands and the [deployment guide](docs/queue_operations_deployment.md)
for scheduled checks on Linux.

Open **Existing reports** to review results. In temporary storage mode, download
reports you want to keep before restarting the server.
See the [report browsing guide](docs/ui_report_browser.md).

### Basic checks and troubleshooting

In another terminal on the Linux host, check that Flask responds:

```bash
curl -fsS http://127.0.0.1:5051/healthz
```

This confirms the HTTP process is reachable, **not** that Archive queries or
Queue downloads work. If setup fails, check these common causes:

- `python3 -m venv` fails: install the `venv` package matching your Python version.
- `No module named flask`: activate `.venv` and reinstall `.[ui]`.
- Port 5051 is occupied: choose another port and update the browser/tunnel URL.
- Queue unavailable: check the startup log for download or validation errors,
  verify outbound HTTPS and write access to the snapshot directory, then restart
  Flask. For a manually managed root, verify the active selection with
  `python -m alma_duplicate.cli.queue_active --store-root "$ALMA_UI_QUEUE_SNAPSHOT_ROOT" status`.
- Archive unavailable: verify outbound HTTPS/DNS and review application logs;
  source failure is not a non-duplication result.
- Old browser reports missing: temporary run history may expire or disappear
  after restarting the process; download reports you need to retain.

For automated Linux services, refer to the [deployment guide](docs/queue_operations_deployment.md)
instead of exposing this development server.

## Minimal example

Validate the committed partial observation request without network access:

```bash
python examples/validate_proposed_observation.py
```

Exercise Queue ingestion with the committed fixture:

```python
from pathlib import Path
from alma_duplicate.clients import QueueCsvClient, run_queue_pipeline

result = QueueCsvClient().load(
    Path("tests/fixtures/queue/queue_pipeline_v1.csv")
)
print(result.status.value)
batch = run_queue_pipeline(result)
print(len(batch.reconstruction.associations))
```

Run this from the repository root. This fixture is an engineering test dataset;
it is not the full current queue. The [Queue contract](docs/queue_csv_contract.md)
describes source requirements and the [storage guide](docs/queue_snapshot_store.md)
distinguishes reading a historical source from reparsing it.

## Tests

Default tests, including the UI tests, do not contact ALMA services. For the
base Python CI configuration use the commands below. See the [validation
report](docs/status.md#verification-register) for additional dependencies, Node tests,
Queue snapshot checks and the offline acceptance catalog.

```bash
python -m pip install -e ".[test,ui]"
python -m pip check
python -m pytest -q
```

See [Queue test fixtures](tests/fixtures/queue/README.md) for the offline
data and [live smoke tests](docs/live_archive_smoke.md) for the optional TAP checks.

## Documentation

The [documentation index](docs/README.md) links the implementation, scientific
rules, deployment instructions and dated evidence.

## License

The project license is undecided. Copyright ownership and distribution terms
remain to be confirmed with Nordic ARC or the responsible institution.
Keep the [bundled Aladin Lite license and notices](src/alma_duplicate/ui/static/vendor/aladin-lite/3.8.2/)
with that component. See the [handover checklist](docs/deployment-guide.md#handover).

## Offline candidate-beam replay

```bash
python -m alma_duplicate.cli.evaluate \
  --request examples/single_point/request.json \
  --queue-csv tests/fixtures/queue/queue_pipeline_v1.csv \
  --queue-candidate-beam --output reports/candidate-beam.json
```

The source-documented Queue profile derives the beam from the candidate's
frequency and supported array evidence. It needs no hand-written sidecar.
The original `examples/proposed_observation.json` remains the incomplete-input
example. Read the [profile contract](docs/queue_candidate_beam.md) and
[verified official sources](docs/evidence/official_sources.md) for scientific
scope, source-version corrections and unresolved cases. This is a provisional
Queue-only replay, not a completed duplication verdict.
