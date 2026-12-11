"""Publish the built Saratov map or refresh its interface from the published snapshot."""

import argparse
import base64
import gzip
import json
import re

from make_map import SINGLE_NAME, build_single_file
from paths import ML, OUT

DEMO = ML / "demo"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh-interface", action="store_true",
                        help="reuse the published data and rebuild the HTML interface")
    args = parser.parse_args()
    source = (DEMO if args.refresh_interface else OUT) / SINGLE_NAME
    match = re.search(r'window\.MAP_PAYLOAD="([A-Za-z0-9+/=]+)";', source.read_text(encoding="utf-8"))
    if not match:
        raise ValueError(f"No embedded snapshot in {source}")
    data = json.loads(gzip.decompress(base64.b64decode(match[1])))
    for offers in data["listings"].values():
        for offer in offers:
            for field in ("description", "title"):
                offer.pop(field, None)
            review = offer.get("assessment", {}).get("expert_review")
            if review:
                review.pop("comment", None)
    DEMO.mkdir(exist_ok=True)
    print(build_single_file(json.dumps(data, ensure_ascii=False, separators=(",", ":")), DEMO))


if __name__ == "__main__":
    main()
