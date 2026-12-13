// Fixed design snapshots. Only navigation and focus change in this reference.
const workspace = document.getElementById('workspace');
const library = document.getElementById('library');

for (const [id, folder, count] of [['north-quay', 'North quay', 42], ['south-quay', 'South quay', 36]]) {
  const view = library.cloneNode(true);
  view.id = id;
  view.querySelector('.crumb').append(' / ' + folder);
  view.querySelector('.tree-item.active').classList.remove('active');
  view.querySelector('[aria-current]').removeAttribute('aria-current');
  const selection = view.querySelector('.tree-item[href="#' + id + '"]');
  selection.classList.add('active');
  selection.setAttribute('aria-current', 'location');
  view.querySelector('.toolbar > .control:nth-child(2)').textContent = folder + ' ⌄';
  view.querySelector('.toolbar > small').textContent = count + ' artifacts';

  const rows = [...view.querySelectorAll('.library-list tbody tr')];
  for (const row of rows) {
    if (row.cells[1].textContent !== folder) row.remove();
  }
  view.querySelector('.pagination').textContent = 'Sample · ' + view.querySelectorAll('.library-list tbody tr').length + ' of ' + count + ' artifacts';
  if (!view.querySelector('.library-list .selected')) {
    view.querySelector('[aria-label="Artifact properties"]').remove();
    view.querySelector('.wide-reference').remove();
    view.classList.add('list-only');
  }
  library.after(view);
}

const report = document.getElementById('report-table');
for (const panel of document.querySelectorAll('[data-report-table]')) {
  const table = report.content.cloneNode(true);
  const marker = panel.dataset.reportTable === 'equipment' ? '[data-equipment]' : '[data-flow]';
  const evidence = table.querySelector(marker);
  evidence.classList.add('evidence-cell');
  evidence.setAttribute('aria-label', evidence.textContent + ' (selected evidence)');
  panel.append(table);
}
const passage = document.getElementById('document-passage');
for (const panel of document.querySelectorAll('[data-document-passage]')) {
  panel.append(passage.content.cloneNode(true));
}

const frames = [...workspace.querySelectorAll(':scope > .frame')];
const personas = {
  new: ['Alex Tan', 'AT'],
  restricted: ['Nina Park', 'NP'],
  member: ['Nina Park', 'NP'],
  admin: ['Mara Ellis', 'ME'],
};

const frameAreas = {
  start: 'home', request: 'catalog', 'request-engineering': 'catalog', create: 'catalog',
  agent: 'apps', citation: 'apps', apps: 'apps', intake: 'apps', enrich: 'apps',
  activity: 'activity', reviews: 'activity', 'no-activity': 'no-activity', 'admin-activity': 'admin-activity',
};

const reviewLabel = '← Back to Equipment Link Review · P-104 / Run 3';
const returnLinks = {
  document: {
    search: ['#search/search-checklist', '← Back to content search results'],
    ku: ['#operating-procedures/ku-checklist', '← Back to Operating procedures'],
    report: ['#report/report-checklist', '← Back to report evidence · Cell C5'],
    'report-review': ['#report/report-checklist/review', '← Back to report evidence · Cell C5'],
    relations: ['#relations/relation-checklist', '← Back to report relationships'],
    default: ['#operating-procedures/ku-checklist', '← Back to Operating procedures'],
  },
  report: {
    review: ['#enrich/review-report', reviewLabel],
  },
  dataset: {
    review: ['#enrich/review-dataset', reviewLabel],
    default: ['#sensor-readings/ku-dataset', '← Back to Sensor readings'],
  },
};
const documentOrigins = new Set(['search', 'ku', 'report', 'report-review', 'relations']);

for (const link of workspace.querySelectorAll('[data-carry-origin]')) {
  link.dataset.carryOrigin = link.getAttribute('href');
}

function showContext(frame, requestedOrigin) {
  const origin = requestedOrigin === 'review' || documentOrigins.has(requestedOrigin) ? requestedOrigin : '';
  for (const link of frame.querySelectorAll('[data-carry-origin]')) {
    const [target, focus = ''] = link.dataset.carryOrigin.split('/');
    link.href = origin ? target + '/' + focus + '/' + origin : link.dataset.carryOrigin;
  }
  const reportDocument = frame.querySelector('[data-report-document]');
  if (reportDocument) reportDocument.href = origin === 'review' ? '#document//report-review' : '#document//report';

  const returnLink = frame.querySelector('[data-return]');
  if (!returnLink) return;
  const routes = returnLinks[frame.id];
  const route = routes[origin] || routes.default;
  returnLink.hidden = !route;
  if (route) {
    returnLink.href = route[0];
    returnLink.textContent = route[1];
  }
}

function navigation(persona, area) {
  const home = ['Home', 'start', '⌂'];
  const browse = ['Library', 'catalog', '▤'];
  const entries = {
    new: [home, browse, ['Activity', 'no-activity', '◷']],
    restricted: [['Home', 'restricted-home', '⌂']],
    member: [['Library', 'library', '▤'], ['Agents and apps', 'apps', '◈'], ['Activity', 'activity', '◷']],
    admin: [['Overview', 'admin', '⌂'], ['People', 'people', '◎'], ['Collection access', '', '◇'], ['Models', '', '◈'], ['Extensions', 'extensions', '▦'], ['Activity', 'admin-activity', '◷']],
  };
  return entries[persona].map(([label, target, icon]) => {
    const link = document.createElement(target ? 'a' : 'span');
    link.className = 'nav-item';
    link.title = label;
    if (target) link.href = '#' + target;
    if (target === area) link.setAttribute('aria-current', 'page');
    link.innerHTML = '<i aria-hidden="true">' + icon + '</i><span>' + label + '</span>';
    return link;
  });
}

function showFrame(moveFocus) {
  const [id, focusId, origin] = location.hash.slice(1).split('/');
  if (id === 'workspace') return;
  const frame = frames.find(candidate => candidate.id === id) || library;
  for (const candidate of frames) candidate.hidden = candidate !== frame;
  showContext(frame, origin);

  const persona = frame.dataset.persona || 'member';
  const [name, initials] = personas[persona];
  document.getElementById('account-name').textContent = name;
  document.getElementById('initials').textContent = initials;
  document.querySelector('.account summary').setAttribute('aria-label', name + ', preferences and reference scenarios');

  const area = frameAreas[frame.id] || (persona === 'member' ? 'library' : frame.id);
  document.getElementById('workbench-links').replaceChildren(...navigation(persona, area));
  document.getElementById('mobile-links').replaceChildren(...navigation(persona, area));
  document.getElementById('job-status').hidden = persona !== 'member';
  document.getElementById('review-status').hidden = persona !== 'member';
  document.querySelector('.account').open = false;
  document.querySelector('.mobile-nav').open = false;
  const heading = frame.querySelector('h1');
  document.title = heading.textContent + ' | G026 corrected primary direction';
  workspace.scrollTop = 0;
  if (moveFocus) {
    const destination = focusId && document.getElementById(focusId);
    if (destination && frame.contains(destination)) destination.focus();
    else heading.focus({preventScroll: true});
  }
}

showFrame(false);
window.addEventListener('hashchange', () => showFrame(true));
