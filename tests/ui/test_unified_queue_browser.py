"""Browser dispatch retains all supported Queue geometries from one snapshot."""
import re
from unittest.mock import Mock

import pytest

from alma_duplicate.ui import create_app
from tests.integration.test_candidate_search import queue_rows
from tests.integration.test_queue_custom_science import candidate as custom
from tests.integration.test_queue_rectangle_science import candidate as rectangle
from tests.ui.test_queue_custom_mosaic import form, submit
from tests.unit.test_queue_csv_parser import _records, _render


MOSAIC_GEOMETRIES = {'CUSTOM_POINTING', 'RECTANGULAR_MOSAIC', 'SINGLE_FIELD'}


@pytest.mark.parametrize('managed', [False, True])
@pytest.mark.parametrize('sources', [['QUEUE'], ['ARCHIVE', 'QUEUE']])
def test_mosaic_help_matches_queue_geometry_reports(tmp_path, managed, sources):
    from bs4 import BeautifulSoup

    app = create_app(dict(TESTING=True, REPORT_DIRECTORY=None, LIVE_ARCHIVE=True,
        OFFLINE_ARCHIVE_REPLAY=None, MANAGED_QUEUE_ROOT=str(tmp_path) if managed else None,
        OFFLINE_QUEUE_CSV=None if managed else str(tmp_path / 'queue.csv')))
    try:
        response = app.test_client().post('/proposed/mosaic', data={
            'action': 'scope', 'geometry': 'MOSAIC', 'target_kind': 'FIXED', 'sources': sources,
        })
        assert response.status_code == 200
        page = BeautifulSoup(response.data, 'html.parser')
        assert bool(page.select_one('#queue-source-status')) == managed
        for panel in ('#queue-source-popover [data-queue-mosaic-scope]', '#scope-support',
                      '#rules-line', '#rules-continuum'):
            text = page.select_one(panel).get_text(' ', strip=True)
            for kind in MOSAIC_GEOMETRIES:
                assert kind.replace('_', ' ').title() in text, panel
            assert 'each supported array' in text
            assert 'Total Power (TP) data are excluded' in text
        scope = page.select_one('#scope-support').get_text()
        assert ('s_region' in scope) == ('ARCHIVE' in sources)
    finally:
        app.extensions['assessment_runs'].close()


@pytest.mark.parametrize('geometry', ['MOSAIC', 'SINGLE_POINTING'])
def test_mixed_queue_and_both_intents(tmp_path, monkeypatch, geometry):
    from alma_duplicate.ui.runs import QueueCsvClient
    rows = [dict(zip(r.raw_row.declared_columns, r.raw_row.raw_values))
            for parsed in (custom(), rectangle()) for r in parsed.row_inputs]
    parsed = queue_rows(*rows, {'Mosaic': ''})
    path = tmp_path / 'queue.csv'
    path.write_bytes(_render(_records()[:41] + [list(r.raw_values) for r in parsed.raw_rows]))
    loader = Mock(return_value=parsed)
    monkeypatch.setattr(QueueCsvClient, 'parse_bytes', loader)
    app = create_app(dict(TESTING=True, REPORT_DIRECTORY=None, OFFLINE_QUEUE_CSV=str(path),
        MANAGED_QUEUE_ROOT=None, OFFLINE_ARCHIVE_REPLAY=None, LIVE_ARCHIVE=False, LIVE_AQ=False))
    try:
        client = app.test_client()
        data = form(intents=('LINE', 'CONTINUUM'))
        if geometry == 'MOSAIC':
            response = submit(client, data)
        else:
            data['geometry'] = geometry
            data.update(dict(ra='150', dec='-30', action='assess'))
            response = client.post('/proposed', data=data)
        assert response.status_code == 303, response.text
        page = client.get(response.location)
        assert page.status_code == 200
        sibling = re.search(r'href="([^"]+)">Continuum</a>', page.text).group(1)
        for url in (response.location, sibling):
            report = client.get(url + '/download/report').json
            if geometry == 'SINGLE_POINTING':
                assert report['context_evaluations']
                report = report['queue_geometry_assessment']
                expected = {'CUSTOM', 'RECTANGLE'}
            else:
                from bs4 import BeautifulSoup
                summary = BeautifulSoup(client.get(url).data, 'html.parser').select_one('.matching-sources')
                assert 'Archive' not in summary.get_text(strip=True)
                expected = MOSAIC_GEOMETRIES
            assert set(report['geometry_reports']) == expected
            assert all(g['candidates'] for g in report['geometry_reports'].values())
            assert report['search_completeness'] == 'NOT_ESTABLISHED'
            assert client.get(url).status_code == 200
        loader.assert_called_once()
    finally:
        app.extensions['assessment_runs'].close()


def test_single_pointing_queue_geometry_failure_keeps_report_pages_available(tmp_path, monkeypatch):
    path = tmp_path / 'queue.csv'
    parsed = queue_rows({'Mosaic': ''})
    path.write_bytes(_render(_records()[:41] + [list(r.raw_values) for r in parsed.raw_rows]))
    monkeypatch.setattr('alma_duplicate.ui.queue_browser.assess_geometry',
                        Mock(side_effect=ValueError('Invalid Queue geometry evidence')))
    app = create_app(dict(TESTING=True, REPORT_DIRECTORY=None, OFFLINE_QUEUE_CSV=str(path),
        MANAGED_QUEUE_ROOT=None, OFFLINE_ARCHIVE_REPLAY=None, LIVE_ARCHIVE=False, LIVE_AQ=False))
    try:
        client = app.test_client()
        data = form()
        data['geometry'] = 'SINGLE_POINTING'
        data.update(dict(ra='150', dec='-30', action='assess'))
        response = client.post('/proposed', data=data)
        assert response.status_code == 303
        main = client.get(response.location)
        assert main.status_code == 200
        assert 'Queue geometry assessment unavailable: Invalid Queue geometry evidence' in main.text
        for query in ('', '?view=review'):
            queue = client.get(response.location + '/queue' + query)
            assert queue.status_code == 200
            assert 'Search incomplete.' in queue.text
            assert 'Queue geometry assessment failed: Invalid Queue geometry evidence' in queue.text
    finally:
        app.extensions['assessment_runs'].close()


def test_mosaic_keeps_queue_when_archive_not_configured(tmp_path):
    path = tmp_path / 'queue.csv'
    parsed = custom()
    path.write_bytes(_render(_records()[:41] + [list(r.raw_values) for r in parsed.raw_rows]))
    app = create_app(dict(TESTING=True, REPORT_DIRECTORY=None, OFFLINE_QUEUE_CSV=str(path),
        MANAGED_QUEUE_ROOT=None, OFFLINE_ARCHIVE_REPLAY=None, LIVE_ARCHIVE=False, LIVE_AQ=False))
    try:
        client = app.test_client()
        data = form()
        data.setlist('sources', ['ARCHIVE', 'QUEUE'])
        response = submit(client, data)
        assert response.status_code == 303
        report = client.get(response.location + '/download/report').json
        assert report['geometry_reports']['CUSTOM_POINTING']['candidates']
        page = client.get(response.location).text
        assert 'Incomplete assessment' in page and 'Continuum · ARCHIVE' in page
        assert 'Archive results unavailable or incomplete.' in page
        assert '0 matching Archive Members' not in page
    finally:
        app.extensions['assessment_runs'].close()


@pytest.mark.parametrize('legacy', [False, True])
def test_missing_aca_alone_does_not_create_a_review_candidate(tmp_path, legacy):
    import json
    from types import SimpleNamespace
    from alma_duplicate.ui.run_store import RunStore
    from alma_duplicate.ui.queue_saved_pages import read_queue_candidate

    candidates = []
    for index, main_truth in enumerate(('FALSE', 'UNKNOWN', 'TRUE')):
        candidate = dict(candidate_id=str(index),
            pointing_ownership={'unassessed_arrays': ['7M'], 'evaluated_arrays': ['12M']},
            science=dict(branches=[dict(branch='CONTINUUM',
                truth='TRUE' if main_truth == 'TRUE' else 'UNKNOWN')], variants=[
                dict(diameter_m=7, branches=[dict(branch='CONTINUUM', truth='UNKNOWN',
                    reasons=['CUSTOM_ARRAY_POINTINGS_UNAVAILABLE'])]),
                dict(diameter_m=12, branches=[dict(branch='CONTINUUM', truth=main_truth)]),
            ]))
        candidates.append(candidate)
    report = dict(schema_version='queue_mosaic_assessment_1', assessment_status='COMPLETED',
                  duplication_status='NO_SEARCH_WIDE_ABSENCE_CLAIM', proposed={'source_name': 'test'},
                  geometry_reports={'CUSTOM': {'candidates': candidates}})
    store = RunStore(directory=tmp_path)
    try:
        run_id = store.add({}, SimpleNamespace(document=report, status='COMPLETED'))
        index_path = store.directory / run_id / 'view.json'
        projection = json.loads(index_path.read_bytes())
        index = projection['queue_index']
        assert any(entry.get('compressed') for entry in index['entries'])
        if legacy:
            candidate_path = index_path.with_name('queue-candidates.jsonl')
            with candidate_path.open('rb') as stream:
                decoded = [read_queue_candidate(stream, entry) for entry in index['entries']]
            with candidate_path.open('wb') as stream:
                for entry, candidate in zip(index['entries'], decoded, strict=True):
                    payload = json.dumps(candidate).encode()
                    entry.update(offset=stream.tell(), length=len(payload))
                    entry.pop('compressed', None)
                    stream.write(payload + b'\n')
            header = index['header']
            del header['aca_coverage_only_filtered']
            header['candidate_counts']['review'] += 1
            header['candidate_counts_by_intent']['CONTINUUM']['review'] += 1
            index['entries'][0]['bucket'] = 'review'
            index_path.write_text(json.dumps(projection))
        before = index_path.read_bytes()
        review = store.queue_page(run_id, 1, 'review')
        expected_counts = {'matching': 1, 'review': 1, 'not_met': 0}
        assert review['document']['candidate_counts'] == expected_counts
        assert store.overview(run_id)['queue_geometry_counts'] == expected_counts
        assert review['document']['candidate_counts_by_intent']['CONTINUUM']['review'] == 1
        assert review['document']['geometry_reports']['CUSTOM']['candidates'] == [candidates[1]]
        matching = store.queue_page(run_id, 1, 'matching')
        assert matching['document']['geometry_reports']['CUSTOM']['candidates'] == [candidates[2]]
        assert index_path.read_bytes() == before
    finally:
        store.close()


def test_snapshot_error_is_cached():
    from alma_duplicate.ui.queue_browser import memoized_loader
    loader = Mock(side_effect=OSError('unavailable snapshot'))
    pinned = memoized_loader(loader)
    for _ in range(2):
        with pytest.raises(OSError, match='unavailable snapshot'):
            pinned()
    loader.assert_called_once_with()


def test_queue_report_reads_only_matching_page(tmp_path, monkeypatch):
    import json
    from pathlib import Path
    from types import SimpleNamespace
    from alma_duplicate.ui.run_store import RunStore
    store = RunStore(directory=tmp_path)
    candidates = [dict(candidate_id=str(i), science={'branches': [{'truth': truth}]})
                  for i, truth in enumerate(['TRUE'] * 45 + ['UNKNOWN'] * 30 + ['FALSE'] * 25)]
    document = dict(schema_version='queue_mosaic_assessment_1', assessment_status='COMPLETED',
                    duplication_status='NO_SEARCH_WIDE_ABSENCE_CLAIM', proposed={'source_name': 'test'},
                    geometry_reports={'CUSTOM_POINTING': {'candidates': candidates}})
    try:
        run_id = store.add({}, SimpleNamespace(document=document, status='COMPLETED'))
        original = Path.read_bytes
        def bounded(path):
            assert path.name != 'report.json', 'Report views must not read the full scientific report'
            return original(path)
        monkeypatch.setattr(Path, 'read_bytes', bounded)
        for page, expected in [(1, 20), (2, 20), (3, 5)]:
            result = store.page(run_id, page)
            shown = result['document']['geometry_reports']['CUSTOM_POINTING']['candidates']
            assert len(shown) == expected
            assert all(c['science']['branches'][0]['truth'] == 'TRUE' for c in shown)
            assert result['visible_count'] == 45
            assert result['pages'] == 3
        review = store.queue_page(run_id, 1, 'review')
        assert review['visible_count'] == 30
        assert review['document']['candidate_counts'] == {'matching': 45, 'review': 30, 'not_met': 25}
        projection = json.loads(next(store.directory.glob('*/view.json')).read_text())
        assert 'candidates' not in str(projection['document'])
    finally:
        store.close()


def test_legacy_scope_diagnostics_superseded_only_after_geometry_completion():
    from alma_duplicate.ui.report_view import attention_groups, report_summary
    context = dict(context_id='row-1', reference={'source': 'QUEUE'},
        criteria=[dict(details=[['queue_geometry', 'CUSTOM_POINTING']])],
        branches=[dict(branch='CONTINUUM', status='INDETERMINATE')])
    document = dict(context_evaluations=[context], request={},
                    queue_geometry_assessment={'assessment_status': 'COMPLETED'})
    inspection = {'gap_occurrences': [dict(context_id='row-1',
        code='QUEUE_GEOMETRY_UNSUPPORTED', category='SCOPE_UNSUPPORTED')]}
    assert attention_groups(document, inspection) == []
    assert report_summary(document)['total'] == 0
    document['queue_geometry_assessment']['assessment_status'] = 'SOURCES_UNAVAILABLE'
    assert attention_groups(document, inspection)
    assert report_summary(document)['total'] == 1


def test_queue_inventory_counts_rows():
    from bs4 import BeautifulSoup
    from flask import render_template
    from alma_duplicate.ui.queue_browser import report_header

    scope = 'OUTSIDE_SINGLE_TO_MOSAIC_SCOPE'
    document = dict(report_kind='QUEUE_SINGLE_TO_MOSAIC', inventory={'source_rows': [
        {'limitations': ['TP_COVERAGE_NOT_MODELLED', 'SPECTRAL_SCAN_NOT_EXPANDED']},
        {'limitations': ['TP_COVERAGE_NOT_MODELLED', 'GALACTIC_OFFSET_MODEL_NOT_OT_VALIDATED']},
        {'geometry_kind': 'SINGLE_FIELD', 'limitations': [scope, scope]},
        {'geometry_kind': 'UNSPECIFIED_WITH_OFFSET', 'limitations': [scope]},
    ]})
    header = report_header(document)
    assert 'source_rows' not in header['inventory']
    assert header['inventory']['limitation_row_counts'][scope] == 2
    app = create_app(dict(TESTING=True, REPORT_DIRECTORY=None))
    try:
        with app.test_request_context():
            def inventory_text():
                html = render_template('_queue_geometry_results.html', geometry_report=header, report_id='test')
                summary = BeautifulSoup(html, 'html.parser').find('summary', string='Candidate inventory and limitations')
                return summary.parent.get_text(' ', strip=True)

            rendered = inventory_text()
            html = render_template('_queue_geometry_results.html', geometry_report=header, report_id='test')
            link = BeautifulSoup(html, 'html.parser').find('a', string=lambda label:
                label and 'including Single Field results' in label)
            assert link['href'] == '/runs/test?view=all#candidates'
            assert 'TP_COVERAGE_NOT_MODELLED: 2 source rows' in rendered
            assert '2 source rows listed below' in rendered
            assert 'Single field (1 source row)' in rendered
            assert 'Single field with offsets (blank Mosaic cell) (1 source row)' in rendered
            assert 'Geometry could not be classified for comparison' not in rendered
            assert 'GALACTIC_OFFSET_MODEL_NOT_OT_VALIDATED' not in rendered
            assert 'Galactic offset model' not in rendered
            assert '1 source row with a spectral scan' in rendered
            assert scope not in rendered
            del header['inventory']['outside_scope_by_geometry']
            assert '2 source rows listed below' in inventory_text()
            assert 'Single field (1 source row)' not in inventory_text()
            header['inventory']['limitation_row_counts'] = {}
            assert 'No source-row limitations recorded' in inventory_text()
            del header['inventory']['limitation_row_counts']
            header['inventory']['unevaluated_rows'] = 1
            assert 'Download the full report' in inventory_text()
            assert 'No source-row limitations recorded' not in inventory_text()
    finally:
        app.extensions['assessment_runs'].close()


def test_single_field_label_in_matching_list_and_details():
    from bs4 import BeautifulSoup
    from flask import render_template_string
    from alma_duplicate.ui.queue_browser import presentation

    candidate = dict(candidate_id='single', science=dict(branches=[], variants=[]))
    entry, = presentation({'geometry_reports': {'SINGLE_FIELD': {'candidates': [candidate]}}})
    app = create_app(dict(TESTING=True, REPORT_DIRECTORY=None))
    try:
        with app.test_request_context():
            html = render_template_string(
                "{% from '_queue_matching.html' import rows, details with context %}"
                "{{ rows(entries) }}{{ details(entries) }}", entries=[entry],
            )
            soup = BeautifulSoup(html, 'html.parser')
            assert soup.small.get_text(strip=True) == 'Single field'
            assert soup.select_one('.member-project').get_text(strip=True) == 'Queue CSV · Single field'
    finally:
        app.extensions['assessment_runs'].close()


def test_queue_matches_pager_preserves_queue_route_and_request_settings():
    from types import SimpleNamespace
    from bs4 import BeautifulSoup
    from tests.ui.test_visualization import serialized, report
    from tests.ui.test_queue_geometry_visualization import sample
    from tests.ui.test_runs import config

    document = serialized(report())
    geometry = sample()['document']
    candidates = geometry['geometry_reports']['RECTANGLE']['candidates']
    template = candidates.pop()
    candidates.extend(dict(template, candidate_id=str(i)) for i in range(21))
    geometry.update(assessment_status='COMPLETED', inventory={})
    document['queue_geometry_assessment'] = geometry
    app = create_app(config())
    store = app.extensions['assessment_runs']
    try:
        run = store.add({'request': {'target_name': 'Known target', 'geometry': 'SINGLE_POINTING'}},
                        SimpleNamespace(document=document, status='COMPLETED'))
        client = app.test_client()
        first = client.get(f'/runs/{run}/queue')
        assert first.status_code == 200
        page = BeautifulSoup(first.data, 'html.parser')
        assert page.select_one('#target-observation-name').get_text(strip=True) == 'Known target'
        next_url = page.select_one('nav[aria-label="QUEUE result pages"] a')['href']
        second = client.get(next_url)
        assert second.status_code == 200
        page = BeautifulSoup(second.data, 'html.parser')
        assert page.select_one('#queue-20')
        assert page.select_one('#target-observation-name').get_text(strip=True) == 'Known target'
        previous_url = page.select_one('nav[aria-label="QUEUE result pages"] a')['href']
        assert BeautifulSoup(client.get(previous_url).data, 'html.parser').select_one('#queue-0')
    finally:
        store.close()


def test_mosaic_explore_uses_only_bound_queue_beams():
    from copy import deepcopy
    from alma_duplicate.ui.mosaic_visualization import queue_rows
    from tests.ui.test_queue_geometry_visualization import sample

    page = sample()
    original = page['document']['geometry_reports'].pop('RECTANGLE')
    for kind in ('SINGLE_FIELD', 'CUSTOM_POINTING', 'RECTANGULAR_MOSAIC'):
        report = deepcopy(original)
        candidate = report['candidates'][0]
        beam = candidate['position']['beam_variants'][0]
        candidate['candidate_id'] = beam['coverage']['candidate_id'] = kind
        beam['counts'] = {'INSIDE': 1}
        page['document']['geometry_reports'][kind] = report
    rows = list(queue_rows(page))
    assert len(rows) == 3
    for row in rows:
        assert row['geometry'] == row['candidate']
        assert row['array'] == '12 m'
        assert row['inside'] == 1 and len(row['beams']) == 2
    beam['coverage']['candidate_id'] = 'another candidate'
    last = list(queue_rows(page))[-1]
    assert last['inside'] is None and not last['beams']
