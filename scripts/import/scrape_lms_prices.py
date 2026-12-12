#!/usr/bin/env python3
"""Link every course to its hazwoper-osha.com LMS course and copy the LMS price into catalog.json.

    python3 -I scripts/import/scrape_lms_prices.py            # read the LMS, then link
    python3 -I scripts/import/scrape_lms_prices.py --cached   # link again from lms_courses.json
    python3 -I scripts/import/scrape_lms_prices.py --cached --library   # also read library handles not tried yet

The site sells only courses that exist in the LMS, at the LMS price (card checkout's add_order
charges that price, so the page total must equal it). This script:

1. reads every course page the LMS lists in its sitemap (/online-courses/<slug>), plus each
   product's own LMS link and every course-library handle (most are not in the sitemap), and takes the course record (id, name, sku, list price) and the
   "Bulk Buying" box (per-seat price by seat count) from each page;
2. links products and course-library entries to an LMS course, strictly: an entry in LINKS
   below, the same page slug, the product's LMS link, or the same course name;
3. writes, per linked course,
       "lms_id", "lms_name", "lms_sku", "lms_url",
       "lms_price": {"base": 179.99, "bulk": [[1, 1, 179.99], [2, 10, 178.19], ...], "checked": "..."}
   and removes them from anything no longer linked. The site shows lms_name as the course title.

build.py publishes only courses with lms_price; the rest stay in catalog.json, hidden, until
the LMS has them. Near-miss names are printed for review, never linked automatically.
"""
import datetime
import difflib
import html
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG = os.path.join(os.path.dirname(HERE), "catalog.json")
LMS = "https://hazwoper-osha.com"
# Every LMS course read, by page slug: what the links below can point at.
INDEX = os.path.join(HERE, "lms_courses.json")

# Links checked by hand: site handle -> LMS page slug. Shopify linked the first two products
# to the wrong LMS course (Fire Safety, Forklift), and the Cal/OSHA pages use "calosha-".
LINKS = {
    "p:osha-respiratory-protection-safety-training": "osha-respiratory-protection-safety-training",
    "p:osha-driving-safety-training": "osha-driving-safety-training",
    "p:dot-hazmat-carrier-requirements-vessel": "dot-hazmat-carrier-requirements-vessel",
    "p:osha-ladder-safety-training": "osha-ladder-and-stairway-safety-training",
    # Course library entries whose name differs from the LMS course name; same course.
    "l:osha-ladder-safety-training": "osha-ladder-and-stairway-safety-training",
    "l:osha-24-hour-hazwoper-training": "osha-24-hour-hazwoper-online",
    "l:osha-40-hour-hazwoper-training": "osha-40-hour-hazwoper-online",
    "l:osha-8-hour-hazwoper-refresher-training": "osha-8-hour-hazwoper-refresher-online",
    "l:osha-8-hour-hazwoper-incident-commander-training-1910-120-q": "8-hour-hazwoper-incident-command-training",
    "l:osha-8-hour-hazwoper-refresher-for-tsdf-operations": "8-hour-hazwoper-tsd-operations-p",
    "l:osha-hazard-communication-hazcom-ghs-training": "osha-hazard-communication-with-ghs",
    "l:cal-osha-hazard-communication-hazcom-ghs-training": "calosha-hazard-communication-hazcom-with-ghs-training",
    "l:cal-osha-workplace-violence-prevention-plan-training-sb-553": "cal-osha-workplace-violence-prevention-plan-training",
    "l:dot-hazmat-transportation-10-hour-advanced-general-awareness-training": "dot-hazmat-transportation-advanced-general-awareness-training",
    "l:epa-hazardous-waste-manifest-training": "hazardous-waste-manifest-training",
    "l:epa-rcra-hazardous-waste-generator-refresher-training": "rcra-hazardous-waste-generator-refresher-training",
    "l:epa-rcra-hazardous-waste-generator-training": "rcra-hazwoper-waste-generator",
    "l:first-aid-cpr-and-aed-safety-training": "first-aid-cpr-and-aed-safety-awareness-training",
    "l:h2s-hydrogen-sulfide-awareness-training": "hydrogen-sulfide-awareness-training",
    "l:osha-10-hour-general-industry-outreach-training-with-dol-card": "osha-10-hour-general-industry-outreach-training",
    "l:osha-asbestos-awareness-training-class-iv": "asbestos-awareness-training",
    "l:osha-bloodborne-pathogens-certification-training": "bloodborne-pathogens-training",
    "l:osha-emergency-action-plan-eap-training": "osha-emergency-action-plan-training",
    "l:osha-excavation-trenching-safety-training": "osha-excavation-trenching-and-shoring-safety-training",
    "l:osha-fall-protection-training": "osha-fall-protection-safety-training",
    "l:osha-hand-power-tool-safety-training": "osha-hand-and-power-tools-safety-training-new",
    "l:osha-machine-guarding-training": "osha-machine-guarding-safety-training-new",
    "l:osha-ppe-personal-protective-equipment-training": "osha-personal-protective-equipment-training",
    "l:osha-respiratory-protection-training": "osha-respiratory-protection-safety-training",
    "l:osha-scaffold-safety-training": "scaffolding-safety-training",
    "l:shipping-lithium-batteries-fully-regulated-and-excepted-cells-and-batteries-training": "shipping-lithium-batteries-fully-regulated-and-excepted-cells-and-batteries",
}
LMS_KEYS = ("lms_id", "lms_name", "lms_sku", "lms_url", "lms_price")


def get(url):
    for attempt in range(4):
        r = subprocess.run(["curl", "-sL", "-m", "40", "-A", "curl/8.4", url], capture_output=True)
        body = r.stdout.decode("utf-8", "replace")
        time.sleep(1.0)
        if r.returncode == 0 and ('"wp_course_id"' in body or "<urlset" in body):
            return body
        if r.returncode == 0 and len(body) > 5000:
            return None  # a real page without a course record
        time.sleep(5 * (attempt + 1))
    return None


def course_record(page):
    i = page.find('"wp_course_id"')
    st = page.rfind('{"id"', 0, i)
    end = page.find("};", i)
    return json.loads(page[st:end + 1])


def bulk_table(page):
    """[[min, max, per_seat], ...] from the page's "Bulk Buying" box."""
    m = page.find("Bulk Buying")
    if m < 0:
        return []
    text = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", page[m:m + 4000])))
    out, seen = [], set()
    for lo, hi, price in re.findall(r"(\d+)\s*-\s*(\d+)\s*\$([\d,]+\.\d\d)", text):
        if (lo, hi) in seen:  # the box repeats for mobile
            break
        seen.add((lo, hi))
        out.append([int(lo), int(hi), float(price.replace(",", ""))])
    return out


def name_key(s):
    return re.sub(r"[^a-z0-9]", "", html.unescape(s).lower().replace("&", "and"))


def read_course(slug, today):
    page = get(LMS + "/online-courses/" + slug)
    if not page:
        return None
    c = course_record(page)
    base = float(c.get("price") or 0)
    bulk = bulk_table(page)
    if not base or not bulk:
        return None
    return {"slug": slug, "id": int(c["id"]), "name": html.unescape(c.get("name") or "").strip(), "sku": c.get("sku") or "",
            "price": {"base": base, "bulk": [[1, 1, base]] + bulk, "checked": today}}


def library_slugs(cat):
    out = set()
    for x in cat["library"]:
        out.add(x["handle"])
        if x["handle"].startswith("cal-osha-"):
            out.add(x["handle"].replace("cal-osha-", "calosha-", 1))
    return out


def main():
    with open(CATALOG, encoding="utf-8") as f:
        cat = json.load(f)
    today = datetime.date.today().isoformat()

    if "--cached" in sys.argv:
        with open(INDEX, encoding="utf-8") as f:
            saved = json.load(f)
        courses, unreadable = saved["courses"], saved["unreadable"]
        for slug in sorted((set(LINKS.values()) | (library_slugs(cat) if "--library" in sys.argv else set()))
                           - set(courses) - set(unreadable)):
            c = read_course(slug, today)
            if c:
                courses[slug] = c
            else:
                unreadable.append(slug)
    else:
        sitemap = get(LMS + "/sitemap.xml") or ""
        slugs = set(re.findall(r"<loc>https://hazwoper-osha\.com/online-courses/([^<]+)</loc>", sitemap))
        slugs |= {p["hazwoper_url"].rstrip("/").rsplit("/", 1)[-1] for p in cat["products"] if p.get("hazwoper_url")}
        slugs |= set(LINKS.values())
        # Most course-library courses are in the LMS under their own handle but not in its
        # sitemap, so try each one (and the Cal/OSHA "calosha-" spelling); a missing page is a 404.
        slugs |= library_slugs(cat)
        courses, unreadable = {}, []
        for n, slug in enumerate(sorted(slugs), 1):
            c = read_course(slug, today)
            if c:
                courses[slug] = c
            else:
                unreadable.append(slug)
            if n % 25 == 0:
                print("read %d/%d LMS pages" % (n, len(slugs)), flush=True)
    with open(INDEX, "w", encoding="utf-8") as f:
        json.dump({"courses": courses, "unreadable": sorted(unreadable)}, f, ensure_ascii=False, indent=1)
    by_id = {}
    for c in courses.values():
        by_id.setdefault(c["id"], c)
    by_name = {}
    for c in courses.values():
        by_name.setdefault(name_key(c["name"]), c)

    def link(item, c):
        for k in LMS_KEYS:
            item.pop(k, None)
        if c:
            item.update({"lms_id": c["id"], "lms_name": c["name"], "lms_sku": c["sku"],
                         "lms_url": LMS + "/online-courses/" + c["slug"], "lms_price": c["price"]})

    report = {"products": [0, []], "library": [0, []]}
    near = []
    for kind, items in (("p", cat["products"]), ("l", cat["library"])):
        for x in items:
            key = kind + ":" + x["handle"]
            c = None
            if key in LINKS:
                c = courses.get(LINKS[key])
            if not c:  # the same page slug beats Shopify's link, which sent Cal/OSHA Spill to the OSHA course
                c = courses.get(x["handle"]) or courses.get(x["handle"].replace("cal-osha-", "calosha-", 1))
            if not c and kind == "p" and x.get("lms_id") and x.get("hazwoper_url"):
                found = courses.get(x["hazwoper_url"].rstrip("/").rsplit("/", 1)[-1])
                c = found if found and found["id"] == int(x["lms_id"]) else None
            if not c:
                c = by_name.get(name_key(x["title"]))
            link(x, c)
            bucket = report["products" if kind == "p" else "library"]
            if c:
                bucket[0] += 1
            else:
                bucket[1].append(x["handle"])
                m = difflib.get_close_matches(name_key(x["title"]), list(by_name), n=1, cutoff=0.8)
                if m:
                    near.append((key, x["title"], by_name[m[0]]["name"], by_name[m[0]]["slug"]))

    with open(CATALOG, "w", encoding="utf-8") as f:
        json.dump(cat, f, ensure_ascii=False, indent=1)
    print("\nLMS course pages read: %d (unreadable: %s)" % (len(courses), unreadable))
    print("products linked %d, not in the LMS (hidden): %s" % (report["products"][0], report["products"][1]))
    print("library linked %d, not in the LMS (hidden): %d" % (report["library"][0], len(report["library"][1])))
    print("\nnear-miss names, NOT linked (add to LINKS only if they are the same course):")
    for key, mine, theirs, slug in near:
        print("  %s | %s | LMS: %s (%s)" % (key, mine, theirs, slug))


if __name__ == "__main__":
    main()
