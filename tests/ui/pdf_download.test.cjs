const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

test('a failed download can be retried once while pending and preserves the UTF-8 filename', async () => {
  let click, finish, saved, calls = 0;
  const status = {};
  const link = {
    href: '/runs/1/print?download=pdf', nextElementSibling: status,
    setAttribute(key, value) { this[key] = value; },
    removeAttribute(key) { delete this[key]; },
  };
  const event = {target: {closest: () => link}, button: 0, preventDefault() {}};
  const document = {
    addEventListener(type, handler) { click = handler; },
    body: {append() {}},
    createElement() { return {click() { saved = this.download; }, remove() {}}; },
  };
  vm.runInNewContext(fs.readFileSync('src/alma_duplicate/ui/static/pdf-download.js', 'utf8'), {
    document, URL, setTimeout() {},
    fetch() {
      calls++;
      return new Promise(resolve => { finish = resolve; });
    },
  });
  const first = click(event);
  finish({ok: false});
  await first;
  assert.match(status.textContent, /failed/);
  const retry = click(event);
  await click(event);
  assert.equal(calls, 2);
  assert.equal(link['aria-disabled'], 'true');
  assert.equal(status.textContent, 'Generating PDF…');
  finish({ok: true, headers: new Headers({
    'Content-Type': 'application/pdf',
    'Content-Disposition': "attachment; filename=target.pdf; filename*=UTF-8''%CE%A9%2B1.pdf",
  }), blob: async () => new Blob(['%PDF-test'])});
  await retry;
  assert.equal(saved, 'Ω+1.pdf');
  assert.equal(link['aria-disabled'], undefined);
  assert.equal(status.textContent, 'Download started.');
});
