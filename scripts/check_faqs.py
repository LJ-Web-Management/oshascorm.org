#!/usr/bin/env python3
"""Check the FAQ content in scripts/content/faqs/ (standard library only).

Exits 1 and lists every problem when a rule in scripts/content/faqs/README.md is broken;
otherwise prints a summary: categories, questions per category, total.

    python3 scripts/check_faqs.py
"""
import difflib
import html
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import build  # noqa: E402  (catalog, articles, hubs and the FAQ loader; importing builds nothing)

CATEGORY_FIELDS = ("slug", "title", "h1", "seo_title", "description", "intro", "updated", "sections")
FAQ_FIELDS = ("id", "q", "answer", "sources", "evidence", "added")
ALLOWED_DOMAINS = ("ecfr.gov", "osha.gov", "dol.gov", "epa.gov", "phmsa.dot.gov", "transportation.gov", "fmcsa.dot.gov",
                   "msha.gov", "dir.ca.gov", "cdc.gov", "nfpa.org", "iata.org", "imo.org", "adlnet.gov", "iacet.org",
                   "hhs.gov", "usace.army.mil", "federalregister.gov")
SITE_SOURCE_PREFIXES = ("/pages/", "/blogs/resources/")
BANNED = ("osha approved", "osha-approved", "osha certified", "osha-certified", "guarantees compliance",
          "100% compliant", "government approved", "government-approved")
ID_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
# Company claims an answer may only repeat if README.md, config.js or the course data say them.
PRICE_RE = re.compile(r"\$\s?\d[\d,]*(?:\.\d+)?")
PERIOD_RE = re.compile(r"\b(?:(within|for|up to|after|in) )?(\d+)[\s\-]+(business[\s\-]+)?(hour|day|week|month|year)s?\b"
                       r"(?:[\s\-]+(money[\s\-]+back|guarantee|refund))?", re.I)
CLAIM_CONTEXT_RE = re.compile(r"\b(?:deliver\w*|guarantee\w*|refund\w*|money.back|support\w*|ship\w*|renew\w*|licen[cs]\w*|subscription\w*|terms?|credit\w*|price\w*|costs?)\b", re.I)


def words(h):
    return html.unescape(re.sub(r"<[^>]+>", " ", h or "")).split()


def norm(text):
    text = html.unescape(re.sub(r"<[^>]+>", " ", text)).lower()
    text = re.sub(r"[‐-―\-]+", " ", text)
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9$%., ]", " ", text)).strip()


def claim_corpus():
    """The text company claims must come from: README.md, config.js and catalog.json (course and policy data)."""
    parts = [(ROOT / "README.md").read_text(encoding="utf-8"), (HERE / "assets" / "config.js").read_text(encoding="utf-8")]
    cat = json.loads((HERE / "catalog.json").read_text(encoding="utf-8"))
    cat.pop("faq_groups", None)
    parts.append(html.unescape(json.dumps(cat, ensure_ascii=False)))
    corpus = norm(" ".join(parts))
    return corpus, re.sub(r"(\d+) (hour|day|week|month|year)s\b", r"\1 \2", corpus)


def sentences(text):
    return re.split(r"(?<=[.!?])\s+", html.unescape(re.sub(r"<[^>]+>", " ", text)))


def site_paths():
    """Local paths a FAQ may link to as a source or extra link."""
    paths = {"/", "/cart", "/checkout", "/collections", "/collections/all", "/pages/faq", "/pages/regulation-guides",
             "/pages/courses-directory", "/pages/contact", "/blogs/resources", "/search"}
    paths |= {"/pages/%s" % h for h in build.CAT["pages"]}
    paths |= {"/policies/%s" % h for h in build.CAT["policies"]}
    paths |= {"/pages/%s" % h["handle"] for h in build.HUBS}
    paths |= {"/blogs/resources/%s" % h for h in build.ARTICLE_BY_HANDLE}
    paths |= {"/collections/%s" % c["handle"] for c in build.COLLECTIONS}
    paths |= {"/products/%s" % p["handle"] for p in build.PRODUCTS}
    paths |= {"/pages/courses/%s" % x["handle"] for x in build.LIBRARY}
    paths |= {"/pages/faq/%s" % c["slug"] for c in build.FAQ_CATEGORIES}
    return paths


def main():
    errors = []
    err = errors.append
    cats = build.FAQ_CATEGORIES
    published = {"p:" + p["handle"] for p in build.PRODUCTS} | {"l:" + x["handle"] for x in build.LIBRARY}
    collections = {c["handle"] for c in build.COLLECTIONS}
    hubs = {h["handle"] for h in build.HUBS}
    paths = site_paths()
    research_file = HERE / "content" / "faq-research.json"
    research = json.loads(research_file.read_text(encoding="utf-8")) if research_file.exists() else {}
    corpus, corpus_singular = claim_corpus()

    all_faqs = []  # (category slug, faq)
    for c in cats:
        where = "faqs/%s.json" % c.get("slug", "?")
        for f in CATEGORY_FIELDS:
            if not c.get(f):
                err("%s: missing or empty %s" % (where, f))
        if len(c.get("description", "")) > 160:
            err("%s: description is %d characters (max 160)" % (where, len(c["description"])))
        if len(c.get("seo_title", "")) > 65:
            err("%s: seo_title is %d characters (max 65)" % (where, len(c["seo_title"])))
        if c.get("updated") and not DATE_RE.fullmatch(c["updated"]):
            err("%s: updated must be YYYY-MM-DD" % where)
        for h in c.get("collections") or []:
            if h not in collections:
                err("%s: collection %r does not exist (or has no published course)" % (where, h))
        for h in c.get("guides") or []:
            if h not in build.ARTICLE_BY_HANDLE:
                err("%s: guide %r does not exist" % (where, h))
        if c.get("hub") and c["hub"] not in hubs:
            err("%s: hub %r does not exist in scripts/hubs.py" % (where, c["hub"]))
        for link in c.get("links") or []:
            if not link.get("title") or link.get("url") not in paths:
                err("%s: link %r is not a page on this site" % (where, link.get("url")))
        for s in c.get("featured") or []:
            if s not in {f.get("id") for sec in c.get("sections", []) for f in sec.get("faqs", [])}:
                err("%s: featured question %r is not in this category" % (where, s))
        for sec in c.get("sections") or []:
            if not sec.get("heading") or not sec.get("faqs"):
                err("%s: a section is missing its heading or questions" % where)
            for f in sec.get("faqs") or []:
                all_faqs.append((c.get("slug", "?"), f))

    ids = [f.get("id") for _, f in all_faqs]
    known = set(ids)
    for dup in sorted({i for i in ids if ids.count(i) > 1}):
        err("question id %r is used more than once" % dup)

    for slug, f in all_faqs:
        where = "faqs/%s.json#%s" % (slug, f.get("id", "?"))
        for field in FAQ_FIELDS:
            if not f.get(field):
                err("%s: missing or empty %s" % (where, field))
        if f.get("id") and not ID_RE.fullmatch(f["id"]):
            err("%s: id must be a kebab-case slug" % where)
        q = f.get("q", "")
        if not q.endswith("?"):
            err("%s: question does not end with '?'" % where)
        if len(q) > 120:
            err("%s: question is %d characters (max 120)" % (where, len(q)))
        if f.get("added") and not DATE_RE.fullmatch(f["added"]):
            err("%s: added must be YYYY-MM-DD" % where)
        answer = f.get("answer", "")
        first = re.match(r"\s*<p>(.*?)</p>", answer, re.S)
        if not first:
            err("%s: answer must start with a <p> paragraph" % where)
        else:
            n = len(words(first.group(1)))
            if not 25 <= n <= 70:
                err("%s: first paragraph is %d words (25-70)" % (where, n))
        total = len(words(answer))
        if total > 220:
            err("%s: answer is %d words (max 220)" % (where, total))
        low = html.unescape(re.sub(r"<[^>]+>", " ", answer)).lower()
        for phrase in BANNED:
            if phrase in low:
                err("%s: banned claim %r" % (where, phrase))
        for m in PRICE_RE.finditer(html.unescape(answer)):
            amount = m.group(0).replace(" ", "")
            if amount.lower() not in corpus:
                err("%s: price %s is not in README.md, config.js or the course data" % (where, amount))
        for sentence in sentences(answer):
            if not CLAIM_CONTEXT_RE.search(sentence) or re.search(r"\bCFR\b|§", sentence):
                continue  # regulatory periods ("within 90 days under 49 CFR ...") are not company claims
            for m in PERIOD_RE.finditer(sentence):
                claim = " ".join(x for x in ((m.group(1) or "").lower(), m.group(2), "business" if m.group(3) else "",
                                             m.group(4).lower(), re.sub(r"[\s\-]+", " ", (m.group(5) or "").lower())) if x)
                if claim not in corpus_singular:
                    err("%s: %r (a delivery time, term or guarantee) is not in README.md, config.js or the course data" % (where, m.group(0)))
        for href in re.findall(r'href="([^"]+)"', answer):
            if href.startswith("/") and urlsplit(href).path not in paths:
                err("%s: link %s in the answer is not a page on this site" % (where, href))
        for src in f.get("sources") or []:
            url = src.get("url", "")
            if not src.get("title"):
                err("%s: source %s has no title" % (where, url))
            if url.startswith("/"):
                if not url.startswith(SITE_SOURCE_PREFIXES) or urlsplit(url).path not in paths:
                    err("%s: source %s is not a /pages/ or /blogs/resources/ page on this site" % (where, url))
                continue
            parts = urlsplit(url)
            host = (parts.hostname or "").lower()
            if parts.scheme != "https":
                err("%s: source %s is not https://" % (where, url))
            elif not any(host == d or host.endswith("." + d) for d in ALLOWED_DOMAINS):
                err("%s: source domain %s is not on the allowlist" % (where, host))
        for key in f.get("courses") or []:
            if key not in published:
                err("%s: course %r does not exist or is not published" % (where, key))
        for r in f.get("related") or []:
            if r not in known or r == f.get("id"):
                err("%s: related question %r does not exist" % (where, r))
        entry = research.get(f.get("id"))
        if not entry:
            err("%s: no entry in scripts/content/faq-research.json" % where)
        elif not entry.get("seed") or not entry.get("found_in") or not DATE_RE.fullmatch(entry.get("checked", "")):
            err("%s: research entry needs seed, found_in and checked (YYYY-MM-DD)" % where)

    # Near-duplicate questions anywhere on the site.
    normed = [(f.get("id"), re.sub(r"[^a-z0-9 ]", "", f.get("q", "").lower()).strip()) for _, f in all_faqs]
    for i in range(len(normed)):
        sm = difflib.SequenceMatcher(None, "", normed[i][1], autojunk=False)
        for j in range(i + 1, len(normed)):
            sm.set_seq1(normed[j][1])
            if sm.real_quick_ratio() >= 0.85 and sm.quick_ratio() >= 0.85 and sm.ratio() >= 0.85:
                err("near-duplicate questions: %s and %s (ratio %.2f)" % (normed[i][0], normed[j][0], sm.ratio()))

    if errors:
        print("FAIL: %d problem%s in the FAQ content" % (len(errors), "" if len(errors) == 1 else "s"))
        for e in errors:
            print("  - " + e)
        sys.exit(1)
    for c in cats:
        print("  %-32s %3d questions" % (c["slug"], sum(len(s["faqs"]) for s in c["sections"])))
    print("PASS: %d categories, %d questions" % (len(cats), len(all_faqs)))


if __name__ == "__main__":
    main()
