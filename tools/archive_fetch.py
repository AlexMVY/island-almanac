"""Gather reusable historic Martha's Vineyard images from Digital Commonwealth.

Runs on GitHub Actions (the posting runner can reach the site). Only items whose
own record says they are free to reuse are downloaded; everything else is skipped
and counted in archive/report.txt so the rules can be checked.

Writes:
  archive/candidates.json   every reusable item found, with full rights wording
  archive/img/<id>.jpg      a 1600px copy of each, for review
  archive/report.txt        what was seen and why items were skipped
Approved picks are then listed by hand in archive/approved.json.
"""
import collections
import json
import re
import sys
import time
from pathlib import Path

import requests

OUT = Path(__file__).resolve().parent.parent / "archive"
API = "https://www.digitalcommonwealth.org/search.json"
IIIF = "https://iiif.digitalcommonwealth.org/iiif/2/{img}/full/1600,/0/default.jpg"
HEADERS = {"User-Agent": "IslandAlmanac/1.0 (islandalmanac.com; image research, low volume)"}

QUERIES = ["Martha's Vineyard", "Oak Bluffs", "Cottage City", "Edgartown", "Vineyard Haven",
           "Gay Head", "Menemsha", "Chilmark", "West Tisbury", "Chappaquiddick", "Katama",
           "Holmes Hole", "Tisbury", "East Chop", "West Chop", "Nomans Land", "Aquinnah"]
ISLAND_PLACES = re.compile(r"martha'?s vineyard|oak bluffs|cottage city|edgartown|vineyard haven|"
                           r"gay head|menemsha|chilmark|tisbury|chappaquiddick|katama|holmes hole|"
                           r"east chop|west chop|nomans|aquinnah|dukes", re.I)
FREE = re.compile(r"no known (copyright )?restrictions|public domain|no copyright|cc0|"
                  r"creativecommons\.org/publicdomain|no restrictions", re.I)
NOT_FREE = re.compile(r"not evaluated|contact host|all rights reserved|in copyright|copyright \(c\)|"
                      r"noncommercial|non-commercial|by-nc", re.I)


def reusable(a: dict) -> tuple[bool, str]:
    text = " | ".join(str(a.get(k, "")) for k in ("rights_ss", "license_ss", "reuse_allowed_ssi"))
    if NOT_FREE.search(text):
        return False, text
    return bool(FREE.search(text)), text


def main(max_pages: int = 6) -> None:
    (OUT / "img").mkdir(parents=True, exist_ok=True)
    seen, keep = {}, {}
    why = collections.Counter()
    for q in QUERIES:
        for page in range(1, max_pages + 1):
            r = requests.get(API, params={"q": q, "per_page": 100, "page": page}, headers=HEADERS, timeout=60)
            if r.status_code != 200:
                why[f"http {r.status_code} on {q!r} p{page}"] += 1
                break
            data = r.json().get("data", [])
            for d in data:
                a = d.get("attributes", {})
                if d["id"] in seen:
                    continue
                seen[d["id"]] = 1
                why["reuse=" + str(a.get("reuse_allowed_ssi"))] += 1
                places = " ".join(a.get("subject_geographic_sim", []) or []) + " " + a.get("title_info_primary_tsi", "")
                if not ISLAND_PLACES.search(places):
                    why["skip: not on the island"] += 1
                    continue
                if "Still image" not in (a.get("type_of_resource_ssim") or []):
                    why["skip: not an image"] += 1
                    continue
                ok, rights = reusable(a)
                if not ok:
                    why["skip: rights"] += 1
                    continue
                img = a.get("exemplary_image_ssi")
                if not img:
                    why["skip: no image"] += 1
                    continue
                keep[d["id"]] = {
                    "id": d["id"], "title": a.get("title_info_primary_tsi"), "date": a.get("date_tsim"),
                    "abstract": a.get("abstract_tsi"), "subjects": a.get("subject_facet_ssim"),
                    "places": a.get("subject_geographic_sim"), "creator": a.get("name_tsim"),
                    "institution": a.get("institution_name_ssi"), "collection": a.get("collection_name_ssim"),
                    "rights": a.get("rights_ss"), "license": a.get("license_ss"), "reuse": a.get("reuse_allowed_ssi"),
                    "record": f"https://www.digitalcommonwealth.org/search/{d['id']}", "image_id": img,
                }
            if len(data) < 100:
                break
            time.sleep(1)
    why["kept"] = len(keep)
    for k, item in keep.items():
        dest = OUT / "img" / (re.sub(r"[^A-Za-z0-9]+", "_", k) + ".jpg")
        if dest.exists():
            continue
        try:
            r = requests.get(IIIF.format(img=item["image_id"]), headers=HEADERS, timeout=90)
            if r.ok and r.headers.get("content-type", "").startswith("image"):
                dest.write_bytes(r.content)
                item["file"] = f"img/{dest.name}"
            else:
                why[f"image http {r.status_code}"] += 1
        except requests.RequestException as e:
            why["image error " + type(e).__name__] += 1
        time.sleep(0.5)
    (OUT / "candidates.json").write_text(json.dumps(list(keep.values()), indent=1, ensure_ascii=False))
    (OUT / "report.txt").write_text("\n".join(f"{n:6d}  {k}" for k, n in why.most_common()) + "\n")
    print((OUT / "report.txt").read_text())


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 6)
