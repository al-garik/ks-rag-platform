const app = document.querySelector('#app')
const decision = document.querySelector('#decision')

const items = {
  library: ['KU', 'Operating procedures', 'Document corpus'],
  checklist: ['D', 'Maintenance checklist', 'Document · r2'],
  startup: ['D', 'Pump startup procedure', 'Document · r1'],
  agent: ['A', 'Flow limits', 'Document assistant'],
  graph: ['G', 'Report relationships', 'Bounded neighborhood'],
  report: ['R', 'Pump performance report', 'Report · r3'],
  dataset: ['T', 'Pump station readings', 'Dataset · r5'],
  review: ['LR', 'Equipment Link Review', 'Application · P-104 / Run 3'],
  reference: ['D', 'Document numbering guide', 'Engineering references · r1']
}
const scenes = {
  start: {active: 'catalog', open: [], newcomer: true},
  simple: {active: 'library', open: ['library']},
  properties: {active: 'checklist', open: ['library', 'checklist', 'agent'], pane: 'properties'},
  compare: {active: 'checklist', open: ['library', 'checklist', 'agent'], pane: 'second'},
  agent: {active: 'agent', open: ['library', 'checklist', 'agent']},
  evidence: {active: 'agent', open: ['library', 'checklist', 'agent'], pane: 'citation'},
  'selective-access': {active: 'agent', open: ['checklist', 'agent', 'reference'], pane: 'citation', mixedAccess: true},
  graph: {active: 'graph', open: ['library', 'report', 'graph'], pane: 'edge', future: true},
  review: {active: 'review', open: ['report', 'dataset', 'review'], jobs: true, future: true},
  people: {active: 'people', open: [], admin: true},
  settings: {active: 'settings', open: [], admin: true, section: 'settings'},
  access: {active: 'denied', open: [], revoked: true}
}

function loadScene() {
  const name = location.hash.slice(1)
  const scene = scenes[name] || scenes.simple
  state = {pane: '', jobs: false, section: scene.admin ? 'admin' : 'library', selected: 'equipment',
    nav: true, navOverlay: false, focusOnly: false, role: 'Member', dirty: false, error: false,
    person: 'Nina Park', back: [], ...scene, open: [...scene.open]}
  app.style.removeProperty('--sidecar')
  render()
}

let state
let afterDiscard
const viewPositions = new Map()
const badge = (label, kind = 'info') => `<span class="${kind}">${label}</span>`
const glyph = label => `<span class="glyph" aria-hidden="true">${label}</span>`
const btn = (label, action, attrs = '') => `<button type="button" data-action="${action}" ${attrs}>${label}</button>`
const link = (label, action, attrs = '') => btn(label, action, `class="text" ${attrs}`)
const close = (label, action) => btn('×', action, `class="icon" aria-label="${label}" title="${label}"`)
const terms = rows => `<dl class="terms">${rows.map(([k,v]) => `<dt>${k}</dt><dd>${v}</dd>`).join('')}</dl>`
const table = (heads, rows, selected = -1, label = '') => `<div class="table-wrap" tabindex="0" role="region" aria-label="${label || heads.join(', ')}"><table><thead><tr>${heads.map(h => `<th scope="col">${h}</th>`).join('')}</tr></thead><tbody>${rows.map((r,i) => `<tr${i === selected ? ' class="selected"' : ''}>${r.map(c => `<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`

function remember() {
  if (!items[state.active] || state.revoked) return
  viewPositions.set(state.active, {
    scroll: document.querySelector('.primary-work')?.scrollTop || 0,
    pane: state.pane,
    selected: state.selected
  })
}
function render(target = '') {
  app.innerHTML = `
    <header class="top">
      <div class="brand"><span class="mark">K</span> Knowledge Workbench</div>
      <span class="design-label">Synthetic reference · ${state.future ? 'Future mixed knowledge' : state.admin ? 'Platform administration' : 'Document milestone'} </span>
      ${btn(state.admin ? 'ME · Mara Ellis' : state.newcomer ? 'AT · Alex Tan' : 'NP · Nina Park', 'settings', 'class="account" aria-label="Personal settings"')}
    </header>
    <div class="body ${state.navOverlay ? 'nav-overlay' : ''}">
      ${rail()}
      ${state.nav && !state.focusOnly ? navigator() : ''}
      <main class="bench" id="workspace" tabindex="-1">
        ${header()}
        <div class="stage">
          <div class="primary-work">${body()}</div>
          ${state.pane && !state.focusOnly ? sidePane() : ''}
        </div>
        ${state.jobs ? jobs() : ''}
      </main>
    </div>
    ${status()}
  `
  if (state.active === 'graph') drawGraph()
  document.querySelector('.primary-work').scrollTop = viewPositions.get(state.active)?.scroll || 0
  if (target) {
    const control = [...app.querySelectorAll('[data-action]')].find(el => el.dataset.action === target && el.getClientRects().length)
    const destination = control || app.querySelector(target.startsWith('#') ? target : '#work-title')
    destination?.focus({preventScroll: true})
  }
}

function rail() {
  const control = (label, code, id) => btn(glyph(code) + label, id, `aria-pressed="${state.section === id}"`)
  return `<nav class="rail" aria-label="Workbench areas">
    ${control('Library', '▤', 'library')}
    ${!state.admin && !state.revoked ? control('Apps', '◇', 'apps') : ''}
    ${state.admin ? control('Admin', '≡', 'admin') : ''}
    <div class="fill"></div>
    ${control('Settings', '⚙', 'settings')}
  </nav>`
}

function navRow(label, sub, code, action, current = false, extra = '', cls = '') {
  return `<div class="nav-row ${current ? 'current' : ''} ${cls}">${btn(`${glyph(code)}<span class="label"><strong>${label}</strong>${sub ? `<small>${sub}</small>` : ''}</span>`, action, `class="nav-button" ${current ? 'aria-current="true"' : ''}`)}${extra}</div>`
}
function navigator() {
  const title = {library:'Explorer', apps:'Apps', admin:'Administration', settings:'Settings'}[state.section]
  const open = state.open.map(key => navRow(...items[key].slice(1), items[key][0], 'activate:' + key, key === state.active,
    btn('×', 'close:' + key, `class="close" title="Close ${items[key][1]}${key === state.active ? ` · Return to ${items[returnDestination(key)]?.[1] || 'collection catalog'}` : ''}" aria-label="Close ${items[key][1]}"`))).join('')
  let content
  if (state.section === 'admin') content = `<section class="nav-section">${navRow('People', '', 'P', 'admin', true)}<p class="muted">People, teams and platform roles</p></section>`
  else if (state.section === 'settings') content = `<section class="nav-section">${navRow('Preferences', '', '⚙', 'settings', true)}${state.admin ? navRow('People administration', '', 'P', 'admin') : navRow('Return to library', '', '▤', 'library')}</section>`
  else if (state.active === 'reference') {
    content = `<section class="nav-section"><h2>Open work</h2>${open}</section>
      <section class="nav-section"><h2>Collection</h2>
        ${navRow('Engineering references', 'Reader access', '▤', 'activate:reference', true)}
        ${navRow('Discover collections', '', '+', 'catalog')}
      </section>`
  } else if (state.admin || state.revoked || (state.active === 'catalog' && !state.open.length)) {
    content = `<section class="nav-section"><h2>Collections</h2>${navRow('Discover collections', '', '▤', 'catalog', state.active === 'catalog')}</section>`
  } else {
    content = `<section class="nav-section"><h2>Open work</h2>${open || '<p class="muted">Open an item from the collection.</p>'}</section>
    <section class="nav-section"><h2>Collection</h2>
      ${navRow('Harbor operations', 'Contributor · Confidential', '▤', 'collection')}
      ${navRow('Operating procedures', 'Document corpus', 'KU', 'open:library', state.active === 'library')}
      ${navRow('Maintenance checklist', 'Document · r2', 'D', 'open:checklist', false, '', 'child')}
      ${navRow('Pump startup procedure', 'Document · r1', 'D', 'open:startup', false, '', 'child')}
      ${state.future ? navRow('Equipment inspection', 'Report corpus', 'KU', 'open:report') +
        navRow('Sensor readings', 'Dataset corpus', 'KU', 'open:dataset') : ''}
      ${navRow('Discover collections', '', '+', 'catalog')}
    </section>
    ${state.section === 'apps' ? `<section class="nav-section"><h2>Available for this scope</h2>
      ${navRow('Document assistant', 'Confirm scope to open', 'A', 'scope')}
      ${state.future ? navRow('Equipment Link Review', 'Compatible application', 'LR', 'open:review') : ''}</section>` : ''}`
  }
  return `<aside class="navigator" aria-label="${title}"><div class="nav-head">${title}${btn('‹', 'nav', 'class="icon" aria-label="Hide navigator"')}</div>${content}</aside>`
}

function returnDestination(current) {
  return state.back.findLast(entry => entry.active !== current && state.open.includes(entry.active))?.active
    || state.open.findLast(key => key !== current)
}

function header() {
  const id = state.active
  const titles = {catalog:'Discover collections', people:'People', settings:'Personal preferences', denied:'Access changed'}
  const locations = {
    library:'Harbor operations / Document corpus · Contributor', checklist:'Harbor operations / Operating procedures · Source r2 · Derived text',
    startup:'Harbor operations / Operating procedures · Source r1 · Derived text', agent:'Document assistant · Harbor operations / Published documents you can read',
    graph:'Harbor operations / Equipment inspection · Report r3', report:'Harbor operations / Equipment inspection · Source r3 · Derived table layout',
    dataset:'Harbor operations / Sensor readings · Source r5 · Typed published rows', review:'Equipment Link Review · Harbor operations · P-104 / Run 3',
    reference:'Engineering references / Document standards · Source r1 · Derived text',
    people:'Platform administration · People and platform roles', settings:'Account settings · Personal', catalog:'Collection catalog', denied:'The work you were viewing is unavailable.'
  }
  const action = {
    library: btn('KU properties', 'pane:ku', `aria-pressed="${state.pane === 'ku'}"`),
    checklist: btn('Properties & relationships', 'pane:properties', `aria-pressed="${state.pane === 'properties'}"`) + btn('Ask about this passage', 'scope'),
    startup: btn('Properties', 'pane:properties', `aria-pressed="${state.pane === 'properties'}"`),
    agent: state.pane === 'citation' ? btn('Focus answer', 'dismiss') : '',
    graph: btn('Inspect selected link', 'pane:edge', `aria-pressed="${state.pane === 'edge'}"`),
    report: btn('Explore relationships', 'open:graph'),
    review: btn('Background jobs', 'jobs', `aria-expanded="${state.jobs}"`),
  }[id] || ''
  return `<header class="work-head">
    ${state.back.length ? btn('←', 'back', `class="icon" aria-label="Return to ${items[returnDestination(id)]?.[1] || 'collection catalog'}"`) : ''}
    ${!state.nav || state.focusOnly ? btn('▤', 'nav', 'class="icon" aria-label="Show navigator"') : ''}
    <div class="id"><h1 id="work-title" tabindex="-1">${items[id]?.[1] || titles[id]}</h1><p class="small muted">${locations[id]}</p></div>
    <div class="actions">${action}
      ${items[id] ? btn(state.focusOnly ? 'Restore layout' : 'Focus view', 'focus', `aria-pressed="${state.focusOnly}"`) : ''}
    </div></header>`
}

function libraryBody() {
  return `<div class="near flow">
    <div class="surface panel-head"><div><strong>Published documents</strong><small class="muted">2 shown · Maintenance and Operations</small></div></div>
    <div class="surface">${table(['Document','Folder','Revision','Publication'], [
      [link('Maintenance checklist','open:checklist'), 'Maintenance', 'r2', badge('Published','good')],
      [link('Pump startup procedure','open:startup'), 'Operations', 'r1', badge('Published','good')]
    ])}</div>
  </div>`
}
function paper(which, cited = false) {
  const isStart = which === 'startup'
  return `<article class="paper" aria-label="${isStart ? 'Pump startup procedure' : 'Maintenance checklist'}">
    <div class="doc-title"><small class="muted">${isStart ? 'OPERATING PROCEDURE · OP-09' : 'MAINTENANCE PROCEDURE · OP-17'}</small>
      <h2>${isStart ? 'Pump startup procedure' : 'Maintenance checklist'}</h2>
      <p class="muted">${isStart ? 'Source r1 · Derived text' : 'Source r2 · Derived text'}</p></div>
    ${isStart ? `<section><h3>§3.2 Bring pump online</h3><ol><li>Confirm that the discharge path is open.</li><li>Start the pump using the local control panel.</li><li>Wait until the operating speed and pressure stabilize.</li></ol></section>
      <section><h3>§3.3 Handoff to flow test</h3><p>Record the steady operating speed before starting the maintenance flow test.</p></section>` :
      `<section><h3>§4.1 Preparation</h3><p>Follow the startup procedure before opening the flow test.</p></section>
      <section><h3>§4.2 Flow test</h3><p>Run the pump at operating speed and let the flow reading stabilize.</p>
      <blockquote class="excerpt"><small class="muted">§4.2 · ¶2 · sentence 1${cited ? ' · Citation 1' : ''}</small><p>Check measured flow against the operating minimum of 115 m³/h at operating speed.</p></blockquote></section>
      <section><h3>§4.3 Recording</h3><p>Record the measured flow and applicable minimum in the inspection report.</p></section>`}
  </article>`
}
function agentBody() {
  return `<div class="agent">
    <div class="surface panel-head"><div><strong>Flow limits</strong><small class="muted">Working session · Started from Maintenance checklist r2 §4.2</small></div>${badge('Answer complete','good')}</div>
    <div class="agent-log">
      <p class="question">What is the minimum operating flow for the maintenance test?</p>
      <article class="surface answer flow">
        <h2>Operating flow minimum</h2><p>The maintenance checklist specifies <strong>115 m³/h at operating speed</strong>. Let the reading stabilize before comparing it with the minimum.</p>
        ${btn('1 · Maintenance checklist · §4.2', 'pane:citation', `aria-pressed="${state.pane === 'citation'}"`)}
        <p class="small muted">Working answer based on the cited checklist passage.</p>
      </article>
    </div>
    <div class="composer"><label for="example-prompt" class="small muted">Follow-up</label><textarea id="example-prompt" readonly placeholder="Follow-ups are unavailable in this reference"></textarea></div>
  </div>`
}
const edges = {
  equipment: ['Describes', 'Pump P-104', 'Equipment entity', 'Source-derived · Validated', 'PDF r3 · p. 6 · Table 2 · cell A5'],
  checklist: ['References', 'Maintenance checklist', 'Document · r2', 'Source-declared reference', 'PDF r3 · p. 6 · Table 2 · note 1'],
  dataset: ['May correspond to', 'Observation R-823', 'Dataset row · r5', 'Unreviewed hypothesis', 'PDF r3 · Table 2 · C5 and dataset r5 · R-823 · Flow']
}
function graphBody() {
  return `<div class="near graph-zone flow">
    <section class="surface" aria-label="Bounded relationship neighborhood">
      <div class="panel-head"><div><strong>Outgoing neighborhood</strong><small class="muted">Depth 1 · 3 links shown · limit 20 · this collection only</small></div>${badge('No truncation in this sample')}</div>
      <div class="graph" aria-label="Relationship diagram">
        <canvas class="graph-lines" aria-hidden="true"></canvas>
        <div class="node surface inset" style="left:19%;top:50%"><small class="muted">Report · r3 · Starting object</small><strong>Pump performance report</strong></div>
        ${Object.entries(edges).map(([id,e],i) => `<button class="node ${id === 'dataset' ? 'hypothesis' : ''}" style="left:77%;top:${[20,50,80][i]}%" data-action="edge:${id}" aria-pressed="${state.selected === id}"><small class="muted">${e[2]}</small><strong>${e[1]}</strong></button>`).join('')}
      </div>
      <div class="legend inset small"><span><i></i>Source-derived or declared</span><span><i class="dash"></i>Unreviewed hypothesis</span></div>
    </section>
    <section class="surface" aria-label="Relationship list">
      <div class="panel-head"><strong>Neighborhood list</strong><small class="muted">Same links as the diagram</small></div>
      ${table(['Relation','Target','Evidence state'], Object.entries(edges).map(([id,e]) => [e[0],link(e[1],'edge:' + id),e[3]]), Object.keys(edges).indexOf(state.selected))}
    </section>
  </div>`
}
function drawGraph() {
  const canvas = document.querySelector('.graph-lines')
  const box = canvas.getBoundingClientRect()
  if (!box.width) return
  const scale = window.devicePixelRatio || 1
  canvas.width = box.width * scale
  canvas.height = box.height * scale
  const ctx = canvas.getContext('2d')
  ctx.scale(scale, scale)
  ctx.lineWidth = 2
  for (const [i, y] of [0.20, 0.50, 0.80].entries()) {
    const end = box.width * .643
    const base = box.height * y
    ctx.strokeStyle = i === 2 ? '#915821' : '#5076a2'
    ctx.setLineDash(i === 2 ? [6, 5] : [])
    ctx.beginPath()
    ctx.moveTo(box.width * .315, box.height * .5)
    ctx.bezierCurveTo(box.width * .49, box.height * .5, box.width * .49, base, end, base)
    ctx.stroke()
    ctx.setLineDash([])
    ctx.beginPath()
    ctx.moveTo(end - 7, base - 4)
    ctx.lineTo(end, base)
    ctx.lineTo(end - 7, base + 4)
    ctx.stroke()
  }
}
function reportBody(inApp = false) {
  return `<section class="surface">
    <div class="panel-head"><div><strong>Pump performance report</strong><small class="muted">Harbor operations · PDF r3 · Derived table layout · p. 6</small></div>${badge('Cell C5')}</div>
    <div class="inset flow">
      <h3>Table 2 · Flow test at operating speed</h3>
      ${table(['Pump','Run','Measured flow (m³/h)','Minimum (m³/h)','Result'], [
        ['P-104','1','118','115','Pass'],['P-104','2','119','115','Pass'],['P-104','3','<strong>120</strong>','115','Pass'],
        ['P-105','1','122','115','Pass'],['P-105','2','121','115','Pass']
      ], 2)}
      <p class="small muted">Scoped note · Flow values are rounded to the nearest whole unit.</p>
      ${inApp ? link('Open report as a standard reader ›','open:report') : ''}
    </div>
  </section>`
}
function datasetBody(inApp = false) {
  return `<section class="surface">
    <div class="panel-head"><div><strong>Pump station readings</strong><small class="muted">Harbor operations · Typed data · r5 · Published rows</small></div>${badge('R-823 · Flow')}</div>
    <div class="inset flow">
      <div class="actions">${badge('Pump = P-104')}${badge('Run = 3')}<small class="muted">Exact typed filter · 1 matching row</small></div>
      ${table(['Record','Pump','Run','Flow (m³/h)'], [
        ['R-823','P-104','3','<strong>120</strong>']
      ], 0)}
      ${inApp ? link('Open dataset as a standard reader ›','open:dataset') : '<p class="small muted">Filter applies to this published dataset revision.</p>'}
    </div>
  </section>`
}
function reviewBody() {
  return `<div class="near flow app-layout">
    <div class="surface inset flow">
      <div class="panel-head"><div><strong>Does observation R-823 support the proposed link?</strong><small class="muted">P-104 / Run 3 · Proposed relation: Corresponds to</small></div>${badge('Unreviewed hypothesis','warn')}</div>
      <p>Compare the reported reading with the matching typed row. Confirm the evidence and identity before recording a review decision.</p>
    </div>
    <div class="app-layout two">${reportBody(true)}${datasetBody(true)}</div>
    <div class="surface inset flow">
      <h3>Review decision</h3>
      <p>Confirm the test context before accepting or rejecting the proposed link. Matching values alone do not identify the instrument and sampling window.</p>
      <p class="muted">A review decision must go through publication before it changes the active library.</p>
      <div class="actions"><button type="button" disabled>Accept link</button><button type="button" disabled>Reject link</button><small class="muted">Decision controls are shown for reference.</small></div>
    </div>
  </div>`
}
const people = ['Avery Ellis', 'Alex Tan', 'Bea Moreno', 'Cameron Ng', 'Dara Okafor', 'Elliot Price', 'Harper Bell', 'Jordan Kim', 'Lee Martin', 'Mara Ellis', 'Nina Park', 'Samir Patel']
function peopleBody() {
  return `<div class="near admin-grid">
    <section class="surface" aria-label="People list">
      <div class="panel-head"><div><strong>Accounts</strong><small class="muted">12 accounts · Platform directory</small></div></div>
      ${table(['Name','Platform role','Account'], people.map(p => [
        link(p,'person:' + p), p === 'Mara Ellis' || p === 'Avery Ellis' ? 'Administrator' : 'Member', p === 'Elliot Price' ? badge('Suspended','warn') : badge('Active','good')
      ]), people.indexOf(state.person))}
    </section>
    <section class="surface" aria-label="Selected account">
      <div class="panel-head"><div><strong>${state.person}</strong><small class="muted">Selected account</small></div>${badge(state.person === 'Elliot Price' ? 'Suspended' : 'Active', state.person === 'Elliot Price' ? 'warn' : 'good')}</div>
      <div class="inset flow">
        <label for="platform-role">Platform role<select id="platform-role"><option${state.role === 'Member' ? ' selected' : ''}>Member</option><option${state.role === 'Administrator' ? ' selected' : ''}>Administrator</option></select></label>
        <p class="small muted">Controls platform-wide capabilities. Collection access requires a separate grant.</p>
        <div class="actions">${btn('Save changes','save',`class="primary" ${state.dirty ? '' : 'disabled'}`)}${state.dirty ? badge('Unsaved','warn') : ''}</div>
        ${state.error ? '<p class="warn" role="status">Save failed in this example. Your change remains here for retry or discard.</p>' : ''}
      </div>
    </section>
  </div>`
}
function catalogBody() {
  return `<div class="near flow">
    <section class="surface inset flow"><h2>${state.revoked || state.admin ? 'Discover collections' : 'Find a collection to work in'}</h2>
      <p class="muted">${state.admin ? 'You have platform administration access. The catalog displays only approved discovery information.' : 'Find shared material using the catalog or create your own collection.'}</p>
      ${table(['Catalog name','Safe description','Content access'],[['Harbor operations','Operating guidance and inspection material','Requestable'],['Engineering references','Shared engineering reference material','Requestable']])}
      <p class="small muted">Collection creation and access requests are future actions in this reference.</p>
    </section>
  </div>`
}
function body() {
  switch (state.active) {
    case 'library': return libraryBody()
    case 'checklist': case 'startup': return paper(state.active)
    case 'agent': return agentBody()
    case 'reference': return `<div class="near flow">
      ${state.revoked ? '<p class="surface inset" role="status">Access changed. Affected work and previews were cleared. This collection is still available.</p>' : ''}
      <article class="paper">
        <div class="doc-title"><small class="muted">DOCUMENT STANDARD · DS-01</small><h2>Document numbering guide</h2><p class="muted">Source r1 · Derived text</p></div>
        <section><h3>§1 Assign a document number</h3><p>Use the document class and sequence together. Record the revision separately so each update keeps its source identity.</p></section>
      </article>
    </div>`
    case 'graph': return graphBody()
    case 'report': return `<div class="near">${reportBody()}</div>`
    case 'dataset': return `<div class="near">${datasetBody()}</div>`
    case 'review': return reviewBody()
    case 'people': return peopleBody()
    case 'settings': return `<div class="near flow"><section class="surface inset flow"><h2>Appearance and language</h2>${terms([['Theme','Light'],['Language','English']])}<p class="small muted">Personal preferences apply across library and administration. This reference shows English and the light theme.</p></section></div>`
    case 'denied': return `<div class="near"><section class="surface inset flow"><h2>Return to the collection catalog</h2><p>Access changed for this example's collection. The affected views and previews have been cleared.</p>${btn('Browse catalog','catalog','class="primary"')}</section></div>`
    default: return catalogBody()
  }
}

function sidePane() {
  const e = edges[state.selected]
  const panes = {
    ku: ['Properties', 'Operating procedures · Harbor operations', `<div class="near surface inset flow">${terms([['Type','Document corpus'],['Publication mode','Incremental'],['Capabilities','Browse and read published documents, search text, open citations, follow supported references'],['Access','Inherited from Harbor operations']])}</div>`],
    collection: ['Collection properties', 'Harbor operations', `<div class="near surface inset flow">${terms([['Effective access','Contributor'],['Sensitivity','Confidential'],['Processing','Approved local endpoints'],['Readiness','Ready in this example']])}</div>`],
    properties: ['Properties & relationships', items[state.active]?.[1] || '', documentDetails()],
    second: ['Read alongside', 'Harbor operations / Operating procedures · Source r1', paper('startup')],
    citation: ['Citation 1 · Source preview', 'Harbor operations / Operating procedures · Source r2', paper('checklist', true)],
    edge: ['Selected relationship', 'Harbor operations · Report r3', `<div class="near surface inset flow"><h2>${e[0]} · ${e[1]}</h2>${terms([['Target type',e[2]],['State',badge(e[3],state.selected === 'dataset' ? 'warn' : 'good')],['Evidence',e[4]],['Scope','One collection · one step']])}${state.selected === 'equipment' ? link('Open source report','open:report') : link('Open target in reader','open:' + state.selected)}</div>`],
    scope: ['Start document assistant', 'MS2 · Example only', `<div class="near surface inset flow"><h2>Confirm document scope</h2>${terms([['Collection','Harbor operations'],['Scope','Published documents you can read in this collection'],['Start from',state.active === 'checklist' ? 'Maintenance checklist r2 · §4.2' : 'Collection scope'],['Processing','Confidential · approved local endpoints']])}<p class="small muted">Scope stays fixed for this session. To add scope, start another session.</p>${btn('Open example session','open:agent','class="primary"')}</div>`]
  }
  const [title, sub, content] = panes[state.pane]
  const controls = state.pane === 'second'
    ? link('Properties','pane:properties') + btn('Open in reader','open:startup')
    : state.pane === 'citation' ? btn('Open in reader','open:checklist') : ''
  return `<div class="resize" tabindex="0" role="separator" aria-label="Resize complementary view" aria-orientation="vertical"></div>
    <aside class="secondary" aria-label="${title}">
      <header class="panel-head"><div><strong id="pane-title" tabindex="-1">${title}</strong><small class="muted">${sub}</small></div>
        <div class="actions">${controls}${close('Close complementary view','dismiss')}</div></header>
      <div class="secondary-body">${content}</div>
    </aside>`
}
function documentDetails() {
  const key = state.active === 'startup' ? 'startup' : 'checklist'
  return `<section class="near surface inset flow">
    <h2>${items[key][1]}</h2>
    ${terms([['Source revision',key === 'startup' ? 'r1' : 'r2'],['Representation','Derived text'],['Publication',badge('Published','good')],['Collection access','Contributor']])}
    ${key === 'checklist' ? `<div class="divided flow"><h3>Relationships</h3><p><strong>Pump startup procedure</strong> · r1<br><small class="muted">Source-declared reference · §4.1</small></p><div class="actions">${btn('Read alongside','pane:second')}${btn('Open in reader','open:startup')}</div></div>` : ''}
  </section>`
}
function jobs() {
  return `<section class="job-drawer" aria-label="Background jobs">
    <div class="panel-head"><div><strong id="job-focus" tabindex="-1">Background jobs</strong><small class="muted">${state.future ? 'Updates disconnected · Last confirmed 10:42 · Execution may have changed' : 'Jobs continue independently from open views.'}</small></div>${close('Hide background jobs','jobs')}</div>
    ${state.future ? table(['Job','Last confirmed execution','Progress','Request'],[
      ['Index operating procedures',badge('Running at 10:42','info'),'23 / 40 documents indexed at 10:42','Cancel requested · unconfirmed'],
      ['Refresh equipment links',badge('Paused at 10:41','warn'),'Checkpoint recorded · 8 proposals processed','—']
    ]) : '<p class="inset muted">No jobs in this example.</p>'}
  </section>`
}
function status() {
  return `<footer class="status" aria-label="Application status">
    ${btn('◷ Jobs' + (state.future && !state.revoked && !state.admin ? ' · Last confirmed 10:42' : ''), 'jobs', `id="jobs-toggle" aria-expanded="${state.jobs}"`)}
    <span class="${state.future && !state.revoked ? 'disconnected' : ''}">${state.future && !state.revoked ? '◌ Job updates disconnected' : '◌ API responded at 10:42'}</span>
    <div class="right"></div>
    ${!state.admin && !state.revoked && state.open.length ? btn('Preview access change', 'revoke') : ''}
    ${state.admin ? '<span>Platform administration</span>' : ''}
  </footer>`
}

function open(key, trigger) {
  if (state.admin || (state.revoked && key !== 'reference')) return
  if (key !== state.active) {
    state.back.push({active: state.active, pane: state.pane, selected: state.selected, section: state.section, trigger})
    if (!state.open.includes(key)) state.open.push(key)
    state.active = key
    state.pane = trigger.startsWith('activate:') ? viewPositions.get(key)?.pane || '' : ''
    state.selected = viewPositions.get(key)?.selected || 'equipment'
  } else if (state.pane === 'citation') {
    state.pane = ''
  }
  state.navOverlay = false
  state.focusOnly = false
  render('#work-title')
}

function returnToPrior() {
  while (state.back.length) {
    const prior = state.back.pop()
    if (!state.open.includes(prior.active)) continue
    state.active = prior.active
    state.pane = prior.pane
    state.selected = prior.selected
    state.section = prior.section
    render(prior.trigger)
    return
  }
  state.active = state.open.at(-1) || 'catalog'
  state.pane = viewPositions.get(state.active)?.pane || ''
  state.selected = viewPositions.get(state.active)?.selected || 'equipment'
  render('#work-title')
}

function requireDiscard(action) {
  if (state.active !== 'people' || !state.dirty) {
    action()
    return
  }
  afterDiscard = action
  decision.returnValue = 'stay'
  decision.showModal()
}

decision.addEventListener('close', () => {
  if (decision.returnValue === 'discard') {
    state.dirty = false
    state.error = false
    state.role = peopleRole(state.person)
    afterDiscard?.()
  }
  afterDiscard = null
})

const peopleRole = name => ['Mara Ellis', 'Avery Ellis'].includes(name) ? 'Administrator' : 'Member'
const originForPane = {second:'pane:properties', citation:'pane:citation', properties:'pane:properties', scope:'scope', edge:'pane:edge', ku:'pane:ku', collection:'collection'}

function action(id) {
  remember()
  const [type, arg] = id.split(':')
  switch (type) {
    case 'open': case 'activate':
      open(arg, id)
      break
    case 'close':
      state.open = state.open.filter(key => key !== arg)
      state.back = state.back.filter(entry => entry.active !== arg)
      viewPositions.delete(arg)
      if (state.active === arg) returnToPrior()
      else render('activate:' + state.active)
      break
    case 'back': returnToPrior(); break
    case 'pane':
      state.pane = arg
      state.focusOnly = false
      render('#pane-title')
      break
    case 'scope': case 'collection':
      state.pane = type
      state.focusOnly = false
      render('#pane-title')
      break
    case 'dismiss': {
      const trigger = originForPane[state.pane]
      state.pane = ''
      render(trigger)
      break
    }
    case 'edge':
      state.selected = arg
      state.pane = 'edge'
      render('#pane-title')
      break
    case 'library':
      requireDiscard(() => {
        state.section = 'library'
        state.nav = true
        state.navOverlay = true
        if (state.admin || !state.open.length) {
          state.active = 'catalog'
          state.pane = ''
        } else if (!items[state.active]) {
          state.active = state.open.at(-1)
          state.pane = viewPositions.get(state.active)?.pane || ''
        }
        render('library')
      })
      break
    case 'catalog':
      state.active = 'catalog'
      state.section = 'library'
      state.pane = ''
      state.back = []
      state.navOverlay = false
      render('#work-title')
      break
    case 'apps':
      state.section = 'apps'
      state.nav = true
      state.navOverlay = true
      state.focusOnly = false
      render('apps')
      break
    case 'admin': case 'settings':
      if (state.section === type && state.active === (type === 'admin' ? 'people' : 'settings')) {
        state.navOverlay = !state.navOverlay
        state.nav = true
        render(type)
        break
      }
      requireDiscard(() => {
        state.active = type === 'admin' ? 'people' : 'settings'
        state.section = type
        state.pane = ''
        state.focusOnly = false
        state.nav = true
        state.navOverlay = false
        state.back = []
        render('#work-title')
      })
      break
    case 'person':
      if (state.person === arg) break
      requireDiscard(() => {
        state.person = arg
        state.role = peopleRole(arg)
        render('person:' + arg)
      })
      break
    case 'save':
      state.error = true
      render('#platform-role')
      break
    case 'nav':
      if (matchMedia('(max-width: 700px)').matches) {
        state.nav = true
        state.navOverlay = !state.navOverlay
      } else {
        state.nav = !state.nav || state.focusOnly
        state.focusOnly = false
      }
      render('nav')
      break
    case 'focus':
      state.focusOnly = !state.focusOnly
      render('focus')
      break
    case 'jobs':
      state.jobs = !state.jobs
      render(state.jobs ? '#job-focus' : '#jobs-toggle')
      break
    case 'revoke': {
      const remaining = state.mixedAccess && state.open.includes('reference') ? ['reference'] : []
      for (const key of state.open) {
        if (!remaining.includes(key)) viewPositions.delete(key)
      }
      state = {...state, revoked: true, active: remaining[0] || 'denied', section: 'library', open: remaining,
        pane: '', jobs: false, future: false, back: [], focusOnly: false}
      render('#work-title')
      break
    }
  }
}

app.addEventListener('click', event => {
  const button = event.target.closest('button[data-action]')
  if (button) action(button.dataset.action)
})
app.addEventListener('change', event => {
  if (event.target.id !== 'platform-role') return
  state.role = event.target.value
  state.dirty = state.role !== peopleRole(state.person)
  state.error = false
  render('#platform-role')
})
function resizePane(width) {
  const stage = app.querySelector('.stage')
  const paneWidth = Math.max(350, Math.min(width, 1050, stage.clientWidth - 360))
  app.style.setProperty('--sidecar', paneWidth + 'px')
  if (state.active === 'graph') drawGraph()
}
app.addEventListener('pointerdown', event => {
  const grip = event.target.closest('.resize')
  if (!grip) return
  grip.setPointerCapture(event.pointerId)
})
app.addEventListener('pointermove', event => {
  const grip = event.target.closest('.resize')
  if (!grip?.hasPointerCapture(event.pointerId)) return
  resizePane(app.querySelector('.stage').getBoundingClientRect().right - event.clientX)
})
document.addEventListener('keydown', event => {
  if (event.target.matches('.resize') && ['ArrowLeft','ArrowRight'].includes(event.key)) {
    event.preventDefault()
    resizePane(app.querySelector('.secondary').clientWidth + (event.key === 'ArrowLeft' ? 32 : -32))
  } else if (event.key === 'Escape' && state.pane && !state.focusOnly && !decision.open) {
    action('dismiss')
  }
})
window.addEventListener('resize', () => {
  if (state.active === 'graph') drawGraph()
})
window.addEventListener('hashchange', () => {
  viewPositions.clear()
  loadScene()
})
loadScene()
