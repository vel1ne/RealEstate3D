'use strict';

const $ = id => document.getElementById(id);
const set = (id, value) => { $(id).textContent = value; };
const format = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 2 });
const numeric = value => typeof value === 'number' && Number.isFinite(value);
const money = value => numeric(value) ? format.format(value) + ' ₽' : 'Нет данных';
const categories = {
  warehouse: 'Склад', retail: 'Торговля', office: 'Офис',
  industrial: 'Производство', production: 'Производство', building: 'Здание',
  'food-service': 'Общепит', flexible: 'Свободное назначение',
};
const labels = {
  area_m2: ['Площадь', 'м²'], district: ['Район'], floor: ['Этаж'],
  ceiling_height_m: ['Высота потолка', 'м'], power_kw: ['Выделенная мощность', 'кВт'],
  temperature_mode: ['Температурный режим'], floor_load_t_m2: ['Нагрузка на пол', 'т/м²'],
  truck_access: ['Подъезд грузового транспорта'], truck_access_count: ['Количество подъездов'],
  separate_entrance: ['Отдельный вход'], entrance: ['Вход'], ventilation: ['Вентиляция'], parking: ['Парковка'],
  rent_month_rub: ['Аренда', '₽/мес.'], minutes_to_stop: ['Время до остановки', 'мин'],
  office_class: ['Класс офиса'],
  pedestrian_traffic_level: ['Пешеходный трафик'], display_windows: ['Витрины'],
  first_line_entrance: ['Вход с первой линии'], kitchen_exhaust: ['Вытяжка'],
  office_layout: ['Планировка'], on_site_parking: ['Парковка'], loading_ramp: ['Пандус'],
  minutes_to_center: ['Время до центра', 'мин'], minutes_to_arterial: ['Время до магистрали', 'мин'],
  minutes_to_city_exit: ['Время до выезда из города', 'мин'],
};
const values = { heated: 'Отапливаемое', unheated: 'Без отопления', cold: 'Холодное' };
const availability = { available: 'Доступность подтверждена', unavailable: 'Недоступно', unknown: 'Доступность нужно уточнить' };
const offers = window.LOCA_BIZ_OFFERS.slice();
const params = new URLSearchParams(location.search);
const key = offer => offer.id ?? [offer.platform, offer.external_id].join(':');
const rate = offer => {
  if (offer.deal !== 'sale' && offer.historical && offer.price_period !== 'month') return null;
  if (numeric(offer.price_per_m2_rub) && offer.price_per_m2_rub > 0) return offer.price_per_m2_rub;
  const { rent_month_rub: rent, area_m2: area } = offer.filter_values;
  if (offer.deal === 'sale') return numeric(offer.price_total_rub) && numeric(area) && area > 0 ? offer.price_total_rub / area : null;
  return numeric(rent) && rent > 0 && numeric(area) && area > 0 ? rent / area : null;
};
const create = (tag, content) => {
  const element = document.createElement(tag);
  if (content !== undefined) element.textContent = content;
  return element;
};
const describe = (value, unit) => {
  if (value === null || value === undefined || value === '') return 'Нет данных';
  if (typeof value === 'boolean') return value ? 'Да' : 'Нет';
  if (numeric(value)) return [format.format(value), unit].filter(Boolean).join(' ');
  return values[value] ?? value;
};

let current;
let saved;

function storageRead(offer) {
  try {
    return JSON.parse(localStorage.getItem('locabiz:preview:' + key(offer))) ?? {};
  } catch {
    return {};
  }
}
function persist() {
  try {
    localStorage.setItem('locabiz:preview:' + key(current), JSON.stringify(saved));
  } catch {
    showStatus('Браузер ограничил локальное сохранение.');
  }
}
function showStatus(message) {
  set('load-status', message);
  $('load-status').hidden = !message;
}
function setSource(url) {
  const link = $('source');
  link.hidden = true;
  link.removeAttribute('href');
  try {
    const parsed = new URL(url);
    if (['https:', 'http:'].includes(parsed.protocol)) {
      link.href = parsed.href;
      link.hidden = false;
    }
  } catch {
    // An offer can omit its source URL.
  }
  set('contact-note', link.hidden ? 'Ссылка для связи отсутствует.' : 'Откроется объявление на площадке. Там можно проверить доступность связи.');
}

function renderFacts(offer) {
  const fields = offer.filter_values;
  const visible = new Set(['area_m2', 'district', 'ceiling_height_m', 'power_kw']);
  for (const field of Object.keys(labels)) if (field in fields) visible.add(field);
  for (const field of Object.keys(fields)) {
    if (!['osm_id', 'rent_month_rub'].includes(field)) visible.add(field);
  }
  $('facts').replaceChildren(...Array.from(visible, field => {
    const [label, unit] = labels[field] ?? [field.replaceAll('_', ' ')];
    const item = create('div');
    item.append(create('dt', label), create('dd', describe(fields[field], unit)));
    return item;
  }));
}

function renderAbout(offer) {
  const fields = offer.filter_values;
  const area = numeric(fields.area_m2) ? ' площадью ' + describe(fields.area_m2, 'м²') : '';
  const type = categories[offer.property_type_slug] ?? 'Коммерческое помещение';
  const address = offer.address?.trim();
  const sentences = [type + area + (address ? ' по адресу ' + address.replace(/[.]+$/, '') : '') + '.'];
  const features = ['office_class', 'floor', 'ceiling_height_m', 'power_kw', 'entrance', 'separate_entrance', 'ventilation', 'truck_access', 'parking'];
  const known = features.filter(field => fields[field] != null && String(fields[field]).trim() !== '');
  if (known.length) {
    const items = known.map(field => {
      const [label, unit] = labels[field];
      return label.toLowerCase() + ' — ' + describe(fields[field], unit);
    });
    sentences.push('В объявлении указаны ' + items.join(', ') + '.');
  }
  const price = offer.price_total_rub ?? fields.rent_month_rub;
  if (numeric(price)) {
    const sale = offer.deal === 'sale';
    const monthly = !sale && (!offer.historical || offer.price_period === 'month');
    const unitRate = rate(offer);
    const perMeter = unitRate === null ? '' : ', или ' + money(unitRate) + ' за м²' + (monthly ? ' в месяц' : '');
    sentences.push((sale ? 'Цена продажи' : 'Арендная ставка') + ' в объявлении — ' + money(price) +
      (monthly ? ' в месяц' : '') + perMeter + '.');
  }
  if (offer.historical) sentences.push('Предложение из архива. Актуальность нужно уточнить.');
  const description = offer.description?.trim() ?? '';
  $('about').hidden = false;
  set('about-text', sentences.join(' '));
  set('about-description', description);
  $('about-description').hidden = !description;
}

function showCriterionValue(field, value, unit) {
  if (field === 'pedestrian_traffic_level' && value != null) {
    return ['низкий', 'средний', 'высокий'][value] ?? describe(value, unit);
  }
  return describe(value, unit);
}

function renderRating(offer) {
  const { rating, score, criteria } = offer;
  const checks = criteria?.length ? criteria : (rating?.factors ?? []).flatMap(factor =>
    (factor.checks ?? []).map(check => ({ field: factor.field, ...check }))
  );
  const body = $('rating-body');
  body.replaceChildren();
  const factors = (rating?.factors ?? []).filter(factor =>
    numeric(factor.weight) && factor.weight > 0 && numeric(factor.earned)
  );
  $('rating').hidden = !checks.length && !numeric(score) && !factors.length;
  if (numeric(score)) {
    const coverage = numeric(rating?.coverage) ? ' · Покрытие данных ' + describe(rating.coverage, '%') : '';
    body.append(create('p', 'Соответствие запросу ' + format.format(score) + ' из 100' + coverage));
  }
  if (factors.length) {
    const chart = create('ul');
    chart.className = 'rating-chart';
    chart.setAttribute('aria-label', 'Баллы модели по критериям');
    for (const factor of factors) {
      const label = labels[factor.field]?.[0] ?? factor.field.replaceAll('_', ' ');
      const status = { unknown: 'Нет данных', partial: 'Частично', unmet: 'Не выполнено' }[factor.status];
      const points = format.format(factor.earned) + ' из ' + format.format(factor.weight);
      const row = create('li');
      const caption = create('span', label + (status ? ' · ' + status : ''));
      const bar = create('progress');
      bar.max = factor.weight;
      bar.value = factor.earned;
      bar.setAttribute('aria-label', label + ': ' + points + (status ? ', ' + status : ''));
      row.append(caption, bar, create('strong', points));
      chart.append(row);
    }
    body.append(chart);
  }
  const groups = new Map();
  for (const check of checks) {
    const groupKey = [check.field, check.kind, check.status].join(':');
    if (!groups.has(groupKey)) groups.set(groupKey, []);
    groups.get(groupKey).push(check);
  }
  const sections = { matched: [], different: [], unknown: [] };
  for (const group of groups.values()) {
    const first = group[0];
    const [label, unit] = labels[first.field] ?? [first.field.replaceAll('_', ' ')];
    const target = group.map(check => {
      const operator = { gte: 'от ', lte: 'до ', eq: '' }[check.operator] ?? '';
      return operator + showCriterionValue(first.field, check.target, unit);
    }).join(' и ');
    const wanted = first.kind === 'preference' ? 'предпочтение' : 'условие запроса';
    const actual = showCriterionValue(first.field, first.actual, unit);
    const detail = first.status === 'unknown' ? label.toLowerCase() : label.toLowerCase() + ' — ' + actual;
    const line = detail + ' (' + wanted + ' — ' + target + ')';
    const bucket = first.status === 'met' ? 'matched' : first.status === 'unknown' ? 'unknown' : 'different';
    sections[bucket].push(line);
  }
  const narrative = [
    sections.matched.length ? 'По вашим условиям совпадают ' + sections.matched.join(', ') + '.' : '',
    sections.different.length ? 'Есть отклонения по следующим параметрам: ' + sections.different.join(', ') + '.' : '',
    sections.unknown.length ? 'Перед просмотром стоит уточнить следующие параметры: ' + sections.unknown.join(', ') + '.' : '',
  ].filter(Boolean).join(' ');
  if (narrative) body.append(create('p', narrative));
}

function renderComparison(offer) {
  const field = 'property_type_slug';
  const baseRate = rate(offer);
  const related = offers.filter(other =>
    key(other) !== key(offer) &&
    offer[field] && other[field] === offer[field] &&
    (other.deal ?? 'rent') === (offer.deal ?? 'rent') &&
    (offer.osm_id == null || other.osm_id !== offer.osm_id) &&
    rate(other) !== null
  );
  const targetArea = offer.filter_values.area_m2;
  related.sort((a, b) => Math.abs(a.filter_values.area_m2 - targetArea) - Math.abs(b.filter_values.area_m2 - targetArea));
  const rows = related.slice(0, 4);
  renderRelated(offer, rows);
  $('market-summary').hidden = true;
  $('comparison').replaceChildren();
  if (baseRate === null || !rows.length) {
    set('comparison-note', 'В выгрузке недостаточно данных для сравнения по ставке за м².');
    return;
  }
  const unit = offer.deal === 'sale' ? 'за м²' : 'за м² в месяц';
  set('comparison-note', 'Взяли ' + rows.length + ' предложения того же назначения и типа сделки с ближайшей площадью, исключив объявления из этого здания. Показаны цены из объявлений ' + unit + '.');
  const rates = rows.map(rate).sort((a, b) => a - b);
  const median = (rates[Math.floor((rates.length - 1) / 2)] + rates[Math.floor(rates.length / 2)]) / 2;
  const difference = (baseRate / median - 1) * 100;
  const comparison = Math.abs(difference) < 0.005 ? 'На уровне медианы' :
    'На ' + format.format(Math.abs(difference)) + '% ' + (difference > 0 ? 'выше' : 'ниже') + ' медианы';
  set('market-summary', comparison + ' · Медиана ' + money(median) + ' · Диапазон ' + money(rates[0]) + ' – ' + money(rates.at(-1)));
  $('market-summary').hidden = false;
  const max = Math.max(baseRate, ...rows.map(rate));
  for (const row of [offer, ...rows]) {
    const item = create('div');
    item.className = 'comparison-row';
    const name = row === offer ? create('strong', 'Этот объект') : create('a', row.address || row.name);
    if (row !== offer) name.href = '?offer=' + encodeURIComponent(key(row));
    const bar = create('progress');
    bar.max = max;
    bar.value = rate(row);
    bar.setAttribute('aria-label', row.name + ': ' + money(rate(row)) + ' ' + unit);
    item.append(name, bar, create('span', money(rate(row))));
    $('comparison').append(item);
  }
}

function renderRelated(offer, rows) {
  $('related').hidden = !rows.length;
  const action = $('compare-action');
  const remaining = new Set(rows.map(key));
  const selected = new Set((saved.comparison ?? []).filter(id => remaining.has(id)));
  const updateSelection = () => {
    action.disabled = selected.size === 0;
    set('compare-count', 'Выбрано объектов: ' + (selected.size + 1));
    set('compare-status', '');
  };
  action.onclick = () => {
    try {
      localStorage.setItem('locabiz:comparison', JSON.stringify([key(offer), ...selected]));
      saved.comparison = [...selected];
      persist();
      set('compare-status', 'Выбор сохранён. Страница сравнения появится позже.');
    } catch {
      set('compare-status', 'Браузер ограничил сохранение выбора.');
    }
  };
  $('related-list').replaceChildren(...rows.map(other => {
    const card = create('article');
    const photo = create('div', 'Фото');
    photo.className = 'photo-placeholder';
    const name = create('a', other.name);
    name.href = '?offer=' + encodeURIComponent(key(other));
    const box = create('input');
    box.type = 'checkbox';
    box.checked = selected.has(key(other));
    box.setAttribute('aria-label', 'Выбрать для сравнения: ' + other.name + ', ' + (other.address || 'адрес не указан'));
    box.addEventListener('change', () => {
      if (box.checked) selected.add(key(other));
      else selected.delete(key(other));
      updateSelection();
    });
    const label = create('label');
    label.append(box, 'Выбрать');
    card.append(photo, name, create('p', other.address || 'Адрес не указан'), label);
    return card;
  }));
  updateSelection();
}

function calculate() {
  const ids = ['rent', 'fixed', 'check', 'variable', 'days', 'orders', 'investment'];
  const [rent, fixed, check, variable, days, orders, investment] = ids.map(id => $(id).valueAsNumber);
  const valid = ids.slice(0, 5).every(id => $(id).validity.valid);
  const margin = 1 - variable / 100;
  const cost = rent + fixed;
  const minimum = valid ? Math.ceil(cost / (check * margin * days)) : NaN;
  const revenue = orders * days * check;
  const profit = valid && $('orders').validity.valid
    ? Math.round((revenue * margin - cost) * 100) / 100 : NaN;
  const outcome = !numeric(profit) ? 'Заполните обязательные поля' :
    profit > 0 ? 'В плюсе' : profit < 0 ? 'В минусе' : 'В ноль';
  set('verdict', outcome);
  const fieldNames = ['аренда', 'постоянные расходы', 'средний чек', 'процент переменных расходов', 'рабочие дни', 'покупки в день'];
  const pending = fieldNames.filter((_, index) => !$(ids[index]).validity.valid);
  const result = profit > 0 ? 'останется ' + money(profit) :
    profit < 0 ? 'не хватит ' + money(-profit) + ' для покрытия расходов' : 'выручка полностью покроет расходы';
  set('scenario-summary', numeric(profit)
    ? 'При ' + format.format(orders) + ' покупках в день выручка за месяц составит ' + money(revenue) + '. После учтённых расходов ' + result + '.'
    : pending.length ? 'Заполните или проверьте поля: ' + pending.join(', ') + '.' : 'Проверьте введённые значения.');
  $('scenario-result').dataset.outcome = numeric(profit) ? String(Math.sign(profit)) : '';
  set('break-even', numeric(minimum) ? format.format(minimum) + ' покупок в день' : '—');
  set('profit', numeric(profit) ? money(profit) : '—');
  const payback = profit > 0 && $('investment').validity.valid ? investment / profit : NaN;
  set('payback', numeric(payback) ? format.format(payback) + ' мес.' : (profit <= 0 ? 'Нет положительного результата' : '—'));
}

const paymentNames = ['Коммунальные платежи', 'Эксплуатация и обслуживание', 'Прочие расходы'];
const paymentFields = paymentNames.map(name => {
  const fieldset = create('fieldset');
  const statusLabel = create('label', 'Статус платежа');
  const status = create('select');
  for (const [value, text] of [['unknown', 'Не знаю'], ['included', 'Включено в аренду'], ['extra', 'Оплачивается отдельно']]) {
    const option = create('option', text);
    option.value = value;
    status.append(option);
  }
  statusLabel.append(status);
  const amountLabel = create('label', 'Сумма, ₽/мес.');
  const amount = create('input');
  amount.type = 'number';
  amount.min = '0';
  amount.step = 'any';
  amountLabel.append(amount);
  fieldset.append(create('legend', name), statusLabel, amountLabel);
  $('cost-payments').append(fieldset);
  return { name, status, amountLabel, amount };
});

function calculateCosts() {
  const rent = $('cost-rent');
  const fields = paymentFields.filter(({ status, amountLabel, amount }) => {
    const separate = status.value === 'extra';
    amountLabel.hidden = !separate;
    amount.disabled = !separate;
    return separate;
  });
  const valid = rent.validity.valid && fields.every(({ amount }) => amount.validity.valid);
  const total = fields.reduce((sum, { amount }) => sum + (numeric(amount.valueAsNumber) ? amount.valueAsNumber : 0), rent.valueAsNumber);
  const area = current.filter_values.area_m2;
  const unknown = paymentFields.filter(({ status, amount }) =>
    status.value === 'unknown' || (status.value === 'extra' && !numeric(amount.valueAsNumber))
  );
  const partial = unknown.length > 0;
  set('cost-total-label', partial ? 'Известные расходы в месяц' : 'Расходы на помещение в месяц');
  set('cost-rate-label', partial ? 'Известные расходы на м² в месяц' : 'Расходы на м² в месяц');
  set('cost-total', valid ? money(total) : '—');
  set('cost-rate', valid && numeric(area) && area > 0 ? money(total / area) : '—');
  set('cost-summary', !valid ? 'Укажите аренду и проверьте, что суммы неотрицательные.' :
    partial ? 'Ещё нужно уточнить: ' + unknown.map(({ name }) => name.toLowerCase()).join(', ') + '.' :
    'В итог вошли аренда и все указанные отдельные платежи.');
}

function showEconomyMode() {
  const costs = $('cost-mode').checked;
  $('profit-panel').hidden = costs;
  $('cost-panel').hidden = !costs;
}

function draw(offer) {
  current = offer;
  $('main').removeAttribute('data-awaiting');
  saved = storageRead(offer);
  document.title = offer.name + ' · LocaBiz';
  set('category', categories[offer.property_type_slug] ?? 'Коммерческое помещение');
  set('title', offer.name);
  set('address', offer.address || 'Адрес не указан');
  const sale = offer.deal === 'sale';
  set('price-label', sale ? 'Цена продажи в выгрузке' : 'Цена аренды в выгрузке');
  set('price', money(offer.price_total_rub ?? offer.filter_values.rent_month_rub));
  const unitRate = rate(offer);
  set('rate', unitRate === null ? '' : money(unitRate) + (sale ? ' / м²' : ' / м² в месяц'));
  const checkedAt = new Date(offer.availability_checked_at ?? '');
  const date = Number.isFinite(checkedAt.getTime()) ? ' · ' + checkedAt.toLocaleDateString('ru-RU', { timeZone: 'Europe/Saratov' }) : '';
  const observed = offer.observed_on ?? offer.source_period;
  set('availability', offer.historical
    ? 'Архивное объявление' + (observed ? ' · ' + observed : '')
    : (availability[offer.availability] ?? availability.unknown) + date);
  const osmId = offer.osm_id ?? offer.filter_values.osm_id;
  $('map-link').hidden = !osmId && !offer.address;
  const mapParams = new URLSearchParams();
  if (osmId) mapParams.set('osm_id', osmId);
  if (offer.address) mapParams.set('address', offer.address);
  if (offer.platform && offer.external_id) {
    mapParams.set('platform', offer.platform);
    mapParams.set('external_id', offer.external_id);
  }
  $('map-link').href = 'team-map.html?' + mapParams;
  set('source', sale ? 'Написать продавцу ↗' : 'Написать арендодателю ↗');
  setSource(offer.source_url);
  updateSave();
  renderFacts(offer);
  renderAbout(offer);
  renderRating(offer);
  renderComparison(offer);
  $('economy').hidden = sale;
  $('economy-link').hidden = sale;
  $('calculator').reset();
  $('rent').value = offer.filter_values.rent_month_rub ?? '';
  $('cost-calculator').reset();
  $('cost-rent').value = $('rent').value;
  const warehouse = offer.property_type_slug === 'warehouse';
  $('economy-modes').hidden = warehouse;
  set('economy-heading', warehouse ? 'Расходы на склад' : 'Экономика аренды');
  $('cost-mode').checked = warehouse || ['industrial', 'production'].includes(offer.property_type_slug);
  $('profit-mode').checked = !$('cost-mode').checked;
  $('landlord-question').hidden = sale;
  const rent = offer.filter_values.rent_month_rub;
  $('landlord-message').value = 'Здравствуйте! Подскажите, что входит в ' +
    (numeric(rent) ? 'арендную ставку ' + money(rent) + ' в месяц' : 'арендную ставку') +
    ' по объявлению' + (offer.address ? ' по адресу ' + offer.address : '') +
    '? Какие коммунальные и эксплуатационные платежи оплачиваются отдельно и сколько они составляли летом и зимой?';
  set('copy-landlord-status', '');
  calculate();
  calculateCosts();
  showEconomyMode();
}

function updateSave() {
  $('save').setAttribute('aria-pressed', String(Boolean(saved.favorite)));
  set('save', saved.favorite ? 'Сохранено' : 'Сохранить');
}

$('save').addEventListener('click', () => {
  saved.favorite = !saved.favorite;
  updateSave();
  persist();
});
$('calculator').addEventListener('input', calculate);
$('calculator').addEventListener('submit', event => event.preventDefault());
$('cost-calculator').addEventListener('input', calculateCosts);
$('cost-calculator').addEventListener('submit', event => event.preventDefault());
$('profit-mode').addEventListener('change', showEconomyMode);
$('cost-mode').addEventListener('change', showEconomyMode);
$('copy-landlord-message').addEventListener('click', async () => {
  const message = $('landlord-message');
  try {
    await navigator.clipboard.writeText(message.value);
    set('copy-landlord-status', 'Вопрос скопирован.');
  } catch {
    message.focus();
    message.select();
    set('copy-landlord-status', 'Текст выделен. Нажмите Ctrl+C, чтобы скопировать.');
  }
});
async function start() {
  const offerId = params.get('offer');
  const osmId = params.get('osm_id');
  const listing = offers.find(offer => key(offer) === offerId) ??
    offers.find(offer => osmId && String(offer.osm_id) === osmId);
  const id = params.get('id');
  if (!id) {
    if (!listing && (offerId || osmId)) {
      $('main').setAttribute('data-awaiting', '');
      showStatus('Запрошенного объекта в локальной выборке нет.');
      return;
    }
    draw(listing ?? offers[0]);
    return;
  }
  $('main').setAttribute('data-awaiting', '');
  let context;
  try {
    if (params.get('from') !== 'catalog') {
      context = JSON.parse(sessionStorage.getItem('locabiz:result:' + id));
    }
  } catch {
    // The full object can still be fetched from the API.
  }
  const withRating = property => ({
    ...property,
    rating: context?.rating ?? property.rating,
    score: context?.score ?? property.score,
    criteria: context?.criteria ?? property.criteria,
  });
  const api = window.LocaBizCatalog;
  const merge = (property, slugs) => withRating(api.merge(property, offers, slugs));
  if (context?.property?.id === id && context.property.filter_values) {
    const offer = merge(context.property);
    if (offer.property_type_slug || !offer.property_type_id) {
      draw(offer);
      return;
    }
    showStatus('Загружаем тип помещения…');
    const slugs = await api.types().catch(() => null);
    showStatus('');
    draw(merge(context.property, slugs));
    return;
  }
  showStatus('Загружаем объявление из бэкенда…');
  try {
    const [property, slugs] = await Promise.all([
      api.get('/api/v1/properties/' + encodeURIComponent(id)),
      api.types().catch(() => null),
    ]);
    if (!property.id || !property.name || !property.filter_values) throw new Error('Invalid property');
    showStatus('');
    draw(merge(property, slugs));
  } catch {
    showStatus('Не удалось загрузить объект из бэкенда. Проверьте, запущен ли API.');
  }
}

start();
