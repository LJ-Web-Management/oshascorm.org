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
| Products, sold in seat tiers (10–200, nine go to 500) | `/products/<handle>` | 121 |
| Collections (one empty Shopify collection left out) | `/collections/<handle>`, `/collections/all`, `/collections` | 22 |
| Course library (metaobject pages, formula pricing) | `/pages/courses/<handle>`, `/pages/courses-directory` | 721 |
| Pages | `/pages/about`, `contact`, `faq`, `return-policy`, `terms-of-service` | 5 |
| Policies | `/policies/privacy-policy`, `refund-policy`, `terms-of-service`, `shipping-policy`, `contact-information` | 5 |
| Blog | `/blogs/resources`, 6 articles | 7 |
| Cart, checkout, search | `/cart`, `/checkout`, `/search` | |

URLs, canonicals and the sitemap use Shopify's exact paths (no trailing slash), so existing
links and search rankings carry over when the domain moves. Images and the Poppins font are
copied into `docs/images` and `docs/fonts`; no page loads anything from Shopify.

## Prices

- **Products with an LMS course (116)**: priced the way hazwoper-osha.com's `add_order`
  charges, so card checkout's total is the amount charged. Each LMS course page has a "Bulk
  Buying" box (list price less 1% at 2-10 seats, 2% at 11-20, 3% at 21-50, 5% at 51-100, 7% at
  101-250, 8% at 251-500 for most courses; a few courses differ). `scripts/import/scrape_lms_prices.py`
  copies it into `products[].lms_price`; `product_tiers()` in `build.py` makes each tier
  per-seat price x seats, with list price x seats as the struck-through regular price. A tier
  past the end of a course's table is left out (OSHA 10-Hour Construction: 150 and 200 seats).
  Re-run the scraper when LMS prices change. Since 5 Dec 2026, replacing the Shopify prices
  (which capped every course at $12,000 for 200 seats).
- **Products without an LMS course (5, listed below)**: the Shopify variant price
  (`products[].variants`, `price` and `compare_at`); these go by order request.
- **Course library**: computed from each course's `base_price` with the formula the Shopify
  library page ran (`library_tiers()` in `scripts/build.py`): a 10-seat starting discount by price band,
  then a straight line down to the 200-seat subtotal, capped at $12,000. The per-seat price is
  rounded to the cent and the tier total is per-seat × seats, so the total shown is exactly the
  amount charged. (Shopify displayed the unrounded subtotal, a few cents off on some tiers.)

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

`checkoutMode` in `scripts/assets/config.js` picks the mode:

- `'request'`: checkout writes the full order (courses, seat tiers, prices,
  LMS course ids, SKUs, SCORM version, LMS, contact) into an email to info@oshascorm.org. Nothing
  is charged; the team invoices and sends the SCORM ZIP. This needs no backend change.
- `'card'` (**the setting since 5 Dec 2026**): the flow above. Carts containing a course
  without an LMS id (every library course, and five products, below) still go by request.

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

`products[].lms_id` comes from each Shopify product's "Click here if you require less than 10
seats" link to `hazwoper-osha.com/online-courses/<slug>` (the course record in that page). 116 of
121 products are mapped. Not mapped:

- `osha-respiratory-protection-safety-training`: Shopify linked it to LMS 222, OSHA Fire Safety
- `osha-driving-safety-training`: Shopify linked it to LMS 248, OSHA Forklift Safety
- `osha-ladder-safety-training`, `osha-competent-person-for-fall-protection-training-refresher`,
  `dot-hazmat-carrier-requirements-vessel`: no link on Shopify

The 721 library courses have no LMS ids (Shopify sold them by name through a separate Vercel
checkout service); 82 of them have a public course page on hazwoper-osha.com. Add `lms_id` to a
product in `catalog.json` to make it card-eligible.

## Re-importing from Shopify

Extra scrapers in `scripts/import/` fill what products.json lacks: `scrape_reviews.py`
(per-product review carousels and ratings), `scrape_collections.py` (collection landing
sections), `scrape_faq.py` (the grouped `/pages/faq` accordions → `faq_groups`) and
`scrape_card_images.py` (thumbnails for the 33 products whose only Shopify media is a video).
Run `scripts/fetch_images.py` after any of them.

While the Shopify store is live, `import/extract.py` and `import/map_lms.py` rebuild
`catalog.json` from a scrape (products.json, collections, pages, and the product, library, blog
and policy pages). Shopify answers bot checks to fast or browser-like requests: fetch with a
plain `curl/8.4` user agent, about one request a second, and re-fetch any page whose body says
"Verifying your connection". After the store closes, `catalog.json` is the source of truth.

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
