"""Read-only scientific summary of one complete saved single-pointing report."""
from dataclasses import dataclass, field

from alma_duplicate.ui.queue_browser import presentation, report_header, result_bucket
from alma_duplicate.ui.queue_spectral_display import continuum_windows
from alma_duplicate.ui.report_pages import report_projection
from alma_duplicate.ui.report_view import context_identity, criterion_status, criterion_view
from alma_duplicate.ui.visualization import visualization_data


def supported(document):
    proposal = (document.get('request') or {}).get('normalized') or {}
    return proposal.get('geometry') == 'SINGLE_POINTING' and proposal.get('target_kind') == 'FIXED'


def scientific_operands(records):
    result = []
    for record in records:
        if record['criterion_id'] == 'LINE-FDM':
            continue
        view = criterion_view(record)
        derived = {f['key']: f for f in view['derived']}
        # Position often stores the actual operands only in the derived quantities.
        facts = [derived[k] for k in ('separation_deg', 'candidate_radius_deg', 'sky_frequency_ghz',
                                      'theta_plan_arcsec', 'theta_archive_arcsec', 'theta_queue_arcsec')
                 if k in derived]
        result.append(dict(label=view['label'], proposed=view['proposed'], candidate=view['candidate'],
                           facts=facts, status=criterion_status(record)))
    return result


def comparison_rows(scope, request_criteria, spw, diameter):
    for branch in scope.get('branches', []):
        intent, status = branch['branch'], branch['status']
        records = scope.get('criteria', [])
        if intent == 'CONTINUUM':
            records = [r for r in request_criteria if r['criterion_id'] == 'CONT-SETUP'] + records
        pairs = scope.get('line_pairs', []) if intent == 'LINE' else []
        if pairs:
            records = [r for r in records if not r['criterion_id'].startswith('CONT-')
                       and not all(r in p.get('criteria', []) for p in pairs)]
        if diameter is None:
            position = next((r for r in scope.get('criteria', []) if r.get('criterion_id') == 'POS-SINGLE'), {})
            diameter = dict(position.get('derived') or []).get('antenna_diameter_m')
        yield dict(intent=intent, status=status, diameter=diameter, spw=spw,
                   window=None, reasons=branch.get('reasons', []),
                   evidence=scientific_operands(records) if status == 'CRITERIA_MET' else [])
        for pair in pairs:
            if status == 'CRITERIA_NOT_MET' or pair.get('status') == 'CRITERIA_NOT_MET':
                continue
            ref = (pair.get('attempt') or {}).get('reference') or pair.get('reference') or {}
            token = (ref.get('candidate_association') or {}).get('spw_token')
            yield dict(intent=intent, status=pair.get('status') or pair.get('truth'), diameter=diameter,
                       spw=token if token is not None else ref.get('spw_number'),
                       window=ref.get('proposed_window_id'), reasons=pair.get('reasons', []),
                       evidence=scientific_operands(pair.get('criteria', [])))


def comparison_figures(document, context, index, spatial):
    data = dict(document=document, contexts=[context], context_indices=[index], spatial=spatial)
    page = 1
    while True:
        visual = visualization_data(data, page)
        for row in visual['rows']:
            if not (row['spatial']['available'] or row['spectral']['available']):
                continue
            if row['source'] == 'QUEUE' and row['intent'] == 'CONTINUUM' and row['spectral']['available']:
                variants = context.get('beam_variants') or [context]
                scope = variants[row['beam_variant'] or 0]
                row['spectral']['coverage'] = continuum_windows(scope.get('criteria', []))
            # Only chart operands enter the embedded plot, not the full criterion audit.
            row.pop('criteria', None)
            setup = visual['spectral_setups'].get(row.get('spectral_setup_id'))
            yield row, visual['origin'], setup
        if page == visual['plot_pages']:
            return
        page += 1


def group_matched_objects(entries):
    """List each recorded target name once per project and data source."""
    objects = {}
    for source, project, target, identifier, intent in entries:
        name = target if target not in ('Not recorded', 'Queue candidate') else None
        project = None if project == 'Not recorded' else project
        key = (source, project, name, None if name and project else identifier)
        if key not in objects:
            objects[key] = dict(source=source, project=project, target=name or identifier,
                                intents=[])
        if intent not in objects[key]['intents']:
            objects[key]['intents'].append(intent)
    return list(objects.values())


@dataclass
class ScientificPrintProjection:
    summary: dict
    sources: list
    attention: list
    groups: list = field(default_factory=list)
    figures: list = field(default_factory=list)
    geometry_counts: dict = field(default_factory=dict)

    def matched_objects(self):
        def entries():
            for group in self.groups:
                for candidate in group['candidates']:
                    identity = candidate['identity']
                    project = identity.get('Project')
                    if not project and len(group['projects']) == 1:
                        project = group['projects'][0]
                    for branch in candidate['branches']:
                        if branch.get('status') == 'CRITERIA_MET' or (
                            not branch.get('status') and branch.get('truth') == 'TRUE'
                        ):
                            yield (group['source'].title(), project, identity.get('Target'),
                                   group.get('member') or candidate['id'], branch['branch'])
        return group_matched_objects(entries())

    @classmethod
    def from_saved(cls, document, inspection, *, include_figures=True):
        index = report_projection(document, inspection)
        result = cls(index['summary'], index['source_overview'], index['attention'])
        by_source = {}
        candidate_number = 0
        for group in index['groups']:
            candidates = []
            for i in group['entries']:
                candidate_number += 1
                context = document['context_evaluations'][i]
                identity = dict(context_identity(context))
                rows = []
                for scope in context.get('beam_variants') or [context]:
                    rows.extend(comparison_rows(scope, document.get('request_criteria', []),
                                                identity.get('SPW'), scope.get('diameter_m')))
                candidates.append(dict(id=context['context_id'], identity=identity, rows=rows,
                                       branches=context.get('branches', [])))
                if include_figures:
                    figure = by_source.setdefault(group['source'], dict(source=group['source'], rows=[],
                                                                         spectral_setups={}))
                    if len(figure['rows']) < 8:
                        for row, origin, setup in comparison_figures(document, context, i, index['spatial']):
                            row['display_number'] = candidate_number
                            figure['rows'].append(row)
                            figure['origin'] = origin
                            if setup:
                                figure['spectral_setups'][row['spectral_setup_id']] = setup
                            if len(figure['rows']) == 8:
                                break
            result.groups.append(dict(title=group['label'], source=group['source'], member=group['member'],
                                      projects=group['projects'], candidates=candidates))

        result.figures = [figure for figure in by_source.values() if figure['rows']]
        geometry = document.get('queue_geometry_assessment') or {}
        if geometry and not geometry.get('error'):
            result.geometry_counts = report_header(geometry)['candidate_counts']
        for entry in presentation(geometry):
            candidate = entry['candidate']
            ownership = candidate.get('pointing_ownership') or {}
            if result_bucket(candidate) != 'matching':
                continue
            science = candidate.get('science') or {}
            rows = []
            for scope in science.get('variants', []):
                rows.extend(comparison_rows(scope, [], None, scope.get('diameter_m')))
            identity = {'Target': entry['target'], 'Geometry': entry['kind']}
            for key in ('evaluated_arrays', 'unassessed_arrays'):
                if ownership.get(key):
                    identity[key.replace('_', ' ')] = ownership[key]
            result.groups.append(dict(title=candidate['candidate_id'], source='QUEUE',
                projects=[entry['project']], candidates=[dict(id=candidate['candidate_id'],
                    identity=identity, rows=rows, branches=science.get('branches', []))]))
        return result


def candidate_tables(groups):
    """Build small side-by-side tables; a column always belongs to one saved scope."""
    tables = []
    number = 0
    for group in groups:
        executions = {}
        for candidate in group['candidates']:
            number += 1
            identity = candidate['identity']
            target, execution = identity.get('Target'), identity.get('ASDM')
            key = (target, execution, None if execution and target else number)
            columns = executions.setdefault(key, [])
            for row in candidate['rows'] or candidate['branches']:
                cells = {}
                for item in row.get('evidence', []):
                    label = item['label']
                    facts = item['facts']
                    if item['candidate'] or item['proposed'] or not facts:
                        cells[label] = (item['proposed'], item['candidate'], item['status'])
                    for fact in facts:
                        quantity = {'value': fact['value'], 'unit': fact['unit']}
                        if any(q and q.get('value') == quantity['value'] and q.get('unit') == quantity['unit']
                               for q in (item['proposed'], item['candidate'])):
                            continue
                        cells[fact['label']] = (None, quantity, item['status'])
                columns.append(dict(number=number, row=row, cells=cells,
                                    unassessed=identity.get('unassessed arrays') or []))
        for (target, execution, _), columns in executions.items():
            for offset in range(0, len(columns), 4):
                subset = columns[offset:offset + 4]
                metrics = []
                for label in dict.fromkeys(key for column in subset for key in column['cells']):
                    cells = [column['cells'].get(label) for column in subset]
                    proposals = [cell[0] for cell in cells if cell]
                    common = proposals[0] if all(q == proposals[0] for q in proposals) else None
                    metrics.append(dict(label=label, proposed=common, cells=cells))
                tables.append(dict(source=group['source'], projects=group['projects'],
                                   member=group.get('member'), target=target, execution=execution,
                                   queue_id=group['title'] if group['source'] == 'QUEUE' else None,
                                   columns=subset, metrics=metrics))
    return tables
