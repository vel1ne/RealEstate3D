"""Classify rental descriptions using source categories as weak labels."""

from collections import Counter
import re

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import make_pipeline

TYPES = ("warehouse", "retail", "office", "production")
TERMS = {
    "warehouse": r"склад[а-я]*|ангар[а-я]*",
    "retail": r"магазин[а-я]*|кафе|торгов[а-я]*|ресторан[а-я]*",
    "office": r"офис[а-я]*|коворкинг[а-я]*",
    "production": r"цех[а-я]*|производств[а-я]*|мастерск[а-я]*",
}
NUMBER_FIELDS = {
    "ceiling_m": r"\b(?:высота потолк[а-я]*|потолки)\s*[:—–-]?\s*(\d{1,2}(?:[.,]\d+)?)\s*м\b",
    "power_kw": r"\b(?:электрическая мощность|мощность электросети)\s*[:—–-]?\s*(\d{1,4}(?:[.,]\d+)?)\s*квт\b",
}
TRUCK_BLOCK = re.compile(
    r"\b(?:въезд|заезд|подъезд)\s+(?:для\s+)?(?:фур[а-я]*|"
    r"грузов[а-я]*\s+транспорт[а-я]*)\s*[:—–-]?\s*(?:запрещ[её]н|невозможен|отсутствует)\b"
    r"|\bнет\s+(?:въезда|заезда|подъезда)\s+(?:для\s+)?фур[а-я]*\b"
)


def description(item):
    return " ".join((item.get("description") or "").casefold().replace("ё", "е").split())


def enrich_listings(cards, reviewed_keys):
    entries = [(osm, item) for osm, offers in cards.items() for item in offers if item["deal"] == "rent"]
    reviewed_buildings = {
        osm for osm, item in entries if (item["platform"], item["external_id"]) in reviewed_keys
    }
    # Keep one copy of each description and all reviewed buildings out of training.
    examples = {}
    for osm, item in entries:
        text = description(item)
        category = item["category"]
        if osm not in reviewed_buildings and category in TYPES and len(text) >= 50:
            examples.setdefault(text, []).append((osm, category))
    data = [(text, group[0][0], group[0][1]) for text, group in examples.items()
            if len(set(group)) == 1]
    report = {"training": "source categories used as weak labels", "eligible_examples": len(data),
              "excluded_reviewed_buildings": len(reviewed_buildings), "counts": {}}
    model = None
    if data and set(row[2] for row in data) == set(TYPES):
        texts, groups, labels = map(np.array, zip(*data))
        train, test = next(GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=42).split(texts, labels, groups))
        if set(labels[train]) == set(TYPES) and set(labels[test]) == set(TYPES):
            model = make_pipeline(TfidfVectorizer(analyzer="char", ngram_range=(3, 5), min_df=2, max_features=40000),
                                  LogisticRegression(class_weight="balanced", max_iter=500))
            model.fit(texts[train], labels[train])
            report.update(train=len(train), test=len(test), train_categories=dict(Counter(labels[train])),
                          test_categories=dict(Counter(labels[test])),
                          held_out_macro_f1=round(f1_score(labels[test], model.predict(texts[test]), average="macro"), 4))
            assert not set(groups[train]) & set(groups[test])
    counts = Counter()
    flexible = [item for _, item in entries if item["category"] in {"flexible", "unclassified"} and description(item)]
    if model is not None and flexible:
        for item, probabilities in zip(flexible, model.predict_proba([description(item) for item in flexible]), strict=True):
            i = int(probabilities.argmax())
            category = str(model.classes_[i])
            title = (item.get("title") or "").casefold()
            head = {name for name, pattern in TERMS.items() if re.search(rf"\b(?:{pattern})\b", title)}
            # Publication requires a consistent, unambiguous title in addition to the model.
            if probabilities[i] >= 0.8 and head == {category} and not re.search(r"\b(?:под|бывш[а-я]*|можно)\b", title):
                item["original_category"] = item["category"]
                item["category"] = category
                item["category_source"] = "description_model_and_title"
                counts[f"category:{category}"] += 1
    for _, item in entries:
        text = description(item)
        extracted = []
        for field, regex in NUMBER_FIELDS.items():
            found = {float(v.replace(",", ".")) for v in re.findall(regex, text)}
            if item[field] is None and len(found) == 1 and min(found) > 0:
                item[field] = found.pop()
                extracted.append(field)
        if item["entrance"] is None and re.search(r"\b(?:есть|имеется|предусмотрен)\s+отдельный вход\b", text) and not re.search(r"\bнет отдельного входа\b", text):
            item["entrance"] = "отдельный вход"
            extracted.append("entrance")
        if item["category"] in {"warehouse", "production"} and TRUCK_BLOCK.search(text):
            item["truck_access_blocked"] = True
            extracted.append("truck_access_blocked")
        if extracted:
            item["description_features"] = extracted
            counts.update(extracted)
    report["counts"] = dict(counts)
    return report
