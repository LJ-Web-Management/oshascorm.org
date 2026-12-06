#!/usr/bin/env python3
"""Copy every image the oshascorm site uses off the Shopify CDN into docs/images/.

    python3 scripts/fetch_images.py

Reads catalog.json (product, collection, library, article images) plus the fixed
home-page images in HOME_IMAGES, downloads each once as WebP at a sensible width
(SVGs as-is), and writes images.json: { shopify url -> /images/<file> }. build.py
uses that map, so a page never points at the Shopify CDN once its image is here.
Safe to re-run: files already on disk are skipped.
"""
import concurrent.futures as cf
import json
import os
import re
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "docs", "images")
MAP = os.path.join(HERE, "images.json")

HOME_IMAGES = [
    "https://oshascorm.org/cdn/shop/files/LOGO_copy.jpg?v=1717086070",
    "https://oshascorm.org/cdn/shop/files/safety_scorm_d24e94bd-7610-4bf9-8c33-40e88916285f_1.webp?v=1749627612",
    "https://oshascorm.org/cdn/shop/files/AdobeStock_867181340_copy.webp?v=1779201340",
    "https://oshascorm.org/cdn/shop/files/AdobeStock_924889218_copy.jpg?v=1737952306",
    "https://oshascorm.org/cdn/shop/files/OSHA_SCORM_slide3_61541fb5-07df-4f26-8c49-72728df830cf_1.webp?v=1749626734",
    "https://oshascorm.org/cdn/shop/files/paper.png?v=1753366414",
    "https://oshascorm.org/cdn/shop/files/man.png?v=1753366414",
    "https://oshascorm.org/cdn/shop/files/Layer_2.png?v=1753366414",
    "https://oshascorm.org/cdn/shop/collections/40-hour.webp?v=1781031263",
    "https://oshascorm.org/cdn/shop/collections/hazardous_waste.webp?v=1781031264",
    "https://oshascorm.org/cdn/shop/collections/electrical-safety.webp?v=1781031264",
    "https://oshascorm.org/cdn/shop/collections/asbestos.webp?v=1781031265",
    "https://oshascorm.org/cdn/shop/collections/ammonia-refrigeration-basics-and-safety-awareness.jpg?v=1781031264",
    "https://oshascorm.org/cdn/shop/collections/dot-general-awareness.webp?v=1781031264",
    "https://oshascorm.org/cdn/shop/files/ChatGPT_Image_Sep_7_2026_09_05_47_PM_1.png?v=1788797252",
    "https://oshascorm.org/cdn/shop/files/Kelvin_Sidaway_73772dc1-b652-44ef-afb5-95703e3900ce.jpg?v=1721760057",
    "https://oshascorm.org/cdn/shop/files/Tamara_Parris_a4ebd190-a7c1-4bc1-8737-97bcaa288a3e.jpg?v=1721760058",
    "https://oshascorm.org/cdn/shop/files/Daryl_Kellenberger_628aa2c5-e75d-401b-9f97-62d68b578ab5.jpg?v=1721760058",
    "https://oshascorm.org/cdn/shop/files/Craig_Paton.jpg?v=1721759341",
    "https://oshascorm.org/cdn/shop/files/Heather_Beach_151c9f78-ec53-4ebf-8cc9-f82d9aa7070f.jpg?v=1721760059",
    "https://oshascorm.org/cdn/shop/files/Steven_Harris_14808c85-90ba-433f-8379-30659db2edfa.jpg?v=1721760891",
    "https://oshascorm.org/cdn/shop/files/fbi-logo.svg?v=1713947091",
    "https://oshascorm.org/cdn/shop/files/us-army-logo.svg?v=1713947091",
    "https://oshascorm.org/cdn/shop/files/water-meter.svg?v=1713947091",
    "https://oshascorm.org/cdn/shop/files/nasa-logo.svg?v=1713947089",
    "https://oshascorm.org/cdn/shop/files/us-sailors-logo.svg?v=1713947089",
    "https://oshascorm.org/cdn/shop/files/pfizer-logo.svg?v=1713947087",
    "https://oshascorm.org/cdn/shop/files/CornerStone-Services-Better-Business-Bureau-A-Rating_png_eac7ae05-5b3b-4b92-9cb5-7d1c05ae9bba.webp?v=1749975372",
    "https://oshascorm.org/cdn/shop/files/IACET-small_ceec1b41-1428-4f50-a620-613018b046f2.webp?v=1749975373",
    "https://oshascorm.org/cdn/shop/files/kevinsig_small.gif?v=6048",
    "https://oshascorm.org/cdn/shop/files/AdobeStock_543734675.jpg?v=1721864130",
    "https://oshascorm.org/cdn/shop/files/OSHA_employee.webp?v=1720074265",
    "https://oshascorm.org/cdn/shop/files/AdobeStock_867181340_copy.webp?v=1779201340",
]

# Small theme images the stylesheet points at by name (/images/people.webp, /images/quote.webp).
THEME_IMAGES = [
    "https://oshascorm.org/cdn/shop/files/people.png",
    "https://oshascorm.org/cdn/shop/files/quote.png",
]

# Display width per kind; Shopify's CDN resizes and serves WebP for Accept: image/webp.
WIDTHS = {"product": 900, "library": 700, "collection": 700, "article": 1200, "home": 1400,
          "avatar": 160, "theme": 128, "landing": 1400}


def local_name(url, used):
    base = url.split("?")[0].rsplit("/", 1)[-1]
    stem, _, ext = base.rpartition(".")
    stem = re.sub(r"[^a-z0-9]+", "-", stem.lower()).strip("-")[:90] or "image"
    ext = "svg" if ext.lower() == "svg" else ("gif" if ext.lower() == "gif" else "webp")
    name = "%s.%s" % (stem, ext)
    n = 2
    while name in used and used[name] != url:
        name = "%s-%d.%s" % (stem, n, ext)
        n += 1
    used[name] = url
    return name


def fetch(job):
    url, name, width = job
    dest = os.path.join(OUT, name)
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return url, name, "skip"
    src = url
    if not name.endswith((".svg", ".gif")):
        src += ("&" if "?" in url else "?") + "width=%d" % width
    for attempt in range(4):
        r = subprocess.run(["curl", "-sfL", "-m", "60", "-A", "curl/8.4", "-H", "Accept: image/webp,image/*",
                            "-o", dest, src], capture_output=True)
        if r.returncode == 0 and os.path.exists(dest) and os.path.getsize(dest) > 200:
            with open(dest, "rb") as f:
                head = f.read(64)
            if b"<html" not in head.lower() and b"<!doctype" not in head.lower():
                return url, name, "ok"
        time.sleep(2 * (attempt + 1))
    if os.path.exists(dest):
        os.remove(dest)
    return url, name, "fail"


def main():
    with open(os.path.join(HERE, "catalog.json"), encoding="utf-8") as f:
        cat = json.load(f)
    jobs = []
    seen = set()

    def add(url, kind):
        if url and url not in seen:
            seen.add(url)
            jobs.append((url, kind))

    for u in HOME_IMAGES:
        add(u, "home")
    for u in THEME_IMAGES:
        add(u, "theme")
    for p in cat["products"]:
        for u in p["images"]:
            add(u, "product")
        for r in p.get("reviews", []):
            add(r.get("image"), "avatar")
    for c in cat["collections"]:
        add(c.get("image"), "collection")
        for s in c.get("landing", []):
            for u in s.get("images", []):
                add(u, "landing")
    for x in cat["library"]:
        add(x.get("image"), "library")
    for a in cat["articles"]:
        add(a.get("image"), "article")

    old = {}
    if os.path.exists(MAP):
        with open(MAP) as f:
            old = json.load(f)
    used = {v.rsplit("/", 1)[-1]: k for k, v in old.items()}
    work = []
    for url, kind in jobs:
        name = old[url].rsplit("/", 1)[-1] if url in old else local_name(url, used)
        work.append((url, name, WIDTHS[kind]))

    os.makedirs(OUT, exist_ok=True)
    result, failed = {}, []
    with cf.ThreadPoolExecutor(6) as ex:
        for url, name, status in ex.map(fetch, work):
            if status == "fail":
                failed.append(url)
            else:
                result[url] = "/images/" + name
    with open(MAP, "w") as f:
        json.dump(result, f, indent=1, sort_keys=True)
    print("images: %d mapped, %d failed" % (len(result), len(failed)))
    for u in failed:
        print("  FAILED", u)


if __name__ == "__main__":
    main()
