#!/usr/bin/env python3
"""Copy each product's LMS price and bulk-seat price table from hazwoper-osha.com into catalog.json.

    python3 -I scripts/import/scrape_lms_prices.py

Card checkout's add_order charges the LMS price, not a price the site sends. Each LMS course
page prints the same numbers in its "Bulk Buying" box (2-10 seats $x per seat, 11-20 ...).
This stores them per product as

    "lms_price": {"base": 179.99, "bulk": [[1, 1, 179.99], [2, 10, 178.19], ...], "checked": "2026-12-05"}

and build.py prices every seat tier from it, so the total on the page is the amount charged.
Products without an lms_id keep their Shopify prices (and go by order request).
"""
import datetime
import html
import json
import os
import re
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG = os.path.join(os.path.dirname(HERE), "catalog.json")


def get(url):
    for attempt in range(4):
        r = subprocess.run(["curl", "-sL", "-m", "40", "-A", "curl/8.4", url], capture_output=True)
        body = r.stdout.decode("utf-8", "replace")
        time.sleep(1.0)
        if r.returncode == 0 and '"wp_course_id"' in body:
            return body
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
    rows = re.findall(r"(\d+)\s*-\s*(\d+)\s*\$([\d,]+\.\d\d)", text)
    out, seen = [], set()
    for lo, hi, price in rows:
        key = (int(lo), int(hi))
        if key in seen:  # the box repeats for mobile
            break
        seen.add(key)
        out.append([int(lo), int(hi), float(price.replace(",", ""))])
    return out


def main():
    with open(CATALOG, encoding="utf-8") as f:
        cat = json.load(f)
    today = datetime.date.today().isoformat()
    problems = []
    for p in cat["products"]:
        if not p.get("lms_id") or not p.get("hazwoper_url"):
            continue
        page = get(p["hazwoper_url"])
        if not page:
            problems.append((p["handle"], "page not fetched"))
            continue
        c = course_record(page)
        if str(c.get("id")) != str(p["lms_id"]):
            problems.append((p["handle"], "page is LMS %s, catalog says %s" % (c.get("id"), p["lms_id"])))
            continue
        base = float(c.get("price") or 0)
        bulk = bulk_table(page)
        disc = float(c.get("discounted_price") or 0)
        note = {}
        if disc and disc != base:
            note["discounted_price"] = disc
        if float(c.get("online_demand_price") or 0) not in (0, base):
            note["online_demand_price"] = float(c["online_demand_price"])
        if not base or not bulk:
            problems.append((p["handle"], "no price (%s) or bulk table (%d rows)" % (base, len(bulk))))
            continue
        p["lms_price"] = dict({"base": base, "bulk": [[1, 1, base]] + bulk, "checked": today}, **note)
        print("%-60s $%8.2f  %s%s" % (p["handle"][:60], base, " ".join("%d-%d:$%.2f" % tuple(b) for b in bulk[:3]),
                                      ("  NOTE %s" % note) if note else ""), flush=True)
    with open(CATALOG, "w", encoding="utf-8") as f:
        json.dump(cat, f, ensure_ascii=False, indent=1)
    print("\npriced %d products; problems: %s" % (sum(1 for p in cat["products"] if p.get("lms_price")), problems))


if __name__ == "__main__":
    main()
