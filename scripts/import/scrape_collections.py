#!/usr/bin/env python3
"""Add each collection page's landing sections from the live Shopify store to catalog.json.

    python3 -I scripts/import/scrape_collections.py

A Shopify collection page shows, above its product grid, an image banner (heading, text,
button), an image-with-text block and a "Who requires ..." set of columns, filled from the
collection's metafields. This copies them into collections[].landing as a list of
{type, heading, html, images, buttons, columns}; build.py renders them in the same order.
Run scripts/fetch_images.py afterwards to copy the images.
"""
import html
import json
import os
import re
import subprocess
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


def cdn_url(src):
    src = html.unescape(src)
    if src.startswith("//"):
        src = "https:" + src
    path, _, query = src.partition("?")
    v = re.search(r"(?:^|&)v=(\d+)", query)
    return path + ("?v=" + v.group(1) if v else "")


def clean_html(h):
    h = re.sub(r"<div class=\"metafield-rich_text_field\">|</div>", "", h)
    h = re.sub(r"<p>\s*(<p>)", r"\1", h)
    h = re.sub(r"(</p>)\s*</p>", r"\1", h)
    h = re.sub(r"<p>\s*</p>", "", h)
    return re.sub(r"\s+", " ", h).strip()


def inner(seg, cls):
    """Inner HTML of the first <div class="...cls..."> in seg, balancing nested divs."""
    m = re.search(r'<div[^>]*class="(?:[^"]*\s)?%s(?:\s[^"]*)?"[^>]*>' % re.escape(cls), seg)
    if not m:
        return ""
    i, depth = m.end(), 1
    for t in re.finditer(r"<(/?)div\b[^>]*>", seg[i:]):
        depth += -1 if t.group(1) else 1
        if depth == 0:
            return seg[i:i + t.start()]
    return seg[i:]


def text(h):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))).strip()


def sections(page):
    main = page[page.find("<main"):page.find("</main>")]
    out = []
    for part in re.split(r'(?=<(?:section|div) id="shopify-section-template)', main)[1:]:
        sid = re.search(r'id="shopify-section-template--\d+__([^"]+)"', part).group(1)
        kind = re.sub(r"_[A-Za-z0-9]{6}$", "", sid)
        if kind in ("product-grid", "main-collection-product-grid", "main-collection-banner"):
            continue
        part = re.sub(r"<style.*?</style>|<script.*?</script>|<link[^>]*>", "", part, flags=re.S)
        h = re.search(r"<h[12][^>]*>(.*?)</h[12]>", part, re.S)
        s = {"type": kind, "heading": text(h.group(1)) if h else "",
             "images": [cdn_url(x) for x in re.findall(r'<img[^>]+src="([^"]+)"', part)],
             "buttons": [[text(b), html.unescape(a)] for a, b in re.findall(r'<a[^>]+href="([^"]+)"[^>]*class="[^"]*button[^"]*"[^>]*>(.*?)</a>', part, re.S)]
                        + [[text(b), html.unescape(a)] for a, b in re.findall(r'<a[^>]+class="[^"]*button[^"]*"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', part, re.S)],
             "html": "", "columns": []}
        if kind == "multicolumn":
            for li in re.findall(r'<li[^>]*class="multicolumn-list__item[^"]*"[^>]*>(.*?)</li>\s*(?=<li[^>]*multicolumn-list__item|</ul>)', part, re.S):
                s["columns"].append(clean_html(inner(li, "rte")))
        else:
            s["html"] = clean_html(inner(part, "banner__text") or inner(part, "image-with-text__text") or inner(part, "rich-text__text") or inner(part, "rte"))
        out.append(s)
    return out


def main():
    with open(CATALOG, encoding="utf-8") as f:
        cat = json.load(f)
    for c in cat["collections"]:
        if not c["products"]:
            continue
        c["landing"] = sections(get("/collections/" + c["handle"]))
        print(c["handle"], [s["type"] for s in c["landing"]], flush=True)
    with open(CATALOG, "w", encoding="utf-8") as f:
        json.dump(cat, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
