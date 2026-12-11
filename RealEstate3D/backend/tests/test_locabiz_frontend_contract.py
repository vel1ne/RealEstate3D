import ast
import re
from pathlib import Path

from app.main import app
from app.schemas.locabiz import LocabizSearchRequest

LOCABIZ = Path(__file__).resolve().parents[2] / "frontend" / "locabiz"


def test_locabiz_accepts_the_upstream_forms_options():
    script = (LOCABIZ / "locabiz.js").read_text(encoding="utf-8")
    profiles = [
        ast.literal_eval(fields)
        for fields in re.findall(r"fields:\s*(\[\[.+?\]\])", script)
    ]
    assert len(profiles) == 4

    markup = (LOCABIZ / "index.html").read_text(encoding="utf-8")
    district_select = re.search(
        r'<select id="district-filter"[^>]*>(.*?)</select>', markup, re.S
    )
    assert district_select is not None
    districts = re.findall(r"<option>([^<]+)</option>", district_select[1])
    assert districts

    for category, fields in enumerate(profiles):
        default_profile = [values[0] for _, *values in fields]
        query = {"category": category, "min": 40, "max": 80, "budget": 200_000}
        for district in districts:
            LocabizSearchRequest.model_validate(
                {**query, "area": district, "profile": default_profile}
            )
        for index, (_, *values) in enumerate(fields):
            for value in values:
                profile = default_profile.copy()
                profile[index] = value
                LocabizSearchRequest.model_validate(
                    {**query, "area": "Любой", "profile": profile}
                )


def test_locabiz_route_is_registered_in_the_api():
    path = app.openapi()["paths"]["/api/v1/locabiz/search"]
    request_schema = path["post"]["requestBody"]["content"]["application/json"][
        "schema"
    ]
    assert request_schema["$ref"].endswith("/LocabizSearchRequest")
