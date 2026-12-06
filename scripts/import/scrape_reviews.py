#!/usr/bin/env python3
"""Add each product's star rating and customer reviews from the live Shopify store to catalog.json.

    python3 -I scripts/import/scrape_reviews.py

Ratings come from the product cards on /collections/all?page=N ("(4.6)" plus stars);
reviews from the "Customer Reviews" slider on each /products/<handle> page (text, the
reviewer's name and title, and their photo). Writes products[].rating (a number) and
products[].reviews ([{text, name, image}]) into scripts/catalog.json; run
scripts/fetch_images.py afterwards to copy the reviewer photos. About one request a second
with a plain curl user agent, so Shopify's bot check stays quiet; a page that comes back as
the check is fetched again after a pause.
"""
import html
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG = os.path.join(os.path.dirname(HERE), "catalog.json")
BASE = "https://oshascorm.org"


def get(path):
    for attempt in range(5):
        r = subprocess.run(["curl", "-sfL", "-m", "60", "-A", "curl/8.4", BASE + path], capture_output=True)
        body = r.stdout.decode("utf-8", "replace")
        time.sleep(1.1)
        if r.returncode == 0 and "Verifying your connection" not in body and len(body) > 5000:
            return body
        time.sleep(10 * (attempt + 1))
    raise SystemExit("could not fetch %s" % path)


def text_of(fragment):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment))).strip()


def cdn_url(src):
    src = html.unescape(src)
    if src.startswith("//"):
        src = "https:" + src
    # keep the file and its version; drop Shopify's resize parameters
    path, _, query = src.partition("?")
    v = re.search(r"(?:^|&)v=(\d+)", query)
    return path + ("?v=" + v.group(1) if v else "")


def reviews_from(page):
    i = page.find('class="pp-customer-reviews"')
    if i == -1:
        return []
    j = page.find("</slideshow-component>", i)
    seg = page[i:j]
    out = []
    for slide in re.split(r'class="ss-review-slideshow__slide ', seg)[1:]:
        t = re.search(r'class="banner__text rte review_text"\s*>(.*?)</div>', slide, re.S)
        name = re.search(r'<h4[^>]*ss-review__desig-title[^>]*>(.*?)</h4>', slide, re.S)
        img = re.search(r'<img[^>]+src="([^"]+)"', slide)
        if t and text_of(t.group(1)):
            out.append({"text": text_of(t.group(1)), "name": text_of(name.group(1)) if name else "",
                        "image": cdn_url(img.group(1)) if img else ""})
    return out


def main():
    with open(CATALOG, encoding="utf-8") as f:
        cat = json.load(f)
    ratings = {}
    page_no = 1
    while True:
        page = get("/collections/all?page=%d" % page_no)
        found = re.findall(r'href="/products/([^"?#]+)".*?<div class="rating">\s*<span>\(([\d.]+)\)', page, re.S)
        for handle, rating in found:
            ratings.setdefault(handle, float(rating))
        print("collections/all page %d: %d ratings" % (page_no, len(found)), flush=True)
        if not found or ('href="/collections/all?page=%d"' % (page_no + 1)) not in page:
            break
        page_no += 1
    with_reviews = 0
    for n, p in enumerate(cat["products"], 1):
        page = get("/products/" + p["handle"])
        p["reviews"] = reviews_from(page)
        with_reviews += bool(p["reviews"])
        if p["handle"] in ratings:
            p["rating"] = ratings[p["handle"]]
        if n % 10 == 0:
            print("products: %d/%d" % (n, len(cat["products"])), flush=True)
    with open(CATALOG, "w", encoding="utf-8") as f:
        json.dump(cat, f, ensure_ascii=False, indent=1)
    print("done: %d products rated, %d with reviews" % (sum("rating" in p for p in cat["products"]), with_reviews))


if __name__ == "__main__":
    sys.exit(main())
