"""Automatic Queue acquisition at startup and on explicit browser retry."""

from secrets import compare_digest, token_hex
from threading import Lock
from time import monotonic

from flask import abort, render_template, request, session

from alma_duplicate.cli.queue_update import QueueUpdateBusyError, SUCCESS_STATUSES
from alma_duplicate.storage import QueueSnapshotStoreError
from alma_duplicate.storage.queue_active import QueueActiveError, QueueActiveRegistry
from alma_duplicate.ui.managed_queue import managed_queue_status


def _can_retry(status):
    return status["status"] != "INVALID" and (
        status["check_status"] in {"DOWNLOAD_FAILED", "PARSE_FAILED", "VALIDATION_FAILED",
                                   "KNOWN_INVALID", "STORAGE_FAILED"}
        or (status["status"] == "NOT_ACTIVATED" and status["check_status"] == "NOT_CHECKED")
    )


def register_auto_queue(app, root, update):
    """Only the implicit local store permits automatic activation."""
    def refresh():
        check = update(root)
        if check["status"] not in SUCCESS_STATUSES:
            app.logger.warning("Queue update failed: %s", check.get("error", check["status"]))
            return
        QueueActiveRegistry(root).activate(
            check["source_id"], check["run_id"], reason="Website verified official Queue CSV",
        )

    try:
        refresh()
    except (QueueUpdateBusyError, QueueActiveError, QueueSnapshotStoreError, OSError) as exc:
        app.logger.warning("Queue startup update unavailable: %s", exc)

    if app.config["AUTH_MODE"] != "local":
        return

    lock = Lock()
    next_retry = 0.0

    @app.template_global()
    def queue_retry_token(status):
        if _can_retry(status):
            return session.setdefault("queue_retry_csrf", token_hex(32))

    @app.post("/queue/retry")
    def retry_queue():
        nonlocal next_retry
        token = session.get("queue_retry_csrf")
        if not token or not compare_digest(request.headers.get("X-Queue-Token", "").encode(), token.encode()):
            abort(403)
        if not lock.acquire(blocking=False):
            abort(409)
        try:
            activation_failed = False
            status = managed_queue_status(root)
            if _can_retry(status):
                if monotonic() < next_retry:
                    abort(429)
                next_retry = monotonic() + 10
                try:
                    refresh()
                except QueueUpdateBusyError:
                    abort(409)
                except QueueActiveError as exc:
                    app.logger.warning("Queue activation refused: %s", exc)
                    activation_failed = True
                except (QueueSnapshotStoreError, OSError) as exc:
                    app.logger.warning("Queue retry unavailable: %s", exc)
                    abort(503)
                status = managed_queue_status(root)
            workflow = request.args.get("workflow")
            return render_template(
                "_queue_source_status.html", queue_status=status, retried=True,
                geometry="MOSAIC" if workflow == "mosaic" else "SINGLE_POINTING",
                batch_entry=workflow == "batch", activation_failed=activation_failed,
            )
        finally:
            lock.release()
