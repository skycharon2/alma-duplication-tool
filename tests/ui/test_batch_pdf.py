from io import BytesIO

from pypdf import PdfReader, PdfWriter

from alma_duplicate.ui import batch_pdf


def test_final_page_numbers_and_nested_bookmarks_follow_rendered_destinations(monkeypatch):
    renders = []

    def render(labels):
        renders.append(labels)
        writer = PdfWriter()
        for _ in range(4):
            writer.add_blank_page(width=595, height=842)
        for anchor, page in [('contents', 0), ('result-1-LINE', 0), ('details-1-LINE', 1),
                             ('end-1-LINE', 2), ('plate-1-LINE-1', 3)]:
            writer.add_named_destination(anchor, page)
        out = BytesIO()
        writer.write(out)
        return out.getvalue()

    monkeypatch.setattr(batch_pdf, 'render_pdf', render)
    child = dict(purpose='LINE', result=dict(tables=[{}], figures=[dict(source='ARCHIVE')]))
    batch = dict(sources=[dict(source=dict(name='Target α'), reports=[child])])
    reader = PdfReader(BytesIO(batch_pdf.indexed_pdf(batch, lambda labels: labels)))
    assert renders == [{}, {'contents': 1, 'result-1-LINE': 1, 'details-1-LINE': 2,
                            'end-1-LINE': 3, 'plate-1-LINE-1': 4}]
    contents, target, children = reader.outline
    assert [contents.title, target.title, children[0].title] == ['Contents', 'Target α', 'Spectral line']
    assert [(item.title, reader.get_destination_page_number(item)) for item in children[1]] == [
        ('Results', 0), ('Candidate comparisons', 1), ('Archive figures', 3)]
