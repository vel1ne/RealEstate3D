'use strict';

const $ = id => document.getElementById(id);
const format = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 2 });
let offers = window.LOCA_BIZ_OFFERS;
const types = {
  retail: 'Торговля', office: 'Офис', warehouse: 'Склад', production: 'Производство',
  industrial: 'Промышленное', flexible: 'Свободное назначение', building: 'Здание',
  'food-service': 'Общепит', unclassified: 'Назначение уточняется',
};
const typeName = code => types[code] ?? 'Другое';
const typeGroup = code => Object.hasOwn(types, code) ? code : 'other';
let page = 1;

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function renderTypes() {
  const select = $('type');
  const previous = select.value;
  const any = element('option', 'Любое');
  any.value = '';
  select.replaceChildren(any);
  const distinctTypes = [...new Set(offers.map(offer => typeGroup(offer.property_type_slug)))];
  for (const code of distinctTypes.sort((a, b) => typeName(a).localeCompare(typeName(b), 'ru'))) {
    const option = element('option', typeName(code));
    option.value = code;
    select.append(option);
  }
  select.value = distinctTypes.includes(previous) ? previous : '';
}

function listing(offer) {
  const item = element('li', '', 'panel catalog-item');
  const body = element('div');
  const deal = offer.deal === 'sale' ? 'Продажа' : 'Аренда';
  const heading = element('h2');
  const title = element('a', offer.name);
  const key = offer.platform + ':' + offer.external_id;
  const query = offer.id ? { id: offer.id, from: 'catalog' } : { offer: key };
  title.href = 'property-preview.html?' + new URLSearchParams(query);
  heading.append(title);
  const area = offer.filter_values.area_m2;
  const meta = [deal, typeName(offer.property_type_slug), offer.historical ? 'Архив' : '', offer.observed_on ?? offer.source_period].filter(Boolean).join(' · ');
  body.append(element('p', meta, 'eyebrow'), heading, element('p', offer.address || 'Адрес не указан', 'address'));
  const side = element('div', '', 'catalog-price');
  const price = offer.price_total_rub ?? offer.filter_values.rent_month_rub;
  const suffix = offer.price_period === 'month' ? ' / мес.' : '';
  side.append(element('strong', price == null ? 'Цена не указана' : format.format(price) + ' ₽' + suffix));
  if (area != null) side.append(element('p', format.format(area) + ' м²', 'address'));
  item.append(body, side);
  return item;
}

function render() {
  const words = $('query').value.toLowerCase().trim().split(/\s+/).filter(Boolean);
  const deal = $('deal').value;
  const type = $('type').value;
  const filtered = offers.filter(offer => {
    const haystack = (offer.name + ' ' + offer.address + ' ' + offer.external_id).toLowerCase();
    return (!deal || offer.deal === deal) && (!type || typeGroup(offer.property_type_slug) === type) &&
      words.every(word => haystack.includes(word));
  });
  const pageSize = $('page-size').value === 'all' ? Math.max(1, filtered.length) : 24;
  const pages = Math.max(1, Math.ceil(filtered.length / pageSize));
  page = Math.min(page, pages);
  const first = (page - 1) * pageSize;
  $('list').replaceChildren(...filtered.slice(first, first + pageSize).map(listing));
  $('count').textContent = filtered.length
    ? 'Показано ' + format.format(first + 1) + '–' + format.format(Math.min(first + pageSize, filtered.length)) + ' из ' + format.format(filtered.length)
    : 'По этим условиям объявлений нет.';
  $('page').textContent = page + ' / ' + pages;
  $('prev').disabled = page === 1;
  $('next').disabled = page === pages;
}

$('filters').addEventListener('submit', event => event.preventDefault());
$('filters').addEventListener('input', () => { page = 1; render(); });
$('show-all').addEventListener('click', () => {
  $('filters').reset();
  page = 1;
  render();
});
$('page-size').addEventListener('change', () => { page = 1; render(); });
for (const [id, delta] of [['prev', -1], ['next', 1]]) {
  $(id).addEventListener('click', () => {
    page += delta;
    render();
    $('count').scrollIntoView({ block: 'center' });
  });
}
renderTypes();
render();

async function loadBackendOffers() {
  if (location.protocol === 'file:') return;
  const api = window.LocaBizCatalog;
  try {
    offers = await api.offers(window.LOCA_BIZ_OFFERS);
    renderTypes();
    render();
  } catch {
    // The local archive stays available when the API is offline.
  }
}
loadBackendOffers();
