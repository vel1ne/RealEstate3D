"""Render the offline map from processed roads and the optional retail CSV."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RETAIL_SOURCE = ROOT / 'data/raw/osm/retail_saratov_osm.csv'


def data(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


def script_json(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')


def retail_features(path):
    if not path.exists():
        return []
    features = []
    seen = set()
    with path.open(encoding='utf-8-sig', newline='') as source:
        for row in csv.DictReader(source, delimiter=';'):
            point_id = row['id']
            if not point_id or point_id in seen:
                continue
            latitude = float(row['Широта'])
            longitude = float(row['Долгота'])
            if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
                raise ValueError(f'Invalid retail coordinates for {point_id}')
            categories = [
                category for category in row['Рубрики'].split(' | ')
                if category and '=' not in category
            ]
            features.append({
                'type': 'Feature',
                'id': point_id,
                'geometry': {'type': 'Point', 'coordinates': [longitude, latitude]},
                'properties': {
                    'name': row['Название'],
                    'categories': categories,
                    'address': row['Адрес'],
                    'building_id': row['ID_здания'],
                    'hours': row['Время_работы'],
                },
            })
            seen.add(point_id)
    return features


def render_map(roads, points, stats):
    retail = retail_features(RETAIL_SOURCE)
    template = (ROOT / 'scripts/map_template.html').read_text(encoding='utf-8')
    page = template.replace('__ROADS_JSON__', script_json(roads))
    page = page.replace('__POINTS_JSON__', script_json(points))
    page = page.replace('__STATS_JSON__', script_json(stats))
    page = page.replace('__RETAIL_JSON__', script_json(retail))
    (ROOT / 'maps/saratov_trucks.html').write_text(page, encoding='utf-8')
    print(f'Map updated with {len(retail)} retail points.')


if __name__ == '__main__':
    render_map(
        data('data/processed/roads.geojson'),
        data('data/processed/point_constraints.geojson')['features'],
        data('data/processed/quality_report.json'),
    )
