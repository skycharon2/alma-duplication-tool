# Deployment guide

The application defaults to temporary storage in local mode. The
[README](../README.md#run-locally-from-github) describes the PostgreSQL
trial and browser session key setup. Use public targets for deployment tests.

| Mode | Configuration | What survives restart |
| --- | --- | --- |
| Temporary local | `ALMA_AUTH_MODE=local`, `ALMA_REPORT_STORAGE=temporary` | No guarantee for temporary reports or running jobs |
| Browser database | `ALMA_AUTH_MODE=local`, `ALMA_REPORT_STORAGE=database` | Completed reports and batches within retention, with the same database, artifact root, key and browser cookie |
| Authenticated workspace | `ALMA_AUTH_MODE=oidc`, follow [authentication setup](reference/assessment/authentication_workspaces.md) | Authorized persistent report reads. The local browser submission workflow is restricted in this mode. |

The application rejects combining OIDC and browser database storage.
Browser-scoped access uses a cookie. Anyone using the same profile
can reopen its reports. Clearing the cookie removes that access. For private proposals establish an
institutionally approved access boundary before allowing submissions.

## Quick local form check

From a clean checkout in an activated Python 3.11+ virtual environment with
no previously configured source variables, run:

```bash
python -m pip install -e '.[ui]'
ALMA_UI_AUTO_QUEUE=0 python -m flask --app alma_duplicate.ui.app:create_app run --host 127.0.0.1 --port 5051
```

Open [the form](http://127.0.0.1:5051/proposed). This configuration permits
validation without a source. Stop it before changing the environment.

## Configure an assessment service

1. For persistent browser reports install `.[ui,persistence]`. Set the
   [database and artifact variables](reference/assessment/browser_report_storage.md), use a stable
   private session key and run `python -m alembic upgrade head` followed by
   `python -m alembic current`. Keep the artifact directory outside served
   paths. Use secure cookies with HTTPS. Reserve the README's insecure-cookie
   override for loopback HTTP development.
2. Set `ALMA_UI_LIVE_ARCHIVE=1` for TAP and `ALMA_UI_LIVE_ARCHIVE_AQ=1` for
   post-TAP array evidence. Avoid simultaneous replay and live configuration.
3. Choose one Queue mode. Default local startup checks and attempts to activate
   a validated CSV. Set `ALMA_UI_QUEUE_CSV` for an explicit file or
   `ALMA_UI_QUEUE_SNAPSHOT_ROOT` for a managed store. Either bypasses automatic
   startup acquisition. If the automatic check fails, select **Retry download**
   under **Data sources**. The previous active CSV stays available during the
   check. If the new file requires approval, review the [snapshot details](reference/queue/queue_managed_ui.md)
   before activating it. For controlled updates use a managed store and follow
   [annual review and activation](#annual-cycle-update).
4. Install Chrome or Chromium on the server for PDF exports. For Linux,
   install Gunicorn and adapt the [service example](../deploy/systemd/alma-browser.service)
   and [operator instructions](reference/queue/queue_operations_deployment.md). The example
   binds to loopback port 5050, uses a managed Queue root and defaults to
   temporary storage. Configure the web service and cleanup job with the
   same database and artifact settings if you enable persistent reports.
5. Keep one serving process with concurrent request handling for active
   assessments and polling. Terminate HTTPS and enforce access at the
   institution’s approved boundary. Restrict logs, backups and exports.
   The sample units do not provision external access or monitoring.

## Check the installation

- Use `curl -fsS http://127.0.0.1:5050/healthz` for the sample service
  (5051 for the local trial). Check Archive and Queue independently with
  a public target. Verify the Queue source date and open a PDF.
- On a disposable instance, try a batch and a Mosaic. Check that a second
  browser profile cannot open the first profile’s private database report.
  Restart after completion and reopen it in the original profile.
- Enable [scheduled cleanup](reference/assessment/browser_report_storage.md#scheduled-cleanup)
  for database mode. Verify the timer and both expiry and file cleanup.
  A report expires after seven days. Trash shortens access to at most
  24 hours within that period. Physical deletion depends on cleanup.
- Before a change, record the code revision and schema and back up metadata
  and artifacts together. Test recovery in isolation. If validation fails,
  stop new submissions and restore a compatible application, database and
  artifact set. Queue rollback is a separate operation.

## Annual cycle update

The current rules and Queue schema apply to Cycle 13. Before activating a new
CSV, check [ALMA duplication guidance](https://almascience.eso.org/proposing/duplications)
for project grades and cutoff dates. The Cycle 13 reference date is 3 March
2026. A later Archive query alone cannot establish which Grade B/C projects
had started by that date.

Compare Appendix A with the [rule inputs](reference/assessment/duplication_rule_inputs.md) and
[policy version](../src/alma_duplicate/rules/model.py). Review the
[CSV dictionary](reference/queue/queue_csv_contract.md), units, missing values, SPW layout,
mode and bandwidth mappings. Record the reviewer, date and any changes in
interpretation. Preserve earlier method versions and pinned fixtures.

For a controlled deployment set `ALMA_UI_QUEUE_SNAPSHOT_ROOT` explicitly
in the service and operator environment. The default local startup can
activate a download automatically. The CLI below only acquires and validates.

```bash
root="${ALMA_UI_QUEUE_SNAPSHOT_ROOT:?Set the managed Queue directory first}"
python -m alma_duplicate.cli.queue_active --store-root "$root" status
python -m alma_duplicate.cli.queue_update --once --store-root "$root"
```

For a new store expect no active snapshot initially. Save the updater JSON,
source ID, run ID, source date, UTC check time, checksum and parse diagnostics.
Investigate changed bytes for the same date. A failed check can leave an older
snapshot available. Verify which snapshot is actually active.

Run the [validation suite](status.md#verification-register) and compare candidate counts,
boundary cases, unresolved reasons and independent calculations. The historical
snapshot tests require exact pinned bytes. Add a separate reviewed baseline for
a changed release. Keep raw operational snapshots outside Git.

### Activate or roll back

After review, use the actual IDs returned for the validated candidate and a
reason identifying the review. Run in the same shell with `root` set above.

```bash
python -m alma_duplicate.cli.queue_active --store-root "$root" activate \
  --source-id "${SOURCE_ID:?Set the verified source ID}" \
  --run-id "${RUN_ID:?Set the verified parse run ID}" \
  --reason "${REASON:?Identify the cycle review}"
python -m alma_duplicate.cli.queue_active --store-root "$root" status
python -m alma_duplicate.cli.queue_health --store-root "$root" --max-check-age-hours 48
```

Run a fresh assessment and compare its snapshot identity with the active
selection. If the check fails, inspect `queue_active` history and follow
[rollback instructions](reference/queue/queue_active_snapshot.md). A previous revision must
still pass parser compatibility. Record the decision, update [status](status.md)
and retain old reports with their original provenance.

## Handover

Confirm responsibility for scientific review, maintenance and service access
with the host institution. Record contacts, release commit, software versions,
database revision, storage paths, active Queue revision and recovery procedure
privately. Keep secrets and unpublished proposals out of Git and issue reports.

Before release, check [validation results](status.md#verification-register),
test migrations and recovery on a disposable copy, reopen a historical report
and confirm [licensing](../README.md#license) with the institution.

| Symptom | First checks |
| --- | --- |
| Unexpected match or missing candidate | Capture the exact request, query or snapshot and report identity privately. Compare [retrieval](reference/assessment/automatic_retrieval.md) before tracing [scientific conditions](scientific-methods.md). |
| Queue failed to refresh | Compare last check status with active source date and hash. Follow [Queue operations](reference/queue/queue_operations_deployment.md). Preserve the previous working snapshot. |
| Archive partial failure | Distinguish TAP candidate retrieval from AQ array binding. Preserve source-specific results and diagnose [mirror attempts](reference/archive/archive_mirror_failover.md). |
| Missing reports | Confirm browser profile, expiry, Trash, service key, database and artifact mount. Check [storage and cleanup](reference/assessment/browser_report_storage.md). |
| PDF unavailable | Check Chrome or Chromium under the web service account and temporary-directory access. Preserve the JSON export. |
