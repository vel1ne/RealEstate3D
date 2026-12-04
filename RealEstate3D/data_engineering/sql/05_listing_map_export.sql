-- One historical offer snapshot per platform and external ID for the building map.
WITH ranked AS (
    SELECT
        l.platform, l.external_id, l.osm_id, m.reason AS match_method,
        o.deal, o.category, o.area_m2, o.price_total_rub, o.price_per_m2_rub,
        o.price_period, o.observed_on, o.source_period,
        o.floor, o.entrance, o.ceiling_m, o.power_kw, o.parking,
        o.title, o.description,
        ROW_NUMBER() OVER (
            PARTITION BY l.platform, l.external_id
            ORDER BY
                CASE WHEN o.observed_on IS NULL THEN 1 ELSE 0 END,
                o.observed_on DESC, o.source_period DESC,
                o.source_file, o.source_sheet, o.source_row DESC
        ) AS position
    FROM listings AS l
    JOIN listing_osm_matches AS m
        ON m.platform = l.platform AND m.external_id = l.external_id AND m.osm_id = l.osm_id
    JOIN listing_observations AS o
        ON o.platform = l.platform AND o.external_id = l.external_id
    WHERE m.status IN ('linked', 'manual')
        AND o.address_scope = 'saratov'
        AND o.deal IN ('rent', 'sale')
        AND o.category <> 'land'
)
SELECT
    platform, external_id, osm_id, match_method, deal, category, area_m2,
    price_total_rub, price_per_m2_rub, price_period, observed_on, source_period,
    'historical' AS listing_status, floor, entrance, ceiling_m, power_kw, parking
/* local_ml_projection */
FROM ranked
WHERE position = 1
ORDER BY platform, external_id;
