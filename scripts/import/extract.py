#!/usr/bin/env python3
"""Turn the scraped oshascorm.org Shopify store into one catalog.json.

    python3 -I extract.py <scrape dir> <out catalog.json>

Reads products-1.json, collections.json, coll/*.json, pages.json, prod/*.html,
lib/*.html, blog/*.html, pol-*.html, lms-map.json from the scrape dir.
"""
import html as htmlmod
import json
import os
import re
import sys

from bs4 import BeautifulSoup

SRC, OUT = sys.argv[1], sys.argv[2]


def load(name):
    with open(os.path.join(SRC, name), encoding="utf-8") as f:
        return json.load(f)


def soup_of(path):
    with open(path, encoding="utf-8", errors="ignore") as f:
        return BeautifulSoup(f.read(), "lxml")


def clean_url(u):
    """Shopify CDN URL -> absolute https URL without size params."""
    if not u:
        return None
    u = u.strip()
    if u.startswith("//"):
        u = "https:" + u
    u = re.sub(r"([?&])(width|height|format|crop)=[^&]*", r"\1", u)
    u = re.sub(r"[?&]+$", "", u).replace("?&", "?")
    return u


ALLOWED = {"p", "ul", "ol", "li", "strong", "b", "em", "i", "h2", "h3", "h4", "a", "br",
           "table", "thead", "tbody", "tr", "td", "th", "blockquote", "span", "section", "div", "u", "sup", "sub"}


def clean_html(node):
    """Keep simple structural markup only (drop classes, styles, scripts, svgs, ids)."""
    if node is None:
        return ""
    node = BeautifulSoup(str(node), "lxml")
    for t in node(["script", "style", "svg", "link", "meta", "noscript", "iframe", "button", "img", "input", "form"]):
        t.decompose()
    for t in node.find_all(True):
        if t.name not in ALLOWED:
            t.unwrap()
            continue
        attrs = {}
        if t.name == "a" and t.get("href"):
            attrs["href"] = t["href"]
        t.attrs = attrs
    for t in node.find_all(["section", "div", "span"]):
        t.unwrap()
    body = node.body or node
    out = "".join(str(c) for c in body.contents)
    out = re.sub(r"\s+", " ", out)
    out = re.sub(r"<p>\s*(&nbsp;|\xa0)?\s*</p>", "", out)
    return out.strip()


def text(node):
    return re.sub(r"\s+", " ", node.get_text(" ", strip=True)).strip() if node else ""


def key_details(main):
    out = []
    block = main.select_one(".key-details-list")
    if not block:
        return out
    for li in block.select("li"):
        k = li.select_one("strong")
        v = li.select_one(".detail-text")
        if k and v:
            out.append({"label": text(k).rstrip(":"), "text": text(v)})
    return out


def tabs(main):
    out = []
    names = [text(b) for b in main.select(".prod-tabs_header .tab_btn")]
    panes = main.select(".prod-tabs_content > .tab")
    for i, pane in enumerate(panes):
        h = clean_html(pane)
        if h:
            out.append({"title": names[i] if i < len(names) else "Details", "html": h})
    return out


def duration(main):
    d = main.select_one(".duration-main .duration") or main.select_one(".duration")
    if not d:
        return None
    m = re.search(r"([\d.]+)\s*Hours?", text(d))
    if not m:
        return None
    h = float(m.group(1))
    return int(h) if h == int(h) else h


def languages(main):
    return [text(s) for s in main.select(".lang-availability .lang strong")]


def breadcrumb(main):
    nav = main.select_one("nav.breadcrumb, nav.course-breadcrumbs, .breadcrumb")
    if not nav:
        return None
    parts = [text(x) for x in nav.find_all(["a", "span"]) if text(x) and text(x) != "Home"]
    return parts[0] if len(parts) >= 2 else None


# ---------------------------------------------------------------- products
products = load("products-1.json")["products"]
lmsmap = {r["handle"]: r for r in load("lms-map.json")}

coll_meta = load("collections.json")["collections"]
membership = {}
collections = []
for c in coll_meta:
    path = os.path.join(SRC, "coll", c["handle"] + ".json")
    handles = [p["handle"] for p in json.load(open(path))["products"]] if os.path.exists(path) else []
    for h in handles:
        membership.setdefault(h, []).append(c["handle"])
    collections.append({
        "handle": c["handle"],
        "title": c["title"],
        "description_html": clean_html(BeautifulSoup(c.get("body_html") or "", "lxml")),
        "image": clean_url((c.get("image") or {}).get("src")),
        "products": handles,
    })

out_products = []
for p in products:
    page = os.path.join(SRC, "prod", p["handle"] + ".html")
    s = soup_of(page)
    main = s.select_one("main") or s
    lm = lmsmap.get(p["handle"], {})
    variants = []
    for v in p["variants"]:
        variants.append({
            "seats": int(v["option1"]),
            "price": float(v["price"]),
            "compare_at": float(v["compare_at_price"]) if v.get("compare_at_price") else None,
        })
    variants.sort(key=lambda v: v["seats"])
    seo_title = s.title.string.strip() if s.title and s.title.string else p["title"]
    md = s.find("meta", attrs={"name": "description"})
    out_products.append({
        "handle": p["handle"],
        "title": p["title"],
        "sku": (p["variants"][0].get("sku") or "").strip(),
        "shopify_id": p["id"],
        "created_at": p.get("created_at"),
        "images": [clean_url(i["src"]) for i in p["images"]],
        "description_html": clean_html(BeautifulSoup(p["body_html"] or "", "lxml")),
        "variants": variants,
        "key_details": key_details(main),
        "duration_hours": duration(main),
        "languages": languages(main),
        "category": breadcrumb(main),
        "tabs": tabs(main),
        "collections": membership.get(p["handle"], []),
        "hazwoper_url": lm.get("hz_link"),
        "lms": lm.get("lms"),
        "seo_title": seo_title,
        "seo_description": md["content"].strip() if md and md.get("content") else None,
    })

# ---------------------------------------------------------------- library (metaobject course pages)
library = []
for fn in sorted(os.listdir(os.path.join(SRC, "lib"))):
    if not fn.endswith(".html"):
        continue
    s = soup_of(os.path.join(SRC, "lib", fn))
    main = s.select_one("main") or s
    h1 = main.select_one(".product__title h1") or main.select_one("h1")
    picker = main.select_one("#course-seats-picker")
    img = main.select_one("img.course-hero-img")
    md = s.find("meta", attrs={"name": "description"})
    library.append({
        "handle": fn[:-5],
        "title": text(h1),
        "category": breadcrumb(main),
        "image": clean_url(img["src"]) if img and img.get("src") else None,
        "key_details": key_details(main),
        "duration_hours": duration(main),
        "languages": languages(main),
        "base_price": float(picker["data-base-price"]) if picker and picker.get("data-base-price") else None,
        "seats": [int(x) for x in picker["data-seats"].split(",")] if picker and picker.get("data-seats") else [],
        "tabs": tabs(main),
        "seo_title": s.title.string.strip() if s.title and s.title.string else text(h1),
        "seo_description": md["content"].strip() if md and md.get("content") else None,
    })

# ---------------------------------------------------------------- pages
pages = {}
for pg in load("pages.json")["pages"]:
    pages[pg["handle"]] = {"title": pg["title"], "html": clean_html(BeautifulSoup(pg["body_html"] or "", "lxml"))}

# ---------------------------------------------------------------- policies
policies = {}
for key in ("privacy-policy", "refund-policy", "terms-of-service", "shipping-policy", "contact-information"):
    path = os.path.join(SRC, "pol-%s.html" % key)
    if not os.path.exists(path):
        continue
    s = soup_of(path)
    body = s.select_one(".shopify-policy__body") or s.select_one("main")
    title = s.select_one(".shopify-policy__title")
    policies[key] = {"title": text(title) or key.replace("-", " ").title(), "html": clean_html(body)}

# ---------------------------------------------------------------- blog
articles = []
for fn in sorted(os.listdir(os.path.join(SRC, "blog"))):
    if not fn.endswith(".html") or fn == "resources.html":
        continue
    s = soup_of(os.path.join(SRC, "blog", fn))
    art = s.select_one("article") or s.select_one("main")
    h1 = art.select_one("h1") if art else None
    t = art.select_one("time") if art else None
    content = (art.select_one(".article-template__content") or art.select_one(".rte")) if art else None
    img = art.select_one(".article-template__hero-container img, .article-template img") if art else None
    md = s.find("meta", attrs={"name": "description"})
    articles.append({
        "handle": fn[:-5],
        "title": text(h1),
        "date": t["datetime"] if t and t.get("datetime") else None,
        "image": clean_url(img.get("src")) if img else None,
        "html": clean_html(content),
        "seo_description": md["content"].strip() if md and md.get("content") else None,
    })

catalog = {
    "source": "https://oshascorm.org (Shopify store scorm-online.myshopify.com)",
    "products": out_products,
    "collections": collections,
    "library": library,
    "pages": pages,
    "policies": policies,
    "articles": articles,
}
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(catalog, f, indent=1, ensure_ascii=False)

print("products", len(out_products), "| collections", len(collections), "| library", len(library),
      "| pages", len(pages), "| policies", len(policies), "| articles", len(articles))
