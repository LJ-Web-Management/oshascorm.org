# Codex task: 1,000 FAQs in 50-question loops, one page per category

Give this file to Codex with the **GitHub plugin** and **web search** enabled. It runs as 21
loops: Loop 0 builds the FAQ pages, then Loops 1–20 each research and write 50 questions for one
category (20 x 50 = 1,000). Every loop is one pull request. Codex must not merge anything: a merge
to `main` is a live deploy.

---

## Instructions for Codex

You are working in the GitHub repository **LJ-Web-Management/oshascorm.org**: a static site for
SCORM safety-training packages, generated from `scripts/` into `docs/` by `python3 scripts/build.py`
and published by GitHub Pages from `main`. Use the GitHub plugin for every repository action.
Read `README.md` and `scripts/content/README.md` first.

### Rules for every loop

1. **Never push to `main` or merge a pull request.** Branch from the latest `main` as
   `codex/faq-<nn>-<category-slug>` (e.g. `codex/faq-01-hazwoper`), open one pull request per
   loop against `main`, and leave it open for review. Start the next loop only after the previous
   pull request is merged.
2. Edit `scripts/` only (and commit the rebuilt `docs/`). Never hand-edit `docs/`.
3. **Questions must be ones people actually search.** Research before writing (see "Research").
   Do not invent questions to fill a quota; if a category runs short of real questions, stop at
   the real ones and say so in the pull request.
4. **Accuracy over volume.** Every factual or regulatory claim must be traceable to a primary
   source listed in the question's `sources`. If you cannot verify something, leave it out.
5. Each loop must pass `python3 scripts/build.py`, `python3 scripts/check_faqs.py` and
   `python3 scripts/check_content.py` before you commit.

---

## Loop 0: build the FAQ system (no new questions yet)

Branch `codex/faq-00-setup`. Build the following, keeping the site's existing look (reuse the
classes and helpers in `scripts/build.py`: `page()`, `breadcrumbs()`, `breadcrumb_ld()`,
`faq_ld()`, `product_card()`, `esc()`, `icon()`, and the `.faq` styles in `scripts/assets/site.css`).

### Content files

One JSON file per category in `scripts/content/faqs/<category-slug>.json`:

```json
{
  "slug": "hazwoper",
  "title": "HAZWOPER Training FAQs",
  "h1": "HAZWOPER Training: Frequently Asked Questions",
  "seo_title": "HAZWOPER Training FAQs: 40-Hour, 24-Hour, 8-Hour Refresher | OSHASCORM",
  "description": "Answers to the most-searched HAZWOPER questions: who needs 40 vs 24 hours, refresher deadlines, online training and certificates. Under 160 characters.",
  "intro": "<p>Two or three sentences on who this page is for.</p>",
  "collections": ["hazwoper-training-29-cfr-1910-120"],
  "guides": ["hazwoper-24-vs-40-vs-8-hour"],
  "hub": "hazwoper-training-requirements",
  "updated": "2026-12-12",
  "sections": [
    {
      "heading": "Who needs HAZWOPER training",
      "faqs": [
        {
          "id": "who-needs-40-hour-hazwoper-training",
          "q": "Who needs 40-hour HAZWOPER training?",
          "answer": "<p>Direct answer in the first sentence, 40–60 words total for this first paragraph.</p><p>Optional detail.</p>",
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

Field rules: `id` is a unique kebab-case slug of the question across **all** files (it becomes
the URL anchor). `courses` are catalog keys of **published** courses only: `p:<product handle>` or
`l:<library handle>` where the item has `lms_price` in `scripts/catalog.json`. `collections`,
`guides` and `hub` must exist (collections in `catalog.json`, guides in
`scripts/content/articles/`, hubs in `scripts/hubs.py`). `related` lists ids of other questions.

### Pages (in `scripts/build.py`)

- **`/pages/faq`**: the FAQ hub. H1 "Frequently Asked Questions", a short intro, a search box that
  filters questions client-side, and a card per category (title, question count, its three
  most important questions as links). Keep the 27 existing questions in `catalog.json`
  `faq_groups`: move them into the matching new category files (SCORM basics, LMS upload,
  buying and licensing, certificates) and count them toward those categories' 50.
- **`/pages/faq/<slug>`**: one page per category, with:
  - breadcrumbs: Home › FAQs › <category>, plus `BreadcrumbList` JSON-LD;
  - H1, intro, "Last updated" date and an on-page table of contents of section headings;
  - each section as an `<h2>`; each question as an `<h3 id="<id>">` with its answer **visible
    in the HTML** (not loaded by script, so search engines and AI crawlers can read it). A
    collapsible `<details>` is fine only if the answer text is in the page source;
  - under each answer: its sources as links, links to its `courses` (course name and "from $X/seat"),
    and its `related` questions as anchor links;
  - after the questions: course cards for the category's `collections`, and links to its
    `guides` and `hub`;
  - `FAQPage` JSON-LD containing every question and its plain-text answer, plus `BreadcrumbList`.
- Add every FAQ page to the sitemap, and every question to the site search index
  (`build_data_assets`) with its anchor URL (`/pages/faq/<slug>#<id>`) and type "FAQ".
- On each course page, show up to 5 FAQ questions whose `courses` include that course, linking
  to their anchors (a "Common questions" block below the tabs).
- Keep `/pages/faq` in the header and footer navigation. Respect the preview rules in the README:
  do not remove `noindex` or change `CUSTOM_DOMAIN`.

### Checker: `scripts/check_faqs.py`

Fails (exit 1) with a clear message when any of these is true:

- a required field is missing or empty; a `description` is over 160 characters or a
  `seo_title` over 65;
- two questions share an `id`, or two questions anywhere are near-duplicates (normalized text,
  `difflib.SequenceMatcher` ratio of 0.85 or more);
- a question does not end with "?" or is over 120 characters;
- an answer's first paragraph is under 25 or over 70 words, or a whole answer is over 220 words;
- a source URL is not `https://`, or its domain is not on the allowlist: `ecfr.gov`, `osha.gov`,
  `dol.gov`, `epa.gov`, `phmsa.dot.gov`, `transportation.gov`, `fmcsa.dot.gov`, `msha.gov`,
  `dir.ca.gov`, `cdc.gov`, `niosh` pages on `cdc.gov`, `nfpa.org`, `iata.org`, `imo.org`,
  `adlnet.gov`, `iacet.org`, `hhs.gov`, `usace.army.mil`, `federalregister.gov`, plus pages on
  this site (`/pages/...`, `/blogs/resources/...`);
- a `courses`, `collections`, `guides`, `hub` or `related` reference does not exist (or the
  course is not published);
- an answer contains a banned claim: "OSHA approved", "OSHA-approved", "OSHA certified",
  "OSHA-certified", "guarantees compliance", "100% compliant", "government approved", or a
  price, delivery time or guarantee that is not in `README.md`, `scripts/assets/config.js` or
  the course data;
- `scripts/content/faq-research.json` lacks an entry for a question.

It prints a summary: categories, questions per category, total.

Also write `scripts/content/faqs/README.md` (how to add a question, the rules above, how to run
the checks). Loop 0's pull request contains the build changes, the checker, the README and the
migrated 27 questions. Include before/after screenshots of `/pages/faq` and one category page.

---

## Loops 1–20: 50 questions per loop, one category each

| Loop | Slug | Category | Link it to |
|---|---|---|---|
| 1 | `hazwoper` | HAZWOPER (40-hour, 24-hour, 8-hour refresher, supervisor, first responder) | HAZWOPER collection, hub `hazwoper-training-requirements` |
| 2 | `osha-10-30-hour` | OSHA 10 and 30 Hour Outreach (DOL cards, who needs them, state mandates) | OSHA 10 & 30 collection |
| 3 | `dot-hazmat` | DOT hazmat employee training (49 CFR 172.704, function-specific, recurrence) | hazmat collection, hub `dot-hazmat-training-requirements` |
| 4 | `dangerous-goods-shipping` | IATA, IMDG and lithium battery shipping | lithium battery collection |
| 5 | `nfpa-70e-electrical` | NFPA 70E, arc flash, qualified persons, electrical safety | NFPA 70E collection, hub `nfpa-70e-training-requirements` |
| 6 | `rcra-hazardous-waste` | RCRA and EPA hazardous waste (generators, manifests, TSDF, annual review) | RCRA collection |
| 7 | `confined-space` | Permit-required confined spaces (general industry and construction) | confined space collection |
| 8 | `fall-protection` | Fall protection, scaffolds and ladders | related courses |
| 9 | `powered-equipment` | Forklifts, aerial lifts, cranes and rigging | related courses |
| 10 | `hazcom-chemical-exposure` | HazCom/GHS, SDS, chemical exposure, respiratory protection, H2S | HazCom and H2S collections |
| 11 | `cal-osha-state-plans` | Cal/OSHA and other state-plan requirements (IIPP, heat illness, SB 553) | Cal/OSHA courses |
| 12 | `construction-safety` | Construction: competent person, excavation, silica, Focus Four, EM 385-1-1 | construction and EM 385 collections |
| 13 | `general-industry-safety` | General industry: LOTO, machine guarding, PPE, recordkeeping (300 logs) | general safety collection |
| 14 | `healthcare-bloodborne` | Healthcare safety, bloodborne pathogens, HIPAA awareness | healthcare collection |
| 15 | `cdl-eldt-driver-training` | CDL Entry-Level Driver Training (ELDT) and driver safety | ELDT collection |
| 16 | `msha-mining` | MSHA Part 46 and Part 48 training | MSHA courses |
| 17 | `scorm-basics` | SCORM basics: what it is, 1.2 vs 2004, xAPI and cmi5, packages | guides `what-is-scorm`, `scorm-1-2-vs-scorm-2004` |
| 18 | `lms-upload-troubleshooting` | Uploading SCORM to an LMS, tracking, completion and troubleshooting | the LMS upload guides |
| 19 | `buying-licensing` | Buying from OSHASCORM: seats, pricing, subscription vs one-time, delivery, white-label, customization, refunds | cart, checkout, about, refund policy |
| 20 | `online-training-certificates` | Is online safety training accepted, certificates, IACET, recordkeeping, refresher tracking | related guides |

Organize each category's 50 questions into 4–7 sections (for example "Who needs it", "Hours and
content", "Refreshers and deadlines", "Online training and certificates", "Employer
responsibilities", "Costs and buying").

### Research (for every question)

1. Collect real search phrasing from: Google autocomplete and "People also ask" for the category's
   core terms (e.g. "hazwoper training", "hazwoper refresher", "40 hour hazwoper"), Bing
   autocomplete, related searches, Reddit and safety forums (r/OSHA, r/safety, r/Truckers,
   r/elearning), Quora, OSHA letters of interpretation and FAQs on osha.gov, agency FAQ pages, and
   the seeds already in `scripts/content/keyword-research.json`.
2. Prefer questions a buyer or safety manager asks before training: who needs it, how many hours,
   how often, does online count, what a certificate must show, what it costs, how to deliver it
   in an LMS.
3. Keep the searcher's wording in the question (natural, conversational), one intent per
   question, and no near-duplicates of questions in other categories: link to them with
   `related` instead.
4. Record each question in `scripts/content/faq-research.json` under its id:
   `{"seed": "...", "found_in": ["google-autocomplete", "people-also-ask", "reddit:r/OSHA", "osha-interpretation"], "checked": "YYYY-MM-DD"}`.
   Do not invent search-volume numbers.

### Writing each answer

- **First paragraph answers the question directly in 40–60 words** (this is what search
  snippets and AI assistants quote). Start with the answer, not a restatement of the question.
- Then, if needed, up to 160 more words: the rule, exceptions, and what an employer should do.
- Cite the exact regulation section (e.g. "29 CFR 1910.120(e)(8)") and link it in `sources`.
  At least one primary source per regulatory answer.
- Plain US English, second person ("you"), short sentences. No marketing fluff, no keyword
  stuffing, no "As an AI".
- Never say a course is "OSHA approved" or "OSHA certified": OSHA does not approve or certify
  training courses (OSHA Outreach cards come only from authorized trainers). Say what the course
  is designed to meet, e.g. "covers the training topics in 29 CFR 1910.120(e)".
- Do not give legal advice; where rules depend on a site's specifics, say so and point to the
  employer's own hazard assessment or the regulation.
- Company facts (prices, delivery within 24 hours, guarantees, accreditation, SCORM versions,
  languages) only as stated in `README.md`, `scripts/assets/config.js` and the course data.
- Link 1–3 relevant **published** courses in `courses` where a course genuinely answers the need.

### Steps for each loop

1. Branch from the latest `main`.
2. Research and draft 50 questions for the loop's category, in sections.
3. Fact-check every answer against its sources; remove anything you cannot verify.
4. Add them to `scripts/content/faqs/<slug>.json` and their research entries to
   `scripts/content/faq-research.json`.
5. Run:

   ```bash
   python3 scripts/check_faqs.py
   python3 scripts/build.py
   python3 scripts/check_content.py
   ```

6. Commit the content and the rebuilt `docs/` with the message
   `FAQs: <category> (loop <n>, 50 questions)`.
7. Open a pull request titled `FAQs loop <n>: <category>` whose body lists: the section headings,
   the 50 questions, how many came from each research source, any question you dropped because it
   could not be verified, and the checker's summary line. Leave it open for review.

### Done when

20 category pages exist under `/pages/faq/<slug>`, each with 50 researched questions (or fewer,
with the reason stated in its pull request), the `/pages/faq` hub links to all of them,
`check_faqs.py` reports 1,000 questions with no errors, and every pull request has been reviewed
and merged by a person.
