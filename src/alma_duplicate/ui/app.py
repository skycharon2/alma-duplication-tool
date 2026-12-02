"""Flask application factory for the thin browser interface."""

from io import BytesIO
from pathlib import Path
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from contextvars import copy_context
from dataclasses import replace
from datetime import datetime, timezone
import weakref

from flask import Flask, Response, abort, redirect, render_template, request, send_file, session, url_for
from itsdangerous import BadData, URLSafeSerializer
from secrets import token_hex

from alma_duplicate.cli.queue_update import QueueUpdateBusyError, SUCCESS_STATUSES, run_update
from alma_duplicate.storage.queue_active import QueueActiveError, QueueActiveRegistry
from alma_duplicate.storage import QueueSnapshotStoreError
from alma_duplicate.progress import observe_progress
from alma_duplicate.performance import PerformanceRecorder, measure_stage
from alma_duplicate.ui.assessment_reuse import load_draft_form, register_assessment_reuse
from alma_duplicate.ui.progress import ProgressStore
from alma_duplicate.ui.reports import load_reports
from alma_duplicate.ui.calculation_view import calculation_view, line_preparation
from alma_duplicate.ui.report_view import (
    criterion_view, context_identity, display_number, STATUS_LABELS,
    criterion_explanation, criterion_status, pair_title, standalone_criteria, PURPOSE_LABELS,
    summary_line_conditions,
)
from alma_duplicate.ui.runs import ARCHIVE_CONNECTIONS, BrowserAssessment, RunStore
from alma_duplicate.ui.pdf_download import PDFUnavailable, render_pdf
from alma_duplicate.ui.print_report import ScientificPrintProjection, candidate_tables, supported as print_supported
from alma_duplicate.ui.report_pages import report_page, report_projection
from alma_duplicate.ui.visualization import visualization_data
from alma_duplicate.ui.queue_geometry_visualization import queue_geometry_visualization_data
from alma_duplicate.ui.unified_queue_visualization import merge_queue_matches
from alma_duplicate.ui.run_store import DEFAULT_DISK_BYTES, DEFAULT_MAX_AGE, DownloadLease
from alma_duplicate.ui.proposed import assessment_supported, initial_form, read_form, validate_form
from alma_duplicate.reporting import report_json_text
from alma_duplicate.ui.archive_status import archive_run_status
from alma_duplicate.ui.mosaic_form import (
    prepare_mosaic_validation, remove_mosaic_upload, replace_mosaic_upload, restore_mosaic_upload,
)
from alma_duplicate.ui.proposal_form_actions import ProposalFormState, apply_common_edit
from alma_duplicate.ui.workflow_policy import (
    apply_browser_source_policy, initial_mosaic_values, is_fixed_mosaic,
)


def _env_flag(name):
    value = os.environ.get(name)
    if value is None:
        return False

    normalized = value.strip().lower()

    if normalized in {"1", "true", "yes", "on"}:
        return True

    if normalized in {"0", "false", "no", "off", ""}:
        return False

    raise ValueError(f"{name} must be a boolean flag")


def create_app(config=None):
    """Create the browser application and prepare the default Queue source."""
    app = Flask(__name__)
    from alma_duplicate.ui.mosaic_uploads import MosaicUploadStore
    mosaic_uploads = MosaicUploadStore()
    app.extensions["mosaic_uploads"] = mosaic_uploads
    app.config.update(SECRET_KEY=token_hex(32), SESSION_COOKIE_NAME='alma_report_history',
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax')
    app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024
    app.config["REPORT_DIRECTORY"] = os.environ.get("ALMA_UI_REPORT_DIR")
    app.config["OFFLINE_ARCHIVE_REPLAY"] = os.environ.get("ALMA_UI_ARCHIVE_REPLAY")
    app.config["LIVE_ARCHIVE"] = _env_flag("ALMA_UI_LIVE_ARCHIVE")
    app.config["LIVE_AQ"] = _env_flag("ALMA_UI_LIVE_ARCHIVE_AQ")
    app.config["ASSESSMENT_TIMINGS"] = _env_flag("ALMA_UI_ASSESSMENT_TIMINGS")
    app.config["SUBMITTED_LINE_V2_UI_ENABLED"] = _env_flag("ALMA_UI_SUBMITTED_LINE_V2")
    app.config["OFFLINE_QUEUE_CSV"] = os.environ.get("ALMA_UI_QUEUE_CSV")
    app.config["MANAGED_QUEUE_ROOT"] = os.environ.get("ALMA_UI_QUEUE_SNAPSHOT_ROOT")
    app.config["ARCHIVE_ARRAY_EVIDENCE"] = os.environ.get("ALMA_UI_ARCHIVE_ARRAY_EVIDENCE")
    app.config["MAX_RETAINED_RUNS"] = 40
    app.config["BATCH_MAX_WORKERS"] = int(os.environ.get('ALMA_UI_BATCH_WORKERS', '4'))
    tap_workers = os.environ.get('ALMA_UI_BATCH_TAP_WORKERS')
    app.config['BATCH_TAP_WORKERS'] = int(tap_workers) if tap_workers is not None else None
    app.config["MAX_RETAINED_BYTES"] = int(os.environ.get('ALMA_UI_MAX_RETAINED_BYTES', str(DEFAULT_DISK_BYTES)))
    app.config["MAX_RUN_AGE_SECONDS"] = DEFAULT_MAX_AGE
    app.config["RUN_STORAGE_PARENT"] = None
    app.config['AUTH_MODE'] = os.environ.get('ALMA_AUTH_MODE', 'local')
    app.config['REPORT_STORAGE'] = os.environ.get('ALMA_REPORT_STORAGE', 'temporary')
    app.config['BROWSER_SESSION_SECRET'] = os.environ.get('ALMA_BROWSER_SESSION_SECRET')
    app.config['BROWSER_COOKIE_SECURE'] = (_env_flag('ALMA_BROWSER_COOKIE_SECURE')
        if 'ALMA_BROWSER_COOKIE_SECURE' in os.environ else True)
    for setting in ('OIDC_ISSUER', 'OIDC_METADATA_URL', 'OIDC_CLIENT_ID', 'OIDC_CLIENT_SECRET',
                    'OIDC_REDIRECT_URI', 'AUTH_SESSION_SECRET', 'ARTIFACT_ROOT', 'DATABASE_URL'):
        app.config[setting] = os.environ.get('ALMA_' + setting)
    if config is not None:
        app.config.from_mapping(config)
    workers = app.config['BATCH_MAX_WORKERS']
    if type(workers) is not int or not 1 <= workers <= 4:
        raise ValueError('BATCH_MAX_WORKERS must be an integer between 1 and 4')
    tap_workers = app.config['BATCH_TAP_WORKERS']
    if tap_workers is not None and (type(tap_workers) is not int or not 1 <= tap_workers <= 5):
        raise ValueError('BATCH_TAP_WORKERS must be an integer between 1 and 5')

    if app.config['AUTH_MODE'] not in {'local', 'oidc'}:
        raise ValueError('AUTH_MODE must be local or oidc')
    if app.config['REPORT_STORAGE'] not in {'temporary', 'database'}:
        raise ValueError('REPORT_STORAGE must be temporary or database')
    if app.config['REPORT_STORAGE'] == 'database':
        if app.config['AUTH_MODE'] != 'local':
            raise ValueError('Browser database storage requires local mode')
        app.config['REPORT_DIRECTORY'] = None
    if app.config['AUTH_MODE'] == 'oidc':
        from alma_duplicate.ui.auth import register_auth
        register_auth(app)
        app.config.setdefault('AUTO_QUEUE', False)
        app.config['REPORT_DIRECTORY'] = None

    auto_queue = app.config.get("AUTO_QUEUE")
    if auto_queue is None:
        auto_queue = (_env_flag("ALMA_UI_AUTO_QUEUE") if "ALMA_UI_AUTO_QUEUE" in os.environ
                      else not app.testing)
    if auto_queue and not (app.config["OFFLINE_QUEUE_CSV"] or app.config["MANAGED_QUEUE_ROOT"]):
        root = "data/cache/queue-snapshots"
        app.config["MANAGED_QUEUE_ROOT"] = root
        try:
            check = run_update(root)
            if check["status"] in SUCCESS_STATUSES:
                QueueActiveRegistry(root).activate(
                    check["source_id"], check["run_id"], reason="Website startup verified official Queue CSV",
                )
            else:
                app.logger.warning("Queue update failed: %s", check.get("error", check["status"]))
        except (QueueUpdateBusyError, QueueActiveError, QueueSnapshotStoreError, OSError) as exc:
            app.logger.warning("Queue startup update unavailable: %s", exc)

    reports = load_reports(app.config["REPORT_DIRECTORY"])
    configured = BrowserAssessment(
        archive_replay=app.config["OFFLINE_ARCHIVE_REPLAY"],
        queue_csv=app.config["OFFLINE_QUEUE_CSV"],
        managed_queue_root=app.config["MANAGED_QUEUE_ROOT"],
        archive_array_evidence=app.config["ARCHIVE_ARRAY_EVIDENCE"],
        live_archive=app.config["LIVE_ARCHIVE"],
        live_aq=app.config["LIVE_AQ"],
    )
    if app.config['REPORT_STORAGE'] == 'database':
        from alma_duplicate.ui.browser_persistence import register_browser_persistence
        runs = register_browser_persistence(app)
        register_assessment_reuse(app, runs)
    else:
        runs = RunStore(
            app.config["MAX_RETAINED_RUNS"],
            app.config["MAX_RETAINED_BYTES"],
            max_age=app.config["MAX_RUN_AGE_SECONDS"],
            directory=app.config["RUN_STORAGE_PARENT"],
        )
    app.extensions["assessment_runs"] = runs
    weakref.finalize(app, runs.close)
    progress = ProgressStore()
    app.extensions["assessment_progress"] = progress
    from alma_duplicate.ui.batch_routes import register_batch_routes

    @app.before_request
    def expire_runs():
        runs.prune()

    @app.after_request
    def private_response(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.template_filter('report_timestamp')
    def report_timestamp(value):
        if not value:
            return None
        try:
            timestamp = datetime.fromisoformat(value)
        except (TypeError, ValueError):
            return None
        return (timestamp.astimezone(timezone.utc) if timestamp.tzinfo
                else timestamp.replace(tzinfo=timezone.utc))

    @app.get("/reports")
    def report_index():
        persistent = app.config['REPORT_STORAGE'] == 'database'
        groups = session.get('mosaic_report_groups', [])
        cursor = request.args.getlist('older') if persistent else []
        history_next = None
        search = ''
        history_kind = ''
        if persistent:
            queries = request.args.getlist('q')
            if len(queries) > 1:
                abort(400)
            search = queries[0].strip() if queries else ''
            if len(search) > 80 or not all(char.isprintable() for char in search):
                abort(400)
            kinds = request.args.getlist('kind')
            if len(kinds) > 1 or (kinds and kinds[0] not in {'', 'batch', 'report'}):
                abort(400)
            history_kind = kinds[0] if kinds else ''
            salt = 'report-history-v1:' + session['batch_owner']
            if history_kind:
                salt = 'report-history-v2:' + session['batch_owner'] + ':' + json.dumps([search, history_kind])
            elif search:
                salt += ':' + search
            signer = URLSafeSerializer(app.secret_key, salt=salt)
            cursors = None
            if cursor:
                if len(cursor) != 1 or len(cursor[0]) > 1024:
                    abort(400)
                try:
                    cursors = signer.loads(cursor[0])
                except BadData:
                    abort(400)
            recent_runs, recent_batches, next_cursors = runs.history_page(
                limit=20, cursors=cursors, search=search, kind=history_kind,
                hidden_report_ids={key for group in groups for key in list(group)[1:]},
            )
            if cursors and not (recent_runs or recent_batches):
                abort(404)
            if next_cursors:
                history_next = signer.dumps(next_cursors)
        else:
            recent = runs.summaries(session.get('report_history', []))
            available = {row['id'] for row in recent}
            hidden = {key for group in groups for key in [item for item in group if item in available][1:]}
            recent_runs = [row for row in recent if row['id'] not in hidden]
            recent_batches = runs.batches.summaries(
                session.get('batch_history', []), session.get('batch_owner'))
        reusable_ids = runs.reusable_assessment_ids(
            [row['id'] for row in recent_runs],
            [row['batch_id'] for row in recent_batches],
        ) if persistent else set()
        return render_template("reports.html", reports={} if cursor or search or history_kind else reports,
                               recent_runs=recent_runs, recent_batches=recent_batches,
                               reusable_ids=reusable_ids, browser_persistent=persistent,
                               history_is_older=bool(cursor),
                               history_next=history_next,
                               history_search=search,
                               history_kind=history_kind,
                               retention_hours=runs.max_age / 3600)

    def artifact(report_id):
        if report_id not in reports:
            abort(404)
        return reports[report_id]

    def assessment_navigation(report_id):
        if app.config['REPORT_STORAGE'] == 'database':
            saved = runs.assessment_navigation(report_id)
            if saved is not None:
                return dict(source_group=dict(saved.get('source_reports', [])) or None,
                            failed_branches=saved.get('failed_branches', []),
                            purpose_pair=saved.get('purpose_pair'))
        return dict(
            source_group=next((group for group in session.get('mosaic_report_groups', [])
                               if report_id in group), None),
            failed_branches=next((group['branches'] for group in session.get('partial_assessments', [])
                                  if report_id in group['report_ids']), []),
            purpose_pair=next((pair for pair in session.get('purpose_report_pairs', [])
                               if report_id in pair), None),
        )

    def page_selection(allow_mosaic_views=False):
        page = request.args.get("page", "1")
        if not page.isdecimal() or len(page) > 8 or int(page) < 1:
            abort(400)
        view = request.args.get("view", "matches")
        allowed = (("matches", "all", "matching", "review", "not_met")
                   if allow_mosaic_views else ("matches", "all"))
        if view not in allowed:
            abort(400)
        return int(page), view

    from alma_duplicate.ui.queue_browser import presentation as queue_geometry_candidates
    app.jinja_env.globals['queue_geometry_candidates'] = queue_geometry_candidates
    from alma_duplicate.ui.queue_browser import ownership_notice_groups
    app.jinja_env.globals['ownership_notice_groups'] = ownership_notice_groups
    app.jinja_env.globals['status_labels'] = STATUS_LABELS
    from alma_duplicate.ui.queue_spectral_display import continuum_windows
    app.jinja_env.globals['queue_continuum_windows'] = continuum_windows

    def render_report(data, report_id):
        is_run = data.get('run') is not None
        if ((data.get('unified_queue') or data.get('mosaic'))
                and data['result_view'] in {'matches', 'matching'}
                and not (data.get('unified_queue') and data['document'].get('error'))):
            return render_template('combined_mosaic_report.html',
                sections=[dict(source='QUEUE' if data.get('unified_queue') else 'ARCHIVE', data=data, report_id=report_id)],
                observation_settings=data.get('observation_settings', {}),
                purpose='Mosaic assessment', purpose_tabs={}, purpose_pair=data.get('purpose_pair'), report_id=report_id,
                failed_branches=data.get('failed_branches', []), criterion_view=criterion_view,
                criterion_status=criterion_status, criterion_explanation=criterion_explanation,
                display_number=display_number, calculation_view=calculation_view,
                status_labels=STATUS_LABELS, pair_title=pair_title)
        if data.get('unified_queue'):
            return render_template('queue_unified_report.html', **data, report_id=report_id,
                criterion_view=criterion_view, criterion_status=criterion_status,
                criterion_explanation=criterion_explanation, display_number=display_number,
                calculation_view=calculation_view)
        if data.get('queue_custom'):
            return render_template('queue_custom_report.html', **data, report_id=report_id,
                criterion_view=criterion_view, criterion_status=criterion_status,
                criterion_explanation=criterion_explanation, display_number=display_number,
                calculation_view=calculation_view)
        if data.get("mosaic"):
            return render_template("mosaic_report.html", **data, report_id=report_id,
                                   criterion_view=criterion_view,
                                   criterion_status=criterion_status,
                                   criterion_explanation=criterion_explanation,
                                   pair_title=pair_title, display_number=display_number,
                                   status_labels=STATUS_LABELS)
        return render_template("report.html", **data, report_id=report_id,
                               pdf_url=(url_for("run_print" if is_run else "report_print", report_id=report_id, download="pdf")
                                          if print_supported(data["document"]) else None),
                               archive_status=archive_run_status(data['document']),
                               show_technical=request.args.get('technical') == '1',
                               visualization_url=url_for("run_visualization" if is_run else "report_visualization",
                                                         report_id=report_id, page=data["page"] if data["result_view"] == "matches" else 1),
                               criterion_view=criterion_view, criterion_explanation=criterion_explanation,
                               criterion_status=criterion_status, pair_title=pair_title, standalone_criteria=standalone_criteria,
                               summary_line_conditions=summary_line_conditions,
                               purpose_labels=PURPOSE_LABELS, context_identity=context_identity,
                               display_number=display_number, status_labels=STATUS_LABELS,
                               calculation_view=calculation_view, line_preparation=line_preparation,
                               view_endpoint="run_view" if is_run else "report_view",
                               download_endpoint="run_download" if is_run else "report_download")

    @app.get("/reports/<report_id>")
    def report_view(report_id):
        item = artifact(report_id)
        page, view = page_selection()
        try:
            data = report_page(report_projection(item.document, item.inspection), page, view,
                               lambda i: item.document['context_evaluations'][i])
        except IndexError:
            abort(404)
        data.update(item=item, run=None, disk_backed=False)
        return render_report(data, report_id)

    def unavailable_run(report_id):
        reason = runs.unavailable_reason(report_id)
        notices = {
            'EXPIRED': ('Report expired', 'The retention period for this report has ended.'),
            'EVICTED': ('Report removed to free storage',
                        'The server reached its report count or storage retention limit. This earlier report was removed to make room for a newer run.'),
            'OTHER_SESSION': ('Report belongs to another server session',
                              'This link identifies a different server session. Restarting the application ends access to its temporary reports.'),
            'CLOSED': ('Report session ended', 'The server session that stored this report has ended.'),
        }
        title, explanation = notices.get(reason, (
            'Report unavailable',
            'This server has no retained record for this link. Check the URL. Older reports may have expired, been removed, or belonged to a previous server session.',
        ))
        return render_template('run_unavailable.html', title=title, explanation=explanation), 404

    def persistent_report(report_id):
        # Deployment supplies a resolver that authorizes the current request's
        # workspace. No default workspace or unscoped database lookup exists.
        resolver = app.extensions.get('persistent_report_resolver')
        if resolver is None:
            return None
        try:
            return resolver(report_id)
        except LookupError:
            return None

    def read_run_page(report_id, page=1, view='matches'):
        data = runs.page(report_id, page, view)
        if data is not None:
            return data
        saved = persistent_report(report_id)
        if saved is None:
            return None
        try:
            return saved.page(page, view)
        except (OSError, ValueError, KeyError):
            return None

    def read_run_queue_page(report_id, page=1, view='matches'):
        data = runs.queue_page(report_id, page, view)
        if data is not None:
            return data
        saved = persistent_report(report_id)
        if saved is None:
            return None
        try:
            return saved.queue_page(page, view)
        except (OSError, ValueError, KeyError):
            return None

    def open_run_download(report_id, kind):
        download = runs.open_download(report_id, kind)
        if download is not None:
            return download
        saved = persistent_report(report_id)
        if saved is None:
            return None
        try:
            stream = saved.open_download(kind)
            return DownloadLease(stream, saved.artifacts[kind].byte_size, lambda: None)
        except (OSError, ValueError, KeyError):
            return None

    def saved_observation_settings(report_id):
        lease = open_run_download(report_id, 'request')
        if lease is None:
            return None
        try:
            submitted = json.load(lease.stream)
        finally:
            lease.close()
        return submitted.get('request', {})

    def scientific_print(document, inspection, proposal=None, failures=()):
        if not print_supported(document):
            abort(404)
        download = request.args.get('download') == 'pdf'
        projection = ScientificPrintProjection.from_saved(document, inspection)
        css = (Path(app.static_folder) / 'print-report.css').read_text(encoding='utf-8') if download else None
        html = render_template('print_report.html', doc=document, report=projection, pdf_css=css, plot_nonce=token_hex(16),
            geometry=document.get('queue_geometry_assessment') or {}, failures=failures,
            proposal=proposal or document['request'].get('raw') or document['request']['normalized'],
            matched_objects=projection.matched_objects(), tables=candidate_tables(projection.groups))
        return print_response(html, projection.summary['target'], document.get('generated_at'))

    def print_response(html, target, generated_at, *, pdf_factory=None):
        if request.args.get('download') != 'pdf':
            return html
        try:
            pdf = pdf_factory() if pdf_factory else render_pdf(html)
        except PDFUnavailable as exc:
            abort(503, description=str(exc))
        target = re.sub(r'[^\w.+-]+', '_', target)[:55].strip('._') or 'target'
        date = (generated_at or '')[:10]
        if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', date):
            date = 'undated'
        return send_file(BytesIO(pdf), mimetype='application/pdf', as_attachment=True,
                         download_name=f'{target}-duplication-assessment-{date}.pdf')

    register_batch_routes(app, configured, runs, progress, print_response)

    @app.get("/reports/<report_id>/print")
    def report_print(report_id):
        item = artifact(report_id)
        return scientific_print(item.document, item.inspection)

    @app.get("/runs/<report_id>/print")
    def run_print(report_id):
        if app.config['REPORT_STORAGE'] != 'database' and app.config['AUTH_MODE'] == 'local':
            owner = session.get('batch_owner')
            if not (runs.owned_by(report_id, owner) or runs.batches.lookup_run(report_id, owner)):
                abort(404)
        documents = {}
        for kind in ('request', 'report', 'inspection'):
            lease = open_run_download(report_id, kind)
            if lease is None:
                return unavailable_run(report_id)
            try:
                documents[kind] = json.load(lease.stream)
            finally:
                lease.close()
            if kind == 'request' and documents[kind].get('request', {}).get('geometry') == 'MOSAIC':
                first = read_run_page(report_id)
                if first is None:
                    return unavailable_run(report_id)
                if first.get('mosaic') or first['document'].get('report_kind') == 'QUEUE_MOSAIC':
                    return mosaic_print(report_id, first, documents[kind])
                abort(404)
        return scientific_print(documents['report'], documents['inspection'],
                                documents['request'].get('request'),
                                assessment_navigation(report_id)['failed_branches'])

    def mosaic_print(report_id, first, submitted):
        from alma_duplicate.ui.mosaic_print import mosaic_section
        from alma_duplicate.ui.print_report import group_matched_objects

        proposal = submitted['request']
        pointings = submitted.get('mosaic_pointings') or {}
        target = proposal.get('target_name') or pointings.get('source_name') or 'Unnamed target'
        nav = assessment_navigation(report_id)
        group = nav['source_group'] or {report_id: ''}
        purpose = group[report_id].partition(' · ')[0]
        failures = [label for label in nav['failed_branches'] if label.partition(' · ')[0] == purpose]
        sections = []
        for key, label in sorted(group.items(), key=lambda item: item[1]):
            if label.partition(' · ')[0] != purpose:
                continue
            data = first if key == report_id else read_run_page(key)
            if data is None:
                failures.append(label)
                continue
            sections.append(mosaic_section(data, lambda page: read_run_page(key, page), pointings))
        date = first['document'].get('generated_at')
        if not date and first.get('persistent'):
            created = first['run'].get('created_at')
            date = created.isoformat() if isinstance(created, datetime) else created
        css = (Path(app.static_folder) / 'print-report.css').read_text(encoding='utf-8') if request.args.get('download') == 'pdf' else None
        objects = group_matched_objects(
            (section['source'], row.get('project'), row.get('target'), row['candidate'], row['intent'])
            for section in sections for row in section['rows'])
        html = render_template('print_report.html', matched_objects=objects, mosaic_sections=sections, pointings=pointings,
            report=dict(summary=dict(target=target, intents=proposal.get('intents', []))),
            doc=dict(generated_at=date), proposal=proposal, failures=failures, pdf_css=css)
        return print_response(html, target, date)

    @app.get("/runs/<report_id>/queue")
    def run_queue_view(report_id):
        page, view = page_selection(allow_mosaic_views=True)
        try:
            data = read_run_queue_page(report_id, page, view)
        except IndexError:
            abort(404)
        if data is None:
            return unavailable_run(report_id)
        if data['result_view'] == 'matching':
            data['observation_settings'] = saved_observation_settings(report_id)
            if data['observation_settings'] is None:
                return unavailable_run(report_id)
        return render_report(data, report_id)

    @app.get("/runs/<report_id>")
    def run_view(report_id):
        page, view = page_selection(allow_mosaic_views=True)
        try:
            data = read_run_page(report_id, page, view)
        except IndexError:
            abort(404)
        if data is None:
            return unavailable_run(report_id)
        data['observation_settings'] = saved_observation_settings(report_id)
        if data['observation_settings'] is None:
            return unavailable_run(report_id)
        if data.get('document', {}).get('queue_geometry_assessment'):
            queue_number = request.args.get('queue_page', '1')
            if not queue_number.isdecimal() or len(queue_number) > 8 or int(queue_number) < 1:
                abort(400)
            try:
                queue_data = read_run_queue_page(report_id, int(queue_number), 'matches')
            except IndexError:
                abort(404)
            if queue_data:
                data['document']['queue_geometry_assessment'] = queue_data['document']
                data['queue_pagination'] = queue_data
        data.update(assessment_navigation(report_id))
        group = data.get("source_group")
        if group and view in {"matches", "matching"}:
            purpose = group[report_id].split(" · ", 1)[0]
            tabs = {}
            sections = []
            for sibling_id, label in sorted(group.items(), key=lambda item: item[1]):
                sibling_purpose, _, source = label.partition(" · ")
                tabs.setdefault(sibling_purpose, sibling_id)
                if sibling_purpose != purpose:
                    continue
                sibling = data if sibling_id == report_id else read_run_page(sibling_id, 1, "matches")
                if sibling is None:
                    sections.append(dict(source=source, data=None, report_id=sibling_id))
                    continue
                sections.append(dict(source=source, data=sibling, report_id=sibling_id))
            if f"{purpose} · ARCHIVE" in data["failed_branches"]:
                sections.append(dict(source="ARCHIVE", data=None))
            return render_template("combined_mosaic_report.html", sections=sections,
                observation_settings=data['observation_settings'],
                purpose=purpose, purpose_tabs=tabs, failed_branches=data["failed_branches"],
                report_id=report_id, criterion_view=criterion_view,
                criterion_status=criterion_status, criterion_explanation=criterion_explanation,
                display_number=display_number, calculation_view=calculation_view,
                status_labels=STATUS_LABELS, pair_title=pair_title)
        return render_report(data, report_id)

    def render_visualization(data, report_id, is_run):
        plot_page = request.args.get("plot_page", "1")
        if not plot_page.isdecimal() or len(plot_page) > 8 or int(plot_page) < 1:
            abort(400)
        try:
            visual = visualization_data(data, int(plot_page))
        except IndexError:
            abort(404)
        queue_visual = None
        if is_run:
            raw_queue_page = request.args.get('queue_page', '1')
            queue_view = request.args.get('queue_view', 'matching')
            if (not raw_queue_page.isdecimal() or len(raw_queue_page) > 8
                    or int(raw_queue_page) < 1 or queue_view not in
                    {'matching', 'review', 'not_met', 'all'}):
                abort(400)
            try:
                queue_page = read_run_queue_page(report_id, int(raw_queue_page), queue_view)
            except IndexError:
                abort(404)
            if queue_page is not None:
                queue_visual = queue_geometry_visualization_data(queue_page, visual['origin'])
                visual = merge_queue_matches(visual, queue_visual,
                    details_url=url_for('run_queue_view', report_id=report_id,
                                        page=queue_visual['page'], view=queue_visual['view']))
        endpoint = "run_visualization" if is_run else "report_visualization"
        return render_template(
            "visualization.html", **data, visual=visual, queue_visual=queue_visual, report_id=report_id,
            visual_endpoint=endpoint,
            visualization_url=url_for(endpoint, report_id=report_id, page=data["page"]),
            report_url=url_for("run_view" if is_run else "report_view", report_id=report_id, page=data["page"]),
        )

    @app.get("/reports/<report_id>/visualization")
    def report_visualization(report_id):
        item = artifact(report_id)
        page, _ = page_selection()
        try:
            data = report_page(report_projection(item.document, item.inspection), page, "matches",
                               lambda i: item.document['context_evaluations'][i])
        except IndexError:
            abort(404)
        return render_visualization(data, report_id, False)

    @app.get("/runs/<report_id>/mosaic-visualization")
    def mosaic_visualization(report_id):
        from alma_duplicate.ui.mosaic_visualization import archive_rows, queue_rows, position_chart, frequency_chart, spectral_overview
        from alma_duplicate.ui.mosaic_sky_preview import sky_preview

        page, view = page_selection()
        if view != 'matches':
            abort(400)
        try:
            current = read_run_page(report_id, page, 'matches')
        except IndexError:
            abort(404)
        if current is None:
            return unavailable_run(report_id)
        if not (current.get('mosaic') or current['document'].get('report_kind') == 'QUEUE_MOSAIC'):
            abort(404)
        lease = open_run_download(report_id, 'request')
        if lease is None:
            return unavailable_run(report_id)
        try:
            submitted = json.load(lease.stream)
        finally:
            lease.close()
        navigation_data = assessment_navigation(report_id)
        group = navigation_data['source_group'] or {}
        purpose = group.get(report_id, '').partition(' · ')[0]
        pages = [(report_id, current)]
        notices = []
        for sibling, label in group.items():
            if sibling != report_id and label.partition(' · ')[0] == purpose:
                data = read_run_page(sibling, 1, 'matches')
                if data:
                    pages.append((sibling, data))
                else:
                    notices.append(f'{label}: saved report unavailable.')
        notices.extend(f'{label}: assessment unavailable.' for label in navigation_data['failed_branches']
                       if label.partition(' · ')[0] == purpose)
        rows, navigation = [], []
        for key, data in pages:
            archive = data.get('mosaic')
            source = 'Archive' if archive else 'Queue'
            if data['document'].get('assessment_status') != 'COMPLETED':
                notices.append(f'{source}: assessment incomplete. Showing retained comparisons.')
            report_url = url_for('run_view', report_id=key, page=data['page'])
            for row in (archive_rows(data) if archive else queue_rows(data)):
                row['spectral_overview'] = spectral_overview(row['spectra'], row.get('spectral_setup'))
                row['position_chart'] = position_chart(row, submitted.get('mosaic_pointings') or {})
                row['sky_preview'] = sky_preview(row, submitted.get('mosaic_pointings') or {}, row['position_chart'])
                for spectrum_index, spectrum in enumerate(row['spectra']):
                    spectrum['chart'] = frequency_chart(spectrum)
                    if 'pair_index' in spectrum and (not archive or spectrum_index < 10):
                        spectrum['details_url'] = report_url + '#' + row['anchor'] + '-pair-' + str(spectrum['pair_index'])
                row['details_url'] = report_url + '#' + row['anchor']
                rows.append(row)
            navigation.append(dict(source=source, report_id=key, page=data['page'], pages=data['pages']))
        return render_template('mosaic_visualization.html', rows=rows, saved=True, navigation=navigation,
                               visualization_url=url_for('mosaic_visualization', report_id=report_id, page=page),
                               criterion_view=criterion_view, criterion_status=criterion_status,
                               criterion_explanation=criterion_explanation, display_number=display_number,
                               calculation_view=calculation_view, status_labels=STATUS_LABELS,
                               notices=notices, proposed=submitted.get('mosaic_pointings') or {},
                               target=submitted.get('request', {}).get('target_name'),
                               report_url=url_for('run_view', report_id=report_id, page=page))

    @app.get("/runs/<report_id>/visualization")
    def run_visualization(report_id):
        page, _ = page_selection()
        try:
            data = read_run_page(report_id, page, "matches")
        except IndexError:
            abort(404)
        if data is None:
            return unavailable_run(report_id)
        if data.get("mosaic") or data.get('queue_custom') or data.get('unified_queue'):
            abort(404)
        return render_visualization(data, report_id, True)

    @app.get("/runs/<report_id>/download/<kind>")
    def run_download(report_id, kind):
        if kind not in {"report", "inspection", "request"}:
            abort(404)
        download = open_run_download(report_id, kind)
        if download is None:
            return unavailable_run(report_id)
        response = Response(download, mimetype="application/json", headers={
            "Content-Disposition": f'attachment; filename="{kind}-{report_id}.json"',
            "Content-Length": str(download.size),
        })
        response.call_on_close(download.close)
        return response

    @app.get("/reports/<report_id>/download/<kind>")
    def report_download(report_id, kind):
        item = artifact(report_id)
        if kind not in {"report", "inspection"}:
            abort(404)
        data = item.raw if kind == "report" else item.inspection_bytes
        return Response(data, mimetype="application/json", headers={
            "Content-Disposition": f'attachment; filename="{kind}-{report_id}.json"',
        })

    @app.get("/assessment-progress/<token>")
    def assessment_progress(token):
        if re.fullmatch(r"[a-f0-9]{32}", token) is None:
            abort(404)
        state = progress.get(token)
        if state is None:
            abort(404)
        return state

    # The public controllers own their workflow, including legacy Mosaic POSTs.
    # Scientific validation, common form edits, storage and progress stay shared.
    @app.route("/proposed", methods=["GET", "POST"])
    def proposed():
        if request.method == "POST" and is_fixed_mosaic(request.form):
            return _mosaic_controller(legacy_post=True)
        return _single_controller()

    @app.route("/proposed/mosaic", methods=["GET", "POST"])
    def proposed_mosaic():
        return _mosaic_controller()

    def _form_state(*, mosaic=False):
        state = load_draft_form(app, 'MOSAIC' if mosaic else 'SINGLE')
        if state is None:
            values, rows = initial_form()
            if mosaic:
                values = initial_mosaic_values(values)
            state = ProposalFormState(values=values, rows=rows)
        state.owner = session.setdefault("mosaic_owner", token_hex(24))
        if mosaic and state.upload_token:
            state.values["mosaic_upload_token"] = state.upload_token
            state.upload_token, state.mosaic_preview, state.mosaic_preview_error = restore_mosaic_upload(
                state.values, mosaic_uploads, state.owner)
        return state

    def _read_post(state, *, require_mosaic=False):
        try:
            state.values, state.rows = read_form(request.form)
            if state.values.get("archive_connection", "AUTO") not in ARCHIVE_CONNECTIONS:
                raise ValueError("Invalid Archive connection selection")
        except ValueError as exc:
            abort(400, description=str(exc))
        if require_mosaic and not is_fixed_mosaic(state.values):
            abort(400, description="Mosaic form requires a fixed-target Mosaic request")
        state.upload_token, state.mosaic_preview, state.mosaic_preview_error = restore_mosaic_upload(
            state.values, mosaic_uploads, state.owner)
        apply_browser_source_policy(state.values)
        return state.values.get("action", "validate")

    def _download_request(state, action):
        if action == "download" and state.result.is_valid:
            return Response(report_json_text(state.document), mimetype="application/json",
                            headers={"Content-Disposition": 'attachment; filename="proposed-request.json"'})
        return None

    def _run_and_store(state, dispatch):
        """Shared progress and report transport; dispatch owns scientific execution."""
        token = request.headers.get("X-Assessment-Progress")
        if token and re.fullmatch(r"[a-f0-9]{32}", token) is None:
            abort(400)
        if token and not progress.begin(token):
            return Response("Assessment already submitted or server busy. Wait before trying again.", status=429), None
        report_url = None
        recorder = PerformanceRecorder() if app.config['ASSESSMENT_TIMINGS'] else None
        try:
            observer = (observe_progress(lambda event: progress.update(token, event))
                        if token else nullcontext())
            with (observer, recorder.record() if recorder else nullcontext(),
                  measure_stage('browser_assessment')):
                input_options = {}
                if app.config['REPORT_STORAGE'] == 'database':
                    from alma_duplicate.ui.input_snapshot import capture_input_snapshot
                    mosaic = is_fixed_mosaic(state.values)
                    upload = mosaic_uploads.get(state.owner, state.upload_token) if mosaic else None
                    if mosaic and (not upload or upload['input_sha256'] != state.mosaic_preview['input_sha256']):
                        raise ValueError('The OT upload expired or no longer matches its preview')
                    input_options = dict(input_snapshot=capture_input_snapshot(
                        state, workflow='MOSAIC' if mosaic else 'SINGLE'), upload=upload)
                runner = replace(configured, archive_connection=state.values.get("archive_connection", "AUTO"))
                if "QUEUE" in state.values["sources"]:
                    with measure_stage('queue_pin'):
                        runner = runner.pin_queue_for_submission(True)
                documents = [state.document]
                both = set(state.values["intents"]) == {"LINE", "CONTINUUM"}
                if both:
                    from alma_duplicate.ui.proposed import build_document
                    documents = [build_document(state.values | {"intents": [intent]}, state.rows)[0]
                                 for intent in ("LINE", "CONTINUUM")]
                dual_source = is_fixed_mosaic(state.values) and len(state.values["sources"]) == 2
                if dual_source:
                    documents = [doc | {"search_options": doc["search_options"] | {"sources": [source]}}
                                 for doc in documents for source in state.values["sources"]]
                def run_branch(document):
                    label = ({"LINE": "Spectral line", "CONTINUUM": "Continuum"}[
                        document["request"]["intents"][0]] + " · " +
                        " + ".join(document["search_options"]["sources"]))
                    try:
                        with measure_stage(label):
                            saved_document, assessment, extra_input = dispatch(runner, document)
                            if assessment.document is None:
                                raise ValueError("Assessment returned no report")
                    except (OSError, UnicodeError, ValueError, TypeError) as exc:
                        app.logger.warning("Assessment branch %s failed: %s", label, exc)
                        return label, None
                    return label, (saved_document | extra_input, assessment)

                if dual_source:
                    # Pair only the two sources for each purpose. Publish all
                    # branches in submitted order on the request thread.
                    results = []
                    with ThreadPoolExecutor(max_workers=1, thread_name_prefix='mosaic-source') as executor:
                        for first, second in zip(documents[::2], documents[1::2], strict=True):
                            sibling = executor.submit(copy_context().run, run_branch, second)
                            results.extend((run_branch(first), sibling.result()))
                else:
                    results = [run_branch(document) for document in documents]
                completed = [result for _, result in results if result is not None]
                failures = [label for label, result in results if result is None]
                successful_labels = [label for label, result in results if result is not None]
                if not completed:
                    return None, "Assessment could not be completed. No report was created. Check the configured sources and server log."
                if app.config['REPORT_STORAGE'] == 'database':
                    input_options.update(
                        source_labels=successful_labels if dual_source or failures else None,
                        failed_branches=failures, pair_purposes=both and not (dual_source or failures),
                    )
                else:
                    input_options['owner'] = session.setdefault('batch_owner', token_hex(24))
                with measure_stage('report_save'):
                    ids = runs.add_group(completed, **input_options)
                history = (ids + session.get("report_history", []))[:20]
                session["report_history"] = history
                partial = [group for group in session.get("partial_assessments", [])
                           if all(key in history for key in group["report_ids"])]
                if failures:
                    partial.insert(0, {"report_ids": ids, "branches": failures})
                session["partial_assessments"] = partial
                if dual_source or failures:
                    groups = session.get("mosaic_report_groups", [])
                    group = dict(zip(ids, successful_labels))
                    session["mosaic_report_groups"] = [group] + [g for g in groups if all(i in history for i in g)]
                elif both:
                    pairs = [pair for pair in session.get("purpose_report_pairs", [])
                             if all(item in history for item in pair)]
                    session["purpose_report_pairs"] = [ids] + pairs
                report_url = url_for("run_view", report_id=ids[0])
                return ({"report_url": report_url} if token else redirect(report_url, code=303)), None
        except (OSError, UnicodeError, ValueError, TypeError) as exc:
            app.logger.warning("Browser assessment failed: %s", exc)
            return None, "Assessment could not be completed. Check the configured sources and server log. No report was created."
        finally:
            if token:
                progress.finish(token, report_url=report_url)
            if recorder:
                from dataclasses import asdict
                app.logger.warning('Assessment timings %s', json.dumps({
                    'workflow': 'MOSAIC' if is_fixed_mosaic(state.values) else 'SINGLE',
                    'report_saved': report_url is not None,
                    'stages': [asdict(stage) for stage in recorder.stages],
                }))

    def _single_submission(state, action):
        state.document, state.result, state.issues = validate_form(
            state.values, state.rows, require_line_complete=action == "assess")
        if action == "assess":
            if state.values.get("target_kind") == "SUN":
                state.execution_error = "Solar observations are exempt from duplication checking under Appendix A. No assessment or source search was run."
            elif not assessment_supported(state.values):
                state.execution_error = "This observation type cannot be assessed in this browser version. Your inputs are retained. You can validate and export a valid request."
            elif not configured.enabled:
                state.execution_error = "Assessment sources are not configured. You can still validate and download the request."
            elif state.result.is_valid and state.result.can_search:
                response, state.execution_error = _run_and_store(
                    state, lambda runner, document: (document, runner.assess(document), {}))
                if response is not None:
                    return response
            else:
                state.execution_error = "Assessment was not run. Correct invalid inputs and supply the search information shown below."
        return _download_request(state, action)

    def _mosaic_submission(state, action):
        state.document, state.result, state.issues = validate_form(
            state.values, state.rows, require_line_complete=action == "assess")
        sources = state.values["sources"]
        source_ready = (("ARCHIVE" in sources and configured.live_archive) or
                        ("QUEUE" in sources and bool(configured.queue_csv or configured.managed_queue_root)))
        state.issues, points, state.mosaic_ready, state.execution_error = prepare_mosaic_validation(
            state.values, state.mosaic_preview, state.issues, state.result,
            live_archive=source_ready)
        if action == "assess":
            if not assessment_supported(state.values):
                state.execution_error = "This observation type cannot be assessed in this browser version. Your inputs are retained. You can validate and export a valid request."
            elif not source_ready:
                missing = []
                if "ARCHIVE" in sources and not configured.live_archive:
                    missing.append("Mosaic Archive assessment requires live Archive configuration.")
                if "QUEUE" in sources and not (configured.queue_csv or configured.managed_queue_root):
                    missing.append("Queue CSV is not configured.")
                state.execution_error = " ".join(missing) or "Select at least one data source."
            elif not configured.enabled:
                state.execution_error = "Assessment sources are not configured. You can still validate and download the request."
            elif state.result.is_valid and points is not None:
                def dispatch_mosaic(runner, document):
                    from alma_duplicate.ui.mosaic_line_input import is_mosaic_line, submitted_document
                    if document["search_options"]["sources"] == ["QUEUE"]:
                        queue_points = points | {"setup_id": state.values.get("setup_id", "").strip(),
                                                 "sensitivity_basis": "PER_POINTING"}
                        return document, runner.assess_queue_custom(document, queue_points), {"mosaic_pointings": queue_points}
                    if is_mosaic_line(document) and "line_input_contract" not in document["request"]:
                        document = submitted_document(document)
                    return document, runner.assess_mosaic(document, points), {"mosaic_pointings": points}

                response, state.execution_error = _run_and_store(state, dispatch_mosaic)
                if response is not None:
                    return response
            else:
                state.execution_error = state.execution_error or "Assessment was not run. Correct invalid inputs and supply the search information shown below."
        return _download_request(state, action)

    def _single_controller():
        state = _form_state()
        if request.method == "POST":
            action = _read_post(state)
            if action in {"validate", "download", "assess"}:
                response = _single_submission(state, action)
                if response is not None:
                    return response
            elif action == "preview-pointings":
                abort(400, description="OT preview requires a fixed Mosaic request")
            elif action == "remove-pointings":
                # Preserve old /proposed POST behavior for a stale upload token.
                remove_mosaic_upload(state.values, mosaic_uploads, state.owner, state.upload_token)
                state.mosaic_preview = None
                state.mosaic_preview_error = None
                state.edit_notice = "OT pointings removed."
            elif not apply_common_edit(state, action):
                abort(400)
        return _render_form(state, mosaic_entry=False)

    def _mosaic_controller(*, legacy_post=False):
        state = _form_state(mosaic=True)
        if request.method == "POST":
            action = _read_post(state, require_mosaic=not legacy_post)
            if action == "preview-pointings":
                try:
                    state.mosaic_preview = replace_mosaic_upload(
                        state.values, mosaic_uploads, state.owner, state.upload_token,
                        request.files.getlist("ot_pointings"))
                    state.mosaic_preview_error = None
                except (ValueError, UnicodeError) as exc:
                    state.mosaic_preview_error = str(exc)
            elif action == "remove-pointings":
                remove_mosaic_upload(state.values, mosaic_uploads, state.owner, state.upload_token)
                state.mosaic_preview = None
                state.mosaic_preview_error = None
                state.edit_notice = "OT pointings removed."
            elif action in {"validate", "download", "assess"}:
                response = _mosaic_submission(state, action)
                if response is not None:
                    return response
            elif not apply_common_edit(state, action):
                abort(400)
        # A legacy Mosaic POST must keep the /proposed action and template.
        return _render_form(state, mosaic_entry=not legacy_post)

    def _render_form(state, *, mosaic_entry):
        from alma_duplicate.ui.form_context import form_context
        return render_template("proposed_mosaic.html" if mosaic_entry else "proposed_single.html",
                               mosaic_entry=mosaic_entry, **form_context(state, configured))

    @app.post("/sky-preview")
    def sky_preview():
        values = {key: request.form.get(key, "") for key in
                  ("ra", "dec", "ra_format", "dec_format", "target_kind")}
        if values["target_kind"] != "FIXED":
            return {"errors": [{"field": "target_kind", "message": "Sky preview is available for fixed targets only."}]}, 422
        from alma_duplicate.request_validation import validate_preview_position
        position, issues = validate_preview_position({key: values[key] for key in
            ("ra", "dec", "ra_format", "dec_format")} | {"frame": "ICRS"})
        errors = [{"field": issue.path.rsplit(".", 1)[-1], "message": issue.message}
                  for issue in issues]
        if errors or position is None:
            return {"errors": errors or [{"field": "ra", "message": "Enter valid RA and Dec coordinates."}]}, 422
        return {"html": render_template("sky_preview.html", ra=position.ra_deg, dec=position.dec_deg)}

    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    @app.get("/")
    def index():
        return redirect(url_for("proposed"))

    from alma_duplicate.ui.separated_editor import separated_editor
    app.register_blueprint(separated_editor)

    return app
