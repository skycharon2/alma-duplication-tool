/* Only refresh the Queue status and its details. Never submit the observation. */
(() => {
  const panel = document.getElementById('queue-feedback');
  if (!panel) return;

  function enableRetry() {
    const button = panel.querySelector('[data-queue-retry]');
    if (!button) return;
    button.hidden = false;
    button.addEventListener('click', async () => {
      if (button.disabled) return;
      const message = panel.querySelector('[data-queue-message]');
      button.disabled = true;
      button.textContent = 'Downloading…';
      message.textContent = 'Checking the official Queue CSV…';
      try {
        const response = await fetch(button.dataset.queueRetry, {
          method: 'POST', mode: 'same-origin', redirect: 'error',
          headers: {'X-Queue-Token': button.dataset.token}
        });
        if (!response.ok) {
          const errors = {
            403: 'Session expired. Save your inputs before reloading the page.',
            409: 'Another download is running. Try again shortly.',
            429: 'Please wait 10 seconds before retrying.',
            503: 'Could not activate the download. Check Queue details or contact the operator.'
          };
          message.textContent = errors[response.status] || 'The server could not check the Queue. Try again later.';
          return;
        }
        const fragment = document.createElement('template');
        fragment.innerHTML = await response.text();
        if (!fragment.content.querySelector('#queue-source-status')) throw new Error('Missing Queue status');
        panel.replaceChildren(fragment.content);
        enableRetry();
        panel.querySelector('[tabindex="-1"], [data-queue-retry]')?.focus({preventScroll: true});
      } catch {
        message.textContent = 'Could not reach the server. Check your connection and try again.';
      } finally {
        button.disabled = false;
        button.textContent = 'Retry download';
      }
    });
  }
  enableRetry();
})();
