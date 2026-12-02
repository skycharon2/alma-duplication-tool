"""Render the saved assessment's standalone print HTML using a private browser profile."""
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory


class PDFUnavailable(RuntimeError):
    pass


def render_pdf(html):
    executable = next((path for name in ('google-chrome', 'chromium', 'chromium-browser',
                       '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
                       if (path := shutil.which(name))), None)
    if executable is None:
        raise PDFUnavailable('PDF downloads require Google Chrome or Chromium on the report server.')
    with TemporaryDirectory(prefix='alma-report-') as directory:
        root = Path(directory)
        source = root / 'assessment.html'
        output = root / 'assessment.pdf'
        source.write_text(html, encoding='utf-8')
        for name in ('visualization_view.js', 'visualization.js'):
            shutil.copyfile(Path(__file__).with_name('static') / name, root / name)
        try:
            subprocess.run([
                executable, '--headless', '--disable-background-networking', '--no-first-run',
                '--no-default-browser-check', '--no-pdf-header-footer',
                f'--user-data-dir={root / "profile"}', f'--print-to-pdf={output}',
                source.as_uri(),
            ], check=True, timeout=90, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            data = output.read_bytes()
        except (OSError, subprocess.SubprocessError) as exc:
            raise PDFUnavailable('The report server could not render this PDF. Please retry.') from exc
        if not data.startswith(b'%PDF-'):
            raise PDFUnavailable('The report server returned an incomplete PDF. Please retry.')
        return data
