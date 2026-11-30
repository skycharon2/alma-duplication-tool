"""Presentation indexes and page selection over unchanged report contexts."""

from copy import deepcopy
from alma_duplicate.report_summary import resolve_context_summary

from alma_duplicate.ui.report_view import (
    attention_groups, excluded_from_assessment, group_title, matching_contexts, member_groups,
    report_summary, source_overview,
)


def report_projection(document, inspection, *, compact=False):
    """Index exact recorded matches and identities, without deriving new verdicts."""
    matches = matching_contexts(document)
    groups = member_groups(matches)
    visible = [(index, context) for index, context in enumerate(document.get('context_evaluations', []))
               if not excluded_from_assessment(context)]
    all_groups = member_groups(visible)
    siblings = {(g['member'], c['target'], c['execution']): c['entries']
                for g in all_groups if g['source'] == 'ARCHIVE' and g['member']
                for c in g['children'] if c['target'] and c['execution']}
    for group in groups:
        for child in group['children']:
            matched = {index for index, _ in child['entries']}
            child['other_entries'] = [index for index, _ in siblings.get(
                (group['member'], child['target'], child['execution']), []) if index not in matched]
        group['entries'] = [index for index, _ in group['entries']]
        for child in group['children']:
            child['entries'] = [index for index, _ in child['entries']]
    metadata = {key: value for key, value in document.items() if key != 'context_evaluations'}
    if compact:
        # Per-row retrieval evidence is retained in the complete original download.
        metadata['sources'] = {
            name: {key: value for key, value in source.items()
                   if key not in {'rows', 'omitted_candidate_ids'}}
            for name, source in document['sources'].items()
        }
    # A small exact-context geometry index survives compact source metadata.
    # Duplicate bindings are ambiguous, even if their coordinates look alike.
    matched_ids = {context['context_id'] for _, context in matches}
    spatial = {}
    for source in document.get('sources', {}).values():
        for row in source.get('rows', []):
            key = row.get('context_id')
            if key in matched_ids:
                evidence = row.get('spatial_evidence') or {}
                spatial[key] = None if key in spatial else {
                    'reference': row.get('reference'), 'context_id': evidence.get('context_id'),
                    'center': evidence.get('center'), 'geometry': evidence.get('geometry'),
                }
    return {
        'spatial': spatial,
        'document': metadata, 'summary': report_summary(document),
        'source_overview': source_overview(document),
        'attention': attention_groups(document, inspection),
        'groups': groups, 'match_count': len(matches),
        'total': len(visible), 'visible_indices': [index for index, _ in visible],
    }


def report_page(projection, page, view, load_context):
    """Read only the contexts selected by a complete-Member or audit page."""
    if view not in {'matches', 'all'} or type(page) is not int or page < 1:
        raise ValueError('Invalid report page')
    groups = projection['groups']
    count = projection['total'] if view == 'all' else len(groups)
    pages = max(1, (count + 19) // 20)
    if page > pages:
        raise IndexError('Report page unavailable')
    start = (page - 1) * 20
    page_groups = deepcopy(groups[start:start + 20]) if view == 'matches' else []
    indices = (list(projection.get('visible_indices', range(count))[start:start + 20]) if view == 'all' else
               [index for group in page_groups for child in group['children'] for index in child['entries']])
    contexts = {index: resolve_context_summary(load_context(index), projection['document']) for index in indices}
    for group in page_groups:
        # Derive headings at read time so existing view indexes also benefit.
        group['title'] = group_title(group)
        for child in group['children']:
            child['entries'] = [(index, contexts[index]) for index in child['entries']]
            child['other_count'] = len(child.get('other_entries', []))
            child['other_entries'] = [(index, resolve_context_summary(load_context(index), projection['document']))
                                      for index in child.get('other_entries', [])[:20]]
    return {
        'document': projection['document'], 'summary': projection['summary'],
        'source_overview': projection['source_overview'], 'attention': projection['attention'],
        'spatial': {c['context_id']: projection.get('spatial', {}).get(c['context_id'])
                    for c in contexts.values()},
        'contexts': [contexts[index] for index in indices], 'context_indices': indices,
        'member_groups': page_groups, 'group_count': len(groups),
        'matched_contexts_by_source': {
            source: sum(len(group['entries']) for group in groups if group['source'] == source)
            for source in ('ARCHIVE', 'QUEUE')
        },
        'member_count': sum(g['member'] is not None for g in groups),
        'queue_count': sum(g['source'] == 'QUEUE' for g in groups),
        'ungrouped_count': sum(g['source'] != 'QUEUE' and g['member'] is None for g in groups),
        'result_view': view, 'visible_count': projection['total'] if view == 'all' else projection['match_count'],
        'match_count': projection['match_count'], 'page': page, 'pages': pages,
    }
