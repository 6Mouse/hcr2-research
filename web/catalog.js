const pageSize = 40;
const statusLabels = {enrolled: 'Ready to match', unreviewed: 'Needs review', verified: 'Verified', excluded: 'Excluded'};
const number = new Intl.NumberFormat();

const form = document.querySelector('#catalog-filters');
const query = document.querySelector('#catalog-query');
const state = document.querySelector('#catalog-state');
const size = document.querySelector('#catalog-size');
const sort = document.querySelector('#catalog-sort');
const statusLine = document.querySelector('#catalog-status');
const rows = document.querySelector('#catalog-rows');
const table = document.querySelector('#catalog-table');
const pagination = document.querySelector('#catalog-pages');
const previous = document.querySelector('#catalog-previous');
const next = document.querySelector('#catalog-next');
const pageLabel = document.querySelector('#catalog-page');

const hex = value => `0x${value.toString(16)}`;

function filterEntries(entries) {
  const search = query.value.trim().toLowerCase();
  const offset = /^(?:0x|sub_)?([a-f0-9]+)$/.exec(search);
  const address = offset ? Number.parseInt(offset[1], 16) : null;
  const limit = size.value === 'all' ? Infinity : Number(size.value);
  const selected = entries.filter(entry => {
    if (entry.bytes > limit || (state.value !== 'all' && entry.state !== state.value)) return false;
    if (!search) return true;
    if (address !== null) return address === entry.file_offset || address === entry.virtual_address;
    return entry.name.toLowerCase().includes(search) || (entry.task_id || '').toLowerCase().includes(search);
  });
  if (sort.value !== 'offset') {
    const direction = sort.value === 'smallest' ? 1 : -1;
    selected.sort((a, b) => direction * (a.bytes - b.bytes) || a.file_offset - b.file_offset);
  }
  return selected;
}

function label(tag, value) {
  const element = document.createElement(tag);
  element.textContent = value;
  return element;
}

function makeRow(entry) {
  const row = document.createElement('tr');
  const action = document.createElement('td');
  const offset = hex(entry.file_offset);
  const permalink = label('a', entry.name);
  permalink.href = `?offset=${offset}`;
  const nameCell = document.createElement('td');
  nameCell.append(permalink);
  if (entry.task_id) {
    const task = label('a', entry.task_id);
    task.href = `../functions/${entry.task_id}.txt`;
    action.append(task);
    if (entry.state === 'enrolled') action.append(' · ');
  }
  if (entry.state === 'unreviewed' || entry.state === 'enrolled') {
    const target = new URL('https://github.com/6Mouse/hcr2-research/issues/new');
    target.searchParams.set('template', 'function-claim.yml');
    target.searchParams.set('title', `[Function claim] ${offset}`);
    target.searchParams.set('target', entry.task_id || offset);
    target.searchParams.set('provenance', `Indexed stock range ${offset}, virtual address ${hex(entry.virtual_address)}, ${entry.bytes} bytes.`);
    const claim = label('a', 'Claim');
    claim.href = target.href;
    claim.setAttribute('aria-label', `Claim ${entry.name}`);
    action.append(claim);
  } else if (entry.reason) {
    action.textContent = entry.reason;
  }
  row.append(nameCell, label('td', offset), label('td', hex(entry.virtual_address)), label('td', number.format(entry.bytes)),
             label('td', statusLabels[entry.state]), action);
  return row;
}

async function loadCatalog() {
  const response = await fetch(document.querySelector('#discovery-data').href);
  if (!response.ok) throw new Error('Catalog download failed');
  const {entries} = await response.json();
  const filters = new URLSearchParams(window.location.search);
  const offset = filters.get('offset');
  const initialState = filters.get('state');
  if (offset) query.value = offset;
  if (Object.keys(statusLabels).includes(initialState)) state.value = initialState;
  let selected = [];
  let page = 0;

  function render() {
    const start = page * pageSize;
    const pages = Math.ceil(selected.length / pageSize);
    const pageRows = selected.slice(start, start + pageSize).map(makeRow);
    rows.replaceChildren(...pageRows);
    table.hidden = !pageRows.length;
    pagination.hidden = pages < 2;
    previous.disabled = page === 0;
    next.disabled = page + 1 >= pages;
    statusLine.textContent = selected.length
      ? `${number.format(selected.length)} of ${number.format(entries.length)} ranges · showing ${number.format(start + 1)}–${number.format(start + pageRows.length)}`
      : 'No range matches these filters.';
    pageLabel.textContent = `Page ${number.format(page + 1)} of ${number.format(pages)}`;
  }

  function applyFilters() {
    selected = filterEntries(entries);
    page = 0;
    render();
  }

  form.addEventListener('submit', event => event.preventDefault());
  query.addEventListener('input', applyFilters);
  for (const filter of [state, size, sort]) filter.addEventListener('change', applyFilters);
  previous.addEventListener('click', () => { if (page > 0) { page--; render(); } });
  next.addEventListener('click', () => { if ((page + 1) * pageSize < selected.length) { page++; render(); } });
  form.hidden = false;
  applyFilters();
}

loadCatalog().catch(() => { statusLine.textContent = 'Could not load the catalog. Use the JSON or TSV link above.'; });
