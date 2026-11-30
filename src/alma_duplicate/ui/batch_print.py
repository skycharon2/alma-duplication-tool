"""Project an owner-scoped batch manifest and its saved child assessments for print."""
import json

from alma_duplicate.ui.print_report import ScientificPrintProjection, candidate_tables


def project_child(child, runs):
    if child['state'] != 'COMPLETED':
        return dict(status={'PENDING': 'Waiting', 'RUNNING': 'Running', 'FAILED': 'Assessment failed'}.get(
            child['state'], 'Assessment unavailable'), note=child.get('error'))
    availability = child['availability']
    try:
        documents = {}
        for kind in ('report', 'inspection'):
            if availability != 'AVAILABLE':
                break
            lease = runs.open_download(child['run_id'], kind)
            if lease is None:
                availability = runs.unavailable_reason(child['run_id']) or 'UNREADABLE'
                break
            try:
                documents[kind] = json.load(lease.stream)
            finally:
                lease.close()
        if availability != 'AVAILABLE':
            return dict(status={'EXPIRED': 'Report expired', 'EVICTED': 'Report evicted',
                                'UNREADABLE': 'Report unreadable'}.get(availability, 'Report unavailable'))
        projection = ScientificPrintProjection.from_saved(documents['report'], documents['inspection'],
                                                         include_figures=False)
        count = next(c for c in projection.summary['counts'] if c['intent'] == child['purpose'])
        tables = candidate_tables(projection.groups)
    except (OSError, ValueError, KeyError, TypeError, StopIteration):
        return dict(status='Report unreadable')

    notes = [s['name'] + ' · ' + ('Some filters could not be evaluated' if s['label'] == 'Retrieved'
                                  else s['label']) for s in projection.sources if s['attention']]
    incomplete = any(s['label'] != 'Retrieved' for s in projection.sources)
    geometry = documents['report'].get('queue_geometry_assessment') or {}
    if geometry.get('error'):
        notes.append('Queue geometry assessment unavailable')
    if count['review'] or count['unreported'] or projection.geometry_counts.get('review'):
        notes.append('Some comparisons remain unresolved')
    return dict(matches=count['met'], geometry=projection.geometry_counts.get('matching'), incomplete=incomplete,
                note='. '.join(notes), tables=tables)
