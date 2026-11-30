"""Paginate the batch index against Chrome's actual PDF destinations."""
from io import BytesIO

from pypdf import PdfReader, PdfWriter
from pypdf.generic import Fit

from alma_duplicate.ui.pdf_download import PDFUnavailable, render_pdf


def indexed_pdf(batch, render_html):
    labels = {}
    for _ in range(4):
        reader = PdfReader(BytesIO(render_pdf(render_html(labels))))
        destinations = {str(key).removeprefix('/'): dest for key, dest in reader.named_destinations.items()}
        pages = {key: 1 + reader.get_destination_page_number(dest) for key, dest in destinations.items()}
        if pages == labels:
            break
        labels = pages
    else:
        raise PDFUnavailable('The batch contents could not be paginated consistently.')

    writer = PdfWriter(clone_from=reader)

    def bookmark(title, key, parent=None):
        if key not in destinations:
            raise PDFUnavailable('A batch index destination is missing from the rendered report.')
        return writer.add_outline_item(title, pages[key] - 1, parent=parent,
                                       fit=Fit.fit_horizontally(destinations[key].top))

    bookmark('Contents', 'contents')
    for number, item in enumerate(batch['sources'], 1):
        target = None
        for child in item['reports']:
            suffix = f"{number}-{child['purpose']}"
            summary = 'result-' + suffix
            if target is None:
                target = bookmark(item['source']['name'], summary)
            purpose = 'Spectral line' if child['purpose'] == 'LINE' else 'Continuum'
            branch = bookmark(purpose, summary, target)
            bookmark('Results', summary, branch)
            result = child['result']
            if result.get('tables'):
                bookmark('Candidate comparisons', 'details-' + suffix, branch)
                if 'end-' + suffix not in pages:
                    raise PDFUnavailable('The final candidate page could not be located.')
            for index, fig in enumerate(result.get('figures', []), 1):
                bookmark(fig['source'].title() + ' figures', f'plate-{suffix}-{index}', branch)
    writer.page_mode = '/UseOutlines'
    output = BytesIO()
    writer.write(output)
    return output.getvalue()
