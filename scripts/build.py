#!/usr/bin/env python3
"""Build docs/ (the oshascorm.org SCORM store, off Shopify, on GitHub Pages) from catalog.json.

    python3 scripts/build.py

Inputs (all in scripts/):
  catalog.json        products (seat-tier prices, ratings, reviews), collections (with their
                      landing sections), the course library, pages, FAQ groups, policies,
                      blog articles, home FAQ. Scraped from Shopify once; edit it directly.
  images.json         Shopify image URL -> /images/<file> (written by fetch_images.py)
  payment_icons.json  card-brand SVGs for the footer
  content/articles/   original resource guides, one JSON file per article
  content/*.csv       downloadable planning templates
  assets/             site.css, site.js, cart.js, checkout.js, config.js; copied into
                      docs/assets/ under content-hashed names

The markup and stylesheet follow the Shopify theme the store ran (Dawn with the "Section
Store" sections): same sections, order, copy, sizes and colours.

GitHub Pages serves /x from x.html, so every page is written as <path>.html and
Shopify's URLs (no trailing slash) keep working with no redirect:
  /  /collections  /collections/all  /collections/<handle>  /products/<handle>
  /pages/courses/<handle> (course library)  /pages/courses-directory
  /pages/<about|contact|faq|return-policy|terms-of-service>  /policies/<...>
  /blogs/resources  /blogs/resources/<handle>  /cart  /checkout  /search
  404.html  robots.txt  sitemap.xml  .nojekyll  (CNAME once CUSTOM_DOMAIN is set)
A page whose path is also a folder (/collections, /blogs/resources) is written twice,
as collections.html and collections/index.html, so it loads however Pages resolves it.
docs/images/, docs/fonts/, docs/videos/ and docs/favicon.png are never touched by this script.
"""
import datetime
import hashlib
import html
import json
from hubs import HUBS
import os
import re
import shutil
from pathlib import Path
from decimal import ROUND_HALF_UP, Decimal

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SITE = os.path.join(ROOT, "docs")

# Canonical address of the site, used in canonicals, the sitemap and order emails.
SITE_URL = "https://oshascorm.org"

# Until oshascorm.org's DNS points at GitHub Pages, the site is served from the repo's
# project address, https://lj-web-management.github.io/oshascorm.org/, so every URL
# inside the site needs the /oshascorm.org prefix, and the pages say noindex so search
# engines keep the Shopify store's listings. When DNS moves (README, "Moving the domain"),
# set CUSTOM_DOMAIN = "oshascorm.org" and rebuild: that writes docs/CNAME, drops the
# prefix and the noindex.
CUSTOM_DOMAIN = ""
BASE = "" if CUSTOM_DOMAIN else "/oshascorm.org"
PREVIEW = not CUSTOM_DOMAIN
BRAND = "OSHASCORM.ORG"
PHONE = "1-866-429-6742"
PHONE_TEL = "+18664296742"
EMAIL = "info@oshascorm.org"
LOGIN_URL = "https://hazwoper-osha.com/login"
SAMPLE_SCORM_URL = "https://1drv.ms/u/c/ac63876456a07d06/IQC1d7DNuuTnS4RgtDAB9ZQQAQ5KN8BxVgBwsd1S7ipzUp4?e=M5Daub"
INTRO_VIDEO = "/videos/oshascorm-intro.mp4"
SOCIAL = [
    ("LinkedIn", "https://www.linkedin.com/company/hazwoper-osha"),
    ("YouTube", "https://www.youtube.com/@hazwoper-osha"),
    ("Facebook", "https://www.facebook.com/HazwoperOsha"),
    ("Instagram", "https://www.instagram.com/hazwoper_osha_training/"),
]
# Typeform forms (ljweb.typeform.com): the quote / "Tailor for my team" popup the Shopify theme
# opened, and the live embeds on the contact page and the bundle order page (/pages/bundles).
TF_QUOTE = "LH12ugbu"
TF_ONCE = "iE0yB15i"  # "Bundle/one time SCORM" popup, the Shopify theme's "A One-time Purchase" button
TF_BUNDLE = "SdBt9LkC"  # the same bundle form as a popup: "Request this course" on coming-soon courses
TF_BUNDLE_LIVE = "01M9XYFN417GXYFG7W2QP057ZW"  # "Bundle Form - New Site": contact details, courses, notes
CLARITY_ID = "zrqr4lih92"  # Microsoft Clarity project
TYPEFORM_JS = "https://embed.typeform.com/next/embed.js"
TF_CONTACT = "DUuhwASR"  # contact form shared by all the training sites; its hidden field "site" says which page sent it
GENERATED = ["assets", "products", "collections", "pages", "policies", "blogs", "blog", "downloads", "cart", "checkout", "search"]

with open(os.path.join(HERE, "catalog.json"), encoding="utf-8") as f:
    CAT = json.load(f)
IMAGES = {}
if os.path.exists(os.path.join(HERE, "images.json")):
    with open(os.path.join(HERE, "images.json")) as f:
        IMAGES = json.load(f)
with open(os.path.join(HERE, "payment_icons.json"), encoding="utf-8") as f:
    PAYMENT_ICONS = json.load(f)

esc = html.escape


def load_articles():
    """Preserve imported articles and add maintained, individually authored guides."""
    articles = list(CAT["articles"])
    for source in sorted(Path(HERE, "content", "articles").glob("*.json")):
        article = json.loads(source.read_text(encoding="utf-8"))
        for field in ("handle", "title", "html", "seo_description", "category", "date", "target_query", "sources", "related"):
            if not article.get(field):
                raise ValueError("%s: missing %s" % (source.name, field))
        if article["handle"] != source.stem or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", article["handle"]):
            raise ValueError("Invalid article handle: %s" % source.name)
        articles.append(article)
    handles = [a["handle"] for a in articles]
    if len(handles) != len(set(handles)):
        raise ValueError("Duplicate article handles")
    for article in articles:
        for related in article.get("related", []):
            if related not in handles or related == article["handle"]:
                raise ValueError("Invalid related article %s in %s" % (related, article["handle"]))
    return articles


def load_blog_posts():
    """Blog posts written by blog/scripts/convert.js, newest first."""
    posts = [json.loads(f.read_text(encoding="utf-8")) for f in Path(HERE, "content", "blog").glob("*.json")]
    return sorted(posts, key=lambda p: (p["published"], p["slug"]), reverse=True)


BLOG_POSTS = load_blog_posts()
ARTICLES = load_articles()
ARTICLE_BY_HANDLE = {a["handle"]: a for a in ARTICLES}
ARTICLE_CATEGORIES = ["LMS upload guides", "Creating SCORM content", "SCORM troubleshooting",
                      "Tracking and administration", "Planning safety training", "Safety and SCORM basics"]


# FAQ categories: one JSON file each in scripts/content/faqs/ (see its README). Rendered at
# /pages/faq (hub) and /pages/faq/<slug>; scripts/check_faqs.py enforces the content rules.
FAQ_ORDER = ["hazwoper", "osha-10-30-hour", "dot-hazmat", "dangerous-goods-shipping", "nfpa-70e-electrical",
             "rcra-hazardous-waste", "confined-space", "fall-protection", "powered-equipment", "hazcom-chemical-exposure",
             "cal-osha-state-plans", "construction-safety", "general-industry-safety", "healthcare-bloodborne",
             "cdl-eldt-driver-training", "msha-mining", "scorm-basics", "lms-upload-troubleshooting", "buying-licensing",
             "online-training-certificates"]


def load_faqs():
    cats = []
    for source in sorted(Path(HERE, "content", "faqs").glob("*.json")):
        cat = json.loads(source.read_text(encoding="utf-8"))
        if cat.get("slug") != source.stem:
            raise ValueError("%s: slug must match the file name" % source.name)
        cats.append(cat)
    return sorted(cats, key=lambda c: (FAQ_ORDER.index(c["slug"]) if c["slug"] in FAQ_ORDER else len(FAQ_ORDER), c["slug"]))


FAQ_CATEGORIES = load_faqs()
FAQ_INDEX = {}  # question id -> (category, faq)
for _cat in FAQ_CATEGORIES:
    for _sec in _cat.get("sections", []):
        for _faq in _sec.get("faqs", []):
            FAQ_INDEX[_faq["id"]] = (_cat, _faq)


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", html.unescape(re.sub(r"<[^>]*>", "", text)).lower()).strip("-")


def img(url):
    """Local copy of a Shopify image, or None (never the Shopify CDN)."""
    return IMAGES.get(url) if url else None


def money(n):
    return "{:,.2f}".format(n)


def cents(x):
    """Round half-up to the cent on the exact binary value, like JS Number.toFixed(2)."""
    return float(Decimal(x).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def hours_label(h):
    if h is None:
        return ""
    return ("%g" % h) + (" Hour" if h == 1 else " Hours")


def hours_dec(h):
    """Shopify's product cards and pages: '2.0 Hours', '40.0 Hours'."""
    return "" if h is None else "%.1f Hours" % h


# ------------------------------------------------------------------ pricing
def lms_per_seat(lp, seats):
    """The LMS per-seat price for a seat count, from the course page's bulk table, or None."""
    for lo, hi, per in lp["bulk"]:
        if lo <= seats <= hi:
            return per
    return None


def lms_tiers(lp, seats_list):
    """[[seats, total, regular], ...], priced the way hazwoper-osha.com's add_order charges:
    the LMS bulk-table per-seat price x seats (regular = LMS list price x seats), so the total
    on the page is the card charge. A seat count past the end of the LMS table is left out,
    since what the LMS charges there is unknown."""
    out = []
    for s in seats_list:
        per = lms_per_seat(lp, s)
        if per is not None:
            out.append([s, cents(per * s), cents(lp["base"] * s)])
    return out


def per_seat(tier):
    return tier[1] / tier[0]


def price_from(tiers):
    """Shopify's "Prices From": the per-seat price of the largest seat tier, even where a
    middle tier works out cheaper per seat (Arc Flash: $43.99 at 200 seats, $39.19 at 25)."""
    return per_seat(tiers[-1])


# ------------------------------------------------------------------ data
# Only courses that exist in the hazwoper-osha.com LMS are published, at the LMS price
# (scripts/import/scrape_lms_prices.py links them). The rest are shown as "Coming soon"
# (SOON_PRODUCTS, SOON_LIBRARY below), with no price or cart, until the LMS has them.
for x in CAT["products"]:
    x["_tiers"] = lms_tiers(x["lms_price"], [v["seats"] for v in x["variants"]]) if x.get("lms_price") else []
for x in CAT["library"]:
    x["_tiers"] = lms_tiers(x["lms_price"], x["seats"]) if x.get("lms_price") else []
PRODUCTS = [p for p in CAT["products"] if p["_tiers"]]
LIBRARY = [x for x in CAT["library"] if x["_tiers"]]
# Published courses carry the LMS course name everywhere on the site (cards, page, cart,
# checkout, search, structured data), and where a course's own text names it ("The OSHA
# Lockout Tagout (LOTO) Training course is ...") under any of its old names (a product and
# a library entry can share one LMS course), that name becomes the LMS one too.
# Shopify's title stays in catalog.json; its seo_title was that title cut at 70 characters
# plus the brand, so page() builds "<LMS name> – brand".
def lms_renamer(olds, new):
    """Replace any old name in text or HTML, spaces and dashes counting alike. When the LMS
    name only adds a suffix the text already has ("OSHA 40-Hour HAZWOPER Training — 29 CFR
    1910.120(e)"), the suffix is not doubled.
    A name inside a longer one ("Cal/OSHA 40-Hour ...") is left alone."""
    sep = "[\\s\\-\u2013\u2014]"  # spaces and dashes count alike ("40-Hour" = "40 Hour")

    def loose(t, gap):
        return gap.join(re.escape(w) for w in re.split(sep + "+", t) if w)
    alts = []
    for old in sorted({o for o in olds if o != new}, key=len, reverse=True):
        m = re.match(loose(old, sep + "+"), new)
        tail = "(?:%s*%s)?" % (sep, loose(new[m.end():], sep + "*")) if m and new[m.end():].strip() else ""
        alts += [loose(old, sep + "+") + tail, loose(esc(old, quote=False), sep + "+") + tail]
    if not alts:
        return lambda text, is_html=True: text
    rx = re.compile(r"(?<![\w/])(?:%s)(?!\w)" % "|".join(alts))
    return lambda text, is_html=True: rx.sub(lambda m: esc(new, quote=False) if is_html else new, text) if text else text


OLD_NAMES = {}
for x in PRODUCTS + LIBRARY:
    OLD_NAMES.setdefault(x["lms_id"], set()).add(x["title"].strip())
for x in PRODUCTS + LIBRARY:
    new = " ".join(x["lms_name"].split())
    rename = lms_renamer(OLD_NAMES[x["lms_id"]], new)
    for t in x.get("tabs") or []:
        t["html"] = rename(t["html"])
    if x.get("description_html"):
        x["description_html"] = rename(x["description_html"])
    if x.get("seo_description"):
        x["seo_description"] = rename(x["seo_description"], is_html=False)
    x["title"] = new
    x.pop("seo_title", None)
# Courses in the catalogue with no LMS course yet (content not ready): shown as "Coming soon", with
# a page, directory card and search entry but no price and no cart. They ask for a request instead.
SOON_PRODUCTS = [p for p in CAT["products"] if not p["_tiers"]]
SOON_LIBRARY = [x for x in CAT["library"] if not x["_tiers"]]
PROD_BY_HANDLE = {p["handle"]: p for p in PRODUCTS}
COLLECTIONS = [c for c in CAT["collections"] if any(h in PROD_BY_HANDLE for h in c["products"])]
COLL_BY_HANDLE = {c["handle"]: c for c in CAT["collections"]}
DISCIPLINES = sorted([c for c in COLLECTIONS if c["handle"] != "best-selling-courses"], key=lambda c: c["title"].lower())
# The Discipline filter on Shopify used the product metafield's wording, which differs here.
DISCIPLINE_LABEL = {"epa-regulated-trainings": "EPA Regulated Training"}
BEST_SELLING = [h for h in COLL_BY_HANDLE["best-selling-courses"]["products"] if h in PROD_BY_HANDLE]
# Collections that have landing sections (banner, image with text, "who requires") use the
# wide layout with the filter bar on top; the rest use the sidebar layout.
LANDING_TYPES = ("image_banner", "image_with_text", "multicolumn")


def best_rank():
    """Best-selling order across the store: the Best Selling collection first, then newest."""
    order = BEST_SELLING + [p["handle"] for p in sorted(PRODUCTS, key=lambda p: p.get("created_at") or "", reverse=True)
                            if p["handle"] not in BEST_SELLING]
    return {h: i for i, h in enumerate(order)}


BEST_RANK = best_rank()


def fix_links(h):
    """Make links into the old store relative, so they stay on whichever domain serves the site."""
    return re.sub(r'href="https?://(www\.)?oshascorm\.org(/[^"]*)?"', lambda m: 'href="%s"' % (m.group(2) or "/"), h or "")


def close_tags(h):
    """Close <li>/<ul> left open in Shopify metafield HTML."""
    if h.count("<ul") > h.count("</ul>"):
        if h.count("<li") > h.count("</li>"):
            h += "</li>"
        h += "</ul>"
    return h


# ------------------------------------------------------------------ assets
ASSET_URLS = {}


def write_assets():
    src = os.path.join(HERE, "assets")
    dst = os.path.join(SITE, "assets")
    os.makedirs(dst, exist_ok=True)
    for name in sorted(os.listdir(src)):
        if not name.endswith((".css", ".js")):
            continue
        with open(os.path.join(src, name), "rb") as f:
            data = f.read()
        if name.endswith(".css"):
            data = data.replace(b"url(/", ("url(%s/" % BASE).encode())
        if name == "config.js":
            # site.js, checkout.js and search.js put this in front of links inside the site.
            data += ("\nwindow.OSC_CONFIG.basePath = %s; // set by build.py (BASE)\n" % json.dumps(BASE)).encode()
        stem, ext = name.rsplit(".", 1)
        hashed = "%s.%s.%s" % (stem, hashlib.sha256(data).hexdigest()[:8], ext)
        with open(os.path.join(dst, hashed), "wb") as f:
            f.write(data)
        ASSET_URLS[name] = "/assets/" + hashed


def write_data_asset(name, js):
    data = shopify_urls(js).encode("utf-8")
    stem, ext = name.rsplit(".", 1)
    hashed = "%s.%s.%s" % (stem, hashlib.sha256(data).hexdigest()[:8], ext)
    with open(os.path.join(SITE, "assets", hashed), "wb") as f:
        f.write(data)
    ASSET_URLS[name] = "/assets/" + hashed


# ------------------------------------------------------------------ icons (inline SVG)
OUTLINE = {
    "phone": '<path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1.9.4 1.8.7 2.7a2 2 0 0 1-.5 2.1L8 9.8a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.7.7a2 2 0 0 1 1.7 2z"/>',
    "mail": '<rect x="2" y="4" width="20" height="16" rx="2"/><path d="m22 6-10 7L2 6"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="m20.5 20.5-4.5-4.5"/>',
    "account": '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7"/>',
    "cart": '<path d="M5 8h14l-1.2 13H6.2L5 8z"/><path d="M9 10V6.5a3 3 0 0 1 6 0V10"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.2 2"/>',
    "check": '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
    "pin": '<path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>',
    "caret": '<path d="m3 1.5 7 7 7-7"/>',
    "arrow": '<path d="M4 12h15M13 6l6 6-6 6"/>',
    "prev": '<path d="m15 18-6-6 6-6"/>',
    "next": '<path d="m9 18 6-6-6-6"/>',
    "menu": '<path d="M3 6h18M3 12h18M3 18h18"/>',
    "close": '<path d="M6 6l12 12M18 6 6 18"/>',
}
SOLID = {
    "play": '<path d="M8 5v14l11-7z"/>',
    "LinkedIn": '<path d="M4.98 3.5a2.5 2.5 0 1 1 0 5 2.5 2.5 0 0 1 0-5zM3 9.5h4V21H3V9.5zm6.5 0h3.8v1.6h.1c.5-1 1.8-2 3.8-2 4 0 4.8 2.6 4.8 6V21h-4v-5.2c0-1.2 0-2.8-1.7-2.8s-2 1.3-2 2.7V21h-4V9.5z"/>',
    "YouTube": '<path d="M23 7.2a3 3 0 0 0-2.1-2.1C19 4.6 12 4.6 12 4.6s-7 0-8.9.5A3 3 0 0 0 1 7.2 31 31 0 0 0 .5 12a31 31 0 0 0 .5 4.8 3 3 0 0 0 2.1 2.1c1.9.5 8.9.5 8.9.5s7 0 8.9-.5a3 3 0 0 0 2.1-2.1 31 31 0 0 0 .5-4.8 31 31 0 0 0-.5-4.8zM9.7 15.1V8.9l5.8 3.1-5.8 3.1z"/>',
    "Facebook": '<path d="M13.5 22v-8.2h2.8l.4-3.2h-3.2V8.5c0-.9.3-1.6 1.6-1.6h1.7V4.1c-.3 0-1.3-.1-2.5-.1-2.5 0-4.2 1.5-4.2 4.3v2.4H7.3v3.2h2.8V22h3.4z"/>',
    "Instagram": '<path d="M12 7a5 5 0 1 1 0 10 5 5 0 0 1 0-10zm0 2a3 3 0 1 0 0 6 3 3 0 0 0 0-6zm5.5-3.2a1.2 1.2 0 1 1 0 2.4 1.2 1.2 0 0 1 0-2.4zM12 2c2.7 0 3 0 4.1.1 1.1 0 1.8.2 2.4.5.7.3 1.2.6 1.8 1.2.6.6.9 1.1 1.2 1.8.2.6.4 1.3.5 2.4V12c0 2.7 0 3-.1 4.1 0 1.1-.2 1.8-.5 2.4-.3.7-.6 1.2-1.2 1.8-.6.6-1.1.9-1.8 1.2-.6.2-1.3.4-2.4.5H12c-2.7 0-3 0-4.1-.1-1.1 0-1.8-.2-2.4-.5a4.9 4.9 0 0 1-1.8-1.2 4.9 4.9 0 0 1-1.2-1.8c-.2-.6-.4-1.3-.5-2.4V12c0-2.7 0-3 .1-4.1 0-1.1.2-1.8.5-2.4.3-.7.6-1.2 1.2-1.8.6-.6 1.1-.9 1.8-1.2.6-.2 1.3-.4 2.4-.5H12zm0 2c-2.7 0-3 0-4 .1-1 0-1.5.2-1.8.3-.5.2-.8.4-1.1.7-.3.3-.6.7-.7 1.1-.1.4-.3.9-.3 1.8V12c0 2.7 0 3 .1 4 0 1 .2 1.5.3 1.8.2.5.4.8.7 1.1.3.3.7.6 1.1.7.4.1.9.3 1.8.3H12c2.7 0 3 0 4-.1 1 0 1.5-.2 1.8-.3.5-.2.8-.4 1.1-.7.3-.3.6-.7.7-1.1.1-.4.3-.9.3-1.8V12c0-2.7 0-3-.1-4 0-1-.2-1.5-.3-1.8a3 3 0 0 0-.7-1.1 3 3 0 0 0-1.1-.7c-.4-.1-.9-.3-1.8-.3H12z"/>',
}
# The SCORM delivery steps' icons, as the Shopify block drew them.
FLAGS = {
    "us": '<svg viewBox="0 0 20 14" aria-hidden="true"><rect width="20" height="14" fill="#fff"/><g fill="#b22234">%s</g><rect width="9" height="7.5" fill="#3c3b6e"/></svg>' % "".join(
        '<rect y="%.2f" width="20" height="1.08"/>' % (i * 2.154) for i in range(7)),
    "es": '<svg viewBox="0 0 20 14" aria-hidden="true"><rect width="20" height="14" fill="#c60b1e"/><rect y="3.5" width="20" height="7" fill="#ffc400"/></svg>',
}


def icon(name, size=20):
    if name in OUTLINE:
        vb = "0 0 20 10" if name == "caret" else "0 0 24 24"
        return ('<svg class="icon icon-%s" width="%d" height="%d" viewBox="%s" aria-hidden="true" focusable="false" fill="none" '
                'stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">%s</svg>') % (
            name, size, size if name != "caret" else size // 2, vb, OUTLINE[name])
    return '<svg class="icon icon-%s" width="%d" height="%d" viewBox="0 0 24 24" aria-hidden="true" focusable="false" fill="currentColor">%s</svg>' % (
        name.lower(), size, size, SOLID[name])


def social_links(size):
    return "".join('<a href="%s" rel="noopener" target="_blank" aria-label="%s">%s</a>' % (u, n, icon(n, size)) for n, u in SOCIAL)


# ------------------------------------------------------------------ layout
NAV = [("home", "/", "Home"), ("catalog", "/collections", "Catalog"), ("library", "/collections/all", "Safety Courses Library"),
       ("bundles", "/pages/bundles", "Bundles"), ("resources", "/blogs/resources", "Resources"), ("blog", "/blog", "Blog"), ("contact", "/pages/contact", "Contact Us"), ("faq", "/pages/faq", "FAQs")]
NAV_BY_PATH = {href: key for key, href, _ in NAV}
LOGO = "https://oshascorm.org/cdn/shop/files/LOGO_copy.jpg?v=1717086070"


def header(active):
    links = "".join('<li><a href="%s"%s><span>%s</span></a></li>' % (href, ' aria-current="page"' if key == active else "", label)
                    for key, href, label in NAV)
    return """<a class="skip-link" href="#main">Skip to content</a>
<div class="utility-bar"><div class="page-width utility-inner">
  <div class="utility-contact"><a href="tel:%(tel)s">%(phone_icon)s<span>%(phone)s</span></a><a href="mailto:%(email)s">%(mail_icon)s<span>%(email)s</span></a></div>
  <div class="utility-right"><span class="utility-trust">IACET Accredited &middot; SCORM 1.2 &amp; 2004 &middot; English &amp; Spanish</span><a class="utility-link" href="/pages/contact">Get a quote</a></div>
</div></div>
<header class="site-header"><div class="page-width header-inner">
  <button class="nav-toggle" id="navToggle" type="button" aria-expanded="false" aria-controls="mainNav" aria-label="Menu">%(menu)s</button>
  <a class="logo" href="/"><img src="%(logo)s" alt="OSHASCORM.ORG" width="200" height="32"></a>
  <nav class="main-nav" id="mainNav" aria-label="Main"><ul>%(links)s</ul></nav>
  <div class="header-icons">
    <a href="/search" data-search-toggle aria-label="Search">%(search)s</a>
    <a href="%(login)s" rel="noopener" aria-label="Log in">%(account)s</a>
    <a href="/cart" aria-label="Cart">%(cart)s<span class="cart-count" data-cart-count hidden>0</span></a>
  </div>
</div>
<div class="search-drawer" id="searchDrawer" hidden><div class="page-width"><form action="/search" role="search">
  <input type="search" name="q" placeholder="Search" aria-label="Search"><button class="button" type="submit">Search</button>
  <button type="button" class="close" data-search-close aria-label="Close search">%(close)s</button></form></div></div>
</header>""" % {
        "tel": PHONE_TEL, "phone": PHONE, "email": EMAIL, "phone_icon": icon("phone", 18), "mail_icon": icon("mail", 18),
        "menu": icon("menu", 24),
        "logo": img(LOGO), "links": links, "search": icon("search", 22), "login": LOGIN_URL, "account": icon("account", 22),
        "cart": icon("cart", 24), "close": icon("close", 22),
    }


FOOTER_CATALOG = ["hazwoper-training-29-cfr-1910-120", "osha-10-30-hour-outreach-training", "hazmat-training-dot-iata-imdg-transportation",
                  "nfpa-70e-electrical-arc-flash-safety", "rcra-hazardous-waste-management", "osha-safety-training-in-spanish"]


def footer():
    payments = "".join('<li>%s</li>' % svg for svg in PAYMENT_ICONS.values())
    catalog = "".join('<li><a href="/collections/%s">%s</a></li>' % (h, esc(COLL_BY_HANDLE[h]["title"]))
                      for h in FOOTER_CATALOG if h in COLL_BY_HANDLE and COLL_BY_HANDLE[h] in COLLECTIONS)
    return """<footer class="site-footer">
<div class="page-width footer-top">
  <div class="footer-brand">
    <a class="footer-logo" href="/"><img src="/images/logo-footer.webp" alt="OSHASCORM.org" width="220" height="35" loading="lazy"></a>
    <p>SCORM 1.2 and 2004 safety training packages for corporate LMS platforms.</p>
    <p><a href="tel:%(tel)s">%(phone)s</a> &middot; <a href="mailto:%(email)s">%(email)s</a></p>
    <a class="contact-link" href="/pages/contact">Contact us &rarr;</a>
    <div class="footer-social">%(social)s</div>
    <ul class="footer-logos">
      <li><a href="https://www.bbb.org/us/ca/los-angeles/profile/online-education/hazwoper-osha-training-1216-1424720" target="_blank" rel="noopener"><img src="%(bbb)s" alt="BBB Accredited Business, A+ rating" height="52" loading="lazy"></a></li>
      <li><a href="https://www.iacet.org/affiliates/accredited-providers-list/accredited-provider-overview/?providerID=131618" target="_blank" rel="noopener"><img src="%(iacet)s" alt="IACET Accredited Provider" height="52" loading="lazy"></a></li>
    </ul>
  </div>
  <div class="footer-col"><h2>Catalog</h2><ul>%(catalog)s<li><a href="/collections">All collections</a></li><li><a href="/pages/bundles">Course bundles</a></li></ul></div>
  <div class="footer-col"><h2>Learn</h2><ul><li><a href="/pages/regulation-guides">Regulation guides</a></li><li><a href="/blogs/resources">Resource guides</a></li><li><a href="/blog">Blog</a></li><li><a href="/collections/all">Safety Courses Library</a></li><li><a href="/pages/courses-directory">Courses directory</a></li><li><a href="/pages/faq">FAQs</a></li></ul></div>
  <div class="footer-col"><h2>Company</h2><ul><li><a href="/pages/about">About us</a></li><li><a href="/pages/contact">Contact us</a></li><li><a href="/pages/return-policy">Return policy</a></li><li><a href="/pages/terms-of-service">Terms of service</a></li></ul>
    <ul class="payment-icons" aria-label="Payment methods">%(payments)s</ul></div>
</div>
<div class="page-width footer-disclaimer">
  <p><strong>Disclaimer:</strong> OSHASCORM.org is a private company offering OSHA safety training courses in SCORM format. Our courses are compatible with SCORM-supported Learning Management Systems (LMS), but we are not affiliated with the official OSHA website at <a href="https://www.osha.gov/laws-regs" target="_blank" rel="noopener">https://www.osha.gov</a></p>
  <p>OSHASCORM.org operates as a subsidiary of <a href="https://ictraining.us/" target="_blank" rel="noopener">Industrial Certified Training, LLC</a>, a company specializing in workplace safety training. We partner with <a href="https://hazwoper-osha.com/" target="_blank" rel="noopener">HAZWOPER OSHA Training, LLC</a> to provide a comprehensive selection of OSHA compliance courses.</p>
</div>
<div class="footer-bottom"><div class="page-width copyright">
  <span>&copy; 2026 OSHASCORM.ORG, all rights reserved.</span>
  <nav aria-label="Policies"><a href="/policies/refund-policy">Refund policy</a><a href="/policies/terms-of-service">Terms of service</a><a href="/policies/shipping-policy">Shipping policy</a><a href="/policies/contact-information">Contact information</a><a href="/policies/privacy-policy">Privacy policy</a></nav>
  <a href="/pages/courses-directory" class="visually-hidden" tabindex="-1">Courses Directory</a>
</div></div>
</footer>""" % {
        "tel": PHONE_TEL, "phone": PHONE, "email": EMAIL, "social": social_links(18), "payments": payments, "catalog": catalog,
        "bbb": img("https://oshascorm.org/cdn/shop/files/CornerStone-Services-Better-Business-Bureau-A-Rating_png_eac7ae05-5b3b-4b92-9cb5-7d1c05ae9bba.webp?v=1749975372"),
        "iacet": img("https://oshascorm.org/cdn/shop/files/IACET-small_ceec1b41-1428-4f50-a620-613018b046f2.webp?v=1749975373"),
    }


SITEMAP = []
SLASH_RE = re.compile(r'((?:href|action|content)="|"(?:url|item|u)":\s*")((?:https://oshascorm\.org)?/(?:products|collections|pages|policies|blogs|blog|cart|checkout|search)(?:/[^"?#]*?)?)/(?=["?#])')


def shopify_urls(text):
    """/products/x/ -> /products/x: Shopify's exact URLs, which Pages serves from x.html."""
    return SLASH_RE.sub(lambda m: m.group(1) + m.group(2), text)


SELF_LINK_RE = re.compile(r'href="https://(?:www\.)?oshascorm\.org(/(?:products|collections|pages|policies|blogs|blog|cart|checkout|search)[^"]*|/?)"')
ROOT_URL_RE = re.compile(r'((?:href|src|srcset|action|poster)=")/(?!/)')


def based(text):
    """Put BASE in front of every root-relative href/src/action (/x -> /oshascorm.org/x)."""
    return ROOT_URL_RE.sub(lambda m: m.group(1) + BASE + "/", text) if BASE else text


def out_file(path):
    """'' -> index.html, '404.html' -> 404.html, '/products/x/' -> products/x.html."""
    path = path.strip("/")
    if not path:
        return os.path.join(SITE, "index.html")
    return os.path.join(SITE, path if path.endswith(".html") else path + ".html")


def page(path, title, description, body, scripts=("site.js",), jsonld=None, image=None, noindex=False, in_sitemap=True, typeform=False, og_type="website", css=()):
    """Write docs/<path>.html (path '' = home, or a .html filename). css: stylesheets this page needs besides site.css."""
    canonical = SITE_URL + ("/" + path.strip("/") if path.strip("/") else "/")
    if path.endswith(".html"):
        canonical = SITE_URL + "/" + path
    full_title = title if BRAND.lower() in title.lower() else "%s – %s" % (title, BRAND)
    og_img = SITE_URL + image if image else None
    # Links in Shopify-authored content to oshascorm.org pages: keep them on this site.
    body = SELF_LINK_RE.sub(lambda m: 'href="%s"' % (m.group(1) or "/"), body)
    ld = ""
    for block in (jsonld or []):
        ld += '<script type="application/ld+json">%s</script>\n' % json.dumps(block, ensure_ascii=False).replace("</", "<\\/")
    js = "".join('<script src="%s" defer></script>' % ASSET_URLS[s] for s in scripts)
    if typeform:
        js += '<script src="%s" defer></script>' % TYPEFORM_JS
    active = NAV_BY_PATH.get("/" + path.strip("/").rstrip("/") if path.strip("/") else "/")
    doc = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(title)s</title>
<meta name="description" content="%(desc)s">
<link rel="canonical" href="%(canonical)s">
%(robots)s<meta property="og:site_name" content="%(brand)s">
<meta property="og:type" content="%(ogtype)s">
<meta property="og:title" content="%(title)s">
<meta property="og:description" content="%(desc)s">
<meta property="og:url" content="%(canonical)s">
%(ogimg)s<meta name="twitter:card" content="summary_large_image">
<link rel="icon" type="image/png" href="/favicon.png">
<link rel="preload" href="/fonts/assistant-latin.woff2" as="font" type="font/woff2" crossorigin>
<meta name="theme-color" content="#02458b">
%(css)s
<script type="text/javascript">
    (function(c,l,a,r,i,t,y){
        c[a]=c[a]||function(){(c[a].q=c[a].q||[]).push(arguments)};
        t=l.createElement(r);t.async=1;t.src="https://www.clarity.ms/tag/"+i;
        y=l.getElementsByTagName(r)[0];y.parentNode.insertBefore(t,y);
    })(window, document, "clarity", "script", "%(clarity)s");
</script>
%(ld)s</head>
<body>
%(header)s
<main id="main">
%(body)s
</main>
%(footer)s
<script src="%(config)s" defer></script>
<script src="%(cart)s" defer></script>
%(js)s
</body>
</html>
""" % {
        "title": esc(full_title), "desc": esc((description or "")[:300]), "canonical": canonical, "brand": BRAND,
        "ogtype": esc(og_type),
        "robots": '<meta name="robots" content="noindex">\n' if noindex or PREVIEW else "",
        "ogimg": '<meta property="og:image" content="%s">\n' % og_img if og_img else "",
        "css": "\n".join('<link rel="stylesheet" href="%s">' % ASSET_URLS[c] for c in ("site.css",) + tuple(css)), "clarity": CLARITY_ID, "ld": ld, "header": header(active), "footer": footer(), "body": body,
        "config": ASSET_URLS["config.js"], "cart": ASSET_URLS["cart.js"], "js": js,
    }
    out = out_file(path)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(based(shopify_urls(doc)))
    if in_sitemap and not noindex:
        SITEMAP.append(canonical)


def breadcrumbs(items):
    """items: [(label, href or None)]"""
    parts = ['<a href="/">Home</a>']
    for label, href in items:
        parts.append('<a href="%s">%s</a>' % (href, esc(label)) if href else '<span aria-current="page">%s</span>' % esc(label))
    return '<nav class="breadcrumbs" aria-label="Breadcrumb">%s</nav>' % ' <span class="sep">&rsaquo;</span> '.join(parts)


def breadcrumb_ld(items):
    els = [{"@type": "ListItem", "position": 1, "name": "Home", "item": SITE_URL + "/"}]
    for i, (label, href) in enumerate(items, start=2):
        el = {"@type": "ListItem", "position": i, "name": label}
        if href:
            el["item"] = SITE_URL + href
        els.append(el)
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": els}


def plain(h, n=300):
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h or ""))).strip()
    return t[:n].rsplit(" ", 1)[0] + "…" if len(t) > n else t


# ------------------------------------------------------------------ shared pieces
PLACEHOLDER = "/images/placeholder.svg"


def carousel(items_html, cls="", label="Slides"):
    return ('<div class="carousel %s" data-carousel><ul class="carousel-track" aria-label="%s">%s</ul>'
            '<div class="carousel-buttons"><button type="button" data-prev aria-label="Previous slide">%s</button>'
            '<button type="button" data-next aria-label="Next slide">%s</button></div></div>') % (cls, esc(label), items_html, icon("prev", 16), icon("next", 16))


def rating_html(r):
    if not r:
        return ""
    return ('<div class="rating"><span class="rating-num" aria-hidden="true">(%.1f)</span><span class="stars" style="--r:%s" aria-hidden="true">'
            '&#9733;&#9733;&#9733;&#9733;&#9733;</span><span class="visually-hidden">Rated %.1f out of 5 stars</span></div>') % (r, r, r)


def duration_html(h, dec=True, strong=False):
    if h is None:
        return ""
    label = hours_dec(h) if dec else hours_label(h)
    return '<div class="duration">Course Duration: %s %s</div>' % (icon("clock", 18), "<strong>%s</strong>" % label if strong else label)


def list_per_seat(tiers):
    """List price per seat: the highest regular per-seat price across tiers."""
    return max(t[2] / t[0] for t in tiers)


def card_price(tiers):
    lo, hi = price_from(tiers), per_seat(tiers[0])
    best = min(tiers, key=per_seat)
    lst = list_per_seat(tiers)
    out = '<p class="card-price">$%s to $%s per seat' % (money(lo), money(hi))
    off = cents(lst - per_seat(best))
    if off > 0:
        out += '<small class="card-save">List $%s/seat &middot; save up to <strong>$%s per seat</strong> at %d+ seats</small>' % (
            money(lst), money(off), best[0])
    return out + "</p>"


def product_card(p, attrs=""):
    image = img(p["images"][0]) if p["images"] else None
    return """<li class="card"%(attrs)s><a href="/products/%(h)s">
  <div class="card-media"><img src="%(img)s" alt="%(t)s course" loading="lazy" width="600" height="400"></div>
  <div class="card-info"><h3 class="card-title">%(t)s</h3>%(price)s%(rating)s%(dur)s</div></a></li>""" % {
        "attrs": attrs, "h": p["handle"], "t": esc(p["title"]), "img": image or PLACEHOLDER,
        "price": card_price(p["_tiers"]), "rating": rating_html(p.get("rating")), "dur": duration_html(p["duration_hours"]),
    }


def faq_items(items):
    return "".join('<details><summary><h3>%s</h3>%s</summary><div class="faq-body rte">%s</div></details>' % (
        esc(f["q"]), icon("caret", 16), fix_links(f["html"])) for f in items)


# ------------------------------------------------------------------ course page (product + library share it)
def key_details_html(kd):
    if not kd:
        return ""
    rows = []
    for d in kd:
        text = esc(d["text"])
        if d["label"].lower() == "guarantee":
            text = '<button type="button" class="money-back" data-open-modal="guaranteeModal">%s</button>' % text
        rows.append('<li><span class="kd-icon">%s</span><strong>%s:</strong><span class="kd-text">%s</span></li>' % (
            icon("check", 13), esc(d["label"]), text))
    return '<div class="key-details"><h2>Key Details</h2><ul>%s</ul></div>' % "".join(rows)


GUARANTEE_MODAL = """<div class="modal" id="guaranteeModal" hidden role="dialog" aria-modal="true" aria-label="360 degree guarantee">
  <div class="modal-box guarantee-box"><button type="button" class="modal-close" data-close-modal aria-label="Close">&times;</button>
    <div class="gb-media"><img src="%(logo)s" alt="OSHASCORM.ORG" width="200" height="32" loading="lazy"><img src="%(person)s" alt="Smiling customer support representative" width="240" height="300" loading="lazy"></div>
    <div class="gb-text">
      <h3 class="sm">Be certain with our</h3><h3>360&deg; Guarantee&reg;</h3><h3 class="sm">You're covered from every angle.</h3>
      <h4><strong>Guaranteed</strong> delivery</h4><p>We promise on-time delivery within 24 hours after successful payment. If we miss the deadline, your order is free.</p>
      <h4><strong>Guaranteed</strong> value</h4><p>If you find a lower price elsewhere within 30 days of purchase, let us know, and we'll refund the difference and then some.</p>
      <h4><strong>Guaranteed</strong> happiness</h4><p>If you're not 100%% satisfied with your order, we'll work with you to make it right or refund your money&mdash;your choice.</p>
      <div class="sig"><img src="%(sig)s" alt="Kevin Taylor's signature" width="120" height="40" loading="lazy"><span>Kevin Taylor, General Manager</span></div>
    </div>
  </div>
</div>""" % {"logo": img(LOGO), "person": img("https://oshascorm.org/cdn/shop/files/OSHA_employee.webp?v=1720074265"),
             "sig": img("https://oshascorm.org/cdn/shop/files/kevinsig_small.gif?v=6048")}


def tf_attrs(form_id, title, hidden=True):
    return ('data-tf-popup="%s" data-tf-opacity="100" data-tf-size="100" data-tf-iframe-props="title=%s" '
            'data-tf-transitive-search-params data-tf-medium="snippet"%s') % (
        form_id, esc(title), ' data-tf-hidden="utm_source=OSHASCORM"' if hidden else "")


def langs_html(langs):
    if not langs:
        return ""
    parts = []
    for name in langs:
        flag = FLAGS["es"] if name.lower().startswith(("espa", "span")) else FLAGS["us"] if name.lower().startswith("english") else ""
        parts.append("<strong>%s%s</strong>" % (flag, esc(name)))
    return '<div class="langs" role="group" aria-label="Available languages"><span>Available in:</span> %s</div>' % ' <span aria-hidden="true">|</span> '.join(parts)


def buy_box(key, title, tiers, duration, langs, lms_link=None, dec=True):
    t0 = tiers[0]
    save = cents(t0[2] - t0[1])
    less = ('<p class="less-seats" data-plan-show="sub"><a href="%s" rel="noopener">Click Here</a> <strong>if you require less than %d seats</strong></p>' % (
        lms_link, t0[0])) if lms_link else ""
    return """<div class="facts">%(dur)s%(langs)s</div>
<div class="picker" data-picker data-key="%(key)s" data-title="%(title)s" data-tiers="%(data)s">
  <fieldset class="plan-toggle" data-plan-toggle data-plan="sub">
    <legend class="visually-hidden">Purchase type</legend>
    <input type="radio" name="plan-%(key)s" id="plan-sub-%(key)s" value="sub" checked><label for="plan-sub-%(key)s">Subscription <span class="plan-badge">Best value</span></label>
    <input type="radio" name="plan-%(key)s" id="plan-once-%(key)s" value="once"><label for="plan-once-%(key)s">One-time purchase</label>
  </fieldset>
  <div class="plan-panel" data-plan-panel="sub">
    <ul class="plan-perks" aria-label="Included with a subscription">
      <li>%(check)s<span><strong>Always up to date:</strong> when OSHA, DOT or EPA rules change, you get the revised SCORM package</span></li>
      <li>%(check)s<span><strong>Updates included</strong> for your whole 12-month term, at no extra cost</span></li>
      <li>%(check)s<span><strong>LMS upload support</strong> from our team if a package won&rsquo;t load or track</span></li>
      <li>%(check)s<span><strong>Add seats any time</strong>%(bulk_note)s</span></li>
    </ul>
  </div>
  <div class="plan-panel" data-plan-panel="once" hidden>
    <p class="plan-once-text">Buy the SCORM file for the current version of this course once, with no yearly renewal. One-time purchases are quoted: tell us what you need and our team will reply with a price.</p>
    <ul class="plan-perks plan-perks--once">
      <li>%(check)s<span><strong>No seat limit:</strong> train as many employees as you need</span></li>
      <li>%(check)s<span>Keep the current version with no renewal</span></li>
      <li class="no">%(cross)s<span>No content updates when regulations change</span></li>
      <li class="no">%(cross)s<span>New versions are bought separately</span></li>
    </ul>
  </div>
  <div data-plan-show="sub">
  <div class="picker-label"><strong>Select training seats (per year):</strong><small>Minimum 10 seats. Drag the slider to choose how many employees you will train each year</small></div>
  <div class="picker-slider"><input type="range" class="seat-slider" min="1" max="%(n)d" value="1" step="1" aria-label="Number of training seats" data-range>
    <a href="#" class="need-more" %(tf_quote)s>need more?</a></div>
  <div class="seat-boxes">
    <div><span class="lbl">Seats</span><span class="val" data-seats>%(seats)d</span></div>
    <div><span class="lbl">Cost per seat</span><span class="val"><span data-per>$%(per)s</span>/seat</span></div>
  </div>
  <div class="subtotal" role="status">
    <span class="lbl">Subtotal <small>per year</small></span>
    <div class="amounts"><s data-reg%(reg_hide)s>$%(reg)s USD</s><span class="total" data-total>$%(total)s USD</span>
      <span class="saved" data-save-row%(save_hide)s>You save <strong data-save>$%(save)s</strong> <em>vs. the list price of <span data-list>$%(list)s</span>/seat</em></span></div>
  </div>
  </div>
  <button type="button" class="button btn-block once-quote" data-plan-show="once" hidden %(tf_once)s>Request a one-time price</button>
  <div data-plan-show="sub">
  <button type="button" class="button btn-block add-to-cart" data-add-to-cart>%(cart_icon)s<span>Add to cart</span></button>
  <p class="cart-added" role="status" data-added hidden>%(check)s<span>Added to your cart. <a href="/cart">View cart</a> or <a href="/checkout">check out now</a></span></p>
  </div>
  <p class="plan-switch" data-plan-show="once" hidden>Want updates included? <button type="button" class="link-btn" data-plan-go="sub">Switch to subscription</button></p>
  <div class="customize">
    <button type="button" class="tf-btn btn-block" %(tf_quote)s>%(edit_icon)s<span>Customize this course for my team</span></button>
    <p class="small">Add your logo and branding, company policies or site-specific procedures. We&rsquo;ll reply with a quote.</p>
  </div>
  %(less)s
  <p class="bundle-link">Need several courses? <a href="/pages/bundles">Order them as a bundle</a></p>
  <p class="sample">To ensure compatibility, feel free to <a href="%(sample)s" target="_blank" rel="noopener">download our free sample SCORM 1.2 package</a> and test it within your own LMS.</p>
</div>""" % {
        "dur": ('<div class="duration">Course Duration: %s %s</div>' % (icon("clock", 20), hours_dec(duration) if dec else hours_label(duration))) if duration is not None else "",
        "langs": langs_html(langs), "key": key, "title": esc(title), "data": esc(json.dumps(tiers)), "n": len(tiers),
        "tf_quote": tf_attrs(TF_QUOTE, "Industrial Certified Training, LLC"),
        "check": '<svg class="icon" width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12l5 5L19 7"/></svg>',
        "cross": '<svg class="icon" width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg>',
        "cart_icon": icon("cart", 20),
        "edit_icon": '<svg class="icon" width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/></svg>',
        "seats": t0[0], "list": money(list_per_seat(tiers)), "per": money(per_seat(t0)), "reg": money(t0[2]), "total": money(t0[1]), "save": money(save),
        "bulk_note": ", with bulk pricing from 2 learners" if any(per_seat(t) < t[2] / t[0] for t in tiers) else "",
        "tf_once": tf_attrs(TF_ONCE, "Bundle/one time SCORM"),
        "reg_hide": "" if save > 0 else " hidden", "save_hide": "" if save > 0 else " hidden", "less": less, "sample": SAMPLE_SCORM_URL,
    }


def soon_box(duration, langs, dec=True):
    """The buy box of a course whose content is not ready: no price, no cart, a request form."""
    return """<div class="facts">%s%s</div>
<div class="soon-box"><span class="soon-tag">Coming soon</span>
  <p>This course is in our catalog, but its SCORM package isn&rsquo;t ready to buy yet. Tell us you need it and how many people you train, and our team will reply about timing and price.</p>
  <button type="button" class="button btn-block" %s>Request this course</button>
  <p class="small">Need training now? <a href="/pages/courses-directory">See the full course directory</a> or <a href="/pages/contact">ask us for an alternative</a>.</p>
</div>""" % (('<div class="duration">Course Duration: %s %s</div>' % (icon("clock", 20), hours_dec(duration) if dec else hours_label(duration))) if duration is not None else "",
             langs_html(langs), tf_attrs(TF_BUNDLE, "Bundle Form - New Site"))


def tabs_html(tabs, fallback_html=""):
    if not tabs and fallback_html:
        tabs = [{"title": "Overview", "html": fallback_html}]
    if not tabs:
        return ""
    btns, panes = [], []
    for i, t in enumerate(tabs):
        tid = "tab-%d" % (i + 1)
        btns.append('<button type="button" role="tab" id="%s-btn" aria-controls="%s" aria-selected="%s"%s>%s</button>' % (
            tid, tid, "true" if i == 0 else "false", "" if i == 0 else ' tabindex="-1"', esc(t["title"])))
        panes.append('<div class="tab-panel rte" role="tabpanel" id="%s" aria-labelledby="%s-btn"%s>%s</div>' % (
            tid, tid, "" if i == 0 else " hidden", fix_links(t["html"])))
    return '<section class="product-tabs"><div class="tab-buttons" role="tablist">%s</div>%s</section>' % ("".join(btns), "".join(panes))


def reviews_html(reviews):
    if not reviews:
        return ""
    slides = []
    for r in reviews:
        photo = img(r.get("image"))
        slides.append('<li class="review"><p class="review-text">%s</p><div class="review-who">%s<h3>%s</h3></div></li>' % (
            esc(r["text"]), '<img src="%s" alt="Photo of %s" width="60" height="60" loading="lazy">' % (photo, esc((r.get("name") or "reviewer").split(",")[0])) if photo else "", esc(r.get("name") or "")))
    return '<section class="product-reviews"><h2>Customer Reviews</h2>%s</section>' % carousel("".join(slides), "three", "Customer reviews")


def related_products(exclude, first=()):
    picks = []
    for h in list(first) + BEST_SELLING:
        if h != exclude and h in PROD_BY_HANDLE and h not in picks:
            picks.append(h)
        if len(picks) == 4:
            break
    return '<section class="related"><h2>You may also like</h2><ul class="product-grid">%s</ul></section>' % "".join(
        product_card(PROD_BY_HANDLE[h]) for h in picks)


def course_page(url, crumbs, title, image, kd, box, tabs, after, seo_title, desc, jsonld):
    body = """<div class="page-width">%(crumbs)s
<section class="product">
  <div class="product-media">
    <div class="media-box"><img src="%(img)s" alt="%(title)s" width="900" height="643"></div>
    %(kd)s
  </div>
  <div class="product-info">
    <h1>%(title)s</h1>
    %(box)s
  </div>
</section>
%(tabs)s
%(after)s
</div>
%(modal)s""" % {"crumbs": breadcrumbs(crumbs), "img": image or PLACEHOLDER, "title": esc(title), "kd": key_details_html(kd),
                "box": box, "tabs": tabs, "after": after, "modal": GUARANTEE_MODAL}
    page(url, seo_title or title, desc, body, image=image, jsonld=jsonld, typeform=True)


def offer_ld(name, url, tiers, image, description, sku=None):
    low = min(per_seat(t) for t in tiers)
    high = max(per_seat(t) for t in tiers)
    d = {
        "@context": "https://schema.org", "@type": "Product", "name": name, "url": SITE_URL + url,
        "description": description, "brand": {"@type": "Brand", "name": BRAND},
        "category": "SCORM e-learning package",
        "offers": {"@type": "AggregateOffer", "priceCurrency": "USD", "lowPrice": "%.2f" % low, "highPrice": "%.2f" % high,
                   "offerCount": len(tiers), "availability": "https://schema.org/InStock",
                   "priceSpecification": {"@type": "UnitPriceSpecification", "priceCurrency": "USD", "price": "%.2f" % low,
                                          "unitText": "seat per year"}},
    }
    if image:
        d["image"] = SITE_URL + image
    if sku:
        d["sku"] = sku
    return d


LANG_CODES = {"English": "en", "Español": "es", "Spanish": "es"}


def course_ld(name, url, description, tiers, hours, langs, image=None):
    """schema.org Course with the fields Google's course info rich result reads."""
    inst = {"@type": "CourseInstance", "courseMode": "Online"}
    try:
        h = float(hours)
        if h > 0:
            inst["courseWorkload"] = "PT%gH" % h
    except (TypeError, ValueError):
        pass
    d = {"@context": "https://schema.org", "@type": "Course", "name": name, "description": description, "url": SITE_URL + url,
         "provider": {"@type": "Organization", "name": BRAND, "url": SITE_URL + "/"},
         "inLanguage": [LANG_CODES[l] for l in (langs or ["English"]) if l in LANG_CODES] or ["en"],
         "hasCourseInstance": [inst]}
    if tiers:
        d["offers"] = [{"@type": "Offer", "category": "Paid", "priceCurrency": "USD", "price": "%.2f" % min(per_seat(t) for t in tiers),
                     "url": SITE_URL + url}]
    if image:
        d["image"] = SITE_URL + image
    return d


def faq_ld(items):
    """items: [{q, html}] or [(question, answer text)]"""
    qa = [(it["q"], plain(it["html"], 1000)) if isinstance(it, dict) else it for it in items]
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}


def item_list_ld(products):
    return {"@context": "https://schema.org", "@type": "ItemList", "itemListElement": [
        {"@type": "ListItem", "position": i, "url": SITE_URL + "/products/%s" % p["handle"], "name": p["title"]}
        for i, p in enumerate(products, start=1)]}


def product_collection(p):
    handles = [h for h in p["collections"] if h != "best-selling-courses" and h in COLL_BY_HANDLE] or [
        h for h in p["collections"] if h in COLL_BY_HANDLE]
    return COLL_BY_HANDLE[handles[0]] if handles else None


def build_product(p):
    url = "/products/%s" % p["handle"]
    image = img(p["images"][0]) if p["images"] else None
    coll = product_collection(p)
    # Shopify's breadcrumb names the product's first collection A-Z, Best Selling Courses included.
    first = next((COLL_BY_HANDLE[h] for h in p["collections"] if h in COLL_BY_HANDLE), None)
    crumbs = ([(first["title"], "/collections/%s" % first["handle"])] if first else []) + [(p["title"], None)]
    desc = p.get("seo_description") or plain(p["description_html"], 160)
    same = [h for h in (coll["products"] if coll else []) if h != p["handle"]]
    after = course_faq_block("p:" + p["handle"]) + reviews_html(p.get("reviews")) + related_products(p["handle"], same)
    course_page(url, crumbs, p["title"], image, p["key_details"],
                buy_box("p:" + p["handle"], p["title"], p["_tiers"], p["duration_hours"], p["languages"], p.get("lms_url")) if p["_tiers"] else soon_box(p["duration_hours"], p["languages"]),
                tabs_html(p["tabs"], p["description_html"]), after, p.get("seo_title"), desc,
                ([offer_ld(p["title"], url, p["_tiers"], image, desc, p.get("sku"))] if p["_tiers"] else []) + [course_ld(p["title"], url, desc, p["_tiers"], p["duration_hours"], p["languages"], image),
                 breadcrumb_ld(crumbs)])


def build_library_page(x):
    url = "/pages/courses/%s" % x["handle"]
    image = img(x["image"])
    crumbs = [(x["category"], "/pages/courses-directory"), (x["title"], None)]
    desc = x.get("seo_description") or plain(x["tabs"][0]["html"] if x["tabs"] else "", 160)
    course_page(url, crumbs, x["title"], image, x["key_details"],
                buy_box("l:" + x["handle"], x["title"], x["_tiers"], x["duration_hours"], x["languages"], dec=False) if x["_tiers"] else soon_box(x["duration_hours"], x["languages"], dec=False),
                tabs_html(x["tabs"]), course_faq_block("l:" + x["handle"]) + related_products(None), x.get("seo_title"), desc,
                ([offer_ld(x["title"], url, x["_tiers"], image, desc)] if x["_tiers"] else []) + [course_ld(x["title"], url, desc, x["_tiers"], x["duration_hours"], x["languages"], image),
                 breadcrumb_ld(crumbs)])


# ------------------------------------------------------------------ listing pages
SORTS = [("manual", "Featured"), ("best-selling", "Best selling"), ("title-ascending", "Alphabetically, A-Z"),
         ("title-descending", "Alphabetically, Z-A"), ("price-ascending", "Price, low to high"),
         ("price-descending", "Price, high to low"), ("created-ascending", "Date, old to new"), ("created-descending", "Date, new to old")]


def sort_select(default):
    opts = "".join('<option value="%s"%s>%s</option>' % (v, " selected" if v == default else "", l) for v, l in SORTS)
    return '<div class="sortbar"><label>Sort by: <select data-sort>%s</select></label><span class="count" data-count></span></div>' % opts


def price_filter(products):
    top = max(t[1] for p in products for t in p["_tiers"])
    return ('<p class="price-note">The highest price is $%s</p><div class="price-range"><span>$</span>'
            '<input type="number" min="0" inputmode="decimal" placeholder="From" aria-label="Price from" data-price-min>'
            '<span>$</span><input type="number" min="0" inputmode="decimal" placeholder="To" aria-label="Price to" data-price-max></div>') % money(top)


def landing_html(c):
    out, has_h1 = [], False
    for s in c.get("landing", []):
        if s["type"] == "image_banner":
            bg = img(s["images"][0]) if s["images"] else None
            btns = "".join('<a class="button" href="#collection-products-grid">%s</a>' % esc(t) for t, _ in s["buttons"])
            out.append('<section class="image-banner">%s<div class="page-width"><div class="box"><h1>%s</h1>%s%s</div></div></section>' % (
                '<div class="bg"><img src="%s" alt="%s training" width="1400" height="560" fetchpriority="high"></div>' % (bg, esc(c.get("title", ""))) if bg else "",
                esc(s["heading"]), fix_links(s["html"]), btns))
            has_h1 = True
        elif s["type"] == "image_with_text":
            pic = img(s["images"][0]) if s["images"] else None
            out.append('<section class="image-with-text"><div class="page-width"><div class="iwt">%s<div class="iwt-text"><h2>%s</h2>%s</div></div></div></section>' % (
                '<img src="%s" alt="%s" width="700" height="560" loading="lazy">' % (pic, esc(s["heading"])) if pic else "<div></div>", esc(s["heading"]), fix_links(s["html"])))
        elif s["type"] == "multicolumn":
            cols = "".join('<li class="mc-card">%s</li>' % close_tags(fix_links(col)) for col in s["columns"])
            out.append('<section class="multicolumn landing-columns"><div class="page-width"><h2>%s</h2><ul class="mc-grid">%s</ul></div></section>' % (
                esc(s["heading"]), cols))
    return "".join(out), has_h1


def build_collection(c, products, title, path, default_sort, with_disciplines=False):
    """A collection page. "Best selling" follows the collection's own order (Shopify's), or for
    /collections/all the store-wide order in BEST_RANK."""
    landing, has_h1 = landing_html(c)
    wide = any(s["type"] in LANDING_TYPES for s in c.get("landing", []))
    items = []
    for i, p in enumerate(products):
        attrs = ' data-title="%s" data-price="%.2f" data-prices="%s" data-best="%d" data-featured="%d" data-created="%s" data-colls="%s"' % (
            esc(p["title"].lower()), min(t[1] for t in p["_tiers"]), " ".join("%.2f" % t[1] for t in p["_tiers"]),
            BEST_RANK.get(p["handle"], 9999) if with_disciplines else i, i, p.get("created_at") or "", " ".join(p["collections"]))
        items.append(product_card(p, attrs))
    search = ('<form action="/search" role="search"><input class="facet-search" type="search" name="q" '
              'placeholder="Search All Courses..." aria-label="Search all courses"></form>')
    disciplines = ""
    if with_disciplines:
        rows = "".join('<li%s><label><input type="checkbox" value="%s" data-facet-coll> %s (%d)</label></li>' % (
            " data-extra hidden" if i >= 10 else "", d["handle"], esc(DISCIPLINE_LABEL.get(d["handle"], d["title"])),
            sum(1 for p in products if d["handle"] in p["collections"])) for i, d in enumerate(DISCIPLINES))
        disciplines = '<details open><summary><span>Discipline</span>%s</summary><ul class="facet-list">%s</ul>%s</details>' % (
            icon("caret", 10), rows, '<button type="button" class="show-more" data-show-more>+ Show more</button>' if len(DISCIPLINES) > 10 else "")
    grid = '<ul class="product-grid%s" id="collection-products-grid" data-grid data-per-page="%d">%s</ul><nav class="pagination-wrap" aria-label="Pagination" data-pagination></nav>' % (
        "" if wide else " cols-3", 16 if wide else 15, "".join(items))
    heading = "" if has_h1 else '<h1 class="collection-title"><span class="visually-hidden">Collection: </span>%s</h1>' % esc(title)
    if wide:
        listing = """<div class="page-width collection-full" data-listing>%(heading)s
<div class="facets-top"><h2 class="facets-label">Filter:</h2>%(search)s
  <div class="filter-row"><div class="left"><span>Filter:</span><details><summary>Price %(caret)s</summary><div class="price-pop">%(price)s</div></details></div>%(sort)s</div>
</div>
%(grid)s
</div>""" % {"heading": heading, "search": search, "caret": icon("caret", 10), "price": price_filter(products), "sort": sort_select(default_sort), "grid": grid}
    else:
        listing = """<div class="page-width" data-listing>%(heading)s
<div class="collection-layout">
  <aside class="facets"><h2 class="facets-label">Filter:</h2>%(search)s%(disciplines)s
    <details open><summary><span>Price</span>%(caret)s</summary>%(price)s</details>
  </aside>
  <div class="collection-main">%(sort)s%(grid)s</div>
</div>
</div>""" % {"heading": heading, "search": search, "disciplines": disciplines, "caret": icon("caret", 10),
             "price": price_filter(products), "sort": sort_select(default_sort), "grid": grid}
    desc = plain(c.get("description_html") or "", 160) or plain(" ".join(s.get("html", "") for s in c.get("landing", [])), 160) or \
        "%s – SCORM safety training packages for your LMS." % title
    page(path, title, desc, landing + listing, jsonld=[breadcrumb_ld([(title, None)])])


def build_collections_index():
    cards = []
    for c in DISCIPLINES:
        image = img(c.get("image"))
        if not image:
            first = next((PROD_BY_HANDLE[h] for h in c["products"] if h in PROD_BY_HANDLE and PROD_BY_HANDLE[h]["images"]), None)
            image = img(first["images"][0]) if first else None
        cards.append('<li class="card collection-card"><a href="/collections/%s"><div class="card-media"><img src="%s" alt="%s" loading="lazy" width="600" height="400"></div>'
                     '<div class="card-info"><h2 class="card-title">%s<span class="arrow" aria-hidden="true">&rarr;</span></h2></div></a></li>' % (
                         c["handle"], image or PLACEHOLDER, esc(c["title"]), esc(c["title"])))
    body = '<div class="page-width" style="padding-bottom:50px"><h1 class="collection-title" style="margin-bottom:25px">Collections</h1><ul class="product-grid">%s</ul></div>' % "".join(cards)
    page("/collections", "Collections", "SCORM safety training packages by discipline: HAZWOPER, DOT Hazmat, OSHA construction and general industry, NFPA 70E, ELDT, and more.", body)


def build_directory():
    everything = [("/pages/courses/", x) for x in CAT["library"]] + [("/products/", p) for p in SOON_PRODUCTS]
    cards = "".join('<li class="dir-card"><a href="%s%s"><h2>%s</h2>%s%s</a></li>' % (
        base, x["handle"], esc(x["title"]),
        '<p class="dir-price">Prices From $%s Per Seat</p>' % money(price_from(x["_tiers"])) if x["_tiers"] else '<p class="dir-price"><span class="soon-tag">Coming soon</span></p>',
        duration_html(x["duration_hours"], dec=False, strong=True)) for base, x in everything)
    body = """<div class="page-width dir-wide directory-page"><h1>Courses Library</h1>
<ul class="dir-grid" data-grid data-per-page="50">%s</ul><nav class="pagination-wrap" aria-label="Pagination" data-pagination></nav></div>""" % cards
    page("/pages/courses-directory", "Courses Directory", "Directory of %d SCORM safety and compliance training courses, with per-seat pricing." % len(everything), body)


# ------------------------------------------------------------------ home
HOME_COLUMNS = [
    ("Training Providers & Course Resellers", "<p><br/>You run a training business or LMS and want ready-to-sell compliance courses without building content from scratch.<br/><br/>Our SCORM packages allow you to <strong>expand your catalog instantly</strong> and deliver OSHA, DOT, and EPA training under your own brand or licensing model.<br/><br/></p>"),
    ("Corporate L&D & HR Teams", "<p><br/>If you manage employee training and compliance internally, our SCORM courses integrate directly into your LMS.<br/><br/>Assign training, track completion, and ensure your workforce stays compliant with <strong>OSHA and regulatory requirements</strong>.<br/><br/></p>"),
    ("LMS Owners", "<p><br/>If you operate an LMS and need plug-and-play content, our SCORM packages are fully compatible with major platforms.<br/><br/>Simply upload, assign, and start tracking learner progress immediately.<br/><br/></p>"),
]
HOME_FEATURES = [
    ("https://oshascorm.org/cdn/shop/files/paper.png?v=1753366414", "Ready-to-Deploy", "<p><br/>We offer one of the <strong>largest libraries</strong> of SCORM-compliant safety training courses covering HAZWOPER, RCRA, OSHA, DOT, HAZMAT, MSHA, NFPA 70E and more — all <strong>prepackaged and ready for upload</strong> into any Learning Management System. Perfect for companies needing fast, scalable compliance solutions.<br/><br/></p>"),
    ("https://oshascorm.org/cdn/shop/files/man.png?v=1753366414", "Fully White-Labeled", "<p><br/>Every course comes with <strong>white-labeling options</strong>, enabling businesses to <strong>brand trainings as their own</strong> while ensuring OSHA compliance. Plus, courses include <strong>quizzes, tracking features, and completion certificates</strong> to support audits and employee records.<br/><br/></p>"),
    ("https://oshascorm.org/cdn/shop/files/Layer_2.png?v=1753366414", "SCORM Compatibility (1.2 & 2004)", "<p><br/>Whether you use Moodle, TalentLMS, Blackboard, or any SCORM-based LMS, OSHASCORM.org provides <strong>enterprise-level licensing</strong> with <strong>seamless SCORM 1.2 and 2004 integration</strong>, ongoing updates, and bulk licensing support for HR, Safety, and Training departments.<br/><br/></p>"),
]
HOME_STEPS = [
    ("Select Courses", "Choose from our compliance library with real-time pricing."),
    ("Set Seat Count - Place your Order", "Select learner seats — licensed per user per year and place your order"),
    ("Receive Your SCORM Package (ZIP File)", "After purchase, your course is delivered as a SCORM 1.2 / SCORM 2004 ZIP file via Email"),
    ("Upload to Your LMS", "Upload the SCORM ZIP file directly into your LMS. No technical setup or customization is required."),
    ("Assign & Track Learner Progress", "Once uploaded, you can assign the course to learners and track progress."),
]
HOME_SERIES = [("hazwoper-training-29-cfr-1910-120", "https://oshascorm.org/cdn/shop/collections/40-hour.webp?v=1781031263"),
               ("rcra-hazardous-waste-management", "https://oshascorm.org/cdn/shop/collections/hazardous_waste.webp?v=1781031264"),
               ("nfpa-70e-electrical-arc-flash-safety", "https://oshascorm.org/cdn/shop/collections/electrical-safety.webp?v=1781031264"),
               ("osha-construction-safety-training-series", "https://oshascorm.org/cdn/shop/collections/asbestos.webp?v=1781031265"),
               ("ammonia-refrigeration-training", "https://oshascorm.org/cdn/shop/collections/ammonia-refrigeration-basics-and-safety-awareness.jpg?v=1781031264"),
               ("hazmat-training-dot-iata-imdg-transportation", "https://oshascorm.org/cdn/shop/collections/dot-general-awareness.webp?v=1781031264")]
HOME_REVIEWS = [
    ("Kelvin Sidaway", "Managing Director", "Kelvin_Sidaway_73772dc1-b652-44ef-afb5-95703e3900ce.jpg?v=1721760057", "Industrial Certified Training's vast library of 1500+ SCORM-compliant courses is a game-changer for safety and compliance. Their user-friendly platform and proactive customer support make managing our training programs a breeze. We've seen significant improvements in employee knowledge and confidence since implementing their OSHA, DOT, EPA, and HAZMAT courses."),
    ("Tamara Parris", "International HSE/Risk Leader", "Tamara_Parris_a4ebd190-a7c1-4bc1-8737-97bcaa288a3e.jpg?v=1721760058", "Industrial Certified Training's pre-built SCORM courses have revolutionized our training efficiency. Their QHSSE content is engaging and informative, leading to improved employee performance. We appreciate their dedicated customer support team who has been a valuable resource."),
    ("Daryl Kellenberger", "Global Vice President", "Daryl_Kellenberger_628aa2c5-e75d-401b-9f97-62d68b578ab5.jpg?v=1721760058", "Industrial Certified Training has exceeded our expectations in providing top-notch HSSE and HSSEQ training. Their SCORM-compatible courses are easy to implement and have made a measurable impact on our safety performance. The customer support team is knowledgeable and always goes the extra mile."),
    ("Craig Paton", "Corporate Safety Director", "Craig_Paton.jpg?v=1721759341", "Industrial Certified Training has been instrumental in enhancing our safety culture. Their comprehensive range of SCORM-based OHS, HSE, EHS, and SHE courses ensures our workforce is fully prepared. The platform's easy integration and exceptional customer support have streamlined our training process."),
    ("Heather Beach", "Director HSE Compliance", "Heather_Beach_151c9f78-ec53-4ebf-8cc9-f82d9aa7070f.jpg?v=1721760059", "As a partner in safety, Industrial Certified Training has been invaluable. Their extensive library of SCORM-based courses, including OSHA, DOT, EPA, and HAZMAT, ensures our compliance and protects our workforce. Their proactive customer support fosters a strong partnership."),
    ("Steven Harris", "Division Manager", "Steven_Harris_14808c85-90ba-433f-8379-30659db2edfa.jpg?v=1721760891", "Industrial Certified Training offers a comprehensive solution for our training needs. Their 1500+ SCORM courses cover OSHA, DOT, EPA, HAZMAT, and other essential topics. The platform's ease of use and exceptional customer support make it a top choice for organizations seeking efficient and effective training."),
]
HOME_LOGOS = [("fbi-logo.svg?v=1713947091", "FBI"), ("us-army-logo.svg?v=1713947091", "U.S. Army"), ("water-meter.svg?v=1713947091", "Water utility"),
              ("nasa-logo.svg?v=1713947089", "NASA"), ("us-sailors-logo.svg?v=1713947089", "U.S. Navy"), ("pfizer-logo.svg?v=1713947087", "Pfizer")]
HERO = "https://oshascorm.org/cdn/shop/files/safety_scorm_d24e94bd-7610-4bf9-8c33-40e88916285f_1.webp?v=1749627612"



HOME_HERO_BG = "https://oshascorm.org/cdn/shop/files/AdobeStock_867181340_copy.webp?v=1779201340"
HOME_BAND_BG = "https://oshascorm.org/cdn/shop/files/AdobeStock_924889218_copy.jpg?v=1737952306"
HOME_FACTS = [
    ('<path d="M12 3l8 3v6c0 4.5-3.4 8.3-8 9-4.6-.7-8-4.5-8-9V6z"/><path d="M9 12l2 2 4-4"/>', "IACET Accredited Provider"),
    ('<path d="M21 8l-9-5-9 5 9 5 9-5z"/><path d="M3 8v8l9 5 9-5V8"/><path d="M12 13v8"/>', "SCORM 1.2 &amp; 2004 packages"),
    ('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>', "SCORM ZIP delivered within 24 hours"),
    ('<path d="M4 19.5V5a2 2 0 0 1 2-2h12v18H6a2 2 0 0 1-2-1.5z"/><path d="M8 7h6M8 11h6"/>', "White-label branding available"),
]
# Home page "Designed to work with your LMS" marquee: platforms that import SCORM 1.2 and/or 2004
# packages. Dealt round-robin into three scrolling rows, so the best-known names go first.
HOME_LMS = [
    "Moodle", "Canvas LMS", "Blackboard Learn", "D2L Brightspace", "TalentLMS", "Docebo", "Absorb LMS", "LearnUpon",
    "Cornerstone OnDemand", "SAP SuccessFactors Learning", "Workday Learning", "iSpring Learn", "SAP Litmos", "360Learning",
    "Totara Learn", "Schoology", "Adobe Learning Manager", "Oracle Learning", "Saba Cloud", "Skillsoft Percipio",
    "SumTotal Learn", "Moodle Workplace", "Open edX", "Sakai", "Bridge LMS", "Paradiso LMS", "Skilljar", "Thought Industries",
    "Schoox", "WorkRamp", "Continu", "CYPHER Learning", "LearnWorlds", "eFront", "SkyPrep", "Tovuti LMS", "Kallidus Learn",
    "Learning Pool", "Fuse Universal", "eloomi", "Valamis", "CrossKnowledge", "LMS365", "ELMO Learning",
    "PeopleFluent Learning", "Meridian LMS", "ExpertusONE", "Gyrus Aim", "Inquisiq", "Asentia", "Accord LMS", "ProProfs LMS",
    "Coggno", "DigitalChalk", "Knowledge Anywhere", "Digitec Knowledge Direct", "BizLibrary", "Vector LMS", "NEOGOV Learn",
    "TOPYX", "Torch LMS", "UpsideLMS", "Eurekos", "ePath Learning", "Mentingo", "Learnster", "Learn Amp", "Thrive LXP",
    "HowNow", "Growth Engineering", "Netex learningCloud", "Edvance360", "Zoho Learn", "Brainier", "Wisetail",
    "Administrate", "Lambda Suite", "Learnbook", "Mindtickle", "Rippling Learning", "Trakstar Learn", "Rise Up",
    "JoomlaLMS", "Opigno", "OpenOlat", "ILIAS", "itslearning", "Chamilo", "Claroline", "Dokeos", "Forma LMS", "ATutor",
    "MoodleCloud", "Blackboard Open LMS", "CourseMill", "TrainCaster", "Travitor", "FrontCore", "eLeaP", "Accessplanit",
    "SCORM Cloud", "Oracle Taleo Learn", "HealthStream", "Skillcast", "Seertech", "SmarterU", "ShareKnowledge",
    "UKG Pro Learning", "Dayforce Learning", "Paylocity Learning", "Infor Learning Management", "PeopleSoft ELM",
    "Exceed LMS", "Latitude Learning", "Instancy", "imc Learning Suite", "Avendoo", "Auzmor Learn", "Path LMS",
    "Gainsight Customer Education", "Intellum", "WizIQ",
]
# Upload guides in the resource library, linked under the marquee.
HOME_LMS_GUIDES = [("Moodle", "how-to-upload-scorm-to-moodle"), ("Canvas", "how-to-upload-scorm-to-canvas"),
                   ("Blackboard", "how-to-upload-scorm-to-blackboard"), ("Brightspace", "how-to-upload-scorm-to-brightspace"),
                   ("Docebo", "how-to-upload-scorm-to-docebo"), ("Absorb", "how-to-upload-scorm-to-absorb"),
                   ("TalentLMS", "how-to-upload-scorm-to-talentlms"), ("LearnUpon", "how-to-upload-scorm-to-learnupon")]
HOME_COLUMN_LINKS = [("/pages/contact", "White-label options"), ("/collections/all", "Explore trainings"), ("#lms", "See compatible LMSs")]


def lms_marquee():
    """Three rows of LMS name chips that scroll sideways forever (site.css .lms-row). Each row holds its
    names twice, the copy hidden from screen readers, so sliding by half its width loops without a seam.
    The duration comes from an estimate of the row's width, so every row moves at a steady reading speed."""
    rows = []
    for i, speed in enumerate((40, 34, 46)):  # px per second; the middle row runs the other way
        names = HOME_LMS[i::3]
        width = sum(len(n) * 8.8 + 74 for n in names)
        chips = "".join('<li>%s</li>' % esc(n) for n in names)
        copy = "".join('<li aria-hidden="true">%s</li>' % esc(n) for n in names)
        rows.append('<div class="lms-row%s" style="--lms-dur:%ds"><ul class="lms-track">%s%s</ul></div>' % (
            " lms-row--rev" if i == 1 else "", round(width / speed), chips, copy))
    return "".join(rows)


def build_home():
    H = img
    article_handles = {a["handle"] for a in ARTICLES}
    facts = "".join('<li><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">%s</svg>%s</li>' % (p, t)
                    for p, t in HOME_FACTS)
    columns = "".join('<li class="mc-card"><h3>%s</h3><div class="rte">%s</div><a class="mc-link" href="%s">%s &rarr;</a></li>' % (
        esc(t), h, href, label) for (t, h), (href, label) in zip(HOME_COLUMNS, HOME_COLUMN_LINKS))
    features = "".join('<li class="mc-card"><span class="mc-icon"><img src="%s" alt="%s icon" width="30" height="30" loading="lazy"></span><h3>%s</h3><div class="rte">%s</div></li>' % (
        H(u), esc(t), esc(t), h) for u, t, h in HOME_FEATURES)
    steps = "".join('<li class="step"><span class="step-n">%d</span><h3>%s</h3><p>%s</p></li>' % (i + 1, esc(t), esc(d)) for i, (t, d) in enumerate(HOME_STEPS))
    series = "".join('<li class="series-card"><a href="/collections/%s"><img src="%s" alt="%s course series" width="700" height="467" loading="lazy"><div class="overlay"><h3>%s%s</h3></div></a></li>' % (
        h, H(u), esc(COLL_BY_HANDLE[h]["title"]), esc(COLL_BY_HANDLE[h]["title"]), icon("arrow", 30)) for h, u in HOME_SERIES)
    best = "".join(product_card(PROD_BY_HANDLE[h]) for h in BEST_SELLING[:8])
    reviews = "".join('<li class="review"><p class="review-text">%s</p><div class="review-who"><img src="%s" alt="Photo of %s" width="52" height="52" loading="lazy"><div><h3>%s</h3><span>%s</span></div></div></li>' % (
        esc(q), H("https://oshascorm.org/cdn/shop/files/" + f), esc(n), esc(n), esc(r)) for n, r, f, q in HOME_REVIEWS)
    logos = "".join('<li><img src="%s" alt="%s" width="100" height="100" loading="lazy"></li>' % (
        H("https://oshascorm.org/cdn/shop/files/" + f), esc(a)) for f, a in HOME_LOGOS)
    lms = lms_marquee()
    lms_guides = " &middot; ".join('<a href="/blogs/resources/%s">%s</a>' % (h, esc(n)) for n, h in HOME_LMS_GUIDES if h in article_handles)
    body = """<section class="hero">
  <div class="hero-bg"><img src="%(hero_bg)s" alt="Construction site with a tower crane and an American flag" width="1400" height="625" fetchpriority="high"></div>
  <div class="page-width hero-inner">
    <div class="hero-text">
      <p class="eyebrow">SCORM safety training for corporate LMS platforms</p>
      <h1>Empower your workforce with OSHA-compliant SCORM trainings designed for corporate LMS platforms</h1>
      <p class="lead">Our courses help organizations ensure workplace safety, regulatory compliance, and standardized employee training through ready-to-deploy SCORM packages into your LMS. HAZWOPER, RCRA, DOT Hazmat, NFPA 70E and more, licensed per learner seat.</p>
      <div class="hero-actions"><a class="button" href="/collections">Browse the catalog</a><a class="button button--ghost" href="/blogs/resources">Read the guides</a></div>
      <p class="hero-note">Delivered within 24 hours &middot; White-label branding available &middot; Works in any SCORM LMS</p>
    </div>
    <div class="hero-media">
      <div class="hero-frame"><div class="video-poster"><img src="%(poster)s" alt="Safety SCORM training" width="750" height="422">
        <a class="play-button" href="%(video)s" data-video aria-label="Play video">%(play)s</a></div></div>
      <span class="hero-chip c1">SCORM 1.2 &amp; 2004</span>
      <span class="hero-chip c2">IACET accredited</span>
      <span class="hero-chip c3">English &middot; Spanish</span>
    </div>
  </div>
</section>
<section class="facts-bar" aria-label="Key facts"><ul class="page-width">%(facts)s</ul></section>
<section class="logos-section"><div class="page-width">
  <p class="eyebrow">Trusted by organizations of every size</p>
  <ul class="logos-grid">%(logos)s</ul>
</div></section>
<section class="multicolumn"><div class="page-width">
  <div class="section-head"><p class="eyebrow">Who is this for</p><h2>Built for the teams that run safety training</h2></div>
  <ul class="mc-grid topline">%(columns)s</ul>
</div></section>
<section class="section"><div class="page-width">
  <div class="section-head"><p class="eyebrow">Regulation guides</p><h2>Which training does your team need?</h2><p>Plain-English answers to who needs which training, how many hours and how often, with the exact citation and the courses that meet it.</p></div>
  <ul class="guide-grid">%(guides)s</ul>
</div></section>
<section class="steps-section"><div class="page-width">
  <div class="section-head center center"><p class="eyebrow">How SCORM delivery works</p><h2>LMS-ready training in 5 steps</h2></div>
  <ol class="steps">%(steps)s</ol>
</div></section>
<section class="section"><div class="page-width">
  <div class="section-head"><p class="eyebrow">Best sellers</p><h2>Best-selling safety courses</h2><p>Price per learner seat for a 12-month license, with bulk pricing from 2 seats.</p></div>
  %(best)s
  <div class="section-cta"><a class="button button--ghost button--wide" href="/collections/all">View the full library</a></div>
</div></section>
<section class="section section--grey"><div class="page-width">
  <div class="section-head"><p class="eyebrow">Course series</p><h2>Industrial training and compliance series</h2></div>
  <ul class="series-grid">%(series)s</ul>
  <div class="section-cta"><a class="button button--wide" href="/collections">View all collections</a><a class="button button--ghost button--wide" href="/pages/bundles">Order a course bundle</a></div>
</div></section>
<section class="multicolumn"><div class="page-width">
  <div class="section-head"><p class="eyebrow">Why OSHASCORM.ORG</p><h2>Built for safety. Designed for scalability.</h2></div>
  <ul class="mc-grid">%(features)s</ul>
</div></section>
<section class="section section--grey lms-section" id="lms" aria-labelledby="lms-title">
  <div class="page-width">
    <span class="pill"><svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l9 5-9 5-9-5 9-5z"/><path d="M3 13l9 5 9-5"/><path d="M3 17.5l9 5 9-5" opacity=".55"/></svg>LMS compatibility</span>
    <h2 class="section-title" id="lms-title">Designed to work with your LMS</h2>
    <p class="lms-lead">If your LMS supports SCORM 1.2 or SCORM 2004, our training packages are built to work with it. A few examples of SCORM-compatible platforms:</p>
  </div>
  <div class="lms-marquee" role="region" aria-label="Examples of SCORM-compatible LMS platforms" data-lms-marquee>%(lms)s</div>
  <div class="page-width">
    <button type="button" class="lms-pause" data-lms-pause aria-pressed="false"><svg viewBox="0 0 24 24" width="14" height="14" fill="currentColor" aria-hidden="true"><rect class="lms-pause-bars" x="6" y="5" width="4" height="14" rx="1"/><rect class="lms-pause-bars" x="14" y="5" width="4" height="14" rx="1"/><path class="lms-play-tri" d="M7 5l12 7-12 7z"/></svg><span>Pause scrolling</span></button>
    <ul class="lms-checks">
      <li>%(tick)s<span>SCORM 1.2 and SCORM 2004 packages</span></li>
      <li>%(tick)s<span>Free installation help</span></li>
      <li>%(tick)s<span><a href="%(sample)s" target="_blank" rel="noopener">Sample package</a> to test before you buy</span></li>
    </ul>
    <a class="button lms-cta" href="/collections/all">Explore SCORM packages</a>
    <p class="lms-note">Step-by-step upload guides: %(lms_guides)s, and <a href="/blogs/resources">more in Resources</a>.</p>
    <p class="lms-legal">Platform names are trademarks of their respective owners and are shown only to indicate SCORM compatibility. Their use does not imply endorsement.</p>
  </div>
</section>
<section class="section"><div class="page-width">
  <div class="section-head"><p class="eyebrow">Customer reviews</p><h2>What safety leaders say</h2><p>These reviews were written about Industrial Certified Training, LLC, the parent company of %(brand)s.</p></div>
  %(reviews)s
</div></section>
<section class="faq-section section--grey">
  <div class="section-head center" style="text-align:center"><p class="eyebrow">FAQ</p><h2>Frequently asked questions</h2></div>
  <div class="faq">%(faq)s</div>
  <div class="faq-more"><a class="button button--ghost" href="/pages/faq">Read all FAQs</a></div>
</section>
<section class="photo-band">
  <img src="%(band_bg)s" alt="Safety manager reviewing training on a laptop" width="1400" height="625" loading="lazy">
  <div class="page-width">
    <p class="eyebrow">IACET accredited &middot; Delivered within 24 hours</p>
    <h2>Put compliant safety training in your LMS this week</h2>
    <p>HAZWOPER, NFPA 70E, DOT Hazmat and more as SCORM 1.2 or 2004 packages, in English and Spanish.</p>
    <div class="actions"><a class="button button--light" href="/collections">Enroll now</a><a class="button button--outline-light" href="/pages/contact">Get a seat quote</a></div>
  </div>
</section>""" % {
        "hero_bg": H(HOME_HERO_BG), "poster": H(HERO), "video": INTRO_VIDEO, "play": icon("play", 30), "facts": facts,
        "columns": columns, "steps": steps, "features": features, "series": series, "lms": lms, "lms_guides": lms_guides,
        "sample": SAMPLE_SCORM_URL, "tick": '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12l5 5L19 7"/></svg>',
        "best": carousel(best, "", "Best selling safety courses"), "reviews": carousel(reviews, "three", "Customer reviews"),
        "band_bg": H(HOME_BAND_BG), "logos": logos, "brand": BRAND, "guides": guide_cards(), "faq": faq_items(CAT.get("home_faq", [])),
    }
    org = {"@context": "https://schema.org", "@type": "Organization", "@id": SITE_URL + "/#organization", "name": BRAND, "url": SITE_URL + "/",
           "logo": SITE_URL + H(LOGO), "email": EMAIL, "telephone": PHONE,
           "parentOrganization": {"@type": "Organization", "name": "Industrial Certified Training, LLC", "url": "https://ictraining.us/"},
           "hasCredential": {"@type": "EducationalOccupationalCredential", "name": "IACET Accredited Provider",
                             "recognizedBy": {"@type": "Organization", "name": "IACET", "url": "https://www.iacet.org/"}}}
    site = {"@context": "https://schema.org", "@type": "WebSite", "name": BRAND, "url": SITE_URL + "/",
            "potentialAction": {"@type": "SearchAction", "target": SITE_URL + "/search?q={search_term_string}", "query-input": "required name=search_term_string"}}
    page("", "Safety Training SCORM Packages", "OSHA, DOT, EPA and HAZWOPER safety training as SCORM 1.2 and SCORM 2004 packages for your LMS. Seat-based licensing, delivered within 24 hours.",
         body, jsonld=[org, site, faq_ld(CAT.get("home_faq", [])), item_list_ld([PROD_BY_HANDLE[h] for h in BEST_SELLING[:8]])], image=H(HERO))


# ------------------------------------------------------------------ regulation hubs
def guide_cards():
    shield = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l8 3v6c0 4.5-3.4 8.3-8 9-4.6-.7-8-4.5-8-9V6z"/><path d="M9 12l2 2 4-4"/></svg>'
    return "".join('<li><a class="guide-card" href="/pages/%s"><span class="guide-icon">%s</span><span class="guide-cite">%s</span>'
                   '<span class="guide-title">%s</span><span class="guide-text">%s</span><span class="guide-more">Read the guide &rarr;</span></a></li>' % (
                       hub["handle"], shield, esc(hub["cite"]), esc(hub["title"]), esc(hub["card"])) for hub in HUBS)


def build_hubs():
    for hub in HUBS:
        url = "/pages/%s" % hub["handle"]
        crumbs = [("Regulation guides", "/pages/regulation-guides"), (hub["short"], None)]
        nice = datetime.date.fromisoformat(hub["updated"]).strftime("%B %d, %Y").replace(" 0", " ")
        toc = "".join('<li><a href="#%s">%s</a></li>' % (slug(h), esc(h)) for h, _ in hub["sections"])
        sections = "".join('<h2 id="%s">%s</h2>%s' % (slug(h), esc(h), sec) for h, sec in hub["sections"])
        summary = "".join('<li><strong>%s</strong><span>%s</span></li>' % (esc(a), esc(b)) for a, b in hub["summary"])
        faqs = "".join('<details><summary><h3>%s</h3>%s</summary><div class="faq-body rte"><p>%s</p></div></details>' % (
            esc(q), icon("caret", 16), esc(a)) for q, a in hub["faqs"])
        sources = "".join('<li><a href="%s" target="_blank" rel="noopener">%s</a></li>' % (u, esc(t)) for t, u in hub["sources"])
        prods = []
        for h in hub["collections"]:
            c = COLL_BY_HANDLE.get(h)
            for ph in (c["products"] if c else []):
                if ph in PROD_BY_HANDLE and PROD_BY_HANDLE[ph] not in prods:
                    prods.append(PROD_BY_HANDLE[ph])
        prods = sorted(prods, key=lambda p: (BEST_SELLING.index(p["handle"]) if p["handle"] in BEST_SELLING else 9999))[:8]
        colls = [COLL_BY_HANDLE[h] for h in hub["collections"] if h in COLL_BY_HANDLE and COLL_BY_HANDLE[h] in COLLECTIONS]
        more = " ".join('<a class="button button--ghost" href="/collections/%s">All %s courses</a>' % (c["handle"], esc(c["title"])) for c in colls)
        body = """<div class="hub">
<header class="hub-hero"><div class="page-width">%(crumbs)s
  <p class="eyebrow">%(cite)s</p><h1>%(title)s</h1><p class="lead">%(lead)s</p>
  <p class="hub-meta">By the %(brand)s training team &middot; Last updated <time datetime="%(updated)s">%(nice)s</time></p>
  <ul class="hub-summary">%(summary)s</ul>
</div></header>
<div class="page-width hub-layout">
  <aside class="hub-toc"><nav aria-label="On this page"><p class="eyebrow">On this page</p><ul>%(toc)s<li><a href="#courses">Courses that meet it</a></li><li><a href="#faq">FAQ</a></li></ul></nav></aside>
  <article class="hub-body rte">%(sections)s
    <div class="hub-sources"><h2>Sources</h2><ul>%(sources)s</ul>
    <p class="small">This guide explains the regulations in plain English and is not legal advice. Check the current regulation text and any state-plan rules that apply to you.</p></div>
  </article>
</div>
<section class="section section--grey" id="courses"><div class="page-width">
  <div class="section-head"><p class="eyebrow">SCORM courses</p><h2>Courses that meet %(short)s requirements</h2><p>Licensed per learner seat for 12 months, in English and Spanish, as SCORM 1.2 or 2004 packages.</p></div>
  <ul class="product-grid">%(cards)s</ul>
  <div class="section-cta">%(more)s</div>
</div></section>
<section class="faq-section" id="faq">
  <div class="section-head center" style="text-align:center"><p class="eyebrow">FAQ</p><h2>%(short)s training questions</h2></div>
  <div class="faq">%(faqs)s</div>
</section>
</div>""" % {"crumbs": breadcrumbs(crumbs), "cite": esc(hub["cite"]), "title": esc(hub["title"]), "lead": esc(hub["lead"]), "brand": BRAND,
             "updated": hub["updated"], "nice": nice, "summary": summary, "toc": toc, "sections": sections, "sources": sources,
             "short": esc(hub["short"]), "cards": "".join(product_card(p) for p in prods), "more": more, "faqs": faqs}
        article = {"@context": "https://schema.org", "@type": "Article", "headline": hub["title"], "description": hub["description"],
                   "url": SITE_URL + url, "datePublished": hub["updated"], "dateModified": hub["updated"],
                   "author": {"@type": "Organization", "name": BRAND, "url": SITE_URL + "/"},
                   "publisher": {"@type": "Organization", "name": BRAND, "url": SITE_URL + "/", "logo": {"@type": "ImageObject", "url": SITE_URL + img(LOGO)}},
                   "about": hub["cite"]}
        page(url, hub["seo_title"], hub["description"], body, jsonld=[article, faq_ld(hub["faqs"]), breadcrumb_ld(crumbs)], og_type="article")
    # index of guides
    body = """<div class="page-width page-body">%s<h1 class="page-title">Regulation guides</h1>
<p class="resource-intro">Plain-English guides to the training each regulation requires: who needs it, how many hours, how often, and which SCORM courses meet it.</p>
<ul class="guide-grid">%s</ul></div>""" % (breadcrumbs([("Regulation guides", None)]), guide_cards())
    page("/pages/regulation-guides", "Safety Training Regulation Guides: HAZWOPER, NFPA 70E, DOT Hazmat",
         "Plain-English guides to HAZWOPER, NFPA 70E and DOT hazmat training requirements, with citations and the SCORM courses that meet each.",
         body, jsonld=[breadcrumb_ld([("Regulation guides", None)])])


# ------------------------------------------------------------------ FAQ pages
LIB_BY_HANDLE = {x["handle"]: x for x in LIBRARY}


def faq_course(key):
    """'p:<handle>' / 'l:<handle>' -> (name, url, from-price per seat) for a published course."""
    kind, _, handle = key.partition(":")
    item = PROD_BY_HANDLE.get(handle) if kind == "p" else LIB_BY_HANDLE.get(handle) if kind == "l" else None
    if not item:
        raise ValueError("FAQ course %r is not a published course (run python3 scripts/check_faqs.py)" % key)
    url = ("/products/%s" if kind == "p" else "/pages/courses/%s") % handle
    return item["title"], url, price_from(item["_tiers"])


def faq_url(faq_id, here=None):
    if faq_id not in FAQ_INDEX:
        raise ValueError("FAQ question %r does not exist (run python3 scripts/check_faqs.py)" % faq_id)
    cat = FAQ_INDEX[faq_id][0]
    return "#%s" % faq_id if here == cat["slug"] else "/pages/faq/%s#%s" % (cat["slug"], faq_id)


def faq_questions(cat):
    return [f for sec in cat["sections"] for f in sec["faqs"]]


def faq_featured(cat):
    ids = cat.get("featured") or [f["id"] for f in faq_questions(cat)[:3]]
    return [FAQ_INDEX[i][1] for i in ids[:3]]


def faq_answer_text(faq):
    return plain(faq["answer"], 5000)


def faq_item_html(faq, cat_slug):
    refs = []
    if faq.get("sources"):
        refs.append('<p class="faq-ref"><strong>Sources:</strong> %s</p>' % " &middot; ".join(
            '<a href="%s"%s>%s</a>' % (esc(s["url"], quote=True), "" if s["url"].startswith("/") else ' target="_blank" rel="noopener"', esc(s["title"]))
            for s in faq["sources"]))
    if faq.get("courses"):
        links = []
        for key in faq["courses"]:
            name, url, price = faq_course(key)
            links.append('<a href="%s">%s</a> <span class="muted">from $%s/seat</span>' % (url, esc(name), money(price)))
        refs.append('<p class="faq-ref"><strong>Courses:</strong> %s</p>' % " &middot; ".join(links))
    if faq.get("related"):
        refs.append('<p class="faq-ref"><strong>Related:</strong> %s</p>' % " &middot; ".join(
            '<a href="%s">%s</a>' % (faq_url(r, cat_slug), esc(FAQ_INDEX[r][1]["q"])) for r in faq["related"]))
    return ('<details class="faq-item"><summary><h3 id="%s">%s</h3>%s</summary><div class="faq-body"><div class="rte">%s</div>'
            '<div class="faq-refs">%s</div></div></details>') % (faq["id"], esc(faq["q"]), icon("caret", 16), fix_links(faq["answer"]), "".join(refs))


def faq_section_id(heading):
    return "section-" + slug(heading)


def build_faq_category(cat):
    url = "/pages/faq/%s" % cat["slug"]
    crumbs = [("FAQs", "/pages/faq"), (cat["title"], None)]
    nice = datetime.date.fromisoformat(cat["updated"]).strftime("%B %d, %Y").replace(" 0", " ")
    count = len(faq_questions(cat))
    toc = "".join('<li><a href="#%s">%s</a></li>' % (faq_section_id(sec["heading"]), esc(sec["heading"])) for sec in cat["sections"])
    sections = "".join('<h2 id="%s">%s</h2><div class="faq">%s</div>' % (
        faq_section_id(sec["heading"]), esc(sec["heading"]), "".join(faq_item_html(f, cat["slug"]) for f in sec["faqs"])) for sec in cat["sections"])
    prods = []
    for h in cat.get("collections") or []:
        c = COLL_BY_HANDLE.get(h)
        if not c:
            raise ValueError("FAQ category %s: collection %r does not exist" % (cat["slug"], h))
        for ph in c["products"]:
            if ph in PROD_BY_HANDLE and PROD_BY_HANDLE[ph] not in prods:
                prods.append(PROD_BY_HANDLE[ph])
    prods = sorted(prods, key=lambda p: BEST_RANK.get(p["handle"], 9999))[:8]
    more_links = []
    for h in cat.get("guides") or []:
        if h not in ARTICLE_BY_HANDLE:
            raise ValueError("FAQ category %s: guide %r does not exist" % (cat["slug"], h))
        more_links.append('<li><a href="/blogs/resources/%s">%s</a></li>' % (h, esc(ARTICLE_BY_HANDLE[h]["title"])))
    if cat.get("hub"):
        hub = next((x for x in HUBS if x["handle"] == cat["hub"]), None)
        if not hub:
            raise ValueError("FAQ category %s: hub %r does not exist" % (cat["slug"], cat["hub"]))
        more_links.append('<li><a href="/pages/%s">%s</a></li>' % (hub["handle"], esc(hub["title"])))
    for link in cat.get("links") or []:
        more_links.append('<li><a href="%s">%s</a></li>' % (esc(link["url"], quote=True), esc(link["title"])))
    colls = [COLL_BY_HANDLE[h] for h in cat.get("collections") or [] if COLL_BY_HANDLE[h] in COLLECTIONS]
    courses = ""
    if prods:
        courses = """<section class="section section--grey" id="courses"><div class="page-width">
  <div class="section-head"><p class="eyebrow">SCORM courses</p><h2>Related courses</h2><p>Licensed per learner seat, as SCORM 1.2 or 2004 packages for your LMS.</p></div>
  <ul class="product-grid">%s</ul><div class="section-cta">%s</div></div></section>""" % (
            "".join(product_card(p) for p in prods),
            " ".join('<a class="button button--ghost" href="/collections/%s">All %s courses</a>' % (c["handle"], esc(c["title"])) for c in colls))
    reading = '<div class="faq-more-reading"><h2 id="further-reading">Further reading</h2><ul>%s</ul></div>' % "".join(more_links) if more_links else ""
    body = """<div class="hub faq-category">
<header class="hub-hero"><div class="page-width">%(crumbs)s
  <p class="eyebrow">FAQs &middot; %(count)d questions</p><h1>%(h1)s</h1><div class="lead">%(intro)s</div>
  <p class="hub-meta">By the %(brand)s training team &middot; Last updated <time datetime="%(updated)s">%(nice)s</time></p>
</div></header>
<div class="page-width hub-layout">
  <aside class="hub-toc"><nav aria-label="On this page"><p class="eyebrow">On this page</p><ul>%(toc)s%(toc_extra)s<li><a href="/pages/faq">All FAQ topics</a></li></ul></nav></aside>
  <article class="hub-body faq-body-col">%(sections)s
    <p class="small faq-disclaimer">These answers explain the rules in plain English and are not legal advice. Check the current regulation text, any state-plan rules and your own hazard assessment.</p>
    %(reading)s
  </article>
</div>
%(courses)s
</div>""" % {"crumbs": breadcrumbs(crumbs), "count": count, "h1": esc(cat["h1"]), "intro": cat["intro"], "brand": BRAND,
             "updated": cat["updated"], "nice": nice, "toc": toc, "sections": sections, "reading": reading, "courses": courses,
             "toc_extra": ('<li><a href="#further-reading">Further reading</a></li>' if reading else "") + ('<li><a href="#courses">Related courses</a></li>' if courses else "")}
    ld = faq_ld([(f["q"], faq_answer_text(f)) for f in faq_questions(cat)])
    page(url, cat["seo_title"], cat["description"], body, jsonld=[ld, breadcrumb_ld(crumbs)])


def build_faqs():
    for cat in FAQ_CATEGORIES:
        build_faq_category(cat)
    cards = []
    for cat in FAQ_CATEGORIES:
        top = "".join('<li><a href="/pages/faq/%s#%s">%s</a></li>' % (cat["slug"], f["id"], esc(f["q"])) for f in faq_featured(cat))
        cards.append('<li class="faq-card"><h2><a href="/pages/faq/%s">%s</a></h2><p class="faq-card-count">%d questions</p><ul>%s</ul>'
                     '<a class="faq-card-more" href="/pages/faq/%s">See all %s &rarr;</a></li>' % (
                         cat["slug"], esc(cat["title"]), len(faq_questions(cat)), top, cat["slug"], esc(cat["title"])))
    index = [[f["q"], "/pages/faq/%s#%s" % (cat["slug"], f["id"]), cat["title"]] for cat in FAQ_CATEGORIES for f in faq_questions(cat)]
    total = len(index)
    crumbs = [("FAQs", None)]
    body = """<div class="page-width faq-hub">%(crumbs)s
<h1>Frequently Asked Questions</h1>
<p class="resource-intro">Answers to the questions safety managers, trainers and LMS administrators ask most about SCORM safety training: who needs it, how to deliver it in your LMS, and how buying and licensing work. %(total)d questions in %(n)d topics.</p>
<form class="faq-search" role="search" onsubmit="return false"><label for="faqSearch" class="visually-hidden">Search the FAQs</label>
  <input type="search" id="faqSearch" placeholder="Search %(total)d questions" autocomplete="off"></form>
<p class="muted" id="faqSearchCount" aria-live="polite"></p>
<ul class="faq-search-results" id="faqSearchResults" hidden></ul>
<ul class="faq-cards" id="faqCards">%(cards)s</ul>
<script type="application/json" id="faqSearchData">%(data)s</script>
</div>""" % {"crumbs": breadcrumbs(crumbs), "total": total, "n": len(FAQ_CATEGORIES), "cards": "".join(cards),
             "data": json.dumps(index, ensure_ascii=False).replace("</", "<\\/")}
    page("/pages/faq", "Frequently Asked Questions: SCORM Safety Training",
         "Answers to common questions about SCORM safety training: uploading to your LMS, SCORM versions, seat licensing, delivery, updates and training records.",
         body, scripts=("site.js", "faq.js"), jsonld=[breadcrumb_ld(crumbs)])


def course_faq_block(key):
    """Up to 5 FAQ questions that link this course, for its page (below the tabs)."""
    hits = [(cat, f) for cat in FAQ_CATEGORIES for f in faq_questions(cat) if key in (f.get("courses") or [])][:5]
    if not hits:
        return ""
    return '<section class="course-faqs"><h2>Common questions</h2><ul>%s</ul><p><a href="/pages/faq">All FAQs &rarr;</a></p></section>' % "".join(
        '<li><a href="/pages/faq/%s#%s">%s</a></li>' % (cat["slug"], f["id"], esc(f["q"])) for cat, f in hits)


# ------------------------------------------------------------------ simple pages
def build_simple_pages():
    pages = CAT["pages"]
    for handle in ("about", "return-policy", "terms-of-service"):
        pg = pages[handle]
        body = '<div class="page-width page-body"><h1 class="page-title">%s</h1><div class="rte">%s</div></div>' % (esc(pg["title"]), fix_links(pg["html"]))
        page("/pages/%s" % handle, pg["title"], plain(pg["html"], 160), body)
    contact_cards = "".join(
        '<li class="contact-card">%s<div><h3>%s</h3>%s<p>%s</p></div></li>' % (icon(ic, 22), label, value, note)
        for ic, label, value, note in (
            ("phone", "Call us", '<a href="tel:%s">%s</a>' % (PHONE_TEL, PHONE), "Mon&ndash;Fri, 7:00 AM&ndash;5:00 PM CST"),
            ("mail", "Email us", '<a href="mailto:%s">%s</a>' % (EMAIL, EMAIL), "Quotes, licensing and LMS support"),
            ("pin", "Headquarters", "<strong>Los Angeles, CA</strong>", "Serving employers across the US"),
        ))
    help_items = "".join("<li>%s%s</li>" % (icon("check", 16), t) for t in (
        "Seat quotes and volume pricing",
        "White-label and custom-branded SCORM packages",
        "LMS setup and SCORM 1.2 / 2004 troubleshooting",
        "Online, classroom and virtual instructor-led training",
        "English and Spanish course versions",
    ))
    body = """<div class="contact-hero"><div class="page-width">%(crumbs)s<h1>Contact us</h1>
<p class="lead">OSHASCORM.ORG builds OSHA, EPA and DOT safety training for your LMS. Questions about courses, quotes, licensing or LMS setup? Send us a message and our team will get back to you.</p></div></div>
<div class="page-width contact-layout">
  <div class="contact-info">
    <ul class="contact-cards">%(cards)s</ul>
    <div class="contact-help"><h2>How we can help</h2><ul>%(help)s</ul></div>
  </div>
  <section class="contact-form-card" aria-labelledby="contactFormTitle">
    <h2 id="contactFormTitle">Send us a message</h2>
    <p>Add your contact details, then write your message. <strong>Need a quote?</strong> Say so in your message, along with the courses and number of seats you need.</p>
    <ol class="contact-steps"><li><span>1</span>Contact info</li><li><span>2</span>Message</li></ol>
    <div class="contact-tf" data-tf-widget="%(tf)s" data-tf-opacity="0" data-tf-iframe-props="title=Contact form" data-tf-disable-scroll data-tf-auto-resize data-tf-medium="snippet" data-tf-hidden="site=https://oshascorm.org/pages/contact"></div>
  </section>
</div>""" % {"crumbs": breadcrumbs([("Contact us", None)]), "cards": contact_cards, "help": help_items, "tf": TF_CONTACT}
    page("/pages/contact", "Contact Us", "Contact OSHASCORM.org about SCORM safety training packages, quotes, white-label licensing and LMS support. Call %s or email %s." % (PHONE, EMAIL),
         body, typeform=True, jsonld=[breadcrumb_ld([("Contact us", None)])])
    for key, pol in CAT["policies"].items():
        body = '<div class="page-width page-body" style="max-width:830px"><h1 class="page-title">%s</h1><div class="rte">%s</div></div>' % (esc(pol["title"]), fix_links(pol["html"]))
        page("/policies/%s" % key, pol["title"], plain(pol["html"], 160), body)


with open(os.path.join(HERE, "content", "bundles.json"), encoding="utf-8") as f:
    BUNDLES = json.load(f)
SOON_HANDLES = {x["handle"] for x in SOON_LIBRARY}
ALL_LIBRARY = {x["handle"] for x in CAT["library"]}


# Seat tiers of the catalogue sheet's "B2B Bundles & Seat Tiers" tab; each pack's "prices" follow this order.
BUNDLE_TIERS = ("1\u201324", "25\u201350", "51\u2013100", "101\u2013200", "201\u2013350", "351\u2013500", "501\u20131,000")


def bundle_card(b):
    rows = []
    for c in b["courses"]:
        if c["library"] not in ALL_LIBRARY:
            raise ValueError("bundles.json: %s has no library course %r" % (b["name"], c["library"]))
        rows.append('<li><a href="/pages/courses/%s">%s</a>%s</li>' % (
            c["library"], esc(c["name"]), ' <span class="soon-tag">Coming soon</span>' if c["library"] in SOON_HANDLES else ""))
    soon = sum(1 for c in b["courses"] if c["library"] in SOON_HANDLES)
    tiers = b["prices"]
    price_rows = "".join('<tr><td>%s</td><td>$%s</td></tr>' % (t, money(p)) for t, p in zip(BUNDLE_TIERS, tiers))
    count = "%d courses" % len(rows) + (" &middot; %d coming soon" % soon if soon else "")
    return """<li class="bundle-card" id="%(id)s"><h3>%(name)s</h3><p class="bundle-for">%(aud)s</p><p>%(sum)s</p>
<p class="bundle-price"><strong>$%(first)s</strong> per seat, paid once <span>as low as $%(last)s at 501+ seats</span></p>
<details><summary><span>Price by team size</span>%(caret)s</summary><table class="bundle-tiers"><thead><tr><th scope="col">Seats</th><th scope="col">Price per seat</th></tr></thead><tbody>%(price_rows)s<tr><td>1,001+</td><td><a href="#bundle-form">Ask for a quote</a></td></tr></tbody></table></details>
<details><summary><span>%(count)s</span>%(caret)s</summary><ul>%(rows)s</ul></details>
<a class="button button--ghost" href="#bundle-form" aria-label="Order the %(name)s">Order this bundle</a></li>""" % {
        "id": slug(b["name"]), "name": esc(b["name"]), "aud": esc(b["audience"]), "sum": esc(b["summary"]), "count": count,
        "caret": icon("caret", 12), "rows": "".join(rows), "price_rows": price_rows, "first": money(tiers[0]), "last": money(tiers[-1])}


def build_bundles():
    """/pages/bundles: the ready-made packs in scripts/content/bundles.json, then the bundle Typeform (live embed)."""
    crumbs = [("Course bundles", None)]
    total = sum(len(g["bundles"]) for g in BUNDLES)
    jump = "".join('<li><a href="#%s">%s</a></li>' % (slug(g["group"]), esc(g["group"])) for g in BUNDLES)
    groups = "".join('<section class="bundle-group" id="%s"><h2>%s</h2><ul class="bundle-grid">%s</ul></section>' % (
        slug(g["group"]), esc(g["group"]), "".join(bundle_card(b) for b in g["bundles"])) for g in BUNDLES)
    steps = "".join('<li><span>%d</span><div><h3>%s</h3><p>%s</p></div></li>' % (i + 1, t, d) for i, (t, d) in enumerate((
        ("Name your bundle", "Enter the bundle name under &ldquo;Which courses are you interested in?&rdquo;, or list any courses to build your own."),
        ("Add your team size", "Tell us how many learners you have, so we can apply the right price per seat."),
        ("Confirm and receive", "Our team replies within 24 hours to confirm your price and payment, then sends your SCORM packages. Courses marked Coming soon follow when they are ready."),
    )))
    body = """<div class="contact-hero"><div class="page-width">%(crumbs)s<h1>Course bundles</h1>
<p class="lead">%(total)d ready-made training packs by industry and job role, delivered as SCORM packages for your LMS. Prices are per seat for the whole pack and drop as your team grows. Pick one, or build your own from any courses in the catalog.</p>
<ul class="bundle-jump" aria-label="Bundle groups">%(jump)s<li><a href="#bundle-form">Build your own</a></li></ul></div></div>
<div class="page-width bundle-list">%(groups)s</div>
<div class="page-width contact-layout bundle-layout" id="bundle-form">
  <div class="contact-info">
    <div class="contact-help"><h2>How to order</h2><ol class="bundle-steps">%(steps)s</ol></div>
    <p class="small bundle-note">OSHA 10-Hour and 30-Hour Outreach courses (DOL card) are sold separately. Only need one or two courses? <a href="/collections/all">Add them to your cart</a>.</p>
  </div>
  <section class="contact-form-card" aria-labelledby="bundleFormTitle">
    <h2 id="bundleFormTitle">Order a bundle</h2>
    <p>Include the bundle name, the number of learners, and your LMS if you know it.</p>
    <div class="contact-tf" data-tf-live="%(tf)s"></div>
  </section>
</div>""" % {"crumbs": breadcrumbs(crumbs), "total": total, "jump": jump, "groups": groups, "steps": steps, "tf": TF_BUNDLE_LIVE}
    page("/pages/bundles", "Safety Training Course Bundles",
         "%d ready-made OSHA, DOT, EPA and workplace training bundles by industry and role, as SCORM packages for your LMS. See the courses and per-seat price of each." % total,
         body, typeform=True, jsonld=[breadcrumb_ld(crumbs)])


def with_contents(source, label):
    """(html with an id on every <h2>, table of contents linking to them)."""
    headings, used_ids = [], set()

    def section(match):
        title = match.group(1)
        stem = slug(plain(title, 200)) or "section"
        anchor, suffix = stem, 2
        while anchor in used_ids:
            anchor = "%s-%d" % (stem, suffix)
            suffix += 1
        used_ids.add(anchor)
        headings.append((plain(title, 200), anchor))
        return '<h2 id="%s">%s</h2>' % (anchor, title)
    content = re.sub(r"<h2>(.*?)</h2>", section, fix_links(source), flags=re.S)
    toc = '<nav class="article-toc" aria-label="%s"><strong>%s</strong><ul>%s</ul></nav>' % (label, label, "".join(
        '<li><a href="#%s">%s</a></li>' % (anchor, esc(title)) for title, anchor in headings)) if headings else ""
    return content, toc


def nice_date(iso):
    return datetime.date.fromisoformat(iso[:10]).strftime("%B %d, %Y").replace(" 0", " ")


def build_resources():
    arts = sorted(ARTICLES, key=lambda a: (a.get("date") or "", a["title"]), reverse=True)
    cards = {category: [] for category in ARTICLE_CATEGORIES}
    for a in arts:
        image = img(a.get("image"))
        category = a.get("category", "Safety and SCORM basics")
        category_id = slug(category)
        date = (a.get("date") or "")[:10]
        try:
            nice = datetime.date.fromisoformat(date).strftime("%B %d, %Y").replace(" 0", " ")
        except ValueError:
            nice = date
        media = '<div class="card-media"><img src="%s" alt="%s" loading="lazy" width="600" height="400"></div>' % (image, esc(a["title"])) if image else ""
        cards.setdefault(category, []).append('<li class="article-card"><a href="/blogs/resources/%s">%s'
                     '<div class="ac-body"><h3>%s</h3><time datetime="%s">%s</time><p>%s</p><span class="article-read">Read guide &rarr;</span></div></a></li>' % (
                         a["handle"], media, esc(a["title"]), date, nice, esc(a.get("seo_description") or plain(a["html"], 160))))
        content, toc = with_contents(a["html"], "In this guide")
        sources = '<section class="article-sources"><h2>Sources and further reading</h2><ul>%s</ul></section>' % "".join(
            '<li><a href="%s">%s</a></li>' % (esc(s["url"], quote=True), esc(s["title"])) for s in a["sources"]) if a.get("sources") else ""
        related = a.get("related") or ["how-to-upload-scorm-to-lms", "test-scorm-package-checklist", "buy-off-the-shelf-scorm-courses"]
        related_html = '<nav class="article-related" aria-label="Related guides"><h2>Related guides</h2><ul>%s</ul></nav>' % "".join(
            '<li><a href="/blogs/resources/%s">%s</a></li>' % (h, esc(ARTICLE_BY_HANDLE[h]["title"])) for h in related if h != a["handle"])
        read_minutes = max(1, (len(plain(a["html"], 100000).split()) + 199) // 200)
        byline = '<p class="article-byline">By %s &middot; %d min read</p>' % (esc(BRAND), read_minutes) if a.get("author") else ""
        body = '<article class="page-width article">%s<p class="article-category"><a href="/blogs/resources#%s">%s</a></p><h1>%s</h1><p class="article-date"><time datetime="%s">%s</time></p>%s%s%s<div class="rte">%s%s</div>%s</article>' % (
            breadcrumbs([("Resources", "/blogs/resources"), (a["title"], None)]), category_id, esc(category), esc(a["title"]), date, nice, byline,
            '<img class="article-hero" src="%s" alt="%s" width="1200" height="630">' % (image, esc(a["title"])) if image else "", toc, content, sources, related_html)
        article_url = SITE_URL + "/blogs/resources/%s" % a["handle"]
        ld = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": a["title"], "datePublished": a.get("date"),
              "url": article_url, "mainEntityOfPage": {"@type": "WebPage", "@id": article_url},
              "description": a.get("seo_description") or plain(a["html"], 160), "articleSection": category,
              "inLanguage": "en", "wordCount": len(plain(a["html"], 100000).split()),
              "publisher": {"@type": "Organization", "name": BRAND, "url": SITE_URL + "/"}}
        if a.get("author"):
            ld["author"] = {"@type": "Organization", "name": BRAND, "url": SITE_URL + "/pages/about"}
        if a.get("date_modified"):
            ld["dateModified"] = a["date_modified"]
        if image:
            ld["image"] = SITE_URL + image
        page("/blogs/resources/%s" % a["handle"], a["title"], a.get("seo_description") or plain(a["html"], 160), body, image=image,
             jsonld=[ld, breadcrumb_ld([("Resources", "/blogs/resources"), (a["title"], None)])], og_type="article")
    jump_links = '<nav class="resource-topics" aria-label="Resource topics">%s</nav>' % "".join(
        '<a href="#%s">%s <span>(%d)</span></a>' % (slug(c), esc(c), len(cards[c])) for c in cards if cards[c])
    groups = "".join('<section class="resource-group" id="%s"><h2>%s</h2><ul class="blog-grid">%s</ul></section>' % (
        slug(c), esc(c), "".join(cards[c])) for c in cards if cards[c])
    body = '<div class="page-width resource-library"><h1 class="blog-title">Safety Training and SCORM Resources</h1><p class="resource-intro">Practical guides to uploading, creating, troubleshooting, and managing SCORM courses. Choose a topic to find the steps for your LMS or training program.</p>%s%s</div>' % (jump_links, groups)
    ld = {"@context": "https://schema.org", "@type": "ItemList", "name": "Safety Training and SCORM Resources", "numberOfItems": len(arts),
          "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": a["title"], "url": SITE_URL + "/blogs/resources/" + a["handle"]} for i, a in enumerate(arts)]}
    page("/blogs/resources", "Safety Training and SCORM Resources | OSHASCORM.org", "Step-by-step SCORM upload guides, troubleshooting checklists, authoring tutorials, and advice for managing safety training in your LMS.", body, jsonld=[ld])


def build_cart_checkout_search():
    body = """<div class="page-width cart-page" data-cart-page>
<div class="empty-cart" data-cart-empty hidden>
  <h1>Your cart is empty</h1>
  <a class="button" href="/collections/all">Continue shopping</a>
  <h2>Have an account?</h2>
  <p><a href="%s" rel="noopener">Log in</a> to check out faster.</p>
</div>
<div data-cart-full hidden>
  <h1>Your cart</h1>
  <div class="cart">
    <div class="cart-lines" data-cart-lines></div>
    <aside class="cart-summary" data-cart-summary>
      <p class="row"><span>Subtotal</span><strong data-cart-subtotal></strong></p>
      <p class="row" data-cart-save-row hidden><span>You save</span><strong data-cart-save></strong></p>
      <p class="small">Subscriptions are licensed per learner, per year, with a minimum of 10 seats. Want a one-time purchase instead? <a href="/pages/bundles#bundle-form">Ask us for a price</a>. Your SCORM package (ZIP) is emailed within 24 hours of your order.</p>
      <a class="button btn-block" href="/checkout">Check out</a>
      <a class="btn btn-outline btn-block" href="/collections/all">Continue shopping</a>
      <p class="small">Ordering several courses? <a href="/pages/bundles">Ask for a bundle price</a>.</p>
    </aside>
  </div>
</div>
</div>""" % LOGIN_URL
    page("/cart", "Your Shopping Cart", "Your SCORM course cart.", body, scripts=("catalog.js", "site.js"), noindex=True)

    lock = '<svg class="icon" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>'
    tick = '<svg class="icon" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12l5 5L19 7"/></svg>'
    cards = "".join('<li>%s</li>' % svg for svg in PAYMENT_ICONS.values())
    body = """<div class="page-width checkout-page">
<header class="checkout-header">
  <h1>Checkout</h1>
  <p class="co-secure">%(lock)s<span>Secure checkout</span></p>
  <p class="muted" id="modeNote"></p>
</header>
<form id="checkoutForm" class="checkout" novalidate>
  <div class="checkout-main">
    <section class="co-section co-card"><h2><span class="co-step" aria-hidden="true">1</span>Contact</h2>
      <div class="field-row"><label>First name<input id="firstName" autocomplete="given-name" required></label><label>Last name<input id="lastName" autocomplete="family-name" required></label></div>
      <div class="field-row"><label>Work email<input id="email" type="email" autocomplete="email" required></label><label>Phone<input id="phone" type="tel" autocomplete="tel" required></label></div>
      <label>Company / organization<input id="company" autocomplete="organization" required></label>
    </section>
    <section class="co-section co-card"><h2><span class="co-step" aria-hidden="true">2</span>SCORM delivery</h2>
      <p class="muted small">Your package is built for the SCORM version your LMS uses, and the download link goes to the email above.</p>
      <fieldset class="co-options"><legend>SCORM version</legend>
        <label class="co-option"><input type="radio" name="scormVersion" value="SCORM 1.2" checked><span><strong>SCORM 1.2</strong><small>Works with almost every LMS</small></span></label>
        <label class="co-option"><input type="radio" name="scormVersion" value="SCORM 2004 (4th Edition)"><span><strong>SCORM 2004</strong><small>4th Edition, richer tracking</small></span></label>
        <label class="co-option"><input type="radio" name="scormVersion" value="Not sure"><span><strong>Not sure</strong><small>We&rsquo;ll help you choose</small></span></label>
      </fieldset>
      <label><span>Your LMS <span class="optional">(optional)</span></span><input id="lmsPlatform" placeholder="e.g. Moodle, TalentLMS, Cornerstone, Docebo"></label>
      <label><span>Notes for our team <span class="optional">(optional)</span></span><textarea id="orderNotes" rows="3" placeholder="White-label request, delivery contact, etc."></textarea></label>
    </section>
    <section class="co-section co-card" id="billingSection" hidden><h2><span class="co-step" aria-hidden="true">3</span>Billing address</h2>
      <label>Address<input id="address1" autocomplete="address-line1"></label>
      <label><span>Apartment, suite, etc. <span class="optional">(optional)</span></span><input id="address2" autocomplete="address-line2"></label>
      <div class="field-row three"><label>City<input id="city" autocomplete="address-level2"></label><label>State<input id="state" autocomplete="address-level1"></label><label>ZIP<input id="zip" autocomplete="postal-code"></label></div>
      <label>Country<select id="country" autocomplete="country"><option value="US">United States</option><option value="CA">Canada</option><option value="MX">Mexico</option><option value="GB">United Kingdom</option><option value="AU">Australia</option><option value="OTHER">Other</option></select></label>
    </section>
    <section class="co-section co-card" id="paymentSection" hidden><h2><span class="co-step" aria-hidden="true">4</span>Payment</h2>
      <fieldset class="co-options co-options--two"><legend>Payment method</legend>
        <label class="co-option"><input type="radio" name="payMethod" value="card" checked><span><strong>Credit or debit card</strong><small>Pay now, securely with Stripe</small></span></label>
        <label class="co-option"><input type="radio" name="payMethod" value="po"><span><strong>Purchase order</strong><small>Invoice on NET 30 terms</small></span></label>
      </fieldset>
      <div class="co-pay-panel" id="cardPanel">
        <ul class="co-cards" aria-label="Accepted cards">%(cards)s</ul>
        <div id="card-element" class="card-element"></div>
        <p class="co-secure small">%(lock)s<span>Card details go straight to Stripe over an encrypted connection and never touch this site.</span></p>
      </div>
      <div class="co-pay-panel" id="poPanel" hidden>
        <label>PO number<input id="poNumber" autocomplete="off" pattern="[A-Za-z0-9 ]{5,}" title="At least 5 letters or numbers (spaces allowed, no dashes or symbols)" placeholder="e.g. 4500012345"></label>
        <div class="co-po-terms">
          <p><strong>Purchase order terms</strong></p>
          <ul>
            <li>Available to verified companies only. <a href="/pages/contact">Contact us</a> if you&rsquo;re unsure about eligibility.</li>
            <li>Invoices are due within 30 days (NET 30) and may include a convenience fee, which is added to the invoice if applicable.</li>
            <li>A valid PO number (at least 5 letters or numbers) is required. If you don&rsquo;t have one yet, <a href="/pages/contact">contact us</a>.</li>
          </ul>
        </div>
      </div>
    </section>
    <div class="alert" id="checkoutError" role="alert" hidden></div>
    <button type="submit" class="button btn-block btn-lg co-submit" id="submitBtn">%(lock)s<span class="btn-text">Send order request</span><span class="btn-spinner" hidden>Working&hellip;</span></button>
    <p class="muted small co-submit-note" id="submitNote"></p>
  </div>
  <aside class="checkout-summary" aria-label="Order summary">
    <h2>Order summary <a href="/cart">Edit cart</a></h2>
    <div class="co-lines" data-co-lines></div>
    <div class="co-totals">
      <p class="row"><span>Regular price</span><s data-co-regular></s></p>
      <p class="row co-save" data-co-save-row hidden><span>Seat-tier savings</span><strong data-co-save></strong></p>
      <p class="row total"><span>Total <small>USD</small></span><strong data-co-total></strong></p>
    </div>
    <ul class="co-trust">
      <li>%(tick)s<span>SCORM package emailed within 24 hours</span></li>
      <li>%(tick)s<span>IACET accredited courses</span></li>
      <li>%(tick)s<span>30-day money-back guarantee</span></li>
    </ul>
    <p class="muted small">Subscriptions are per learner, per year (minimum 10 seats). Sales tax, if any, is added on the invoice.</p>
  </aside>
</form>
<section class="done" id="doneView" hidden tabindex="-1"></section>
</div>""" % {"lock": lock, "tick": tick, "cards": cards}
    page("/checkout", "Checkout", "Complete your SCORM package order.", body, scripts=("catalog.js", "site.js", "checkout.js"), noindex=True)

    body = """<div class="page-width search-page"><h1>Search results</h1>
<form class="search-form" action="/search" role="search"><input type="search" name="q" id="searchInput" placeholder="Search courses and guides" aria-label="Search courses and guides" autofocus><button class="button">Search</button></form>
<p class="muted" id="searchCount"></p><ul class="search-results" id="searchResults"></ul></div>"""
    page("/search", "Search", "Search SCORM safety training courses and resource guides.", body, scripts=("search.js", "site.js"), noindex=True)


def build_404():
    body = '<div class="page-width notfound"><h1>Page not found</h1><p>The page you were looking for does not exist.</p><a class="button" href="/collections/all">Continue shopping</a></div>'
    page("404.html", "Page not found", "Page not found.", body, noindex=True)


# ------------------------------------------------------------------ data assets for cart / checkout / search
def build_blog():
    """/blog and /blog/<slug>, from scripts/content/blog/*.json. (/blogs/resources is the guide library.)"""
    publisher = {"@type": "Organization", "name": BRAND, "url": SITE_URL + "/"}
    cards = []
    for i, p in enumerate(BLOG_POSTS):
        path, date, nice = "/blog/" + p["slug"], p["published"][:10], nice_date(p["published"])
        image = p.get("image")
        # The first card is the page's largest paint, so its image is not lazy-loaded.
        media = '<div class="card-media"><img src="%s" alt="" %swidth="720" height="405"></div>' % (p["card_image"], 'loading="lazy" ' if i else "") if image else ""
        cards.append('<li class="article-card" data-date="%s" data-title="%s"><a href="%s">%s<div class="ac-body"><h2>%s</h2><time datetime="%s">%s</time><p>%s</p><span class="article-read">Read post &rarr;</span></div></a></li>' % (
            p["published"], esc(p["title"]), path, media, esc(p["title"]), date, nice, esc(p["description"])))
        content, toc = with_contents(p["html"], "In this post")
        words = len(plain(p["html"], 1000000).split())
        others = [BLOG_POSTS[(i + step) % len(BLOG_POSTS)] for step in (1, -1, 2)]
        related = {o["slug"]: o["title"] for o in others if o is not p}
        related_html = '<nav class="article-related" aria-label="More from the blog"><h2>More from the blog</h2><ul>%s</ul></nav>' % "".join(
            '<li><a href="/blog/%s">%s</a></li>' % (h, esc(t)) for h, t in related.items()) if related else ""
        body = '<article class="page-width article">%s<p class="article-category"><a href="/blog">Blog</a></p><h1>%s</h1><p class="article-date"><time datetime="%s">%s</time></p><p class="article-byline">By %s &middot; %d min read</p>%s%s<div class="rte">%s</div>%s</article>' % (
            breadcrumbs([("Blog", "/blog"), (p["title"], None)]), esc(p["title"]), date, nice, esc(BRAND), max(1, (words + 199) // 200),
            '<img class="article-hero" src="%s" alt="%s" width="%d" height="%d">' % (image, esc(p["title"]), p["image_width"], p["image_height"]) if image else "",
            toc, content, related_html)
        url = SITE_URL + path
        ld = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": p["title"], "description": p["description"],
              "datePublished": p["published"], "dateModified": p["published"], "url": url, "mainEntityOfPage": {"@type": "WebPage", "@id": url},
              "inLanguage": "en", "wordCount": words, "author": dict(publisher, url=SITE_URL + "/pages/about"), "publisher": publisher}
        if image:
            ld["image"] = SITE_URL + p["share_image"]
        page(path, p["title"], p["description"], body, image=p.get("share_image"), og_type="article",
             css=("blog.css", "figures.css") if '<figure class="fig">' in content else ("blog.css",),
             jsonld=[ld, breadcrumb_ld([("Blog", "/blog"), (p["title"], None)])])
    if cards:
        listing = """<div class="blog-controls"><input type="search" id="blogSearch" placeholder="Search posts" aria-label="Search posts">
<select id="blogSort" aria-label="Sort posts"><option value="date-desc">Date: newest first</option><option value="date-asc">Date: oldest first</option><option value="title-asc">Title: A to Z</option><option value="title-desc">Title: Z to A</option></select></div>
<ul class="blog-grid" id="blogList">%s</ul><p class="blog-empty" id="blogNone" role="status" hidden>No posts match your search.</p><nav class="blog-pages" id="blogPages" aria-label="Blog pages"></nav>""" % "".join(cards)
    else:
        listing = '<p class="blog-empty">The first posts are on their way. Until then, browse our <a href="/blogs/resources">SCORM and safety training guides</a>.</p>'
    ld = {"@context": "https://schema.org", "@type": "Blog", "name": "OSHASCORM.ORG Blog", "url": SITE_URL + "/blog", "publisher": publisher,
          "blogPost": [{"@type": "BlogPosting", "headline": p["title"], "url": SITE_URL + "/blog/" + p["slug"], "datePublished": p["published"]} for p in BLOG_POSTS[:20]]}
    # An empty blog stays out of search engines and the sitemap.
    page("/blog", "Safety Training and SCORM Blog", "News and practical advice on OSHA safety training, SCORM courses and running compliance training in your LMS, from OSHASCORM.ORG.",
         '<div class="page-width blog-index"><h1 class="blog-title">Blog</h1><p class="resource-intro">News and practical advice on OSHA safety training, SCORM courses and running compliance training in your LMS.</p>%s</div>' % listing,
         scripts=("site.js", "blog.js"), css=("blog.css",), noindex=not cards, jsonld=[ld, breadcrumb_ld([("Blog", None)])])


def build_data_assets():
    items = {}
    for p in PRODUCTS:
        image = img(p["images"][0]) if p["images"] else None
        items["p:" + p["handle"]] = {"t": p["title"], "u": "/products/%s" % p["handle"], "i": image or "", "s": p.get("lms_sku") or p.get("sku") or "",
                                     "m": p["lms_id"], "h": p["duration_hours"] or 0, "tiers": p["_tiers"]}
    for x in LIBRARY:
        items["l:" + x["handle"]] = {"t": x["title"], "u": "/pages/courses/%s" % x["handle"], "i": img(x["image"]) or "", "s": x.get("lms_sku") or "",
                                     "m": x["lms_id"], "h": x["duration_hours"] or 0, "tiers": x["_tiers"]}
    write_data_asset("catalog.js", "/* generated by scripts/build.py */\nwindow.OSC_ITEMS=%s;\n" % json.dumps(items, separators=(",", ":"), ensure_ascii=False))
    idx = [[p["title"], "/products/%s" % p["handle"], "Course", (product_collection(p) or {}).get("title", ""), round(price_from(p["_tiers"]), 2), p["duration_hours"] or 0] for p in PRODUCTS]
    idx += [[x["title"], "/pages/courses/%s" % x["handle"], "Library", x["category"], round(price_from(x["_tiers"]), 2), x["duration_hours"] or 0] for x in LIBRARY]
    idx += [[x["title"], base + x["handle"], "Soon", cat, None, x["duration_hours"] or 0] for base, x, cat in
            [("/pages/courses/", x, x["category"]) for x in SOON_LIBRARY] + [("/products/", p, (product_collection(p) or {}).get("title", "")) for p in SOON_PRODUCTS]]
    idx += [[a["title"], "/blogs/resources/%s" % a["handle"], "Guide", a.get("category", "Safety and SCORM basics"), None, 0,
             a.get("seo_description", "") + " " + a.get("target_query", "")] for a in ARTICLES]
    idx += [[p["title"], "/blog/%s" % p["slug"], "Blog", "Blog post", None, 0, p["description"]] for p in BLOG_POSTS]
    idx += [[f["q"], "/pages/faq/%s#%s" % (cat["slug"], f["id"]), "FAQ", cat["title"], None, 0, plain(f["answer"], 300)]
            for cat in FAQ_CATEGORIES for sec in cat["sections"] for f in sec["faqs"]]
    write_data_asset("search.js", "/* generated by scripts/build.py */\nwindow.OSC_SEARCH=%s;\n%s" % (
        json.dumps(idx, separators=(",", ":"), ensure_ascii=False), SEARCH_JS))


SEARCH_JS = r"""
document.addEventListener('DOMContentLoaded', function () {
  var input = document.getElementById('searchInput'), list = document.getElementById('searchResults'), count = document.getElementById('searchCount');
  if (!input || !list) return;
  var base = (window.OSC_CONFIG && window.OSC_CONFIG.basePath) || '';
  var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
  var run = function () {
    var q = input.value.trim().toLowerCase(), words = q.split(/\s+/).filter(Boolean);
    if (!words.length) { list.innerHTML = ''; count.textContent = ''; return; }
    var hits = window.OSC_SEARCH.filter(function (r) { var hay = (r[0] + ' ' + r[3] + ' ' + (r[6] || '')).toLowerCase(); return words.every(function (w) { return hay.indexOf(w) !== -1; }); });
    hits.sort(function (a, b) { return (a[0].toLowerCase().indexOf(words[0]) === -1) - (b[0].toLowerCase().indexOf(words[0]) === -1) || (a[2] === 'Course' ? -1 : 1) - (b[2] === 'Course' ? -1 : 1); });
    count.textContent = hits.length + (hits.length === 1 ? ' result' : ' results') + ' for "' + input.value.trim() + '"';
    list.innerHTML = hits.slice(0, 200).map(function (r) {
      var detail = r[2] === 'Blog' ? '' : (r[2] === 'Guide' || r[2] === 'FAQ') ? ' · ' + r[2] : (r[5] ? ' · ' + r[5] + ' hrs' : '') + (r[2] === 'Soon' ? ' · Coming soon' : ' · from $' + r[4].toFixed(2) + '/seat');
      return '<li><a href="' + base + r[1] + '">' + esc(r[0]) + '</a><span class="muted small">' + esc(r[3]) + detail + '</span></li>';
    }).join('');
  };
  var q = new URLSearchParams(location.search).get('q');
  if (q) input.value = q;
  input.addEventListener('input', run);
  run();
});
"""


def write_static():
    downloads = Path(SITE, "downloads")
    downloads.mkdir(exist_ok=True)
    for source in Path(HERE, "content").glob("*.csv"):
        shutil.copyfile(source, downloads / source.name)
    with open(os.path.join(SITE, "robots.txt"), "w") as f:
        f.write("User-agent: *\nAllow: /\nDisallow: /cart\nDisallow: /checkout\nDisallow: /search\n\nSitemap: %s/sitemap.xml\n" % SITE_URL)
    urls = "".join("  <url><loc>%s</loc></url>\n" % esc(u) for u in sorted(set(SITEMAP)))
    with open(os.path.join(SITE, "sitemap.xml"), "w") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n%s</urlset>\n' % urls)
    # No Jekyll: publish docs/ as is (Jekyll would also skip files starting with _ or .).
    open(os.path.join(SITE, ".nojekyll"), "w").close()
    if CUSTOM_DOMAIN:
        with open(os.path.join(SITE, "CNAME"), "w") as f:
            f.write(CUSTOM_DOMAIN + "\n")
    ph = os.path.join(SITE, "images", "placeholder.svg")
    with open(ph, "w") as f:
        f.write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 400"><rect width="600" height="400" fill="#eef2f7"/>'
                '<rect x="190" y="170" width="110" height="60" fill="#02458b"/><text x="245" y="211" font-family="Arial,sans-serif" font-size="30" font-weight="700" fill="#fff" text-anchor="middle">OSHA</text>'
                '<text x="306" y="211" font-family="Arial,sans-serif" font-size="30" font-weight="700" fill="#242833">SCORM</text></svg>')


def clean():
    for d in GENERATED:
        p = os.path.join(SITE, d)
        if os.path.isdir(p):
            shutil.rmtree(p)
    for f in os.listdir(SITE):
        if f.endswith(".html") or f in ("sitemap.xml", "robots.txt", "CNAME"):
            os.remove(os.path.join(SITE, f))


def folder_indexes():
    """collections.html next to a collections/ folder: also write collections/index.html.

    Pages may answer /collections with a redirect to /collections/ when the folder exists;
    the copy makes that address load the same page."""
    for dirpath, dirnames, filenames in os.walk(SITE):
        for name in filenames:
            if name.endswith(".html") and name != "index.html":
                folder = os.path.join(dirpath, name[:-5])
                if os.path.isdir(folder):
                    shutil.copyfile(os.path.join(dirpath, name), os.path.join(folder, "index.html"))


def main():
    os.makedirs(SITE, exist_ok=True)
    clean()
    write_assets()
    build_data_assets()
    build_home()
    build_collections_index()
    build_collection({"handle": "all"}, sorted(PRODUCTS, key=lambda p: p["title"].lower()), "Safety Courses Library",
                     "/collections/all", "title-ascending", with_disciplines=True)
    for c in COLLECTIONS:
        build_collection(c, [PROD_BY_HANDLE[h] for h in c["products"] if h in PROD_BY_HANDLE], c["title"],
                         "/collections/%s" % c["handle"], "best-selling")
    for p in PRODUCTS + SOON_PRODUCTS:
        build_product(p)
    for x in LIBRARY + SOON_LIBRARY:
        build_library_page(x)
    build_directory()
    build_hubs()
    build_simple_pages()
    build_bundles()
    build_faqs()
    build_resources()
    build_blog()
    build_cart_checkout_search()
    build_404()
    folder_indexes()
    write_static()
    print("FAQs: %d categories, %d questions" % (len(FAQ_CATEGORIES), len(FAQ_INDEX)))
    print("built docs/ for %s: %d pages in sitemap (%d products, %d library courses, %d collections)" % (
        "https://" + CUSTOM_DOMAIN if CUSTOM_DOMAIN else "https://lj-web-management.github.io" + BASE + "/ (preview, noindex)",
        len(set(SITEMAP)), len(PRODUCTS), len(LIBRARY), len(COLLECTIONS)))
    print("coming soon (no LMS course yet): %d products, %d library courses; bundles: %d" % (
        len(SOON_PRODUCTS), len(SOON_LIBRARY), sum(len(g["bundles"]) for g in BUNDLES)))


if __name__ == "__main__":
    main()
