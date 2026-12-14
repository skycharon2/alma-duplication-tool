'use strict';
(() => {
const guides = {
  coordinates: ['Right ascension (RA)', 'Enter the ICRS right ascension of the pointing centre and select the matching format.',
    'Decimal degrees · DEG', '180.0', 'Hours · HMS', '12:00:00.0',
    'Both examples point to the same right ascension. One hour corresponds to 15 degrees.'],
  declination: ['Declination (Dec)', 'Enter the ICRS declination of the pointing centre. Use a minus sign for positions south of the celestial equator.',
    'Decimal degrees · DEG', '-21.5', 'Degrees · DMS', '-21:30:00',
    'Both examples give the same declination. Values range from −90 to +90 degrees.'],
  angular: ['Planned angular resolution', 'Enter the angular resolution you request in your proposal. A smaller value resolves finer detail.',
    'Example input', '0.5 arcsec', 'Same resolution', '500 mas',
    'The tool compares this value with the resolution of each candidate observation.'],
  purposes: ['Choose what to check', 'Select one or both purposes. Each one opens fields for that part of your proposal.',
    'Spectral line', 'Enter the window centre, spectral resolution and noise per beam.',
    'Continuum', 'Enter a representative frequency and the noise across the combined bandwidth.',
    'Choosing Continuum confirms that at least two distinct windows each have more than 1.8 GHz of usable bandwidth.'],
  line: ['Spectral line requirements', 'Enter one set of requirements for each correlator window you want to check.',
    'Frequency', 'Use the window centre and choose SKY or REST.',
    'Sensitivity', 'Enter the expected RMS noise at the spectral resolution you specify.',
    'Several lines in one physical window can share one entry. Use another entry for a different window.'],
  frequency: ['Window centre frequency', 'Enter the frequency at the centre of the requested correlator window.',
    'SKY', 'Use the observed frequency directly.', 'REST', 'Use the rest-frame centre and supply the source redshift.',
    'For example, a centre of 230 GHz REST at z = 1 is observed at 115 GHz.'],
  resolution: ['Planned spectral resolution', 'Enter the smallest velocity or frequency interval you need to resolve in this window.',
    'Velocity units', 'km/s or m/s', 'Frequency units', 'GHz, MHz, kHz or Hz',
    'If your sensitivity estimate is for 1 km/s resolution, select km/s, enter 1, and give the RMS at that resolution.'],
  rms: ['Noise in one spectral window', 'Enter the RMS noise per beam that you expect after smoothing to the requested spectral resolution.',
    'Example input', '2 mJy/beam at 1 km/s', 'Same noise level', '0.002 Jy/beam',
    'Use the noise estimate for this window. Continuum has its own combined sensitivity field.'],
  mode: ['Correlator mode', 'Use the correlator mode specified for the window.',
    'FDM', 'Frequency Division Mode', 'TDM', 'Time Division Mode',
    'A spectral-line match requires FDM for both windows. Choose UNKNOWN if the setup does not specify a mode.'],
  bandwidth: ['Window bandwidth', 'Enter the width of one spectral window and select how that width was measured.',
    'Nominal', 'The configured width before edge channels are excluded.',
    'Usable', 'The width available after those channels are excluded.',
    'For a supported 500 MHz nominal window, the tool uses 468.8 MHz of usable bandwidth.'],
  continuum: ['Continuum requirements', 'Describe the sensitivity you expect from the windows combined for continuum imaging.',
    'Frequency', 'Enter the representative frequency of the observation.',
    'Sensitivity', 'Enter the RMS noise per beam across the contributing bandwidth.',
    'At least two distinct windows must each exceed 1.8 GHz of usable bandwidth.'],
  representative: ['Representative frequency', 'Enter the frequency that represents your proposed continuum observation.',
    'Observed frequency', 'Choose SKY if your proposal already gives the observing frequency.',
    'Rest frequency', 'Choose REST and enter the source redshift.',
    'For example, enter 230 and choose GHz and SKY for an observation centred at 230 GHz.'],
  aggregate: ['Combined continuum noise', 'Enter the RMS noise per beam you expect when the contributing continuum windows are combined.',
    'Example input', '0.1 mJy/beam', 'Same noise level', '0.0001 Jy/beam',
    'Use the sensitivity calculated over the combined usable bandwidth.'],
  redshift: ['Source redshift (z)', 'Supply the redshift when you enter a rest-frame frequency. The pointing stays at the RA and Dec you enter.',
    'Conversion', 'SKY frequency = REST frequency / (1 + z)', 'Example', '460 GHz REST at z = 1 gives 230 GHz SKY.',
    'With SKY frequencies you can leave this blank. Enter 0 only when you intend to use zero redshift.'],
  mosaic_sources: ['Mosaic data sources', 'Choose Archive, Queue or both. The report evaluates each selected source separately.',
    'Archive', 'Check uploaded centres against recorded observation footprints using the live Archive.',
    'Queue', document.querySelector('#queue-source-popover [data-queue-mosaic-scope]')?.textContent
      || 'Check planned observations in the configured Queue CSV.',
    'A position match requires more than half of the proposed centres to be covered. The spectral and sensitivity conditions are checked separately.'],
  mosaic_redshift: ['Mosaic source redshift', 'Enter one redshift for the whole mosaic when using REST frequencies. The uploaded file supplies the sky positions.',
    'REST frequencies', 'Enter the target redshift.', 'SKY frequencies', 'You can leave redshift blank.',
    'At z = 1 a 460 GHz rest frequency is observed at 230 GHz.'],
  sources: ['Choose data sources', 'Select the records you want to compare with your proposal.',
    'Archive', 'Search observations recorded in the ALMA Science Archive.',
    'Queue', 'Search planned observations in the configured Queue CSV.',
    'Run assessment searches the selected sources. The report shows the results and availability of each source.'],
  search_scope: ['Automatic search area', 'For a fixed single pointing, the tool chooses the Archive search area from your target position.',
    'Archive', 'Looks for nearby pointing centres and supported mosaic footprints that intersect the target.',
    'Queue', 'Checks rows in the configured snapshot.',
    'A candidate must still pass the position test. Missing coordinates or footprints can leave observations outside the search.']
};
const illustrations = {
frequency: `<figure class="help-figure"><figcaption>Window centre <span>Illustration</span></figcaption>
<svg viewBox="0 0 320 190" role="img" aria-labelledby="frequency-illustration-title frequency-illustration-desc">
<title id="frequency-illustration-title">A requested window with its centre marked</title><desc id="frequency-illustration-desc">A blue frequency interval extends equally on either side of its centre, labelled nu zero. This schematic does not show observed data or assess coverage.</desc>
<line x1="24" y1="144" x2="294" y2="144" stroke="#a7bac8"/><path d="M288 140 L294 144 L288 148" fill="none" stroke="#a7bac8"/>
<rect x="55" y="67" width="210" height="45" rx="4" fill="#e3f1f9" stroke="#6c9ebd"/>
<line x1="160" y1="39" x2="160" y2="145" stroke="#006d9e" stroke-width="2"/>
<circle cx="160" cy="89" r="4" fill="#006d9e"/>
<text x="160" y="27" text-anchor="middle" fill="#234b65">Centre ν₀</text>
<text x="55" y="57" fill="#47677e" font-size="11">Requested window</text>
<text x="55" y="134" text-anchor="middle" fill="#637b8b" font-size="11">Lower edge</text><text x="265" y="134" text-anchor="middle" fill="#637b8b" font-size="11">Upper edge</text>
<text x="293" y="168" text-anchor="end" fill="#637b8b" font-size="12">Frequency</text>
</svg><p class="figure-caption">Enter the centre, not an interval endpoint. Schematic only; no candidate data.</p></figure>`,
bandwidth: `<figure class="help-figure"><figcaption>Width comparison <span>Illustration</span></figcaption>
<svg viewBox="0 0 320 190" role="img" aria-labelledby="bandwidth-illustration-title bandwidth-illustration-desc">
<title id="bandwidth-illustration-title">500 MHz nominal compared with 468.8 MHz usable</title><desc id="bandwidth-illustration-desc">Two centred bars share a width scale. The usable bar is 93.76 percent of the nominal bar. The centred placement is illustrative and does not specify measured band edges.</desc>
<text x="30" y="31" fill="#526e82" font-size="12">Nominal</text><text x="290" y="31" text-anchor="end" fill="#234b65" font-size="13">500 MHz</text>
<rect x="32" y="43" width="256" height="24" rx="3" fill="#e5ebef" stroke="#a7bac8"/>
<path d="M32 72 V137 M288 72 V137" stroke="#c2ced7" stroke-dasharray="3 4"/>
<text x="30" y="103" fill="#006d9e" font-size="12">Usable</text><text x="290" y="103" text-anchor="end" fill="#006d9e" font-size="13">468.8 MHz</text>
<rect x="39.9872" y="115" width="240.0256" height="24" rx="3" fill="#007bb1"/>
<text x="160" y="172" text-anchor="middle" fill="#637b8b" font-size="11">Same width scale · illustrative placement</text>
</svg><p class="figure-caption">One approved mapping example. Do not apply this ratio to other nominal widths.</p></figure>`
};
const guideContent=document.querySelector('#guide-content');
const guide=document.querySelector('#field-guide');
const close=document.querySelector('#close-guide');
let activeHelp=null, pinned=false, openTimer, closeTimer, suppressHover=null;
function dismissHelp(restore=false){
  clearTimeout(openTimer); clearTimeout(closeTimer);
  const previous=activeHelp;
  guide.getAnimations().forEach(animation=>animation.cancel());
  guide.hidden=true; pinned=false; activeHelp=null;
  if(previous){previous.setAttribute('aria-expanded','false');suppressHover=previous;}
  if(restore && previous)previous.focus({preventScroll:true});
}
function positionHelp(){
  if(!activeHelp || guide.hidden)return;
  const r=activeHelp.getBoundingClientRect(), edge=12, gap=12;
  const vp=window.visualViewport;
  const vw=vp?vp.width:window.innerWidth, vh=vp?vp.height:window.innerHeight;
  const ox=vp?vp.offsetLeft:0, oy=vp?vp.offsetTop:0;
  if(r.bottom<oy || r.top>oy+vh || !activeHelp.getClientRects().length){dismissHelp();return;}
  guide.style.width=Math.min(guide.classList.contains('has-illustration')?700:420,vw-2*edge)+'px';
  guide.style.maxHeight=(vh-2*edge)+'px';
  const height=guide.getBoundingClientRect().height;
  const below=oy+vh-r.bottom-gap-edge, above=r.top-oy-gap-edge;
  const side=below>=height || below>=above?'below':'above';
  const left=Math.max(ox+edge,Math.min(r.left-28,ox+vw-guide.offsetWidth-edge));
  const top=Math.max(oy+edge,Math.min(side==='below'?r.bottom+gap:r.top-gap-height,oy+vh-height-edge));
  guide.style.left=left+'px';guide.style.top=top+'px';guide.dataset.side=side;
  guide.style.setProperty('--pointer-x',Math.max(20,Math.min(r.left+r.width/2-left,guide.offsetWidth-20))+'px');
}
function showHelp(button,lock=false){
  clearTimeout(openTimer);clearTimeout(closeTimer);
  if(activeHelp && activeHelp!==button)activeHelp.setAttribute('aria-expanded','false');
  activeHelp=button;pinned=lock;button.setAttribute('aria-expanded','true');
  guideContent.replaceChildren();
  if(button.dataset.help==='source_list'){
    const source=document.querySelector('#source-list-guide');
    document.querySelector('#guide-title').textContent=source.querySelector('summary').textContent;
    guide.classList.remove('has-illustration');
    guideContent.append(source.querySelector('.help-copy').cloneNode(true));
  }else{
    renderFieldGuide(button);
  }
  guide.hidden=false;positionHelp();
  guide.getAnimations().forEach(animation=>animation.cancel());
  if(!matchMedia('(prefers-reduced-motion: reduce)').matches){
    const offset=guide.dataset.side==='above'?3:-3;
    guide.animate([{opacity:0,transform:'translateY('+offset+'px)'},{opacity:1,transform:'translateY(0)'}],{duration:140,easing:'ease-out'});
  }
}
const batchGuideNotes = {
  purposes: 'Select the checks that apply to every target. Selecting Continuum confirms that at least two distinct windows each exceed 1.8 GHz of usable bandwidth.',
  angular: 'Enter one resolution for the whole list. Each candidate is compared with this value.',
  line: 'Every target uses the same requested windows. Enter each physical window once.',
  frequency: 'For REST, add redshift to every source row. A 230 GHz window at z = 1 is checked at 115 GHz SKY.',
  resolution: 'Use the resolution at which you estimated the window RMS for all targets.',
  rms: 'Supply one expected noise level for this window across the batch. Enter combined continuum noise separately.',
  bandwidth: 'Use the width of this individual window across the batch.',
  continuum: 'For each target, the continuum setup must include at least two distinct windows, each with more than 1.8 GHz of usable bandwidth.',
  representative: 'SKY uses the same observing frequency for every target. REST uses the redshift in each source row.',
  aggregate: 'Use one combined sensitivity for all targets. For line checks, enter RMS per window.',
  sources: 'Run assessment searches the selected sources for each target. Validate input checks the form first.',
  search_scope: 'Each source row has its own search area, even when the targets lie far apart on the sky.'
};
function renderFieldGuide(button){
  const data=guides[button.dataset.help];
  document.querySelector('#guide-title').textContent=data[0];
  const layout=document.createElement('div');layout.className='help-layout';
  const text=document.createElement('div');text.className='help-copy';
  const description=document.createElement('p');description.className='popover-description';description.textContent=data[1];text.append(description);
  const grid=document.createElement('div');grid.className='popover-facts';
  for(const i of [2,4]){const cell=document.createElement('div');const heading=document.createElement('h3');heading.textContent=data[i];const body=document.createElement('p');body.textContent=data[i+1];if(i===4)body.className='example';cell.append(heading,body);grid.append(cell);}
  text.append(grid);layout.append(text);
  const illustration=illustrations[button.dataset.help];
  guide.classList.toggle('has-illustration',Boolean(illustration));
  if(illustration){
    // The template is a fixed local illustration; form input is never used as HTML.
    const template=document.createElement('template');template.innerHTML=illustration;
    layout.append(template.content.cloneNode(true));
  }
  guideContent.append(layout);
  const foot=document.createElement('p');foot.className='popover-note';foot.textContent=(button.closest('form')?.dataset.workflow==='batch' && batchGuideNotes[button.dataset.help]) || data[6];guideContent.append(foot);
  // Preserve server-rendered technical facts without keeping them in the form's main flow.
  const advancedId = button.dataset.help === 'search_scope' ? 'auto-scope-details'
    : button.dataset.help === 'sources' ? 'assessment-sources' : null;
  const details = advancedId && button.closest('form')?.querySelector(`#${advancedId}.single-only-advanced`);
  if (details) {
    const copy = details.cloneNode(true);
    copy.removeAttribute('id');
    copy.classList.remove('single-only-advanced');
    copy.classList.add('help-advanced-details');
    guideContent.append(copy);
  }
}
function scheduleClose(){
  clearTimeout(closeTimer);
  if(!pinned)closeTimer=setTimeout(()=>dismissHelp(),220);
}
function registerHelp(root){root.querySelectorAll('[data-help]').forEach(button=>{
  button.setAttribute('aria-expanded','false');button.setAttribute('aria-haspopup','dialog');
  button.addEventListener('pointerenter',event=>{
    if(event.pointerType!=='mouse' || suppressHover===button || pinned)return;
    clearTimeout(closeTimer);clearTimeout(openTimer);
    openTimer=setTimeout(()=>showHelp(button),160);
  });
  button.addEventListener('pointerleave',()=>{clearTimeout(openTimer);if(suppressHover===button)suppressHover=null;scheduleClose();});
  button.addEventListener('click',event=>{
    if(activeHelp===button && pinned){dismissHelp(true);return;}
    showHelp(button,true);
    if(event.detail===0)close.focus({preventScroll:true});
  });
});}

guide.addEventListener('pointerenter',()=>clearTimeout(closeTimer));
guide.addEventListener('pointerleave',scheduleClose);
close.addEventListener('click',()=>dismissHelp(true));
document.addEventListener('keydown',event=>{if(event.key==='Escape'&&!guide.hidden){dismissHelp(true);event.preventDefault();}});
document.addEventListener('pointerdown',event=>{if(!guide.hidden&&!guide.contains(event.target)&&!activeHelp?.contains(event.target))dismissHelp();});
document.addEventListener('focusin',event=>{if(!guide.hidden&&!guide.contains(event.target)&&event.target!==activeHelp)dismissHelp();});
window.addEventListener('scroll',positionHelp,{passive:true});window.addEventListener('resize',positionHelp);
window.visualViewport?.addEventListener('resize',positionHelp);
window.visualViewport?.addEventListener('scroll',positionHelp);

let currentForm = null;
let sectionFrame = null;
function markSection() {
  sectionFrame = null;
  if (!currentForm?.isConnected) return;
  const links = [...currentForm.querySelectorAll('.proposal-sections a')];
  let active = links[0];
  for (const link of links) {
    const section = currentForm.querySelector(link.getAttribute('href'));
    if (section?.getClientRects().length && section.getBoundingClientRect().top <= 120) active = link;
  }
  for (const link of links) {
    if (link === active) link.setAttribute('aria-current', 'location');
    else link.removeAttribute('aria-current');
  }
}
window.addEventListener('scroll', () => {
  if (sectionFrame === null) sectionFrame = requestAnimationFrame(markSection);
}, {passive: true});
window.addEventListener('resize', markSection);

window.initializeProposalWorkbench = function(form) {
  if (form.dataset.workbenchReady) return;
  form.dataset.workbenchReady = 'true';
  currentForm = form;
  dismissHelp();
  registerHelp(form);
  const sourceGuide=form.querySelector('#source-list-guide');
  if(sourceGuide){
    sourceGuide.hidden=true;
    form.querySelector('[data-source-help-trigger]').hidden=false;
  }
  const examples = {ra: {DEG: '180.0', HMS: '12:00:00.0'}, dec: {DEG: '-21.5', DMS: '-21:30:00'}};
  function showCoordinateExample(axis) {
    const field = form.elements.namedItem(axis);
    const format = form.elements.namedItem(axis + '_format');
    if (!field || !format) return;
    const updateExample = () => {
      const example = examples[axis][format.value];
      field.placeholder = example ? 'e.g. ' + example : '';
    };
    updateExample();
    format.addEventListener('change', updateExample);
  }
  showCoordinateExample('ra');
  showCoordinateExample('dec');
  const value = name => form.elements.namedItem(name)?.value?.trim() || '';
  const selected = name => [...form.querySelectorAll(`input[name="${name}"]:checked`)].map(el => el.value);
  const labels = {LINE:'Spectral line', CONTINUUM:'Continuum', ARCHIVE:'Archive', QUEUE:'Queue CSV', FIXED:'Fixed target', MOVING:'Moving target', SUN:'Sun', SINGLE_POINTING:'Single pointing', MOSAIC:'Mosaic'};
  const write = (key, text) => {const el=form.querySelector(`[data-summary="${key}"]`); if(el) el.textContent=text;};
  function update() {
    write('target', value('target_name'));
    write('batch', value('batch_name'));
    const ra = value('ra'), dec = value('dec');
    const coordinate = (entry, format) => entry ? `${entry} ${value(format)}` : '—';
    write('position', ra || dec
      ? `RA ${coordinate(ra, 'ra_format')} / Dec ${coordinate(dec, 'dec_format')}`
      : 'Awaiting coordinates');
    for(const [key, field] of [['purposes','intents'],['sources','sources']]) write(key, selected(field).map(v=>labels[v]||v).join(' + ') || 'Not selected');
  }
  form.addEventListener('input', update);
  form.addEventListener('change', update);
  update();
  markSection();
};
})();
