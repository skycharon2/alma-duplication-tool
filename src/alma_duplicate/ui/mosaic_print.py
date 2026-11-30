"""Paper presentation of the saved pages for a single Mosaic science intent."""
from alma_duplicate.ui.mosaic_visualization import archive_rows, position_chart, queue_rows, spectral_overview
from alma_duplicate.ui.print_report import scientific_operands
from alma_duplicate.ui.queue_browser import presentation


def comparison_metrics(records):
    return [item for item in scientific_operands(records)
            if item['proposed'] or item['candidate']]


def queue_matches(page):
    """Retain recorded configuration matches even when older records lack variant detail."""
    detailed = set()
    for row in queue_rows(page):
        detailed.add((row['candidate'], row['intent']))
        yield row
    for entry in presentation(page['document']):
        candidate = entry['candidate']
        for branch in candidate.get('science', {}).get('branches', []):
            key = (candidate['candidate_id'], branch['branch'])
            if branch.get('truth') == 'TRUE' and key not in detailed:
                yield dict(source='Queue', candidate=key[0], intent=key[1], target=entry['target'],
                           project=entry['project'], pointing_ownership=candidate.get('pointing_ownership'),
                           criteria=[], spectra=[], array='', context_id=None, inside=None, total=None,
                           configuration_only=True)


def mosaic_section(first, load_page, pointings):
    archive = bool(first.get('mosaic'))
    document = first['document']
    if archive:
        buckets = first['mosaic_overview']['candidate_buckets']
        counts = (buckets['MATCH'], buckets['NOT_MET'], buckets['NEEDS_REVIEW'], buckets['UNAVAILABLE'])
    else:
        buckets = document['candidate_counts']
        counts = (buckets['matching'], buckets['not_met'], buckets['review'], None)
    rows, figures = [], []
    complete = document.get('assessment_status') == 'COMPLETED'
    for number in range(1, first['pages'] + 1):
        page = first if number == 1 else load_page(number)
        if page is None:
            complete = False
            continue
        for row in (archive_rows(page) if archive else queue_matches(page)):
            row['metrics'] = comparison_metrics(row['criteria'])
            for spectrum in row['spectra']:
                spectrum['metrics'] = comparison_metrics([record for record in spectrum.get('criteria', [])
                                                          if record not in row['criteria']])
            rows.append(row)
            if len(figures) < 2 and not row.get('configuration_only'):
                figures.append(dict(number=len(rows), row=row, chart=position_chart(row, pointings),
                                    overview=spectral_overview(row['spectra'], row.get('spectral_setup'))))
    return dict(source='Archive' if archive else 'Queue', complete=complete, counts=counts,
                unit='Member / target candidates' if archive else 'Configurations', rows=rows, figures=figures)
