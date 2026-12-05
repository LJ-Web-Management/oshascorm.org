#!/usr/bin/env python3
"""Build docs/ (the oshascorm.org SCORM store, off Shopify, on GitHub Pages) from catalog.json.

    python3 scripts/build.py

Inputs (all in scripts/):
  catalog.json   products (seat-tier prices), collections, the course library, pages,
                 policies, blog articles, home FAQ. Scraped from Shopify once; edit it
                 directly from now on.
  images.json    Shopify image URL -> /images/<file> (written by fetch_images.py)
  assets/        site.css, site.js, cart.js, checkout.js, config.js; copied into
                 docs/assets/ under content-hashed names

GitHub Pages serves /x from x.html, so every page is written as <path>.html and
Shopify's URLs (no trailing slash) keep working with no redirect:
  /  /collections  /collections/all  /collections/<handle>  /products/<handle>
  /pages/courses/<handle> (course library)  /pages/courses-directory
  /pages/<about|contact|faq|return-policy|terms-of-service>  /policies/<...>
  /blogs/resources  /blogs/resources/<handle>  /cart  /checkout  /search
  404.html  robots.txt  sitemap.xml  .nojekyll  (CNAME once CUSTOM_DOMAIN is set)
A page whose path is also a folder (/collections, /blogs/resources) is written twice,
as collections.html and collections/index.html, so it loads however Pages resolves it.
docs/images/, docs/fonts/ and docs/favicon.png are never touched by this script.
"""
import hashlib
import html
import json
import os
import re
import shutil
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
SAMPLE_SCORM_URL = "https://1drv.ms/u/c/ac63876456a07d06/IQC1d7DNuuTnS4RgtDAB9ZQQAQ5KN8BxVgBwsd1S7ipzUp4?e=M5Daub"
SOCIAL = [
    ("LinkedIn", "https://www.linkedin.com/company/hazwoper-osha"),
    ("YouTube", "https://www.youtube.com/@hazwoper-osha"),
    ("Facebook", "https://www.facebook.com/HazwoperOsha"),
    ("Instagram", "https://www.instagram.com/hazwoper_osha_training/"),
]
GENERATED = ["assets", "products", "collections", "pages", "policies", "blogs", "cart", "checkout", "search"]

with open(os.path.join(HERE, "catalog.json"), encoding="utf-8") as f:
    CAT = json.load(f)
IMAGES = {}
if os.path.exists(os.path.join(HERE, "images.json")):
    with open(os.path.join(HERE, "images.json")) as f:
        IMAGES = json.load(f)

esc = html.escape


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


# ------------------------------------------------------------------ pricing
def library_tiers(base, seats_list):
    """Seat tiers for a course-library page, using the formula the Shopify library page ran
    (10-seat starting discount by price band, a straight line down to the 200-seat subtotal,
    capped at $12,000). Each tier is [seats, total, regular]: total = per-seat price
    (rounded to the cent) x seats, so the total shown is exactly the amount charged."""
    def start_rate(b):
        if b >= 300:
            return 0.25
        if b >= 150:
            return 0.20
        if b >= 50:
            return 0.15
        return 0.10

    lo, hi, cap = 10, 200, 12000
    start = base * lo * (1 - start_rate(base))
    if base * hi > cap:
        end = cap
    else:
        rate = 0.40
        if base < 20:
            rate = 0.25
        elif base >= 100:
            rate = 0.50
        end = base * hi * (1 - rate)
    slope = (end - start) / (hi - lo)
    out = []
    for s in seats_list:
        subtotal = start + slope * (s - lo)
        per = cents(subtotal / s)
        out.append([s, cents(per * s), cents(base * s)])
    return out


def product_tiers(p):
    return [[v["seats"], v["price"], v["compare_at"] or v["price"]] for v in p["variants"]]


def per_seat(tier):
    return tier[1] / tier[0]


def price_from(tiers):
    return min(per_seat(t) for t in tiers)


# ------------------------------------------------------------------ data
PRODUCTS = CAT["products"]
LIBRARY = CAT["library"]
COLLECTIONS = [c for c in CAT["collections"] if c["products"]]
COLL_BY_HANDLE = {c["handle"]: c for c in CAT["collections"]}
COLL_BY_TITLE = {c["title"].lower(): c for c in CAT["collections"]}
PROD_BY_HANDLE = {p["handle"]: p for p in PRODUCTS}
for p in PRODUCTS:
    p["_tiers"] = product_tiers(p)
for x in LIBRARY:
    x["_tiers"] = library_tiers(x["base_price"], x["seats"])
NAV_COLLECTIONS = sorted([c for c in COLLECTIONS if c["handle"] != "best-selling-courses"],
                         key=lambda c: c["title"].lower())
LIB_CATEGORIES = sorted({x["category"] for x in LIBRARY})


def cat_slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def fix_links(h):
    """Make links into the old store relative, so they stay on whichever domain serves the site."""
    h = re.sub(r'href="https?://(www\.)?oshascorm\.org(/[^"]*)?"', lambda m: 'href="%s"' % (m.group(2) or "/"), h)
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
def icon(name, size=20):
    paths = {
        "phone": '<path d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.1.4 2.3.6 3.6.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.5.6 3.6.1.3 0 .7-.2 1l-2.3 2.2z"/>',
        "mail": '<path d="M3 5h18a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1zm1 2.4V17h16V7.4l-8 5.3-8-5.3zM5.2 7l6.8 4.5L18.8 7H5.2z"/>',
        "search": '<path d="M10.5 3a7.5 7.5 0 0 1 5.9 12.1l4.8 4.8-1.4 1.4-4.8-4.8A7.5 7.5 0 1 1 10.5 3zm0 2a5.5 5.5 0 1 0 0 11 5.5 5.5 0 0 0 0-11z"/>',
        "cart": '<path d="M7 18a2 2 0 1 1 0 4 2 2 0 0 1 0-4zm10 0a2 2 0 1 1 0 4 2 2 0 0 1 0-4zM1 2h3.3l.9 2H21a1 1 0 0 1 .9 1.4l-3.6 7a2 2 0 0 1-1.8 1.1H8.1l-1 1.8V16h12v2H7a2 2 0 0 1-1.7-3l1.4-2.5L3 4H1V2z"/>',
        "menu": '<path d="M3 6h18v2H3V6zm0 5h18v2H3v-2zm0 5h18v2H3v-2z"/>',
        "close": '<path d="M6.4 5 12 10.6 17.6 5 19 6.4 13.4 12l5.6 5.6-1.4 1.4L12 13.4 6.4 19 5 17.6 10.6 12 5 6.4 6.4 5z"/>',
        "clock": '<path d="M12 2a10 10 0 1 1 0 20 10 10 0 0 1 0-20zm0 2a8 8 0 1 0 0 16 8 8 0 0 0 0-16zm1 3v4.6l3.4 2-1 1.7L11 12.7V7h2z"/>',
        "check": '<path d="M9 16.2 4.8 12l-1.4 1.4L9 19 21 7l-1.4-1.4L9 16.2z"/>',
        "chev": '<path d="M7 10l5 5 5-5H7z"/>',
        "LinkedIn": '<path d="M4.98 3.5a2.5 2.5 0 1 1 0 5 2.5 2.5 0 0 1 0-5zM3 9.5h4V21H3V9.5zm6.5 0h3.8v1.6h.1c.5-1 1.8-2 3.8-2 4 0 4.8 2.6 4.8 6V21h-4v-5.2c0-1.2 0-2.8-1.7-2.8s-2 1.3-2 2.7V21h-4V9.5z"/>',
        "YouTube": '<path d="M23 7.2a3 3 0 0 0-2.1-2.1C19 4.6 12 4.6 12 4.6s-7 0-8.9.5A3 3 0 0 0 1 7.2 31 31 0 0 0 .5 12a31 31 0 0 0 .5 4.8 3 3 0 0 0 2.1 2.1c1.9.5 8.9.5 8.9.5s7 0 8.9-.5a3 3 0 0 0 2.1-2.1 31 31 0 0 0 .5-4.8 31 31 0 0 0-.5-4.8zM9.7 15.1V8.9l5.8 3.1-5.8 3.1z"/>',
        "Facebook": '<path d="M13.5 22v-8.2h2.8l.4-3.2h-3.2V8.5c0-.9.3-1.6 1.6-1.6h1.7V4.1c-.3 0-1.3-.1-2.5-.1-2.5 0-4.2 1.5-4.2 4.3v2.4H7.3v3.2h2.8V22h3.4z"/>',
        "Instagram": '<path d="M12 7a5 5 0 1 1 0 10 5 5 0 0 1 0-10zm0 2a3 3 0 1 0 0 6 3 3 0 0 0 0-6zm5.5-3.2a1.2 1.2 0 1 1 0 2.4 1.2 1.2 0 0 1 0-2.4zM12 2c2.7 0 3 0 4.1.1 1.1 0 1.8.2 2.4.5.7.3 1.2.6 1.8 1.2.6.6.9 1.1 1.2 1.8.2.6.4 1.3.5 2.4V12c0 2.7 0 3-.1 4.1 0 1.1-.2 1.8-.5 2.4-.3.7-.6 1.2-1.2 1.8-.6.6-1.1.9-1.8 1.2-.6.2-1.3.4-2.4.5H12c-2.7 0-3 0-4.1-.1-1.1 0-1.8-.2-2.4-.5a4.9 4.9 0 0 1-1.8-1.2 4.9 4.9 0 0 1-1.2-1.8c-.2-.6-.4-1.3-.5-2.4V12c0-2.7 0-3 .1-4.1 0-1.1.2-1.8.5-2.4.3-.7.6-1.2 1.2-1.8.6-.6 1.1-.9 1.8-1.2.6-.2 1.3-.4 2.4-.5H12zm0 2c-2.7 0-3 0-4 .1-1 0-1.5.2-1.8.3-.5.2-.8.4-1.1.7-.3.3-.6.7-.7 1.1-.1.4-.3.9-.3 1.8V12c0 2.7 0 3 .1 4 0 1 .2 1.5.3 1.8.2.5.4.8.7 1.1.3.3.7.6 1.1.7.4.1.9.3 1.8.3H12c2.7 0 3 0 4-.1 1 0 1.5-.2 1.8-.3.5-.2.8-.4 1.1-.7.3-.3.6-.7.7-1.1.1-.4.3-.9.3-1.8V12c0-2.7 0-3-.1-4 0-1-.2-1.5-.3-1.8a3 3 0 0 0-.7-1.1 3 3 0 0 0-1.1-.7c-.4-.1-.9-.3-1.8-.3H12z"/>',
    }
    return '<svg class="icon icon-%s" width="%d" height="%d" viewBox="0 0 24 24" aria-hidden="true" focusable="false" fill="currentColor">%s</svg>' % (
        name.lower(), size, size, paths[name])


# ------------------------------------------------------------------ layout
def header():
    coll_links = "".join('<li><a href="/collections/%s/">%s</a></li>' % (c["handle"], esc(c["title"])) for c in NAV_COLLECTIONS)
    social = "".join('<a href="%s" rel="noopener" target="_blank" aria-label="%s">%s</a>' % (u, n, icon(n, 16)) for n, u in SOCIAL)
    return """<a class="skip-link" href="#main">Skip to content</a>
<div class="util-bar"><div class="page-width util-inner">
  <div class="util-contact"><a href="tel:%(tel)s">%(phone_icon)s<span>%(phone)s</span></a><a href="mailto:%(email)s">%(mail_icon)s<span>%(email)s</span></a></div>
  <div class="util-right"><a class="util-link" href="/collections/all/">Safety Courses Library</a><span class="util-social">%(social)s</span></div>
</div></div>
<header class="site-header"><div class="page-width header-inner">
  <button class="nav-toggle" id="navToggle" aria-expanded="false" aria-controls="mainNav" aria-label="Menu">%(menu)s</button>
  <a class="logo" href="/" aria-label="%(brand)s home"><img src="%(logo)s" alt="OSHA SCORM" width="200" height="32"></a>
  <nav class="main-nav" id="mainNav" aria-label="Main">
    <ul>
      <li><a href="/">Home</a></li>
      <li class="has-menu"><button class="menu-btn" aria-expanded="false">Catalog %(chev)s</button>
        <div class="mega"><ul>%(colls)s</ul><a class="mega-all" href="/collections/">All categories &rarr;</a></div></li>
      <li><a href="/collections/all/">Safety Courses Library</a></li>
      <li><a href="/pages/courses-directory/">Courses Directory</a></li>
      <li><a href="/blogs/resources/">Resources</a></li>
      <li><a href="/pages/contact/">Contact Us</a></li>
      <li><a href="/pages/faq/">FAQs</a></li>
    </ul>
  </nav>
  <div class="header-icons">
    <a href="/search/" aria-label="Search">%(search)s</a>
    <a href="/cart/" class="cart-link" aria-label="Cart">%(cart)s<span class="cart-count" data-cart-count hidden>0</span></a>
  </div>
</div></header>""" % {
        "tel": PHONE_TEL, "phone": PHONE, "email": EMAIL, "phone_icon": icon("phone", 18), "mail_icon": icon("mail", 18),
        "social": social, "menu": icon("menu", 24), "brand": BRAND, "logo": img("https://oshascorm.org/cdn/shop/files/LOGO_copy.jpg?v=1717086070"),
        "chev": icon("chev", 18), "colls": coll_links, "search": icon("search", 22), "cart": icon("cart", 22),
    }


def footer():
    social = "".join('<a href="%s" rel="noopener" target="_blank" aria-label="%s">%s</a>' % (u, n, icon(n, 18)) for n, u in SOCIAL)
    return """<footer class="site-footer"><div class="page-width">
  <div class="footer-grid">
    <div class="footer-about">
      <img class="footer-logo" src="%(logo)s" alt="OSHA SCORM" width="200" height="32" loading="lazy">
      <p><strong>Disclaimer:</strong> OSHASCORM.org is a private company offering OSHA safety training courses in SCORM format. Our courses are compatible with SCORM-supported Learning Management Systems (LMS), but we are not affiliated with the official OSHA website at <a href="https://www.osha.gov/laws-regs" rel="noopener">www.osha.gov</a>.</p>
      <h3>Subsidiary Partnership</h3>
      <p>OSHASCORM.org operates as a subsidiary of <a href="https://ictraining.us/" rel="noopener">Industrial Certified Training, LLC</a>, a company specializing in workplace safety training. We partner with <a href="https://hazwoper-osha.com/" rel="noopener">HAZWOPER OSHA Training, LLC</a> to provide a comprehensive selection of OSHA compliance courses.</p>
      <div class="footer-badges">
        <a href="https://www.bbb.org/us/ca/los-angeles/profile/online-education/hazwoper-osha-training-1216-1424720" rel="noopener"><img src="%(bbb)s" alt="BBB A+ rating" height="48" loading="lazy"></a>
        <a href="https://www.iacet.org/affiliates/accredited-providers-list/accredited-provider-overview/?providerID=131618" rel="noopener"><img src="%(iacet)s" alt="IACET Accredited Provider" height="48" loading="lazy"></a>
      </div>
    </div>
    <div><h3>Company</h3><ul>
      <li><a href="/pages/contact/">Contact Us</a></li><li><a href="/pages/faq/">FAQs</a></li><li><a href="/pages/about/">About Us</a></li>
      <li><a href="/pages/return-policy/">Return Policy</a></li><li><a href="/pages/terms-of-service/">Terms of Service</a></li>
      <li><a href="/pages/courses-directory/">Courses Directory</a></li></ul></div>
    <div><h3>Policies</h3><ul>
      <li><a href="/policies/refund-policy/">Refund policy</a></li><li><a href="/policies/terms-of-service/">Terms of service</a></li>
      <li><a href="/policies/shipping-policy/">Shipping policy</a></li><li><a href="/policies/contact-information/">Contact information</a></li>
      <li><a href="/policies/privacy-policy/">Privacy policy</a></li></ul></div>
    <div><h3>Get in touch</h3><ul>
      <li><a href="tel:%(tel)s">%(phone)s</a></li><li><a href="mailto:%(email)s">%(email)s</a></li></ul>
      <div class="footer-social">%(social)s</div></div>
  </div>
  <div class="footer-bottom">&copy; 2026 OSHA SCORM.ORG, All rights reserved.</div>
</div></footer>""" % {
        "logo": img("https://oshascorm.org/cdn/shop/files/LOGO_copy.jpg?v=1717086070"),
        "bbb": img("https://oshascorm.org/cdn/shop/files/CornerStone-Services-Better-Business-Bureau-A-Rating_png_eac7ae05-5b3b-4b92-9cb5-7d1c05ae9bba.webp?v=1749975372"),
        "iacet": img("https://oshascorm.org/cdn/shop/files/IACET-small_ceec1b41-1428-4f50-a620-613018b046f2.webp?v=1749975373"),
        "tel": PHONE_TEL, "phone": PHONE, "email": EMAIL, "social": social,
    }


SITEMAP = []
SLASH_RE = re.compile(r'((?:href|action|content)="|"(?:url|item|u)":\s*")((?:https://oshascorm\.org)?/(?:products|collections|pages|policies|blogs|cart|checkout|search)(?:/[^"?#]*?)?)/(?=["?#])')


def shopify_urls(text):
    """/products/x/ -> /products/x: Shopify's exact URLs, which Pages serves from x.html."""
    return SLASH_RE.sub(lambda m: m.group(1) + m.group(2), text)


SELF_LINK_RE = re.compile(r'href="https://(?:www\.)?oshascorm\.org(/(?:products|collections|pages|policies|blogs|cart|checkout|search)[^"]*|/?)"')
ROOT_URL_RE = re.compile(r'((?:href|src|action)=")/(?!/)')


def based(text):
    """Put BASE in front of every root-relative href/src/action (/x -> /oshascorm.org/x)."""
    return ROOT_URL_RE.sub(lambda m: m.group(1) + BASE + "/", text) if BASE else text


def out_file(path):
    """'' -> index.html, '404.html' -> 404.html, '/products/x/' -> products/x.html."""
    path = path.strip("/")
    if not path:
        return os.path.join(SITE, "index.html")
    return os.path.join(SITE, path if path.endswith(".html") else path + ".html")


def page(path, title, description, body, scripts=("site.js",), jsonld=None, image=None, noindex=False, in_sitemap=True):
    """Write docs/<path>.html (path '' = home, or a .html filename)."""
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
    doc = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(title)s</title>
<meta name="description" content="%(desc)s">
<link rel="canonical" href="%(canonical)s">
%(robots)s<meta property="og:site_name" content="%(brand)s">
<meta property="og:type" content="website">
<meta property="og:title" content="%(title)s">
<meta property="og:description" content="%(desc)s">
<meta property="og:url" content="%(canonical)s">
%(ogimg)s<meta name="twitter:card" content="summary_large_image">
<link rel="icon" type="image/png" href="/favicon.png">
<link rel="preload" href="/fonts/poppins-400.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="%(css)s">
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
        "robots": '<meta name="robots" content="noindex">\n' if noindex or PREVIEW else "",
        "ogimg": '<meta property="og:image" content="%s">\n' % og_img if og_img else "",
        "css": ASSET_URLS["site.css"], "ld": ld, "header": header(), "footer": footer(), "body": body,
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


# ------------------------------------------------------------------ cards
PLACEHOLDER = "/images/placeholder.svg"


def product_card(p):
    image = img(p["images"][0]) if p["images"] else None
    tiers = p["_tiers"]
    return """<li class="card"><a href="/products/%(h)s/">
  <div class="card-media">%(img)s</div>
  <div class="card-body"><h3 class="card-title">%(t)s</h3>
  <p class="card-price">From <strong>$%(from)s</strong> per seat</p>
  <p class="card-meta">%(dur)s%(seats)s</p></div></a></li>""" % {
        "h": p["handle"], "t": esc(p["title"]),
        "img": '<img src="%s" alt="" loading="lazy" width="600" height="400">' % image if image else '<img src="%s" alt="" loading="lazy" width="600" height="400" class="ph">' % PLACEHOLDER,
        "from": money(price_from(tiers)),
        "dur": ('%s %s' % (icon("clock", 14), hours_label(p["duration_hours"]))) if p["duration_hours"] else "",
        "seats": '<span>%d&ndash;%d seats</span>' % (tiers[0][0], tiers[-1][0]),
    }


def library_card(x):
    image = img(x["image"])
    return """<li class="card"><a href="/pages/courses/%(h)s/">
  <div class="card-media">%(img)s</div>
  <div class="card-body"><h3 class="card-title">%(t)s</h3>
  <p class="card-price">From <strong>$%(from)s</strong> per seat</p>
  <p class="card-meta">%(dur)s</p></div></a></li>""" % {
        "h": x["handle"], "t": esc(x["title"]),
        "img": '<img src="%s" alt="" loading="lazy" width="600" height="400">' % (image or PLACEHOLDER),
        "from": money(price_from(x["_tiers"])),
        "dur": ('%s %s' % (icon("clock", 14), hours_label(x["duration_hours"]))) if x["duration_hours"] else "",
    }


# ------------------------------------------------------------------ course page (product + library share it)
GUARANTEE = """<div class="guarantee">
  <h3>Be certain with our <span>360&deg; Guarantee&reg;</span></h3>
  <p class="guarantee-sub">You're covered from every angle.</p>
  <dl>
    <dt>Guaranteed delivery</dt><dd>We promise on-time delivery within 24 hours after successful payment. If we miss the deadline, your order is free.</dd>
    <dt>Guaranteed value</dt><dd>If you find a lower price elsewhere within 30 days of purchase, let us know, and we'll refund the difference and then some.</dd>
    <dt>Guaranteed happiness</dt><dd>If you're not 100%% satisfied with your order, we'll work with you to make it right or refund your money&mdash;your choice.</dd>
  </dl>
  <p class="guarantee-sign"><img src="%s" alt="" width="120" height="40" loading="lazy"> Kevin Taylor, General Manager</p>
</div>""" % img("https://oshascorm.org/cdn/shop/files/kevinsig_small.gif?v=6048")


def key_details_html(kd):
    if not kd:
        return ""
    rows = "".join('<li><span class="kd-icon">%s</span><div><strong>%s:</strong> <span>%s</span></div></li>' % (
        icon("check", 14), esc(d["label"]), esc(d["text"])) for d in kd)
    return '<div class="key-details"><h2 class="kd-title">Key Details</h2><ul>%s</ul></div>' % rows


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
    return '<section class="course-tabs page-width"><div class="tabs" role="tablist">%s</div>%s</section>' % ("".join(btns), "".join(panes))


def seat_picker(key, title, tiers, lms_link=None, need_more_subject=None):
    data = esc(json.dumps(tiers))
    pills = "".join('<label class="pill"><input type="radio" name="seats" value="%d"%s><span>%d</span></label>' % (
        t[0], " checked" if i == 0 else "", t[0]) for i, t in enumerate(tiers))
    t0 = tiers[0]
    quote = "/pages/contact/?topic=quote&course=" + key.split(":", 1)[1]
    less = ('<p class="less-seats"><a href="%s" rel="noopener">Click here</a> if you require less than %d seats.</p>' % (lms_link, tiers[0][0])) if lms_link else (
        '<p class="less-seats">Need fewer than %d seats? <a href="%s">Contact us</a>.</p>' % (tiers[0][0], quote))
    return """<div class="seat-picker" data-key="%(key)s" data-title="%(title)s" data-tiers="%(data)s">
  <p class="sp-label"><strong>Select Training Seats (Per year):</strong><br><small>Drag the slider to select the number of employees you want to train annually</small></p>
  <div class="sp-slider"><input type="range" min="1" max="%(n)d" value="1" step="1" aria-label="Number of seats" class="sp-range"><a class="need-more" href="%(quote)s">need more?</a></div>
  <fieldset class="sp-pills"><legend>Seats</legend>%(pills)s</fieldset>
  <div class="sp-prices">
    <p class="sp-per">Cost per seat <strong><span data-sp-per>$%(per)s</span>/Seat</strong></p>
    <p class="sp-sub">Subtotal: <s data-sp-reg>$%(reg)s USD</s> <strong data-sp-total>$%(total)s USD</strong></p>
    <p class="sp-save" data-sp-save-row%(savehide)s>You save <strong data-sp-save>$%(save)s</strong> over minimum seat pricing</p>
  </div>
  <div class="sp-actions">
    <a class="btn btn-outline" href="%(quote)s">Tailor for My Team</a>
    <button type="button" class="btn btn-secondary" data-add-to-cart>Add to Cart</button>
    <button type="button" class="btn btn-primary" data-buy-now>Buy Now</button>
  </div>
  <p class="sp-added" data-sp-added hidden role="status"></p>
  %(less)s
  <p class="sample">To ensure compatibility, feel free to <a href="%(sample)s" rel="noopener" target="_blank">download our free sample SCORM 1.2 package</a> and test it within your own LMS.</p>
</div>""" % {
        "key": key, "title": esc(title), "data": data, "n": len(tiers), "pills": pills, "quote": quote,
        "per": money(per_seat(t0)), "reg": money(t0[2]), "total": money(t0[1]), "save": money(t0[2] - t0[1]),
        "savehide": "" if t0[2] > t0[1] else " hidden", "less": less, "sample": SAMPLE_SCORM_URL,
    }


def offer_ld(name, url, tiers, image, description, sku=None):
    low = min(per_seat(t) for t in tiers)
    high = max(per_seat(t) for t in tiers)
    d = {
        "@context": "https://schema.org", "@type": "Product", "name": name, "url": SITE_URL + url,
        "description": description, "brand": {"@type": "Brand", "name": "OSHA SCORM"},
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


def plain(h, n=300):
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h or ""))).strip()
    return t[:n].rsplit(" ", 1)[0] + "…" if len(t) > n else t


def build_product(p):
    url = "/products/%s/" % p["handle"]
    image = img(p["images"][0]) if p["images"] else None
    cat = p.get("category")
    coll = COLL_BY_TITLE.get((cat or "").lower())
    if not coll:
        handles = [h for h in p["collections"] if h != "best-selling-courses"] or p["collections"]
        coll = COLL_BY_HANDLE.get(handles[0]) if handles else None
    crumbs = ([(coll["title"], "/collections/%s/" % coll["handle"])] if coll else []) + [(p["title"], None)]
    langs = " | ".join(esc(l) for l in p["languages"]) if p["languages"] else ""
    related = []
    if coll:
        related = [PROD_BY_HANDLE[h] for h in coll["products"] if h != p["handle"] and h in PROD_BY_HANDLE][:4]
    desc = p.get("seo_description") or plain(p["description_html"], 160)
    body = """<div class="page-width">%(crumbs)s</div>
<section class="course page-width">
  <div class="course-media">
    %(img)s
    %(kd)s
  </div>
  <div class="course-info">
    <h1>%(title)s</h1>
    <div class="course-facts">%(dur)s%(langs)s</div>
    %(picker)s
    %(guarantee)s
  </div>
</section>
%(tabs)s
%(related)s""" % {
        "crumbs": breadcrumbs(crumbs),
        "img": '<img class="course-hero" src="%s" alt="%s" width="900" height="600">' % (image, esc(p["title"])) if image else '<img class="course-hero ph" src="%s" alt="" width="900" height="600">' % PLACEHOLDER,
        "kd": key_details_html(p["key_details"]),
        "title": esc(p["title"]),
        "dur": ('<p class="fact">Course Duration: %s <strong>%s</strong></p>' % (icon("clock", 16), hours_label(p["duration_hours"]))) if p["duration_hours"] else "",
        "langs": ('<p class="fact">Available in: <strong>%s</strong></p>' % langs) if langs else "",
        "picker": seat_picker("p:" + p["handle"], p["title"], p["_tiers"], lms_link=p.get("hazwoper_url")),
        "guarantee": GUARANTEE,
        "tabs": tabs_html(p["tabs"], p["description_html"]),
        "related": ('<section class="related page-width"><h2>You may also like</h2><ul class="grid">%s</ul></section>' % "".join(product_card(r) for r in related)) if related else "",
    }
    page(url, p.get("seo_title") or p["title"], desc, body, scripts=("site.js",), image=image,
         jsonld=[offer_ld(p["title"], url, p["_tiers"], image, desc, p.get("sku")), breadcrumb_ld([(c[0], c[1]) for c in crumbs])])


def build_library_page(x, related):
    url = "/pages/courses/%s/" % x["handle"]
    image = img(x["image"])
    crumbs = [(x["category"], "/pages/courses-directory/?category=" + cat_slug(x["category"])), (x["title"], None)]
    langs = " | ".join(esc(l) for l in x["languages"]) if x["languages"] else ""
    desc = x.get("seo_description") or plain(x["tabs"][0]["html"] if x["tabs"] else "", 160)
    body = """<div class="page-width">%(crumbs)s</div>
<section class="course page-width">
  <div class="course-media">
    <img class="course-hero" src="%(img)s" alt="%(title)s" width="900" height="600">
    %(kd)s
  </div>
  <div class="course-info">
    <h1>%(title)s</h1>
    <div class="course-facts">%(dur)s%(langs)s</div>
    %(picker)s
    %(guarantee)s
  </div>
</section>
%(tabs)s
%(related)s""" % {
        "crumbs": breadcrumbs(crumbs), "img": image or PLACEHOLDER, "title": esc(x["title"]),
        "kd": key_details_html(x["key_details"]),
        "dur": ('<p class="fact">Course Duration: %s <strong>%s</strong></p>' % (icon("clock", 16), hours_label(x["duration_hours"]))) if x["duration_hours"] else "",
        "langs": ('<p class="fact">Available in: <strong>%s</strong></p>' % langs) if langs else "",
        "picker": seat_picker("l:" + x["handle"], x["title"], x["_tiers"]),
        "guarantee": GUARANTEE, "tabs": tabs_html(x["tabs"]),
        "related": ('<section class="related page-width"><h2>More %s courses</h2><ul class="grid">%s</ul></section>' % (
            esc(x["category"]), "".join(library_card(r) for r in related))) if related else "",
    }
    page(url, x.get("seo_title") or x["title"], desc, body, image=image,
         jsonld=[offer_ld(x["title"], url, x["_tiers"], image, desc), breadcrumb_ld(crumbs)])


# ------------------------------------------------------------------ listing pages
def build_collection(c, products, title=None, description_html=None, path=None):
    path = path or "/collections/%s/" % c["handle"]
    title = title or c["title"]
    filters = ""
    if path == "/collections/all/":
        opts = "".join('<option value="%s">%s</option>' % (cc["handle"], esc(cc["title"])) for cc in NAV_COLLECTIONS)
        filters = '<label class="filter">Discipline <select data-filter-collection><option value="">All</option>%s</select></label>' % opts
    items = []
    for p in products:
        card = product_card(p)
        attrs = ' data-title="%s" data-price="%.2f" data-colls="%s" data-created="%s"' % (
            esc(p["title"].lower()), price_from(p["_tiers"]), " ".join(p["collections"]), p.get("created_at") or "")
        items.append(card.replace('<li class="card">', '<li class="card"%s>' % attrs, 1))
    body = """<div class="page-width">%(crumbs)s
<header class="collection-head"><h1>%(title)s</h1>%(desc)s</header>
<div class="toolbar" data-listing>
  %(filters)s
  <label class="filter">Sort by <select data-sort>
    <option value="">Featured</option><option value="az">Alphabetically, A-Z</option><option value="za">Alphabetically, Z-A</option>
    <option value="low">Price, low to high</option><option value="high">Price, high to low</option>
    <option value="new">Date, new to old</option><option value="old">Date, old to new</option></select></label>
  <span class="count" data-count>%(n)d products</span>
</div>
<ul class="grid" data-grid>%(items)s</ul>
</div>""" % {
        "crumbs": breadcrumbs([(title, None)]), "title": esc(title),
        "desc": '<div class="rte collection-desc">%s</div>' % fix_links(description_html) if description_html else "",
        "filters": filters, "n": len(products), "items": "".join(items),
    }
    page(path, title, plain(description_html or "", 160) or "%s – SCORM safety training packages for your LMS." % title, body,
         jsonld=[breadcrumb_ld([(title, None)])])


def build_collections_index():
    cards = []
    for c in sorted(COLLECTIONS, key=lambda c: c["title"].lower()):
        image = img(c.get("image"))
        if not image:
            first = next((PROD_BY_HANDLE[h] for h in c["products"] if h in PROD_BY_HANDLE and PROD_BY_HANDLE[h]["images"]), None)
            image = img(first["images"][0]) if first else None
        cards.append('<li class="card"><a href="/collections/%s/"><div class="card-media">%s</div><div class="card-body"><h3 class="card-title">%s</h3><p class="card-meta">%d courses</p></div></a></li>' % (
            c["handle"], '<img src="%s" alt="" loading="lazy" width="600" height="400">' % (image or PLACEHOLDER), esc(c["title"]), len(c["products"])))
    body = '<div class="page-width">%s<header class="collection-head"><h1>Catalog</h1><p>Browse SCORM safety training by discipline, or see the <a href="/collections/all/">full course list</a> and the <a href="/pages/courses-directory/">%d-course library</a>.</p></header><ul class="grid">%s</ul></div>' % (
        breadcrumbs([("Catalog", None)]), len(LIBRARY), "".join(cards))
    page("/collections/", "Catalog", "SCORM safety training packages by discipline: HAZWOPER, DOT Hazmat, OSHA construction and general industry, NFPA 70E, ELDT, and more.", body)


def build_directory():
    groups = []
    for cat in LIB_CATEGORIES:
        items = sorted([x for x in LIBRARY if x["category"] == cat], key=lambda x: x["title"].lower())
        rows = "".join('<li data-title="%s"><a href="/pages/courses/%s/">%s</a><span class="dir-meta">%s · from $%s/seat</span></li>' % (
            esc(x["title"].lower()), x["handle"], esc(x["title"]), hours_label(x["duration_hours"]), money(price_from(x["_tiers"]))) for x in items)
        groups.append('<section class="dir-group" id="%s" data-category="%s"><h2>%s <span>(%d)</span></h2><ul>%s</ul></section>' % (
            cat_slug(cat), cat_slug(cat), esc(cat), len(items), rows))
    opts = "".join('<option value="%s">%s</option>' % (cat_slug(c), esc(c)) for c in LIB_CATEGORIES)
    body = """<div class="page-width">%(crumbs)s
<header class="collection-head"><h1>Courses Directory</h1>
<p>%(n)d SCORM 1.2 &amp; SCORM 2004 courses, licensed per seat per year. Pick a course to choose your seat count.</p></header>
<div class="toolbar dir-toolbar" data-directory>
  <label class="filter grow">Find a course <input type="search" placeholder="Search %(n)d courses" data-dir-search></label>
  <label class="filter">Category <select data-dir-category><option value="">All categories</option>%(opts)s</select></label>
  <span class="count" data-dir-count>%(n)d courses</span>
</div>
<div class="directory">%(groups)s</div>
<p class="dir-empty" data-dir-empty hidden>No courses match. Try fewer words, or <a href="/pages/contact/">ask us</a> &mdash; we have 1,500+ titles.</p>
</div>""" % {"crumbs": breadcrumbs([("Courses Directory", None)]), "n": len(LIBRARY), "opts": opts, "groups": "".join(groups)}
    page("/pages/courses-directory/", "Courses Directory", "Directory of %d SCORM safety and compliance training courses by category, with per-seat pricing." % len(LIBRARY), body)


# ------------------------------------------------------------------ home
def build_home():
    H = lambda u: img(u)
    best = [PROD_BY_HANDLE[h] for h in COLL_BY_HANDLE["best-selling-courses"]["products"] if h in PROD_BY_HANDLE][:8]
    series = [("hazwoper-training-29-cfr-1910-120", "https://oshascorm.org/cdn/shop/collections/40-hour.webp?v=1781031263"),
              ("rcra-hazardous-waste-management", "https://oshascorm.org/cdn/shop/collections/hazardous_waste.webp?v=1781031264"),
              ("nfpa-70e-electrical-arc-flash-safety", "https://oshascorm.org/cdn/shop/collections/electrical-safety.webp?v=1781031264"),
              ("osha-construction-safety-training-series", "https://oshascorm.org/cdn/shop/collections/asbestos.webp?v=1781031265"),
              ("ammonia-refrigeration-training", "https://oshascorm.org/cdn/shop/collections/ammonia-refrigeration-basics-and-safety-awareness.jpg?v=1781031264"),
              ("hazmat-training-dot-iata-imdg-transportation", "https://oshascorm.org/cdn/shop/collections/dot-general-awareness.webp?v=1781031264")]
    series_html = "".join('<li class="card series"><a href="/collections/%s/"><div class="card-media"><img src="%s" alt="" loading="lazy" width="600" height="400"></div><div class="card-body"><h3 class="card-title">%s</h3></div></a></li>' % (
        h, H(u), esc(COLL_BY_HANDLE[h]["title"])) for h, u in series)
    reviews = [
        ("Kelvin Sidaway", "Managing Director", "Kelvin_Sidaway_73772dc1-b652-44ef-afb5-95703e3900ce.jpg?v=1721760057", "Industrial Certified Training's vast library of 1500+ SCORM-compliant courses is a game-changer for safety and compliance. Their user-friendly platform and proactive customer support make managing our training programs a breeze. We've seen significant improvements in employee knowledge and confidence since implementing their OSHA, DOT, EPA, and HAZMAT courses."),
        ("Tamara Parris", "International HSE/Risk Leader", "Tamara_Parris_a4ebd190-a7c1-4bc1-8737-97bcaa288a3e.jpg?v=1721760058", "Industrial Certified Training's pre-built SCORM courses have revolutionized our training efficiency. Their QHSSE content is engaging and informative, leading to improved employee performance. We appreciate their dedicated customer support team who has been a valuable resource."),
        ("Daryl Kellenberger", "Global Vice President", "Daryl_Kellenberger_628aa2c5-e75d-401b-9f97-62d68b578ab5.jpg?v=1721760058", "Industrial Certified Training has exceeded our expectations in providing top-notch HSSE and HSSEQ training. Their SCORM-compatible courses are easy to implement and have made a measurable impact on our safety performance. The customer support team is knowledgeable and always goes the extra mile."),
        ("Craig Paton", "Corporate Safety Director", "Craig_Paton.jpg?v=1721759341", "Industrial Certified Training has been instrumental in enhancing our safety culture. Their comprehensive range of SCORM-based OHS, HSE, EHS, and SHE courses ensures our workforce is fully prepared. The platform's easy integration and exceptional customer support have streamlined our training process."),
        ("Heather Beach", "Director HSE Compliance", "Heather_Beach_151c9f78-ec53-4ebf-8cc9-f82d9aa7070f.jpg?v=1721760059", "As a partner in safety, Industrial Certified Training has been invaluable. Their extensive library of SCORM-based courses, including OSHA, DOT, EPA, and HAZMAT, ensures our compliance and protects our workforce. Their proactive customer support fosters a strong partnership."),
        ("Steven Harris", "Division Manager", "Steven_Harris_14808c85-90ba-433f-8379-30659db2edfa.jpg?v=1721760891", "Industrial Certified Training offers a comprehensive solution for our training needs. Their 1500+ SCORM courses cover OSHA, DOT, EPA, HAZMAT, and other essential topics. The platform's ease of use and exceptional customer support make it a top choice for organizations seeking efficient and effective training."),
    ]
    reviews_html = "".join('<li class="review"><blockquote>%s</blockquote><div class="review-who"><img src="%s" alt="" width="56" height="56" loading="lazy"><div><strong>%s</strong><span>%s</span></div></div></li>' % (
        esc(q), H("https://oshascorm.org/cdn/shop/files/" + f), esc(n), esc(r)) for n, r, f, q in reviews)
    logos = ["fbi-logo.svg?v=1713947091", "us-army-logo.svg?v=1713947091", "water-meter.svg?v=1713947091", "nasa-logo.svg?v=1713947089",
             "us-sailors-logo.svg?v=1713947089", "pfizer-logo.svg?v=1713947087"]
    logos_html = "".join('<li><img src="%s" alt="" height="56" loading="lazy"></li>' % H("https://oshascorm.org/cdn/shop/files/" + l) for l in logos)
    faq_html = "".join('<details><summary>%s</summary><div class="rte">%s</div></details>' % (esc(f["q"]), fix_links(f["html"])) for f in CAT.get("home_faq", []))
    steps = [("Select Courses", "Choose from our compliance library with real-time pricing."),
             ("Set Seat Count &amp; Place Your Order", "Select learner seats &mdash; licensed per user per year &mdash; and place your order."),
             ("Receive Your SCORM Package (ZIP File)", "After purchase, your course is delivered as a SCORM 1.2 / SCORM 2004 ZIP file via email."),
             ("Upload to Your LMS", "Upload the SCORM ZIP file directly into your LMS. No technical setup or customization is required."),
             ("Assign &amp; Track Learner Progress", "Once uploaded, you can assign the course to learners and track progress.")]
    steps_html = "".join('<li><span class="step-n">%d</span><h3>%s</h3><p>%s</p></li>' % (i + 1, t, d) for i, (t, d) in enumerate(steps))
    body = """<section class="hero">
  <div class="hero-media"><img src="%(hero)s" alt="Safety SCORM training sign" width="1400" height="700" fetchpriority="high"></div>
  <div class="hero-band"><div class="page-width">
    <h1>Empower your workforce with OSHA-compliant SCORM trainings designed for corporate LMS platforms</h1>
    <p>Our courses help organizations ensure workplace safety, regulatory compliance, and standardized employee training through ready-to-deploy SCORM packages into your LMS.</p>
    <a class="btn btn-light" href="/collections/">Enroll Now</a>
  </div></div>
</section>
<section class="benefits page-width">
  <div><h2>Benefits of SCORM for OSHA Training</h2><p>Convenient, Flexible, and Cost-Effective OSHA Online Training. Streamline your safety compliance with SCORM-based eLearning solutions that offer easy tracking, comprehensive reporting, and effective training outcomes.</p></div>
  <div><h2>Trusted OSHA Training, Designed for Success</h2><p>Join countless organizations that trust our OSHA SCORM packages to deliver high-quality, engaging, and effective training to their employees.</p></div>
</section>
<section class="section alt"><div class="page-width">
  <h2 class="section-title">Who Is This For</h2>
  <ul class="columns three">
    <li><h3>Training Providers &amp; Course Resellers</h3><p>You run a training business or LMS and want ready-to-sell compliance courses without building content from scratch.</p><p>Our SCORM packages allow you to expand your catalog instantly and deliver OSHA, DOT, and EPA training under your own brand or licensing model.</p></li>
    <li><h3>Corporate L&amp;D &amp; HR Teams</h3><p>If you manage employee training and compliance internally, our SCORM courses integrate directly into your LMS.</p><p>Assign training, track completion, and ensure your workforce stays compliant with OSHA and regulatory requirements.</p></li>
    <li><h3>LMS Owners</h3><p>If you operate an LMS and need plug-and-play content, our SCORM packages are fully compatible with major platforms.</p><p>Simply upload, assign, and start tracking learner progress immediately.</p></li>
  </ul>
  <p class="center"><a class="btn btn-primary" href="/collections/all/">Explore Trainings</a></p>
</div></section>
<section class="section"><div class="page-width">
  <h2 class="section-title">How SCORM Delivery Works</h2>
  <p class="section-sub">Simple, LMS-Ready Training in 5 Steps</p>
  <ol class="steps">%(steps)s</ol>
</div></section>
<section class="section alt"><div class="page-width">
  <h2 class="section-title">Built for Safety. Designed for Scalability.</h2>
  <ul class="columns three icon-cols">
    <li><img src="%(i1)s" alt="" width="64" height="64" loading="lazy"><h3>Ready-to-Deploy</h3><p>We offer one of the largest libraries of SCORM-compliant safety training courses covering HAZWOPER, RCRA, OSHA, DOT, HAZMAT, MSHA, NFPA 70E and more &mdash; all prepackaged and ready for upload into any Learning Management System. Perfect for companies needing fast, scalable compliance solutions.</p></li>
    <li><img src="%(i2)s" alt="" width="64" height="64" loading="lazy"><h3>Fully White-Labeled</h3><p>Every course comes with white-labeling options, enabling businesses to brand trainings as their own while ensuring OSHA compliance. Plus, courses include quizzes, tracking features, and completion certificates to support audits and employee records.</p></li>
    <li><img src="%(i3)s" alt="" width="64" height="64" loading="lazy"><h3>SCORM Compatibility (1.2 &amp; 2004)</h3><p>Whether you use Moodle, TalentLMS, Blackboard, or any SCORM-based LMS, OSHASCORM.org provides enterprise-level licensing with seamless SCORM 1.2 and 2004 integration, ongoing updates, and bulk licensing support for HR, Safety, and Training departments.</p></li>
  </ul>
  <p class="center"><a class="btn btn-outline" href="/pages/faq/">Read our frequently asked questions</a></p>
</div></section>
<section class="section"><div class="page-width">
  <h2 class="section-title">Industrial Training and Compliance Series</h2>
  <ul class="grid three">%(series)s</ul>
  <p class="center"><a class="btn btn-outline" href="/collections/">View all</a></p>
</div></section>
<section class="section alt"><div class="page-width">
  <h2 class="section-title">Best Selling Safety Courses</h2>
  <ul class="grid">%(best)s</ul>
  <p class="center"><a class="btn btn-outline" href="/collections/best-selling-courses/">View all</a></p>
</div></section>
<section class="section"><div class="page-width">
  <h2 class="section-title">Customer Reviews</h2>
  <ul class="reviews">%(reviews)s</ul>
</div></section>
<section class="cta"><div class="page-width cta-inner">
  <div><h2>Ready to be Trained?</h2><p>Pick your courses and seat count. Your SCORM package arrives by email within 24 hours of your order.</p><a class="btn btn-light" href="/collections/">Enroll Now</a></div>
  <img src="%(cta)s" alt="" width="520" height="360" loading="lazy">
</div></section>
<section class="section"><div class="page-width">
  <h2 class="section-title">Trusted by Organizations</h2>
  <p class="section-sub">Become a member of our community, along with thousands of businesses of all sizes.</p>
  <ul class="logos">%(logos)s</ul>
</div></section>
<section class="section alt"><div class="page-width narrow">
  <h2 class="section-title">FAQ</h2>
  <div class="faq">%(faq)s</div>
  <p class="center"><a class="btn btn-outline" href="/pages/faq/">Read More</a></p>
</div></section>""" % {
        "hero": H("https://oshascorm.org/cdn/shop/files/safety_scorm_d24e94bd-7610-4bf9-8c33-40e88916285f_1.webp?v=1749627612"),
        "steps": steps_html, "series": series_html, "best": "".join(product_card(p) for p in best),
        "i1": H("https://oshascorm.org/cdn/shop/files/paper.png?v=1753366414"), "i2": H("https://oshascorm.org/cdn/shop/files/man.png?v=1753366414"),
        "i3": H("https://oshascorm.org/cdn/shop/files/Layer_2.png?v=1753366414"), "reviews": reviews_html,
        "cta": H("https://oshascorm.org/cdn/shop/files/ChatGPT_Image_Sep_7_2026_09_05_47_PM_1.png?v=1788797252"),
        "logos": logos_html, "faq": faq_html,
    }
    org = {"@context": "https://schema.org", "@type": "Organization", "name": "OSHA SCORM", "url": SITE_URL + "/",
           "logo": SITE_URL + H("https://oshascorm.org/cdn/shop/files/LOGO_copy.jpg?v=1717086070"), "email": EMAIL, "telephone": PHONE,
           "parentOrganization": {"@type": "Organization", "name": "Industrial Certified Training, LLC", "url": "https://ictraining.us/"},
           "sameAs": [u for _, u in SOCIAL]}
    site = {"@context": "https://schema.org", "@type": "WebSite", "name": BRAND, "url": SITE_URL + "/",
            "potentialAction": {"@type": "SearchAction", "target": SITE_URL + "/search/?q={search_term_string}", "query-input": "required name=search_term_string"}}
    page("", "Safety Training SCORM Packages", "OSHA, DOT, EPA and HAZWOPER safety training as SCORM 1.2 and SCORM 2004 packages for your LMS. Seat-based licensing, delivered within 24 hours.",
         body, jsonld=[org, site], image=H("https://oshascorm.org/cdn/shop/files/safety_scorm_d24e94bd-7610-4bf9-8c33-40e88916285f_1.webp?v=1749627612"))


# ------------------------------------------------------------------ simple pages
CONTACT_FORM = """<form class="contact-form" id="contactForm" novalidate>
  <div class="field-row"><label>Name<input name="name" autocomplete="name" required></label><label>Email<input type="email" name="email" autocomplete="email" required></label></div>
  <div class="field-row"><label>Phone<input type="tel" name="phone" autocomplete="tel"></label><label>Company<input name="company" autocomplete="organization"></label></div>
  <label>Topic<select name="topic"><option value="general">General question</option><option value="quote">Quote: more seats, white-label, or enterprise license</option><option value="demo">Free sample / demo SCORM package</option><option value="order">An existing order</option></select></label>
  <label>Course (optional)<input name="course" list="courseList"></label>
  <label>Message<textarea name="message" rows="6" required></textarea></label>
  <button class="btn btn-primary" type="submit">Send message</button>
  <p class="form-note">This opens your email app with the message addressed to <a href="mailto:%(email)s">%(email)s</a>. You can also call <a href="tel:%(tel)s">%(phone)s</a>.</p>
</form>""" % {"email": EMAIL, "tel": PHONE_TEL, "phone": PHONE}


def build_simple_pages():
    pages = CAT["pages"]
    for handle in ("about", "faq", "return-policy", "terms-of-service"):
        pg = pages[handle]
        body = '<div class="page-width narrow">%s<h1>%s</h1><div class="rte">%s</div></div>' % (
            breadcrumbs([(pg["title"], None)]), esc(pg["title"]), fix_links(pg["html"]))
        page("/pages/%s/" % handle, pg["title"], plain(pg["html"], 160), body)
    pg = pages["contact"]
    body = '<div class="page-width narrow">%s<h1>Contact Us</h1><div class="rte">%s</div>%s</div>' % (
        breadcrumbs([("Contact Us", None)]), fix_links(pg["html"]), CONTACT_FORM)
    page("/pages/contact/", "Contact Us", "Contact OSHASCORM.org about SCORM safety training packages, quotes, white-label licensing and LMS support. Call %s or email %s." % (PHONE, EMAIL), body)
    for key, pol in CAT["policies"].items():
        body = '<div class="page-width narrow">%s<h1>%s</h1><div class="rte">%s</div></div>' % (
            breadcrumbs([(pol["title"], None)]), esc(pol["title"]), fix_links(pol["html"]))
        page("/policies/%s/" % key, pol["title"], plain(pol["html"], 160), body)


def build_blog():
    arts = sorted(CAT["articles"], key=lambda a: a.get("date") or "", reverse=True)
    cards = []
    for a in arts:
        image = img(a.get("image"))
        date = (a.get("date") or "")[:10]
        cards.append('<li class="card"><a href="/blogs/resources/%s/"><div class="card-media">%s</div><div class="card-body"><h3 class="card-title">%s</h3><p class="card-meta"><time datetime="%s">%s</time></p><p>%s</p></div></a></li>' % (
            a["handle"], '<img src="%s" alt="" loading="lazy" width="600" height="400">' % (image or PLACEHOLDER), esc(a["title"]), date, date,
            esc(plain(a.get("seo_description") or a["html"], 140))))
        body = '<article class="page-width narrow article">%s<h1>%s</h1><p class="article-date"><time datetime="%s">%s</time></p>%s<div class="rte">%s</div></article>' % (
            breadcrumbs([("Resources", "/blogs/resources/"), (a["title"], None)]), esc(a["title"]), date, date,
            '<img class="article-hero" src="%s" alt="" width="1200" height="630">' % image if image else "", fix_links(a["html"]))
        ld = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": a["title"], "datePublished": a.get("date"),
              "url": SITE_URL + "/blogs/resources/%s/" % a["handle"], "publisher": {"@type": "Organization", "name": "OSHA SCORM"}}
        if image:
            ld["image"] = SITE_URL + image
        page("/blogs/resources/%s/" % a["handle"], a["title"], a.get("seo_description") or plain(a["html"], 160), body, image=image,
             jsonld=[ld, breadcrumb_ld([("Resources", "/blogs/resources/"), (a["title"], None)])])
    body = '<div class="page-width">%s<header class="collection-head"><h1>Resources</h1><p>Guides to SCORM, OSHA training requirements, and running safety training in your LMS.</p></header><ul class="grid three">%s</ul></div>' % (
        breadcrumbs([("Resources", None)]), "".join(cards))
    page("/blogs/resources/", "Resources", "Guides to SCORM, OSHA training requirements, and running safety training in your LMS.", body)


def build_cart_checkout_search():
    body = """<div class="page-width">%s
<h1>Your cart</h1>
<div class="cart" data-cart-page>
  <div class="cart-lines" data-cart-lines><p class="muted">Loading your cart&hellip;</p></div>
  <aside class="cart-summary" data-cart-summary hidden>
    <p class="row"><span>Subtotal</span><strong data-cart-subtotal></strong></p>
    <p class="row save" data-cart-save-row hidden><span>You save</span><strong data-cart-save></strong></p>
    <p class="muted small">Seat licenses are per learner, per year. Your SCORM package (ZIP) is emailed within 24 hours of your order.</p>
    <a class="btn btn-primary btn-block" href="/checkout/">Check out</a>
    <a class="btn btn-outline btn-block" href="/collections/all/">Continue shopping</a>
  </aside>
</div>
</div>""" % breadcrumbs([("Cart", None)])
    page("/cart/", "Your cart", "Your SCORM course cart.", body, scripts=("catalog.js", "site.js"), noindex=True)

    body = """<div class="page-width checkout-page">
<header class="checkout-header"><h1>Checkout</h1><p class="muted" id="modeNote"></p></header>
<form id="checkoutForm" class="checkout" novalidate>
  <div class="checkout-main">
    <section class="co-section"><h2>Contact</h2>
      <div class="field-row"><label>First name<input id="firstName" autocomplete="given-name" required></label><label>Last name<input id="lastName" autocomplete="family-name" required></label></div>
      <div class="field-row"><label>Work email<input id="email" type="email" autocomplete="email" required></label><label>Phone<input id="phone" type="tel" autocomplete="tel" required></label></div>
      <label>Company / organization<input id="company" autocomplete="organization" required></label>
    </section>
    <section class="co-section"><h2>SCORM delivery</h2>
      <p class="muted small">Your package is built for the SCORM version your LMS uses, and the download link goes to the email above.</p>
      <fieldset class="radio-row"><legend>SCORM version</legend>
        <label><input type="radio" name="scormVersion" value="SCORM 1.2" checked> SCORM 1.2</label>
        <label><input type="radio" name="scormVersion" value="SCORM 2004 (4th Edition)"> SCORM 2004 (4th Edition)</label>
        <label><input type="radio" name="scormVersion" value="Not sure"> Not sure &ndash; help me choose</label>
      </fieldset>
      <label>Your LMS (optional)<input id="lmsPlatform" placeholder="e.g. Moodle, TalentLMS, Cornerstone, Docebo"></label>
      <label>Notes for our team (optional)<textarea id="orderNotes" rows="3" placeholder="Purchase order number, white-label request, delivery contact, etc."></textarea></label>
    </section>
    <section class="co-section" id="billingSection" hidden><h2>Billing address</h2>
      <label>Address<input id="address1" autocomplete="address-line1"></label>
      <label>Apartment, suite, etc. (optional)<input id="address2" autocomplete="address-line2"></label>
      <div class="field-row three"><label>City<input id="city" autocomplete="address-level2"></label><label>State<input id="state" autocomplete="address-level1"></label><label>ZIP<input id="zip" autocomplete="postal-code"></label></div>
      <label>Country<select id="country" autocomplete="country"><option value="US">United States</option><option value="CA">Canada</option><option value="MX">Mexico</option><option value="GB">United Kingdom</option><option value="AU">Australia</option><option value="OTHER">Other</option></select></label>
    </section>
    <section class="co-section" id="paymentSection" hidden><h2>Payment</h2>
      <div id="card-element" class="card-element"></div>
      <p class="muted small">Card details go straight to Stripe and never touch this site.</p>
    </section>
    <div class="alert" id="checkoutError" role="alert" hidden></div>
    <button type="submit" class="btn btn-primary btn-block btn-lg" id="submitBtn"><span class="btn-text">Send order request</span><span class="btn-spinner" hidden>Working&hellip;</span></button>
    <p class="muted small" id="submitNote"></p>
  </div>
  <aside class="checkout-summary">
    <h2>Order summary <a href="/cart/" class="small">Edit cart</a></h2>
    <div data-co-lines></div>
    <p class="row"><span>Regular price</span><s data-co-regular></s></p>
    <p class="row save" data-co-save-row hidden><span>Seat-tier savings</span><strong data-co-save></strong></p>
    <p class="row total"><span>Total (USD)</span><strong data-co-total></strong></p>
    <p class="muted small">Licensed per learner, per year. Sales tax, if any, is added on the invoice.</p>
  </aside>
</form>
<section class="done" id="doneView" hidden tabindex="-1"></section>
</div>"""
    page("/checkout/", "Checkout", "Complete your SCORM package order.", body, scripts=("catalog.js", "site.js", "checkout.js"), noindex=True)

    body = """<div class="page-width narrow">%s<h1>Search</h1>
<form class="search-form" action="/search/" role="search"><input type="search" name="q" id="searchInput" placeholder="Search %d courses" aria-label="Search courses" autofocus><button class="btn btn-primary">Search</button></form>
<p class="muted" id="searchCount"></p><ul class="search-results" id="searchResults"></ul></div>""" % (breadcrumbs([("Search", None)]), len(PRODUCTS) + len(LIBRARY))
    page("/search/", "Search", "Search SCORM safety training courses.", body, scripts=("search.js", "site.js"), noindex=True)


def build_404():
    body = '<div class="page-width narrow center notfound"><h1>Page not found</h1><p>The page you were looking for does not exist. Try the <a href="/pages/courses-directory/">Courses Directory</a> or <a href="/search/">search</a>.</p><form class="search-form" action="/search/"><input type="search" name="q" placeholder="Search courses" aria-label="Search courses"><button class="btn btn-primary">Search</button></form></div>'
    page("404.html", "Page not found", "Page not found.", body, noindex=True)


# ------------------------------------------------------------------ data assets for cart / checkout / search
def build_data_assets():
    items = {}
    for p in PRODUCTS:
        image = img(p["images"][0]) if p["images"] else None
        items["p:" + p["handle"]] = {"t": p["title"], "u": "/products/%s" % p["handle"], "i": image or "", "s": p.get("sku") or "",
                                     "m": p.get("lms_id") or 0, "h": p["duration_hours"] or 0, "tiers": p["_tiers"]}
    for x in LIBRARY:
        items["l:" + x["handle"]] = {"t": x["title"], "u": "/pages/courses/%s" % x["handle"], "i": img(x["image"]) or "", "s": "",
                                     "m": 0, "h": x["duration_hours"] or 0, "tiers": x["_tiers"]}
    write_data_asset("catalog.js", "/* generated by scripts/oshascorm/build.py */\nwindow.OSC_ITEMS=%s;\n" % json.dumps(items, separators=(",", ":"), ensure_ascii=False))
    idx = [[p["title"], "/products/%s" % p["handle"], "Course", p.get("category") or "", round(price_from(p["_tiers"]), 2), p["duration_hours"] or 0] for p in PRODUCTS]
    idx += [[x["title"], "/pages/courses/%s" % x["handle"], "Library", x["category"], round(price_from(x["_tiers"]), 2), x["duration_hours"] or 0] for x in LIBRARY]
    write_data_asset("search.js", "/* generated by scripts/oshascorm/build.py */\nwindow.OSC_SEARCH=%s;\n%s" % (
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
    var hits = window.OSC_SEARCH.filter(function (r) { var hay = (r[0] + ' ' + r[3]).toLowerCase(); return words.every(function (w) { return hay.indexOf(w) !== -1; }); });
    hits.sort(function (a, b) { return (a[0].toLowerCase().indexOf(words[0]) === -1) - (b[0].toLowerCase().indexOf(words[0]) === -1) || (a[2] === 'Course' ? -1 : 1) - (b[2] === 'Course' ? -1 : 1); });
    count.textContent = hits.length + (hits.length === 1 ? ' result' : ' results') + ' for "' + input.value.trim() + '"';
    list.innerHTML = hits.slice(0, 200).map(function (r) {
      return '<li><a href="' + base + r[1] + '">' + esc(r[0]) + '</a><span class="muted small">' + esc(r[3]) + (r[5] ? ' · ' + r[5] + ' hrs' : '') + ' · from $' + r[4].toFixed(2) + '/seat</span></li>';
    }).join('');
  };
  var q = new URLSearchParams(location.search).get('q');
  if (q) input.value = q;
  input.addEventListener('input', run);
  run();
});
"""


def write_static():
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
    all_products = sorted(PRODUCTS, key=lambda p: p.get("created_at") or "", reverse=True)
    build_collection({"handle": "all"}, all_products, title="Safety Courses Library", path="/collections/all/")
    for c in COLLECTIONS:
        build_collection(c, [PROD_BY_HANDLE[h] for h in c["products"] if h in PROD_BY_HANDLE], description_html=c.get("description_html"))
    for p in PRODUCTS:
        build_product(p)
    by_cat = {}
    for x in LIBRARY:
        by_cat.setdefault(x["category"], []).append(x)
    for x in LIBRARY:
        related = [r for r in by_cat[x["category"]] if r["handle"] != x["handle"]][:4]
        build_library_page(x, related)
    build_directory()
    build_simple_pages()
    build_blog()
    build_cart_checkout_search()
    build_404()
    folder_indexes()
    write_static()
    print("built docs/ for %s: %d pages in sitemap (%d products, %d library courses, %d collections)" % (
        "https://" + CUSTOM_DOMAIN if CUSTOM_DOMAIN else "https://lj-web-management.github.io" + BASE + "/ (preview, noindex)",
        len(set(SITEMAP)), len(PRODUCTS), len(LIBRARY), len(COLLECTIONS)))


if __name__ == "__main__":
    main()
