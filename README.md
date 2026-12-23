# oshascorm.org (the OSHASCORM.ORG store, rebuilt off Shopify)

`docs/` is a static copy of the oshascorm.org Shopify store (theme `scorm-online.myshopify.com`),
generated from `scripts/catalog.json` by `scripts/build.py`. GitHub Pages publishes `docs/` from
the `main` branch, so a push to `main` is a deploy (live a minute or two later):

- **now**: https://lj-web-management.github.io/oshascorm.org/ (a preview: every page says
  `noindex` and its canonical points at oshascorm.org, so search engines keep the Shopify listings)
- **after the DNS move** (below): https://oshascorm.org

```bash
python3 scripts/build.py          # regenerate every page in docs/ (about 1 second), then commit docs/
python3 scripts/fetch_images.py   # only after adding images that are still on Shopify's CDN
```

Edit `scripts/` (catalog, assets, build), never `docs/` by hand: the build rewrites it. Commit
the rebuilt `docs/` with the change; Pages serves exactly what is committed.

## What is in it

| Shopify | Here | Count |
|---|---|---|
| Products, sold in seat tiers (10–200, some to 500) | `/products/<handle>` | 121 (1 coming soon) |
| Collections (one empty Shopify collection left out) | `/collections/<handle>`, `/collections/all`, `/collections` | 22 |
| Course library (metaobject pages) | `/pages/courses/<handle>`, `/pages/courses-directory` | 721 (70 coming soon) |
| Pages | `/pages/about`, `contact`, `faq`, `return-policy`, `terms-of-service` | 5 |
| Policies | `/policies/privacy-policy`, `refund-policy`, `terms-of-service`, `shipping-policy`, `contact-information` | 5 |
| Blog | `/blogs/resources`, 56 articles | 57 |
| (new, not on Shopify) | `/blog`, `/blog/<slug>`, see "Blog" below | |
| Cart, checkout, search | `/cart`, `/checkout`, `/search` | |

**FAQs**: `/pages/faq` and one page per category at `/pages/faq/<slug>`, from
`scripts/content/faqs/*.json` (see [`scripts/content/faqs/README.md`](scripts/content/faqs/README.md)).
Check the content with `python3 scripts/check_faqs.py` before building. The 27 Shopify FAQ
questions now live there; `catalog.json` no longer has `faq_groups`.

The resource library includes 50 original guides on LMS uploads, SCORM authoring,
troubleshooting, reporting, and safety-training administration. Their source files are
`scripts/content/articles/*.json`; the six imported articles remain in `catalog.json`.
See [`scripts/content/README.md`](scripts/content/README.md) for editing and search-research
notes. Rebuild with `python3 scripts/build.py` and validate with
`python3 scripts/check_content.py`. The build includes guides in local search and the sitemap,
and copies the blank training-matrix CSV to `/downloads/safety-training-matrix.csv`.

Courses with no LMS course (1 product and 70 library courses) are shown as "Coming soon": a page,
directory card, search entry and sitemap URL, but no price or cart (see "Coming soon" below).

URLs, canonicals and the sitemap use Shopify's exact paths (no trailing slash), so existing
links and search rankings carry over when the domain moves. Images and the Poppins font are
copied into `docs/images` and `docs/fonts` (Poppins for headings, Assistant for body text); no page loads anything from Shopify or Google.

## Blog

`/blog` is separate from the guide library at `/blogs/resources`. To publish, push a `.docx`, a
`.txt`, or a `.zip` (one document plus one featured image) to `blog/uploads/` on `main`. The first
line of the document is the title. `.github/workflows/blog-publish.yml` then converts it, rebuilds
`docs/`, commits both and starts the Pages build. The zip is deleted after converting; a `.docx` or
`.txt` moves to `blog/uploads/processed/`.

By hand: `cd blog && npm ci && node scripts/convert.js && cd .. && python3 scripts/build.py`.

- `blog/scripts/convert.js` writes one file per post, `scripts/content/blog/<slug>.json`, and its
  images in `docs/images/blog/`. Edit that JSON (or delete it) and rebuild to change a post.
- `build_blog()` in `scripts/build.py` draws the pages and adds posts to site search and the
  sitemap. The blog has `noindex` and stays out of the sitemap until its first post.

### Tables and charts in posts

Type a block like this in the .docx or .txt, each part on its own line. It is the same on all our
sites:

```
[bar chart: Median pay by trade]
Trade | Median pay
Electrician | $62,350
Plumber | $61,550
Highlight: Electrician
Note: Full-time workers only.
Source: BLS, May 2025
[/chart]
```

| First line | Best for |
|---|---|
| `[table: Title]` | Exact values, or text in cells. Close it with `[/table]` |
| `[bar chart: Title]` | Comparing items, long names |
| `[column chart: Title]` | A few short categories, such as quarters |
| `[stacked chart: Title]` | Totals made of parts |
| `[line chart: Title]` | Change over time |
| `[donut chart: Title]` | Shares of one whole, 6 parts or fewer |

- The first row holds the column names and the first column the labels. Every other column is a
  data series (6 at most). Separate cells with `|`; rows pasted from a spreadsheet work too.
- Chart cells hold one number each: `$62,350`, `9%`, `1.2M`, `40 hours`. Use `N/A` for missing
  data, and do not mix units in one chart.
- `Highlight:`, `Note:` and `Source:` are optional.
- A chart that cannot be drawn (a cell says `5-7 days`) is published as a table, and the
  workflow log says why.
- Word tables take the site's look automatically. One can also go between the opening and closing
  lines in place of typed rows.

**For an automated blog-writing prompt**, add:

> Tables and charts are optional. Use at most two per post, only where they help the reader, and
> only with real numbers from a source cited in the post. Never estimate or invent a value. Name
> the source on the `Source:` line.

`scripts/figures.cjs` turns the blocks into plain HTML and SVG when the post is converted, and
`scripts/assets/figures.css` styles them; only posts with a table or chart load it. Keep
`figures.cjs` and the shared rules in `figures.css` identical to our other sites: only the theme
block at the top of `figures.css` is this site's own. To change a published chart, run
`node scripts/figures.cjs my-chart.txt` and swap the `<figure class="fig">` in the post's JSON.

## Prices

Every published course is priced exactly as hazwoper-osha.com's `add_order` charges it, so
card checkout's total is the amount charged. Each LMS course page has a "Bulk Buying" box: list
price less 1% at 2-10 seats, 2% at 11-20, 3% at 21-50, 5% at 51-100, 7% at 101-250, 8% at
251-500 for most courses (a few courses differ). `scripts/import/scrape_lms_prices.py` copies the
list price and that table into each course's `lms_price`; `lms_tiers()` in `build.py` makes
every seat tier per-seat price x seats, with list price x seats as the struck-through regular
price. A seat tier past the end of a course's table is left out (OSHA 10-Hour Construction:
150 and 200 seats). Re-run the scraper when LMS prices change, then rebuild.

**Course lengths** come from the same LMS record (`course_hours` in the scraper): a run sets
`duration_hours` and corrects the old length in the course's own description. Micro-modules and courses
the LMS lists at 0 hours keep the catalogue's length.

The Shopify prices (`products[].variants[].price`, which capped every course at $12,000 for 200
seats) and library `base_price` stay in `catalog.json` for reference; nothing uses them.

## Checkout: how it connects to hazwoper-osha.com

The card flow is the one datacentertraining.us and eldttraining.us use, changed for SCORM
packages (`scripts/assets/checkout.js`):

1. Stripe `createPaymentMethod` (card element, live publishable key in `scripts/assets/config.js`)
2. `POST https://hazwoper-osha.com/api/add_new_user` → JWT (`token`, or `checkout_token` for an
   existing email) and the user id
3. `POST /api/add_order` with `Authorization: Bearer <jwt>`. For SCORM it adds
   `order_type: "scorm"`, `delivery_format: "scorm"`, `scorm_version`, `lms_platform`,
   `order_notes`, `expected_total`, and per course `seat_tier`, `unit_price`, `line_total`, `sku`;
   `course_id` is the LMS course id and `quantity` the seat count.
4. Before confirming, checkout retrieves the PaymentIntent from the returned `clientSecret`
   and requires its amount to equal the total shown. If it differs, nothing is charged and the
   buyer can send the order as a request instead (the email notes the LMS order id and the amount
   the API asked for).

**Purchase orders.** In card mode the Payment step offers *Credit or debit card* or *Purchase
order*. A PO order is hazwoper-osha.com's own "Pay by Purchase Order" flow: the same
`add_new_user`, then `add_order` with `payment_method: "cod"` and `po_number` (at least 5
letters, digits or spaces, the rule hazwoper-osha.com's checkout applies), no Stripe step and no
amount guard (nothing is charged). `order_notes` starts with `PURCHASE ORDER <number> (invoice,
NET 30)`. The LMS records a pending order for the team to verify and invoice; the PO terms shown
at checkout are hazwoper-osha.com's (verified companies, NET 30, possible convenience fee). If the
API refuses the order, the buyer can send it as a request email with the PO number in it.
`node scripts/test_lms_order.js ... --po <number>` prints (or, with `--send`, places) the same
request. A live PO order has not been placed yet.

Each course's buy box has a Subscription / One-time purchase switch. Only subscriptions have a price,
a cart and card or PO checkout. **A one-time purchase is by quote**, as on the Shopify store: the
panel's button opens the same Typeform popup the store's "A One-time Purchase" button did
(`TF_ONCE`, "Bundle/one time SCORM"). From 12 to 23 Dec 2026 the rebuild sold one-time purchases by card at
the 100-seat subscription price, a figure that came from no price list; that is removed, and
one-time lines saved in a browser's cart then are dropped. Card checkout for one-time purchases is wanted
back once there is a real price: staging.hazwoper-osha.com was checked on 23 Dec 2026 and has none (its
"SCORM Package: View Pricing" button opens the Shopify product's yearly seat options).

**Every order is a SCORM package order.** Every `add_order` carries `order_type: "scorm"` and
`delivery_format: "scorm"` for the order and for each course. The notes start with
`SCORM PACKAGE ORDER (<version>): deliver every course below as a SCORM package (ZIP) ... not as online
course seats`, then one line per course naming its purchase type and "SCORM package". They go in both
`order_notes` and `customer_notes` (the notes field hazwoper-osha.com's own checkout sends), so the
team sees them even if the API drops the custom fields. Each course's `users` is `[]`: nobody is
enrolled in the online course (hazwoper-osha.com's checkout sends `[]` when the buyer takes no seat).
hazwoper-osha.com has no separate SCORM product in its API; its own SCORM page sells by quote.

**Bundles**: `/pages/bundles` (nav "Bundles", footer, every buy box, cart and home page link to it)
lists the 26 ready-made packs in `scripts/content/bundles.json` (name, audience, summary, courses by
library handle; from the catalogue sheet's "Bundle Contents" tab), grouped by industry, above the
"Bundle Form - New Site" Typeform (`TF_BUNDLE_LIVE` in `build.py`). Each pack's `prices` are the sheet's
"B2B Bundles & Seat Tiers" prices per seat, paid once, for 1-24, 25-50, 51-100, 101-200, 201-350, 351-500
and 501-1,000 seats; 1,001+ is by quote. Bundles are ordered through the form, not the cart: the LMS
charges list price per course, so card checkout would refuse the bundle price.

**Coming soon**: catalogue courses with no LMS course (68 library courses, 1 product) have a page,
a directory card and a search entry with a "Coming soon" tag and a button that opens the bundle form (`TF_BUNDLE`), and no price or
cart. Give one an LMS link (below) and it goes on sale at the next build.

`checkoutMode` in `scripts/assets/config.js` picks the mode:

- `'request'`: checkout writes the full order (courses, seat tiers, prices,
  LMS course ids, SKUs, SCORM version, LMS, contact) into an email to info@oshascorm.org. Nothing
  is charged; the team invoices and sends the SCORM ZIP. This needs no backend change.
- `'card'` (**the setting since 5 Dec 2026**): the flow above, for every published course
  (all have an LMS course id). A cart with anything else would go by request.

To check what `add_order` does with an order (accepts it, the amount it charges), run a dry
run, then, only when needed, one live test order. The open question is delivery: whether
hazwoper-osha.com sends the SCORM package download link for an `order_type: "scorm"` order.

```bash
node scripts/test_lms_order.js --item norm-worker-safety-training --seats 25 --email you+test@example.com          # prints the requests
node scripts/test_lms_order.js --item norm-worker-safety-training --seats 25 --email you+test@example.com --send   # live: creates a user + pending order, no charge
```

With `--send` the script also reads the returned PaymentIntent (publishable key + client
secret, read-only, as checkout does) and says whether its amount matches. Tokens and client
secrets are never printed.

**Live test, 5 Dec 2026** (NORM Worker Safety, 25 seats, `oshascorm-api-test@example.com`):
`add_new_user` returned `checkout_token` (the JWT) and user 32111; `add_order` with the Bearer
token accepted `order_type: "scorm"` and created LMS order **84847**; but the PaymentIntent asks
**$4,364.75** (LMS price $174.59 × 25) instead of the **$4,274.76** seat-tier total. So (a) works
and (b) does not yet: the API ignores `unit_price` / `line_total` / `expected_total`. The site
was then switched to LMS pricing (see Prices), which makes that order $4,364.75 on the page as
well, and card mode was turned on. Order 84847 is a test (pending, never charged) and can be
deleted in the LMS admin.

Four courses show a different `online_demand_price` in their LMS record than the list price
their bulk table is built from (HIPAA General Awareness, OSHA 10-Hour Construction, CDL ELDT
Class A, OSHA 40-Hour HAZWOPER). The test order used a course where they are equal; if
`add_order` charges those four from `online_demand_price`, the amount guard stops the payment
and offers the order as a request.

## LMS course ids

`scripts/import/scrape_lms_prices.py` reads every course page in the LMS sitemap (plus each
product's own LMS link), saves them to `scripts/import/lms_courses.json`, and links each product
and library course to one, strictly, in this order: a hand-checked entry in the script's
`LINKS` (names worded differently, Cal/OSHA `calosha-` slugs, and two products Shopify linked to
the wrong LMS course), the same page slug, the product's LMS link (when its course id matches),
or the same course name. The same slug wins over Shopify's link because Shopify sent Cal/OSHA
Spill Prevention to the federal OSHA course. It prints near-miss names without linking them.
`--cached` re-links from the saved index without re-reading the LMS.

Published courses use the LMS course name (`lms_name`) everywhere: card, page heading, browser
title, breadcrumb, cart, checkout, search, structured data, and A–Z sorting. Where a course's own
description names it under an old name (its Shopify title, or the old title of the product or
library entry that shares its LMS course), the build swaps in the LMS name, treating spaces
and dashes alike and without doubling a suffix the text already has. Shopify's `title` and
`seo_title` stay in `catalog.json` but are not shown. Mentions of other courses, and customer
reviews, are left as written.

Most library courses are in the LMS under their own handle but are not in its sitemap, so the
script also tries every library handle (`--library`); `--retry` re-reads pages that failed last time.
`LINKS` also holds 107 library courses whose LMS page slug differs, taken from the LMS admin course
export of 12 Dec 2026 (same course name).

Many LMS course pages have a list price but no "Bulk Buying" box. Those are sold at the list price
per seat for any seat count (`"flat": true` in `lms_price`), which is what `add_order` charges; their
buy box drops the "bulk pricing from 2 learners" line. An LMS list price under `MIN_PRICE` ($5) is
treated as a placeholder and not linked.

```bash
python3 -I scripts/import/scrape_lms_prices.py --cached --library --retry   # re-read everything that failed, then link
```

As of 23 Dec 2026: 120 of 121 products and 651 of 721 library courses are linked (most of them at a
flat price). [`scripts/import/UNLINKED.md`](scripts/import/UNLINKED.md) lists the 70 coming-soon library
courses: 13 whose LMS price is a $1.00 placeholder and 57 with no LMS course found. The one coming-soon
product is `osha-competent-person-for-fall-protection-training-refresher` (the LMS has only the
full course, LMS 353). The Spanish 40-Hour HAZWOPER page in the LMS sells the same course (123) as
the English one, so both library entries use it.

## Re-importing from Shopify

Extra scrapers in `scripts/import/` fill what products.json lacks (`scrape_lms_prices.py`,
above, is the price source): `scrape_reviews.py`
(per-product review carousels and ratings), `scrape_collections.py` (collection landing
sections), `scrape_faq.py` (the old grouped `/pages/faq` accordions → `faq_groups`, no longer used: the FAQs are in `scripts/content/faqs/`) and
`scrape_card_images.py` (thumbnails for the 33 products whose only Shopify media is a video).
Run `scripts/fetch_images.py` after any of them.

While the Shopify store is live, `import/extract.py` and `import/map_lms.py` rebuild
`catalog.json` from a scrape (products.json, collections, pages, and the product, library, blog
and policy pages). Shopify answers bot checks to fast or browser-like requests: fetch with a
plain `curl/8.4` user agent, about one request a second, and re-fetch any page whose body says
"Verifying your connection". After the store closes, `catalog.json` is the source of truth.

`catalog.json` has copy fixes that Shopify lacks, so a rebuild from a scrape undoes them. Four
products' Course Objective tabs named another course: Fall Protection, Cadmium Awareness, DOT
Hazmat General Awareness (Packaging & Labeling) and SCBA Awareness. The 8-Hour HAZWOPER
Supervisor description named the refresher. All now name their own course. OSHA Qualified
Person for Scaffolding's Course Objective tab was the Basic Rigging course's (name and
objectives); it now lists the 10 course objectives from its LMS course page (6 Dec 2026).

## Moving the domain (oshascorm.org from Shopify to GitHub Pages)

oshascorm.org's DNS is at Cloudflare (registrar GoDaddy). Today the apex points at Shopify
(`A 23.227.38.72`) and `www` at `shops.myshopify.com`. Do these together, within a few minutes:

1. In `scripts/build.py` set `CUSTOM_DOMAIN = "oshascorm.org"`, run `python3 scripts/build.py`,
   commit and push. The build writes `docs/CNAME`, drops the `/oshascorm.org` path prefix from
   every URL and removes the preview `noindex`. (From this push until DNS changes, the github.io
   address redirects to oshascorm.org, which is still Shopify.)
2. Cloudflare → oshascorm.org → DNS. Replace the apex `A 23.227.38.72` with GitHub Pages'
   addresses, all **DNS only** (grey cloud) so GitHub can issue the HTTPS certificate:

   | Type | Name | Content |
   |---|---|---|
   | A | `@` | `185.199.108.153` |
   | A | `@` | `185.199.109.153` |
   | A | `@` | `185.199.110.153` |
   | A | `@` | `185.199.111.153` |
   | AAAA | `@` | `2606:50c0:8000::153` (and `8001`, `8002`, `8003`) |
   | CNAME | `www` | `lj-web-management.github.io` (replaces `shops.myshopify.com`) |

   Leave the `MX` and `TXT` records alone: they are the domain's email (Cloudflare Email Routing)
   and Google site verification.
3. GitHub → this repo → Settings → Pages: the custom domain shows `oshascorm.org` (from
   `docs/CNAME`). When the DNS check passes and the certificate is issued (minutes to an hour),
   tick **Enforce HTTPS**. Optionally verify the domain under your account's Settings → Pages,
   so no other GitHub account can claim it.
4. Check `https://oshascorm.org/`, a product page, `/collections/all` and `https://www.oshascorm.org/`
   (GitHub redirects `www` to the apex), then remove the domain in Shopify admin and close the store.

Roll back: put the Cloudflare records back to `A @ 23.227.38.72` and `CNAME www
shops.myshopify.com` (Shopify serves again once DNS propagates).

Things to revisit at the switch: the privacy policy and other policy pages are Shopify-generated
text that names Shopify as the store platform, and the contact form and request checkout open the
buyer's email app rather than posting to a server.
