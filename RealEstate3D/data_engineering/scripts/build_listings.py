"""Build a reproducible SQLite handoff from the Saratov listing exports."""

import argparse
from datetime import date, datetime
from html import unescape
import io
import math
from pathlib import Path
import re
import sqlite3
import subprocess
from tempfile import TemporaryDirectory

from openpyxl import load_workbook

from address_keys import address_key, clean


ALIASES = {
 'id':('id','cianid','itemid','item.id','id объявления'),
 'link':('ссылка','ссылка на объявление','fullurl','url','item.url'),
 'address':('адрес','address.full','item.geo.address','item.address'),
 'lat':('широта','item.geo.coords.lat','latitude'),
 'lon':('долгота','item.geo.coords.lng','longitude'),
 'area':('общая.площадь','общая_площадь','общая','площадь','area'),
 'price':('цена','item.price','prices.rur','pricetotalrur','pricestring'),
 'category':('назначение','категория','тип','item.title'),
 'currency':('цена_валюта','bargainterms.currency','item.formattedprice.currencysign'),
 'price_display':('pricestring','item.formattedprice.formatedstring'),
 'rent_total_rub':('pricetotalpermonthrur','pricesmonthly.rur'),
 'sale_total_rub':('pricetotalrur',),
 'title':('название','заголовок','item.title'),
 'purpose':('возможное назначение',),
 'floor':('этаж',),
 'levels':('этажность',),
 'ceiling':('высота потолков, м','высота_потолков','высота.потолков','потолок'),
 'power':('мощность_электросети','мощность.электросети','electricitypower'),
 'entrance':('отдельный_вход','отдельный.вход','вход'),
 'description':('описание','item.description','description'),
 'loaded':('загружено',),
 'deal':('типсделки','тип_сделки','тип.сделки','офер'),
 'price_basis':('цена_база','bargainterms.paymentperiod','pricestring'),
 'type_building':('тип_здания','тип.здания','здание'),
 'parking':('парковка',),
}

DUPLICATE = "25 год 4 кв Коммерческая продажа Саратов.xlsx"
ORIGINAL = "241129 Коммерческая Саратов.xlsx"
DEALS = {
    "сдам": "rent", "аренда": "rent", "rent": "rent",
    "продам": "sale", "продажа": "sale", "sale": "sale",
    "сниму": "wanted_rent", "куплю": "wanted_sale",
    "переуступка права аренды": "lease_assignment",
}
CATEGORIES = {
    "land": r"земел|коммерческ[а-я]+ земл|land|\bзу\b",
    "garage": r"гараж|гаражный|garage|машино.?мест|parking",
    "hotel": r"гостиниц|отел|хостел|hotel",
    "business": r"готового бизнеса|готовый бизнес|business",
    "production": r"производств|цех|мастерск|автосервис|автомой|industr",
    "warehouse": r"склад|ангар|холодильн|warehouse",
    "office": r"офис|коворкинг|office",
    "retail": r"торгов|магазин|павильон|кафе|ресторан|аптек|пвз|shopping|retail|publiccatering|общепит",
    "flexible": r"свободного назначения|свободное назначение|freeappointment|\bпсн\b",
    "building": r"^здание\b|\bbuilding(?:sale|rent)\b|^продажа здания|^аренда здания",
}

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE import_files (
    source_file TEXT PRIMARY KEY,
    duplicate_of TEXT REFERENCES import_files(source_file),
    listing_rows INTEGER NOT NULL
);
CREATE TABLE listings (
    platform TEXT NOT NULL,
    external_id TEXT NOT NULL,
    osm_id INTEGER,
    PRIMARY KEY (platform, external_id)
);
CREATE TABLE listing_observations (
    source_file TEXT NOT NULL REFERENCES import_files(source_file),
    source_sheet TEXT NOT NULL,
    source_row INTEGER NOT NULL,
    platform TEXT NOT NULL,
    external_id TEXT NOT NULL,
    source_period TEXT NOT NULL,
    observed_on TEXT,
    observed_raw TEXT,
    url TEXT,
    deal TEXT NOT NULL,
    deal_raw TEXT,
    category TEXT NOT NULL,
    category_raw TEXT,
    purpose_raw TEXT,
    title TEXT,
    description TEXT,
    address TEXT,
    address_scope TEXT NOT NULL,
    street_key TEXT,
    house_key TEXT,
    lat REAL,
    lon REAL,
    area_raw TEXT,
    area_m2 REAL,
    price_raw TEXT,
    price_basis_raw TEXT,
    price_display_raw TEXT,
    currency_raw TEXT,
    price_total_rub REAL,
    price_per_m2_rub REAL,
    price_period TEXT,
    price_method TEXT,
    floor TEXT,
    building_floors TEXT,
    ceiling_m REAL,
    power_kw REAL,
    entrance TEXT,
    parking TEXT,
    building_type TEXT,
    PRIMARY KEY (source_file, source_sheet, source_row),
    FOREIGN KEY (platform, external_id) REFERENCES listings(platform, external_id)
);
CREATE INDEX observations_by_listing
    ON listing_observations(platform, external_id, observed_on);
CREATE INDEX observations_by_category
    ON listing_observations(address_scope, deal, category);
"""


def workbooks(source, unrar):
    for path in sorted(source.iterdir()):
        if path.suffix.casefold() == ".xlsx" and not path.name.startswith("~$"):
            yield path.name, path
        elif path.suffix.casefold() == ".rar":
            members = subprocess.run(
                [unrar, "lb", "-p-", str(path)], capture_output=True, check=True, timeout=30
            ).stdout.decode("cp866").splitlines()
            for member in members:
                if member.casefold().endswith(".xlsx"):
                    data = subprocess.run(
                        [unrar, "p", "-inul", "-p-", str(path), member],
                        capture_output=True, check=True, timeout=60,
                    ).stdout
                    yield f"{path.name} / {member}", io.BytesIO(data)


def source_period(filename, sheet):
    if re.match(r"\d{6} ", filename):
        period = "2024-08/09" if filename.startswith("2409") else "2024-11/12"
    elif filename.startswith("25"):
        quarter = re.search(r"([1-4])\s*кв", filename)[1]
        period = f"2025-Q{quarter}"
    else:
        period = "2026-Q1" if filename.startswith("26") else "2026-Q2"
    source_label = filename.split(" / ")[0] if not filename.startswith(("26", "Парсинг")) else sheet
    return period, "rent" if "аренда" in clean(source_label) else "sale"


def raw(value):
    if value is None:
        return None
    result = str(value).strip()
    return result if clean(result) not in {"", "-", "—", "нет данных", "null", "nan", "none", "#n/a"} else None


def number(value):
    if value is None:
        return None
    try:
        result = float(re.sub(r"\s+", "", str(value)).replace(",", "."))
    except ValueError:
        return None
    return result if math.isfinite(result) else None


def positive(value):
    result = number(value)
    return result if result is not None and result > 0 else None


def area_in_square_metres(value):
    text = clean(value)
    match = re.fullmatch(r"(\d(?:[\d\s]*\d)?(?:[.,]\d+)?)\s*,?\s*(м²|м2|кв\.?\s*м\.?|сот(?:ка|ки|ок)?\.?|га)", text)
    if not match:
        return positive(value)
    area = positive(match[1])
    if area is None:
        return None
    unit = match[2]
    factor = 10000 if unit == "га" else 100 if unit.startswith("сот") else 1
    return area * factor


def scalar_amount(value):
    numeric = positive(value)
    if numeric is not None:
        return numeric
    match = re.match(r"^\s*(\d[\d\s]*(?:[.,]\d+)?)\s*(?:₽|руб\.?)(?![а-я])", unescape(raw(value) or ""), re.I)
    return positive(match[1]) if match else None


def observation_date(value):
    if isinstance(value, date):
        return value.date().isoformat() if isinstance(value, datetime) else value.isoformat()
    value = raw(value) or ""
    for pattern in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value[:10], pattern).date().isoformat()
        except ValueError:
            continue
    return None


def external_id(platform, value, url):
    match = re.fullmatch(r"(\d{6,})(?:\.0)?", raw(value) or "")
    if match is None:
        pattern = r"_(\d{6,})(?:[/?#]|$)" if platform == "avito" else r"/(\d{6,})(?:[/?#]|$)"
        match = re.search(pattern, url or "")
    return match[1] if match else None


def classify(value):
    label = clean(value).split(",")[0] if value else ""
    matches = [category for category, pattern in CATEGORIES.items() if re.search(pattern, label)]
    return matches[0] if len(matches) == 1 else "unclassified"


def normalized_price(fields, deal, area, platform):
    if deal not in {"rent", "sale"}:
        return (None,) * 4
    period = "month" if deal == "rent" else "sale"
    explicit = positive(fields["rent_total_rub" if deal == "rent" else "sale_total_rub"])
    if explicit:
        return explicit, round(explicit / area, 2) if area else None, period, "structured_rub_total"

    display = unescape(raw(fields["price_display"]) or raw(fields["price"]) or "")
    basis = " ".join(clean(" ".join(filter(None, (raw(fields["price_basis"]), display)))).split())
    currency = clean(fields["currency"])
    if re.search(r"\b(?:usd|eur)\b|[$€]", f"{currency} {basis}") or (
        currency and currency not in {"rub", "rur", "₽", "руб", "руб.", "рубль"}
    ):
        return (None,) * 4
    # Avito item.price can be the whole monthly total while the visible quote is per m².
    amount = scalar_amount(display) or scalar_amount(fields["price"])
    if amount is None:
        return (None,) * 4
    per_area = bool(re.search(r"(?:за|/)\s*(?:1\s*)?(?:м²|м2|кв\.?\s*м)|per.?square", basis))
    if platform == "cian" and not re.search(r"руб|₽", display):
        # A payment period alone does not distinguish an amount from a rate.
        return (None,) * 4
    if deal == "rent":
        if re.search(r"за год|в год|годов|annual|yearly", basis):
            amount /= 12
        elif not re.search(r"месяц|monthly", basis):
            return (None,) * 4
    if per_area:
        return round(amount * area, 2) if area else None, round(amount, 2), period, "quoted_per_m2"
    return round(amount, 2), round(amount / area, 2) if area else None, period, "quoted_total"


def read_observations(filename, file):
    workbook = load_workbook(file, read_only=True, data_only=True)
    try:
        for sheet in workbook:
            title = clean(sheet.title)
            platform = "avito" if "авито" in title else "cian" if "циан" in title else None
            if platform is None:
                continue
            period, default_deal = source_period(filename, sheet.title)
            sheet.reset_dimensions()
            rows = sheet.values
            headings = next(rows, ())
            lookup = {}
            for index, value in enumerate(headings):
                if value is not None:
                    lookup.setdefault(clean(value), []).append(index)
            columns = {
                name: [index for alias in aliases for index in lookup.get(alias, ())]
                for name, aliases in ALIASES.items()
            }
            address_parts = [ix[0] for name, ix in lookup.items() if re.fullmatch(r"address\.address\d+", name)]
            for row_number, cells in enumerate(rows, start=2):
                fields = {
                    name: next((cells[ix] for ix in indices if ix < len(cells) and raw(cells[ix]) is not None), None)
                    for name, indices in columns.items()
                }
                url = raw(fields["link"])
                offer_id = external_id(platform, fields["id"], url)
                if offer_id is None:
                    if url:
                        raise ValueError(f"{filename}, {sheet.title}, row {row_number}: unknown offer ID")
                    continue
                address = raw(fields["address"]) or ", ".join(
                    str(cells[ix]).strip() for ix in address_parts if ix < len(cells) and raw(cells[ix])
                ) or None
                city_parts = re.split(r"[,;]", clean(address))
                scope = "unknown"
                if address:
                    scope = "saratov" if any(
                        re.fullmatch(r"(?:(?:г\.?|город)\s*)?саратов", part.strip()) for part in city_parts
                    ) or re.match(r"^(?:г\.\s*)?саратов\s+(?:ул\.|улица|проспект|район)", clean(address)) else "other_or_unclear"
                street, house = address_key(address) or (None, None)
                lat, lon = number(fields["lat"]), number(fields["lon"])
                if lat is None or lon is None or abs(lat) > 90 or abs(lon) > 180 or (lat, lon) == (0, 0):
                    lat = lon = None
                deal = DEALS.get(clean(fields["deal"]), default_deal)
                category = raw(fields["category"])
                area = area_in_square_metres(fields["area"])
                yield (
                    filename, sheet.title, row_number, platform, offer_id, period,
                    observation_date(fields["loaded"]), raw(fields["loaded"]), url,
                    deal, raw(fields["deal"]), classify(category), category, raw(fields["purpose"]),
                    raw(fields["title"]), raw(fields["description"]), address, scope,
                    " ".join(filter(None, street)) if street else None, house, lat, lon,
                    raw(fields["area"]), area, raw(fields["price"]), raw(fields["price_basis"]),
                    raw(fields["price_display"]), raw(fields["currency"]),
                    *normalized_price(fields, deal, area, platform),
                    raw(fields["floor"]), raw(fields["levels"]), positive(fields["ceiling"]),
                    positive(fields["power"]), raw(fields["entrance"]), raw(fields["parking"]),
                    raw(fields["type_building"]),
                )
    finally:
        workbook.close()


def build(source, target, unrar):
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        existing = sqlite3.connect(target.resolve().as_uri() + "?mode=ro", uri=True)
        try:
            if existing.execute("SELECT 1 FROM listings WHERE osm_id IS NOT NULL LIMIT 1").fetchone():
                raise ValueError("Target contains OSM links. Build to a separate file to preserve them.")
        finally:
            existing.close()
    with TemporaryDirectory(dir=target.parent) as temp:
        path = Path(temp) / target.name
        db = sqlite3.connect(path)
        try:
            db.executescript(SCHEMA)
            signatures = {}
            for filename, file in workbooks(source, unrar):
                rows = list(read_observations(filename, file))
                if not rows:
                    raise ValueError(f"No listing rows in {filename}")
                duplicate_of = None
                if filename in {ORIGINAL, DUPLICATE}:
                    signatures[filename] = [(row[3], row[4], row[7]) for row in rows]
                    if filename == DUPLICATE and signatures[filename] == signatures.get(ORIGINAL):
                        duplicate_of = ORIGINAL
                db.execute("INSERT INTO import_files VALUES (?, ?, ?)", (filename, duplicate_of, len(rows)))
                if duplicate_of is None:
                    db.executemany("INSERT OR IGNORE INTO listings(platform, external_id) VALUES (?, ?)",
                                   ((row[3], row[4]) for row in rows))
                    placeholders = ", ".join("?" for _ in rows[0])
                    db.executemany(f"INSERT INTO listing_observations VALUES ({placeholders})", rows)
            total = db.execute("SELECT COUNT(*) FROM listing_observations").fetchone()[0]
            if not total or db.execute("PRAGMA foreign_key_check").fetchone():
                raise ValueError("The import is empty or contains invalid references")
            if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                raise ValueError("SQLite integrity check failed")
            db.commit()
        finally:
            db.close()
        path.replace(target)
    print(f"{total} observations written to {target}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="directory containing XLSX and RAR exports")
    parser.add_argument("--target", type=Path, default=Path(__file__).resolve().parents[1]
                        / "data" / "processed" / "saratov_listings.sqlite")
    parser.add_argument("--unrar", default=r"C:\Program Files\WinRAR\UnRAR.exe")
    args = parser.parse_args()
    build(args.source, args.target, args.unrar)

