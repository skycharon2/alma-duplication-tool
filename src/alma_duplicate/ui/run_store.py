"""Private temporary disk storage for browser runs and indexed report pages."""

from collections import OrderedDict
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from functools import partial
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
from threading import Lock
import time
from uuid import uuid4
import zlib

from alma_duplicate.performance import measure_stage
from alma_duplicate.progress import emit_progress
from alma_duplicate.reporting import report_json_chunks
from alma_duplicate.report_inspection import inspect_report
from alma_duplicate.ui.report_pages import report_page, report_projection
from alma_duplicate.ui.mosaic_report_view import mosaic_report_projection, MOSAIC_REPORT_SCHEMAS
from alma_duplicate.ui.mosaic_report_pages import mosaic_report_page
from alma_duplicate.ui.queue_custom_report import (
    SCHEMA as QUEUE_CUSTOM_SCHEMA, projection as queue_custom_projection, report_page as queue_custom_page,
)
from alma_duplicate.ui.queue_saved_pages import read_queue_candidate

DEFAULT_DISK_BYTES = 1024 * 1024 * 1024
DEFAULT_MAX_AGE = 24 * 60 * 60
MAX_REMOVAL_NOTICES = 1024


def _indexed_report_blocks(document, offsets):
    """Write the publication JSON once, recording UTF-8 context byte ranges.

    Only the root object and its context array are framed here. The standard
    encoder handles every value, including escaped strings and nested objects.
    Indentation matches report_json_chunks exactly; offsets exclude separators.
    """
    encoder = json.JSONEncoder(indent=2, ensure_ascii=False, allow_nan=False)
    position = 0

    def emit(chunks):
        nonlocal position
        for block in _utf8_blocks(chunks):
            position += len(block)
            yield block

    def emit_value(value, indent):
        nonlocal position
        # Reindent batched bytes rather than visiting every encoder token twice.
        # JSON strings contain escaped newlines, so literal LF is formatting only.
        for block in _utf8_blocks(encoder.iterencode(value)):
            block = block.replace(b'\n', b'\n' + indent)
            position += len(block)
            yield block

    yield from emit(['{'])
    for index, (key, value) in enumerate(document.items()):
        yield from emit([',\n' if index else '\n', '  ', encoder.encode(key), ': '])
        if (key == 'context_evaluations' or (key == 'candidates' and
                document.get('schema_version') in MOSAIC_REPORT_SCHEMAS | {QUEUE_CUSTOM_SCHEMA})) and value:
            yield from emit(['[\n    '])
            for context_index, context in enumerate(value):
                if context_index:
                    yield from emit([',\n    '])
                start = position
                yield from emit_value(context, b'    ')
                offsets.append((start, position - start))
            yield from emit(['\n  ]'])
        else:
            yield from emit_value(value, b'  ')
    yield from emit(['\n}\n' if document else '}\n'])


def _utf8_blocks(chunks):
    """Batch encoder tokens; bound each block to 64 Ki characters (256 KiB)."""
    limit = 64 * 1024
    pending, length = [], 0
    for text in chunks:
        for start in range(0, len(text), limit):
            part = text[start:start + limit]
            if length + len(part) > limit:
                yield ''.join(pending).encode('utf-8')
                pending, length = [], 0
            pending.append(part)
            length += len(part)
    if pending:
        yield ''.join(pending).encode('utf-8')


@dataclass(frozen=True)
class StoredRun:
    directory: Path
    status: str
    sha256: str
    byte_size: int
    expires_at: float
    downloads: dict
    owner: str | None = None


class DownloadLease:
    """Keep an already-open file valid until streaming completes or is closed."""

    def __init__(self, stream, size, release):
        self.stream, self.size, self._release = stream, size, release
        self._closed = False

    def __iter__(self):
        try:
            while chunk := self.stream.read(64 * 1024):
                yield chunk
        finally:
            self.close()

    def close(self):
        if not self._closed:
            self._closed = True
            try:
                self.stream.close()
            finally:
                self._release()


class RetentionCapacityError(ValueError):
    """A report cannot be published within configured retention limits."""


class RunStore:
    """Publish complete immutable runs; retain only small descriptors in memory.

    Pages seek to indexed contexts. Downloads stream original files. Expiry is
    enforced on access; pruning deletes expired files on subsequent requests.
    In-flight downloads keep a lease, so eviction never truncates their files.
    This is one local process, not an authenticated persistent report service.
    """

    def __init__(self, max_runs=40, max_bytes=DEFAULT_DISK_BYTES, *,
                 max_age=DEFAULT_MAX_AGE, directory=None, clock=time.monotonic,
                 max_batches=20, max_batch_bytes=1_000_000):
        if any(type(v) is not int or v < 1 for v in (max_runs, max_bytes, max_age)):
            raise ValueError('Run retention limits must be positive integers')
        self._max_runs, self._max_bytes, self.max_age = max_runs, max_bytes, max_age
        self._clock = clock
        self._temporary = TemporaryDirectory(prefix='alma-ui-runs-', dir=directory)
        self.directory = Path(self._temporary.name)
        self._runs, self._retired, self._leases = OrderedDict(), {}, {}
        self._protected = set()
        self._session_id = uuid4().hex
        self._removal_notices = OrderedDict()
        self._size, self._closed = 0, False
        self._lock = Lock()
        self._write_lock = Lock()
        from alma_duplicate.ui.batch_store import BatchStore
        self.batches = BatchStore(self, max_batches=max_batches, max_bytes=max_batch_bytes, clock=clock)

    def _remove(self, item):
        shutil.rmtree(item.directory)
        self._size -= item.byte_size

    def _retire(self, run_id, reason):
        item = self._runs.pop(run_id)
        self._protected.discard(run_id)
        self._removal_notices[run_id] = reason
        while len(self._removal_notices) > MAX_REMOVAL_NOTICES:
            self._removal_notices.popitem(last=False)
        if self._leases.get(run_id):
            self._retired[run_id] = item
        else:
            self._remove(item)

    def _prune_locked(self):
        now = self._clock()
        for run_id, item in list(self._runs.items()):
            if now >= item.expires_at:
                self._retire(run_id, 'EXPIRED')

    def unavailable_reason(self, run_id):
        """Explain known removals without guessing why an unknown ID is absent."""
        with self._lock:
            self._prune_locked()
            if run_id in self._runs:
                return None
            if run_id in self._removal_notices:
                return self._removal_notices[run_id]
            if (re.fullmatch(r'[a-f0-9]{32}\.[a-f0-9]{32}', run_id)
                    and run_id.split('.')[0] != self._session_id):
                return 'OTHER_SESSION'
            return 'UNKNOWN'

    def retention_budget(self):
        """Detached process-wide capacity diagnostics, without report identities."""
        with self._lock:
            self._prune_locked()
            return dict(max_runs=self._max_runs, retained_runs=len(self._runs),
                        max_bytes=self._max_bytes, used_bytes=self._size,
                        protected_runs=len(self._protected),
                        protected_bytes=sum(self._runs[k].byte_size for k in self._protected),
                        retired_download_bytes=sum(r.byte_size for r in self._retired.values()))

    def prune(self):
        with self._lock:
            if not self._closed:
                self._prune_locked()
        self.batches.prune()

    def close(self):
        # Never acquire the batch lock while holding a run lock: batch reads
        # consult run availability in the opposite direction.
        self.batches.close()
        with self._write_lock, self._lock:
            if self._closed:
                return
            self._closed = True
            for run_id in list(self._runs):
                self._retire(run_id, 'CLOSED')
            if not self._leases:
                self._temporary.cleanup()

    def add(self, request_document, result, *, protect=False):
        return self.add_group([(request_document, result)], protect=protect)[0]

    def add_group(self, assessments, *, protect=False, owner=None):
        """Stage all reports, then publish them under one retention decision.

        Protected publications cannot be capacity victims before their fixed
        expiry. Protection is installed atomically, and never prolongs expiry.
        """
        assessments = list(assessments)
        if not assessments or len(assessments) > self._max_runs:
            raise RetentionCapacityError("Report group exceeds the run retention limit")
        emit_progress("storage_wait")
        with self._write_lock:
            with self._lock:
                if self._closed:
                    raise ValueError("Run store is closed")
            staged = []
            total_size = 0
            try:
                for request_document, result in assessments:
                    entry = self._stage(request_document, result, self._max_bytes - total_size)
                    staged.append(entry)
                    total_size += entry[1].byte_size
                with self._lock:
                    self._prune_locked()
                    victims = []
                    projected_size = self._size + total_size
                    remaining = len(self._runs) + len(staged)
                    for old_id, old in self._runs.items():
                        if remaining <= self._max_runs and projected_size <= self._max_bytes:
                            break
                        if old_id in self._protected:
                            continue
                        victims.append(old_id)
                        remaining -= 1
                        if not self._leases.get(old_id):
                            projected_size -= old.byte_size
                    if projected_size > self._max_bytes or remaining > self._max_runs:
                        raise RetentionCapacityError("Report retention capacity is occupied by protected reports or active downloads")
                    # Rename every staged directory before publishing any entry.
                    for index, (run_id, item) in enumerate(staged):
                        target = self.directory / run_id
                        item.directory.rename(target)
                        staged[index] = (run_id, replace(item, directory=target))
                    for old_id in victims:
                        self._retire(old_id, "EVICTED")
                    expires_at = self._clock() + self.max_age
                    for run_id, item in staged:
                        self._runs[run_id] = replace(item, expires_at=expires_at, owner=owner)
                        self._size += item.byte_size
                        if protect:
                            self._protected.add(run_id)
                return [run_id for run_id, _ in staged]
            finally:
                for run_id, item in staged:
                    if run_id not in self._runs and item.directory.exists():
                        shutil.rmtree(item.directory)

    def _stage(self, request_document, result, byte_budget):
        if result.document is None:
            raise ValueError('An assessment without a report cannot be retained')
        document = result.document
        emit_progress('inspection')
        with measure_stage("inspection"):
            unified_queue = document.get('schema_version') == 'queue_mosaic_assessment_1'
            mosaic = document.get("schema_version") in MOSAIC_REPORT_SCHEMAS
            queue_custom = document.get('schema_version') == QUEUE_CUSTOM_SCHEMA
            inspection = ({'schema_version': 'queue_custom_browser_inspection_1',
                           'assessment_status': document['assessment_status'],
                           'absence_interpretation': document['duplication_status']}
                          if queue_custom or unified_queue else {"schema_version": "mosaic_browser_inspection_1",
                           "assessment_status": document["assessment_status"],
                           "absence_interpretation": document["absence_interpretation"]}
                          if mosaic else inspect_report(document, inspection_version='3'))
        for context in document.get('context_evaluations', []):
            for field in ('reference', 'criteria', 'branches', 'line_pairs'):
                if field not in context:
                    raise ValueError(f'Missing context field: {field}')
        run_id = self._session_id + '.' + uuid4().hex
        staging = self.directory / ('.pending-' + run_id)
        staging.mkdir(mode=0o700)
        size = 0
        emit_progress('storage', 0, unit='bytes')

        def write(name, blocks):
            nonlocal size
            digest, length = hashlib.sha256(), 0
            with (staging / name).open('xb') as stream:
                os.chmod(stream.name, 0o600)
                for raw in blocks:
                    size += len(raw)
                    if size > byte_budget:
                        raise RetentionCapacityError("Report exceeds this application's disk retention limit")
                    stream.write(raw)
                    emit_progress("storage", size, unit="bytes")
                    digest.update(raw)
                    length += len(raw)
            return length, digest.hexdigest()

        try:
            downloads = {}
            offsets = []
            with measure_stage('write_report'):
                downloads['report'] = write('report.json', _indexed_report_blocks(document, offsets))
            for kind, data in [('inspection', inspection), ('request', request_document)]:
                with measure_stage('write_' + kind):
                    downloads[kind] = write(kind + '.json', _utf8_blocks(report_json_chunks(data)))
            geometry = document if unified_queue else document.get('queue_geometry_assessment')
            queue_index = None
            if geometry is not None:
                from alma_duplicate.ui.queue_browser import presentation, result_bucket, report_header
                queue_index = dict(header=report_header(geometry), entries=[])
                def candidate_blocks():
                    offset = 0
                    for entry in presentation(geometry):
                        raw = json.dumps(entry['candidate'], ensure_ascii=False, allow_nan=False).encode('utf-8')
                        compressed = zlib.compress(raw, level=1)
                        payload = compressed if len(compressed) < len(raw) else raw
                        location = dict(kind=entry['kind'], bucket=result_bucket(entry['candidate']),
                                        offset=offset, length=len(payload))
                        if payload is compressed:
                            location['compressed'] = True
                        queue_index['entries'].append(location)
                        yield payload + b'\n'
                        offset += len(payload) + 1
                write('queue-candidates.jsonl', candidate_blocks())
            with measure_stage("view_projection"):
                projection = (dict(unified_queue=True, document={'generated_at': document.get('generated_at')},
                                   summary={'target': document['proposed']['source_name']}) if unified_queue else
                              queue_custom_projection(document) if queue_custom else
                              mosaic_report_projection(document) if mosaic
                              else report_projection(dict(document, queue_geometry_assessment=queue_index['header'])
                                   if queue_index is not None else document, inspection, compact=True))
            if mosaic or unified_queue:
                generated_at = document.get('generated_at') or datetime.now(timezone.utc).isoformat()
                projection['document']['generated_at'] = generated_at
                if unified_queue:
                    queue_index['header']['generated_at'] = generated_at
            if queue_index is not None:
                projection['queue_index'] = queue_index
            projection['offsets'] = offsets
            with measure_stage('write_view'):
                write('view.json', _utf8_blocks(report_json_chunks(projection)))
            return run_id, StoredRun(staging, str(result.status), downloads['report'][1], size,
                                     self._clock() + self.max_age, downloads)
        except BaseException:
            if staging.exists():
                shutil.rmtree(staging)
            raise

    def page(self, run_id, page=1, view='matches'):
        with self._lock:
            self._prune_locked()
            item = self._runs.get(run_id)
            if item is None:
                return None
            projection = json.loads((item.directory / 'view.json').read_bytes())
            if projection.get('unified_queue'):
                return self._queue_page(item, projection, page, view)
            if projection.get("mosaic") or projection.get('queue_custom'):
                with (item.directory / 'report.json').open('rb') as stream:
                    def candidate(index):
                        offset, length = projection['offsets'][index]
                        stream.seek(offset)
                        return json.loads(stream.read(length))
                    data = (queue_custom_page if projection.get('queue_custom') else mosaic_report_page)(
                        projection, page, view, candidate)
                data.update(run=item, retention_hours=self.max_age / 3600,
                            remaining_minutes=max(0, math.ceil((item.expires_at - self._clock()) / 60)))
                return data
            if view not in {'matches', 'all'}:
                raise IndexError('Unknown single-pointing report view')
            with (item.directory / 'report.json').open('rb') as stream:
                def context(index):
                    offset, length = projection['offsets'][index]
                    stream.seek(offset)
                    return json.loads(stream.read(length))
                data = report_page(projection, page, view, context)
            if 'queue_index' in projection:
                data['document']['queue_geometry_assessment'] = self._queue_page(item, projection, 1, 'matches')['document']
            data.update(item=item, run=item, disk_backed=True, retention_hours=self.max_age / 3600,
                        remaining_minutes=max(0, math.ceil((item.expires_at - self._clock()) / 60)))
            return data

    def _queue_page(self, item, projection, page, view):
        from alma_duplicate.ui.queue_saved_pages import queue_saved_page
        with (item.directory / 'queue-candidates.jsonl').open('rb') as stream:
            data = queue_saved_page(projection, page, view, partial(read_queue_candidate, stream))
        data.update(run=item, retention_hours=self.max_age / 3600)
        return data

    def queue_page(self, run_id, page=1, view='matches'):
        with self._lock:
            self._prune_locked()
            item = self._runs.get(run_id)
            if item is None:
                return None
            projection = json.loads((item.directory / 'view.json').read_bytes())
            if 'queue_index' not in projection:
                return None
            return self._queue_page(item, projection, page, view)

    def overview(self, run_id):
        """Read saved summary facts, applying current display rules to legacy indexes."""
        with self._lock:
            self._prune_locked()
            item = self._runs.get(run_id)
            if item is None:
                return None
            projection = json.loads((item.directory / 'view.json').read_bytes())
            index = projection.get('queue_index')
            if index is None:
                counts = dict(matching=0, review=0, not_met=0)
            elif index['header'].get('aca_coverage_only_filtered'):
                counts = index['header']['candidate_counts']
            else:
                from alma_duplicate.ui.queue_saved_pages import queue_saved_index
                with (item.directory / 'queue-candidates.jsonl').open('rb') as stream:
                    header, _ = queue_saved_index(index, partial(read_queue_candidate, stream))
                    counts = header['candidate_counts']
            return dict(summary=projection.get('summary', {}),
                        sources=projection.get('source_overview', []),
                        queue_geometry_counts=counts)

    def summaries(self, run_ids):
        """List only explicitly supplied browser links, without loading contexts."""
        with self._lock:
            self._prune_locked()
            result = []
            for run_id in dict.fromkeys(run_ids):
                item = self._runs.get(run_id)
                if item is None:
                    continue
                projection = json.loads((item.directory / 'view.json').read_bytes())
                result.append({'id': run_id, 'target': projection['summary']['target'],
                               'generated_at': projection['document'].get('generated_at'),
                               'status': item.status})
            return result

    def owned_by(self, run_id, owner):
        with self._lock:
            item = self._runs.get(run_id)
            return bool(owner and item and item.owner == owner)

    def open_download(self, run_id, kind):
        if kind not in {'report', 'inspection', 'request'}:
            raise ValueError('Unknown download kind')
        with self._lock:
            self._prune_locked()
            item = self._runs.get(run_id)
            if item is None:
                return None
            stream = (item.directory / (kind + '.json')).open('rb')
            self._leases[run_id] = self._leases.get(run_id, 0) + 1

        def release():
            with self._lock:
                self._leases[run_id] -= 1
                if not self._leases[run_id]:
                    del self._leases[run_id]
                    if run_id in self._retired:
                        self._remove(self._retired.pop(run_id))
                if self._closed and not self._leases:
                    self._temporary.cleanup()

        return DownloadLease(stream, item.downloads[kind][0], release)
