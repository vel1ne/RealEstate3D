'use strict';

window.LocaBizCatalog = (() => {
  const base = document.querySelector('meta[name="locabiz-api"]')?.content ||
    'http://' + (location.hostname || 'localhost') + ':8000';
  async function get(path) {
    const response = await fetch(new URL(path, base), { signal: AbortSignal.timeout(8000) });
    if (!response.ok) throw new Error('HTTP ' + response.status);
    return response.json();
  }
  async function types() {
    const rows = await get('/api/v1/property-types/');
    return new Map(rows.map(row => [row.id, row.slug]));
  }
  function merge(property, archived, slugs) {
    const known = archived.find(offer => property.source_url && offer.source_url === property.source_url);
    return {
      ...known, ...property,
      property_type_slug: property.property_type_slug ?? slugs?.get(property.property_type_id) ?? known?.property_type_slug,
      osm_id: property.filter_values.osm_id ?? known?.osm_id,
      historical: false, price_total_rub: null, price_per_m2_rub: null, price_period: 'month',
    };
  }
  async function offers(archived) {
    if (location.protocol === "file:") return archived;
    const [properties, slugs] = await Promise.all([
      get("/api/v1/properties/"), types().catch(() => null),
    ]);
    const live = properties.map(property => merge(property, archived, slugs));
    const archiveKeys = new Set(live.filter(offer => offer.external_id).map(offer => offer.platform + ":" + offer.external_id));
    return [...live, ...archived.filter(offer => !archiveKeys.has(offer.platform + ":" + offer.external_id))];
  }
  return { get, types, merge, offers };
})();
