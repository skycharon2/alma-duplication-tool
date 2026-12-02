// The catalogue is the server-parsed source list, including rows with valid positions
// whose other fields still need attention.
const batchAladinModule = new URL('vendor/aladin-lite/3.8.2/aladin.js', document.currentScript.src).href;
customElements.define('batch-sky-preview', class extends HTMLElement {
  connectedCallback() {
    const figure = this.querySelector('figure');
    if (!figure || this.initialized) return;
    this.initialized = true;
    const plot = figure.querySelector('svg');
    const caption = figure.querySelector('p');
    const reset = figure.querySelector('button');
    const targets = Array.from(this.querySelectorAll('tr[data-ra]'), row => ({
      row, ra: Number(row.dataset.ra), dec: Number(row.dataset.dec),
      line: row.dataset.line, label: row.querySelector('th').textContent.trim()
    }));
    if (!targets.length) return;
    const rowCount = this.querySelectorAll('tbody tr').length;

    const holder = document.createElement('div');
    holder.className = 'batch-survey';
    holder.setAttribute('aria-label', 'DSS sky image with target centres');
    plot.before(holder);
    const status = document.createElement('p');
    status.className = 'field-note';
    status.setAttribute('role', 'status');
    figure.append(status);
    const retry = document.createElement('button');
    retry.type = 'button';
    retry.className = 'button';
    retry.textContent = 'Retry sky image';
    retry.hidden = true;
    figure.append(retry);

    let viewer, ready = false, current;
    function updateView() {
      figure.classList.toggle('show-survey', ready);
      if (ready) {
        viewer.setProjection(current ? 'SIN' : 'AIT');
        viewer.gotoRaDec(current ? current.ra : 180, current ? current.dec : 0);
        viewer.setFoV(current ? 0.5 : 360);
      }
    }
    async function loadSurvey() {
      retry.hidden = true;
      status.textContent = 'Loading DSS sky image…';
      try {
        const A = await window.AlmaSkyRuntime.load(batchAladinModule);
        if (!this.isConnected) return;
        if (!viewer) {
          viewer = A.aladin(holder, {target: targets[0].ra + ' ' + targets[0].dec,
            cooFrame: 'ICRS', survey: window.AlmaSkyRuntime.surveys.dss, fov: 0.5,
            showReticle: false, showCooLocation: false, showProjectionControl: false, showFullscreenControl: true});
          const catalog = A.catalog({name:'Uploaded targets', color:'#32f4c7', shape:'cross', sourceSize:12});
          viewer.addCatalog(catalog);
          catalog.addSources(targets.map(t => A.source(t.ra, t.dec, {line:t.line})));
        }
        await window.AlmaSkyRuntime.loadReferenceImagery(viewer);
        if (!this.isConnected) return;
        ready = true;
        status.textContent = 'DSS Color · cyan crosses mark uploaded targets.';
        updateView();
      } catch {
        if (!this.isConnected) return;
        status.textContent = 'DSS imagery unavailable. Showing target coordinates.';
        retry.hidden = false;
      }
    }
    const load = loadSurvey.bind(this);
    retry.addEventListener('click', load);
    const rad = Math.PI / 180;
    function draw(tag, attrs, value) {
      const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
      for (const [key, val] of Object.entries(attrs)) node.setAttribute(key, val);
      if (value !== undefined) node.textContent = value;
      plot.append(node);
      return node;
    }
    function render(selected) {
      current = selected;
      updateView();
      plot.replaceChildren();
      reset.hidden = !selected;
      for (const x of [30, 105, 180, 255, 330]) {
        draw('line', {x1:x, x2:x, y1:17, y2:167});
        const ra = (330 - x) * 1.2;
        draw('text', {x, y:185, 'text-anchor':'middle'}, selected
          ? (180 - x) / 75 + '°' : ra + '°');
      }
      for (const y of [17, 92, 167]) {
        draw('line', {x1:30, x2:330, y1:y, y2:y});
        draw('text', {x:26, y:y+4, 'text-anchor':'end'},
          (92 - y) * (selected ? 1/75 : 1.2) + '°');
      }
      draw('text', {x:180, y:200, 'text-anchor':'middle'},
        selected ? 'East offset' : 'Right ascension');
      draw('text', {x:30, y:12}, selected ? 'North offset' : 'Declination');
      const ordered = selected ? targets.filter(t => t !== selected).concat(selected) : targets;
      for (const t of ordered) {
        let x = 330 - (t.ra % 360) / 1.2;
        let y = 92 - t.dec / 1.2;
        if (selected) {
          // Orthographic tangent plane, north up and east left, including across RA zero.
          const delta = (t.ra - selected.ra) * rad;
          const d = t.dec * rad, c = selected.dec * rad;
          if (Math.sin(c)*Math.sin(d) + Math.cos(c)*Math.cos(d)*Math.cos(delta) <= 0) continue;
          x = 180 - 75 * Math.cos(d) * Math.sin(delta) / rad;
          y = 92 - 75 * (Math.cos(c)*Math.sin(d) - Math.sin(c)*Math.cos(d)*Math.cos(delta)) / rad;
          if (x < 30 || x > 330 || y < 17 || y > 167) continue;
        }
        const circle = draw('circle', {cx:x, cy:y, r:t === selected ? 5 : 3.5});
        const title = document.createElementNS(plot.namespaceURI, 'title');
        title.textContent = t.label;
        circle.append(title);
        if (!selected || t === selected) draw('text', {
          x:x > 310 ? x-6 : x+6, y:Math.max(25,y-4),
          'text-anchor':x > 310 ? 'end' : 'start', class:'target-number'
        }, t.line);
      }
      for (const t of targets) t.button.setAttribute('aria-pressed', String(t === selected));
      caption.textContent = selected
        ? selected.label + ' · RA ' + selected.ra + '° · Dec ' + selected.dec + '°'
        : targets.length + ' of ' + rowCount + ' targets plotted. Select a target in the table to zoom in.';
    }
    for (const t of targets) {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'batch-sky-target';
      button.textContent = t.label;
      button.addEventListener('click', () => render(t));
      t.row.querySelector('th').replaceChildren(button);
      t.button = button;
    }
    reset.addEventListener('click', () => render(null));
    figure.hidden = false;
    render(targets.length === 1 ? targets[0] : null);
    if (document.readyState === 'loading' || !window.AlmaSkyRuntime) {
      window.addEventListener('DOMContentLoaded', load, {once:true});
    } else load();
  }
});
