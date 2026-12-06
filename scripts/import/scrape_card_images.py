#!/usr/bin/env python3
"""Give products whose only Shopify media is a video their card thumbnail.

    python3 -I scripts/import/scrape_card_images.py

products.json lists images only, so a product whose media is a video came through with
"images": []. Shopify's product cards show the video's preview image instead; this reads
it from the /collections/all pages and stores it as the product's image. Run
scripts/fetch_images.py afterwards to copy the files.
"""
import html
import json
import os
import re
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG = os.path.join(os.path.dirname(HERE), "catalog.json")


def get(path):
    for attempt in range(5):
        r = subprocess.run(["curl", "-sfL", "-m", "60", "-A", "curl/8.4", "https://oshascorm.org" + path], capture_output=True)
        body = r.stdout.decode("utf-8", "replace")
        time.sleep(1.1)
        if r.returncode == 0 and "Verifying your connection" not in body and len(body) > 5000:
            return body
        time.sleep(10 * (attempt + 1))
    raise SystemExit("could not fetch " + path)


def cdn_url(src):
    src = html.unescape(src).split(" ")[0]
    if src.startswith("//"):
        src = "https:" + src
    path, _, query = src.partition("?")
    v = re.search(r"(?:^|&)v=(\d+)", query)
    return path + ("?v=" + v.group(1) if v else "")


def main():
    with open(CATALOG, encoding="utf-8") as f:
        cat = json.load(f)
    found = {}
    n = 1
    while True:
        page = get("/collections/all?page=%d" % n)
        grid = page[page.find('id="product-grid"'):]
        cards = re.split(r'<li\s+class="grid__item', grid)[1:]
        for li in cards:
            h = re.search(r'href="/products/([^"?#]+)', li)
            src = re.search(r'(?:data-src|src)="(//oshascorm\.org/cdn/shop/[^"]+)"', li)
            if h and src:
                found.setdefault(h.group(1), cdn_url(src.group(1)))
        print("page %d: %d cards" % (n, len(cards)), flush=True)
        if ('href="/collections/all?page=%d"' % (n + 1)) not in page:
            break
        n += 1
    filled = 0
    for p in cat["products"]:
        if not p["images"] and p["handle"] in found:
            p["images"] = [found[p["handle"]]]
            p["video_media"] = True
            filled += 1
    with open(CATALOG, "w", encoding="utf-8") as f:
        json.dump(cat, f, ensure_ascii=False, indent=1)
    print("filled %d products; still without an image: %s" % (
        filled, [p["handle"] for p in cat["products"] if not p["images"]]))


if __name__ == "__main__":
    main()
