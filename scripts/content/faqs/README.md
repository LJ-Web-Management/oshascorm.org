# FAQ content

One JSON file per FAQ category. `scripts/build.py` renders:

- `/pages/faq`: the hub. One card per category (title, question count, three featured
  questions) and a search box that filters every question in the browser (`scripts/assets/faq.js`).
- `/pages/faq/<slug>`: one page per file. Breadcrumbs, H1, intro, "Last updated", a table of
  contents of the section headings, every question as an `<h3 id="<id>">` with its answer in the
  HTML (inside a `<details>`, which opens itself when a link points at it), its sources, courses
  and related questions. Then further reading (guides, hub, links) and course cards for the
  category's collections. `FAQPage` and `BreadcrumbList` JSON-LD.
- Every question goes into the site search (type "FAQ", URL `/pages/faq/<slug>#<id>`), every page
  into the sitemap, and each course page lists up to 5 questions whose `courses` include it
  ("Common questions", below the tabs).

The 27 questions from the old Shopify `/pages/faq` (`catalog.json` `faq_groups`) were moved into
`scorm-basics`, `lms-upload-troubleshooting`, `buying-licensing` and
`online-training-certificates` on 12 Dec 2026, and `faq_groups` was removed. Don't re-run
`scripts/import/scrape_faq.py`: the build no longer reads `faq_groups`.

## File format

```json
{
  "slug": "hazwoper",
  "title": "HAZWOPER Training FAQs",
  "h1": "HAZWOPER Training: Frequently Asked Questions",
  "seo_title": "HAZWOPER Training FAQs: 40-Hour, 24-Hour and 8-Hour",
  "description": "Up to 160 characters.",
  "intro": "<p>Two or three sentences on who this page is for.</p>",
  "collections": ["hazwoper-training-29-cfr-1910-120"],
  "guides": ["hazwoper-24-vs-40-vs-8-hour"],
  "hub": "hazwoper-training-requirements",
  "links": [{"title": "Return policy", "url": "/pages/return-policy"}],
  "featured": ["who-needs-40-hour-hazwoper-training"],
  "updated": "2026-12-12",
  "sections": [
    {
      "heading": "Who needs HAZWOPER training",
      "faqs": [
        {
          "id": "who-needs-40-hour-hazwoper-training",
          "q": "Who needs 40-hour HAZWOPER training?",
          "answer": "<p>Direct answer first, 40-60 words.</p><p>Optional detail.</p>",
          "sources": [{"title": "29 CFR 1910.120(e)(3)", "url": "https://www.ecfr.gov/current/title-29/section-1910.120"}],
          "courses": ["l:osha-40-hour-hazwoper-training"],
          "related": ["how-often-is-hazwoper-refresher-training-required"],
          "evidence": "google-autocomplete: \"who needs 40 hour hazwoper\"; people-also-ask",
          "added": "2026-12-12"
        }
      ]
    }
  ]
}
```

- `slug` must equal the file name. Categories are ordered by `FAQ_ORDER` in `build.py`.
- `seo_title`: the build adds " – OSHASCORM.ORG", so leave the brand out.
- `collections`, `guides`, `hub`, `links` and `featured` are optional (use `[]` or `null`).
  `featured` picks the three questions on the hub card; without it, the first three are used.
- `id`: unique kebab-case slug across **all** files; it is the URL anchor, so never change it
  once published.
- `courses`: `p:<product handle>` or `l:<library handle>` of a **published** course (one with
  `lms_price` in `catalog.json`). 1-3 per question, only where the course answers the need.
- `related`: ids of other questions, in any category. Link instead of repeating a question.
- Links inside answers are site-relative (`/blogs/resources/...`); the build adds the path prefix.

Every question also needs an entry in `../faq-research.json`, keyed by its id:

```json
"who-needs-40-hour-hazwoper-training": {"seed": "who needs 40 hour hazwoper", "found_in": ["google-autocomplete", "people-also-ask"], "checked": "2026-12-12"}
```

`found_in` says where the phrasing was seen (`google-autocomplete`, `bing-autocomplete`,
`people-also-ask`, `related-searches`, `reddit:r/OSHA`, `quora`, `osha-interpretation`,
`agency-faq`, `keyword-research.json`, `oshascorm-faq-page`). It is not search volume: never
record volume numbers.

## Writing rules

- Only questions people actually search. If a category runs short of real questions, stop.
- First paragraph answers the question directly in 40-60 words; then up to 160 more words.
- Cite the exact regulation section and link it in `sources`. Every factual or regulatory claim
  must be traceable to a source; leave out what you cannot verify.
- Plain US English, second person, short sentences. No legal advice: where a rule depends on the
  site, say so.
- Never call a course "OSHA approved" or "OSHA certified". Say what it is designed to meet.
- Company facts (prices, delivery, guarantees, support, SCORM versions, languages) only as
  `README.md`, `scripts/assets/config.js` and the course and policy data in `catalog.json`
  state them.

## What `scripts/check_faqs.py` enforces

It exits 1 and lists every problem when:

- a required field is missing or empty (category: `slug`, `title`, `h1`, `seo_title`,
  `description`, `intro`, `updated`, `sections`; question: `id`, `q`, `answer`, `sources`,
  `evidence`, `added`); `description` is over 160 characters or `seo_title` over 65;
- two questions share an `id`, or two questions anywhere are near-duplicates (normalized
  text, `difflib.SequenceMatcher` ratio 0.85 or more);
- a question does not end with "?" or is over 120 characters;
- an answer's first paragraph is under 25 or over 70 words, or the answer is over 220 words;
- a source is not `https://`, or its domain is not on the allowlist (`ecfr.gov`, `osha.gov`,
  `dol.gov`, `epa.gov`, `phmsa.dot.gov`, `transportation.gov`, `fmcsa.dot.gov`, `msha.gov`,
  `dir.ca.gov`, `cdc.gov` (NIOSH included), `nfpa.org`, `iata.org`, `imo.org`, `adlnet.gov`,
  `iacet.org`, `hhs.gov`, `usace.army.mil`, `federalregister.gov`), unless it is a
  `/pages/...` or `/blogs/resources/...` page on this site;
- a `courses`, `collections`, `guides`, `hub`, `links`, `featured` or `related` reference, or a
  local link in an answer, does not exist (or the course is not published);
- an answer contains "OSHA approved", "OSHA-approved", "OSHA certified", "OSHA-certified",
  "guarantees compliance", "100% compliant" or "government approved"; or a price (`$...`) or a
  delivery time, term or guarantee ("within 24 hours", "30-day money-back", "12 months") that
  does not appear in `README.md`, `config.js` or `catalog.json`;
- `faq-research.json` has no entry (with `seed`, `found_in`, `checked`) for a question.

Otherwise it prints questions per category and the total.

`scripts/check_content.py` then checks the built pages: every question's anchor and answer text
in the HTML, `FAQPage` data matching the questions, local links and cross-page anchors, search
and sitemap entries, and the hub's link to every category.

## Adding questions

```bash
git checkout -b codex/faq-<nn>-<slug>        # from the latest main
# edit scripts/content/faqs/<slug>.json and scripts/content/faq-research.json
python3 scripts/check_faqs.py
python3 scripts/build.py
python3 scripts/check_content.py
# commit scripts/ and the rebuilt docs/ together; open a pull request; never merge to main yourself
```
