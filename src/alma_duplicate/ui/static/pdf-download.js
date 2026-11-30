(() => {
  const pending = new Set();

  function downloadName(response) {
    const disposition = response.headers.get('Content-Disposition') || '';
    const encoded = /filename\*=UTF-8''([^;]+)/i.exec(disposition);
    if (encoded) return decodeURIComponent(encoded[1]);
    const plain = /filename=(?:"([^"]+)"|([^;]+))/i.exec(disposition);
    return plain ? (plain[1] || plain[2]).trim() : 'duplication-assessment.pdf';
  }

  document.addEventListener('click', async event => {
    const link = event.target.closest('a[data-pdf-download]');
    if (!link || event.defaultPrevented || event.button !== 0 || event.ctrlKey ||
        event.metaKey || event.shiftKey || event.altKey) return;

    event.preventDefault();
    const url = link.href;
    if (pending.has(url)) return;
    pending.add(url);
    const status = link.nextElementSibling;
    link.setAttribute('aria-disabled', 'true');
    status.textContent = 'Generating PDF…';
    try {
      const response = await fetch(url, { credentials: 'same-origin' });
      if (!response.ok || !response.headers.get('Content-Type')?.startsWith('application/pdf')) {
        throw new Error('PDF unavailable');
      }
      const name = downloadName(response);
      const blobUrl = URL.createObjectURL(await response.blob());
      const save = document.createElement('a');
      save.href = blobUrl;
      save.download = name;
      document.body.append(save);
      save.click();
      save.remove();
      setTimeout(() => URL.revokeObjectURL(blobUrl), 60000);
      status.textContent = 'Download started.';
    } catch {
      status.textContent = 'PDF download failed. Try again.';
    } finally {
      pending.delete(url);
      link.removeAttribute('aria-disabled');
    }
  });
})();
