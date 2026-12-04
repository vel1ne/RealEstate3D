"""Normalise Saratov street and house identifiers across OSM and cadastral sources."""
import re

ROAD_TYPES = {
    "ул": "улица", "ул-ца": "улица", "пр-кт": "проспект", "пр-т": "проспект",
    "просп": "проспект", "пр-д": "проезд", "пер": "переулок", "пл": "площадь",
    "наб": "набережная", "ш": "шоссе", "б-р": "бульвар", "тр": "тракт",
}
ROAD_TYPES.update({word: word for word in (
    *ROAD_TYPES.values(), "тупик", "аллея", "линия", "спуск", "переезд",
)})
HOUSE_MARKER = re.compile(r"(?:^|[ ,])(?:дом|д|здание|зд|владение|вл)\.?\s*№?\s*(?=\d)")
CITY = re.compile(r"(?:(?:город|г\.?)\s+)?саратов(?:\s+(?:город|г\.?))?")


def clean(value):
    return str(value or "").casefold().replace("ё", "е").strip()


def street_key(street):
    value = clean(street)
    value = re.sub(r"\b(?:имени|им)\.?\s+", "", value)
    value = re.sub(r"\s+(?:[а-я]\.\s*){1,3}$", "", value)
    value = re.sub(r"(?<=\d)-(?:й|я|ая|ый|ой)\b", "", value)
    words = re.findall(r"[а-яa-z0-9]+(?:-[а-яa-z0-9]+)*", value)
    if not words:
        return None
    kind = ROAD_TYPES.get(words[0]) or ROAD_TYPES.get(words[-1])
    if kind:
        words.pop(0 if words[0] in ROAD_TYPES else -1)
    return kind, " ".join(words)


def house_key(house):
    value = clean(house)
    value = re.sub(r"\s*(?:строение|стр\.?)\s*(?=\d)", "с", value)
    value = re.sub(r"\s*(?:корпус|корп\.?)\s*(?=\d)", "к", value)
    value = re.sub(r"[\s,]+", "", value)
    value = value.translate(str.maketrans("abcehkmoptxy", "авсенкмортху"))
    return value if re.fullmatch(r"\d+[а-я]?(?:[/\-]\d+[а-я]?)?(?:[ск]\d+[а-я]?)*", value) else None


def address_key(address):
    parts = [part.strip() for part in clean(address).split(",")]
    if re.fullmatch(r"саратовская (?:область|обл\.?)", parts[0]):
        parts.pop(0)
    if len(parts) < 2 or not CITY.fullmatch(parts[0]):
        return None
    body = ", ".join(parts[1:])
    marker = HOUSE_MARKER.search(body)
    if marker:
        street, house = body[:marker.start()].rstrip(", "), body[marker.end():]
    else:
        street, sep, house = body.rpartition(",")
        if not sep:
            return None
    street, house = street_key(street), house_key(house)
    return (street, house) if street and street[1] and house else None


def normalized_street(street):
    kind, name = street
    words = name.split()
    ordinal = [word for word in words if word.isdecimal()]
    if len(ordinal) == 1 and len(words) > 1 and kind in {"проезд", "переулок", "тупик", "линия"}:
        name = " ".join([ordinal[0], *(word for word in words if word != ordinal[0])])
    return kind, name


def city_key(address):
    # A bare number sign is a house marker only when it starts the final address part.
    if address:
        address = re.sub(r",\s*№\s*(?=\d)", ", д ", address)
    key = address_key(address)
    if not key:
        return None
    street, house = key
    return normalized_street(street), house
