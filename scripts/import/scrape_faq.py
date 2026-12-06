#!/usr/bin/env python3
"""Copy the grouped FAQ accordions from the live Shopify /pages/faq into catalog.json.

    python3 -I scripts/import/scrape_faq.py

Shopify's FAQ page is a stack of "collapsible content" sections (Basics & Licensing,
Delivery & Setup, ...), not the page body. This writes them to faq_groups:
[{heading, items: [{q, html}]}]; build.py renders /pages/faq from it.
"""
import html
import json
import os
import re
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG = os.path.join(os.path.dirname(HERE), "catalog.json")


def get(url):
    for attempt in range(5):
        r = subprocess.run(["curl", "-sfL", "-m", "60", "-A", "curl/8.4", url], capture_output=True)
        body = r.stdout.decode("utf-8", "replace")
        if r.returncode == 0 and "Verifying your connection" not in body and len(body) > 5000:
            return body
        time.sleep(10 * (attempt + 1))
    raise SystemExit("could not fetch " + url)


def text(h):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))).strip()


def inner_div(seg, start):
    """Inner HTML of the <div> whose opening tag ends at start, balancing nested divs."""
    depth = 1
    for t in re.finditer(r"<(/?)div\b[^>]*>", seg[start:]):
        depth += -1 if t.group(1) else 1
        if depth == 0:
            return seg[start:start + t.start()]
    return seg[start:]


def main():
    page = get("https://oshascorm.org/pages/faq")
    main_html = page[page.find("<main"):page.find("</main>")]
    groups = []
    for part in re.split(r'(?=<(?:section|div) id="shopify-section-template)', main_html)[1:]:
        if "collapsible_content" not in part[:200]:
            continue
        h = re.search(r'<h2[^>]*collapsible-content__heading[^>]*>(.*?)</h2>', part, re.S)
        items = []
        for d in re.finditer(r"<details\b.*?</details>", part, re.S):
            block = d.group(0)
            q = re.search(r'<h3[^>]*accordion__title[^>]*>(.*?)</h3>', block, re.S)
            m = re.search(r"<div\s+class=\"accordion__content rte\"[^>]*>", block)
            body = inner_div(block, m.end()) if m else ""
            body = re.sub(r"\s+", " ", body).strip()
            items.append({"q": text(q.group(1)) if q else "", "html": body})
        groups.append({"heading": text(h.group(1)) if h else "", "items": items})
        print(groups[-1]["heading"], len(items))
    with open(CATALOG, encoding="utf-8") as f:
        cat = json.load(f)
    cat["faq_groups"] = groups
    with open(CATALOG, "w", encoding="utf-8") as f:
        json.dump(cat, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
