from copy import deepcopy

import pytest
import requests

from alma_duplicate.ui import create_app
from alma_duplicate.ui.print_report import ScientificPrintProjection
from tests.ui.test_calculation_view import case, report, serialized
from tests.ui.test_runs import config, line_form


def test_all_group_pages_and_line_pairs_survive_without_changing_report():
    document = serialized(case(count=22)[1])
    before = deepcopy(document)
    result = ScientificPrintProjection.from_saved(document, {})
    assert [c['id'] for g in result.groups for c in g['candidates']] == [
        c['context_id'] for c in document['context_evaluations']]
    assert result.summary['counts'][0]['met'] == 22
    assert len(result.figures) == 1
    assert [r['candidate_number'] for r in result.figures[0]['rows']] == list(range(1, 9))
    assert document == before
    document = serialized(report())
    context = document['context_evaluations'][0]
    context['line_pairs'] *= 33
    result = ScientificPrintProjection.from_saved(document, {})
    rows = result.groups[0]['candidates'][0]['rows']
    assert len([r for r in rows if r['window'] == 'line-0']) == 33


def test_owner_prints_complete_saved_run_offline(monkeypatch):
    app = create_app(config(LIVE_AQ=False))
    client = app.test_client()
    form = line_form()
    form.setlist('sources', ['ARCHIVE', 'QUEUE'])
    form.setlist('target_name', ['星系 Ω <script>test</script>'])
    url = client.post('/proposed', data=form).location
    before = client.get(url + '/download/report').data
    monkeypatch.setattr(requests.sessions.Session, 'request', lambda *a, **kw: pytest.fail('source access'))
    assert url + '/print' in client.get(url).text
    response = client.get(url + '/print?page=99')
    assert response.status_code == 200
    for value in ('Duplication Assessment', '星系 Ω &lt;script&gt;', 'CRITERIA_MET',
                  'Archive', 'Queue', '<svg', 'SPW 0', 'line-0'):
        assert value in response.text
    assert client.get(url + '/download/report').data == before
    assert app.test_client().get(url + '/print').status_code == 404
    app.extensions['assessment_runs'].close()


def test_unassessed_array_and_incomplete_source_remain_visible(tmp_path):
    import json

    document = serialized(report())
    document['sources']['ARCHIVE']['status'] = 'INCOMPLETE'
    positive = dict(branch='LINE', truth='TRUE', status='CRITERIA_MET')
    unknown = dict(branch='LINE', truth='UNKNOWN', status='INDETERMINATE',
                   reasons=['CUSTOM_ARRAY_POINTINGS_UNAVAILABLE'])
    document['queue_geometry_assessment'] = dict(assessment_status='COMPLETED', geometry_reports={
        'CUSTOM': dict(candidates=[dict(candidate_id='custom-23', group={'target_name': 'Test'},
            pointing_ownership={'evaluated_arrays': ['12M'], 'unassessed_arrays': ['7M']},
            science={'branches': [positive], 'variants': [
                dict(diameter_m=12, branches=[positive]), dict(diameter_m=7, branches=[unknown])]})])})
    directory = tmp_path / 'example'
    directory.mkdir()
    (directory / 'report.json').write_text(json.dumps(document))
    client = create_app(config(REPORT_DIRECTORY=tmp_path)).test_client()
    response = client.get('/reports/1/print')
    assert response.status_code == 200
    for phrase in ('Search or evidence is incomplete', 'custom-23', '12 m', '7 m', 'INDETERMINATE',
                   'Custom array pointings unavailable', 'Unassessed: 7M'):
        assert phrase in response.text


def test_download_uses_selected_run_and_checks_owner_before_render(monkeypatch):
    from alma_duplicate.ui import app as web

    app = create_app(config(LIVE_AQ=False))
    client = app.test_client()
    rendered = []

    def capture(html):
        rendered.append(html)
        return b'%PDF-test'

    monkeypatch.setattr(web, 'render_pdf', capture)
    for target in ('First target', 'Second target'):
        form = line_form()
        form.setlist('target_name', [target])
        url = client.post('/proposed', data=form).location
        link = url + '/print?download=pdf'
        assert link in client.get(url).text
        assert app.test_client().get(link).status_code == 404
        assert len(rendered) == (0 if target == 'First target' else 1)
        response = client.get(link)
        assert response.status_code == 200
        assert response.mimetype == 'application/pdf'
        assert response.data == b'%PDF-test'
        assert response.headers['Content-Disposition'].startswith('attachment;')
        assert '-duplication-assessment.pdf' in response.headers['Content-Disposition']
        for section in ('Assessment overview', 'Proposed observation', 'Duplication candidates',
                        'Scientific visualizations', '<svg'):
            assert section in rendered[-1]
        for omitted in ('Scientific limitations', 'Snapshot SHA-256', 'Saved report v',
                        'Input SHA-256', 'The assessment reflects the recorded'):
            assert omitted not in rendered[-1]
        assert 'Recorded result' in rendered[-1] and 'SPW 0' in rendered[-1]
        for internal in ('FDM', 'TDM', 'DIRECT_DECLARATION', 'correlator mode', 'purpose LINE'):
            assert internal not in rendered[-1]
        assert target in rendered[-1] and '<style>' in rendered[-1]
    assert 'First target' not in rendered[-1]
    app.extensions['assessment_runs'].close()


def test_candidate_tables_keep_every_window_and_array_separate():
    from alma_duplicate.ui.print_report import candidate_tables

    document = serialized(report())
    context = document['context_evaluations'][0]
    pair = context['line_pairs'][0]
    variants = []
    for diameter in (7, 12):
        variant = deepcopy(context)
        variant['diameter_m'] = diameter
        variant['line_pairs'] = [deepcopy(pair) for _ in range(5)]
        for i, item in enumerate(variant['line_pairs']):
            item['attempt']['reference']['proposed_window_id'] = f'window-{i}'
        variants.append(variant)
    context['beam_variants'] = variants
    projection = ScientificPrintProjection.from_saved(document, {}, include_figures=False)
    tables = candidate_tables(projection.groups)
    columns = [c for table in tables for c in table['columns'] if c['row']['window']]
    assert all(len(t['columns']) <= 4 for t in tables)
    assert [(c['row']['diameter'], c['row']['window']) for c in columns] == [
        (diameter, f'window-{i}') for diameter in (7, 12) for i in range(5)]


def test_print_translates_saved_continuum_settings(tmp_path):
    import json

    document = serialized(case()[1])
    proposal = document['request']['raw']
    proposal['continuum_setup_declaration'] = 'AT_LEAST_TWO_USABLE_WINDOWS_GT_1_8_GHZ'
    directory = tmp_path / 'continuum'
    directory.mkdir()
    (directory / 'report.json').write_text(json.dumps(document))
    html = create_app(config(REPORT_DIRECTORY=tmp_path)).test_client().get('/reports/1/print').text
    for label in ('230 GHz (sky frequency)', 'Continuum RMS sensitivity',
                  '0.1 mJy/beam', 'At least two usable windows wider than 1.8 GHz'):
        assert label in html
    for internal in ('DIRECT_DECLARATION', 'AGGREGATE', 'reference frame unspecified', 'frame UNKNOWN', 'scope SETUP'):
        assert internal not in html


def test_print_axes_for_coincident_markers_and_multiple_windows():
    from alma_duplicate.ui.print_report import figure_axes

    row = dict(bands=[], spatial=dict(available=True, offset=[0, 0], outline=None),
               spectral=dict(available=True, kind='representative', proposed=230, candidate=230))
    axes = figure_axes([row])
    assert axes['sky']['limit'] > 0 and 0 in axes['sky']['ticks']
    assert axes['frequency']['low'] < 230 < axes['frequency']['high']
    row['bands'] = [
        dict(spw=1, low=222.0, high=223.5), dict(spw=2, low=250.0, high=251.5)]
    axes = figure_axes([row])
    assert axes['frequency']['low'] <= 222 < 251.5 <= axes['frequency']['high']
    assert all(a < b for a, b in zip(axes['frequency']['ticks'], axes['frequency']['ticks'][1:]))
