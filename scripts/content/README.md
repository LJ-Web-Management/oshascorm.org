# Resource articles

`articles/*.json` contains 50 original guides added on December 6, 2026. Each file is
the maintained source for one page under `/blogs/resources/<handle>`; the existing
six imported articles remain in `../catalog.json`.

Edit the article JSON, run `python3 scripts/build.py`, then run
`python3 scripts/check_content.py`. Commit the source and rebuilt `docs/` together.
No dependencies are required. The build rejects duplicate handles and missing related
articles. Keep the published date; update `date_modified` after substantive revisions.

Each guide has a distinct search intent, title, description, original body, primary
reference links, category, and related guides. The build adds section navigation,
article structured data, social metadata, sitemap entries, and local search entries.
The training matrix CSV is copied to `docs/downloads/` during the build.

## Search research

`keyword-research.json` records the editorial target for each guide and the public
autocomplete seeds collected during research. Suggestions provide evidence of related
search phrasing; they are not monthly search volume, a ranking guarantee, or proof of
an exact query's frequency. Some specialist platform and administration guides are
supported by public search results and vendor documentation rather than an exact
autocomplete suggestion. The article source links identify those primary references.
No keyword-volume numbers were invented.

The library prioritizes upload, creation, troubleshooting, tracking, and purchasing
tasks. It extends the existing SCORM overview and version-comparison articles without
creating another page for either of those same broad intents.

## Deployment and indexing

The repository publishes `docs/` from `main` through GitHub Pages. The existing
`CUSTOM_DOMAIN = ""` configuration is a preview: links use `/oshascorm.org`, every
page has `noindex`, and canonicals point to `https://oshascorm.org`.

On December 6, the custom domain still served Shopify. This change keeps the planned
domain migration intact. The new articles become eligible for indexing on the custom
domain after that migration and the production rebuild documented in the root README.
Do not remove `noindex` from the preview or add `CNAME` independently of that move.

To validate the production configuration without changing the deployed preview,
build into a separate temporary directory with `CUSTOM_DOMAIN = "oshascorm.org"`,
`BASE = ""`, and `PREVIEW = False`, then run the checker with
`--site <directory> --base '' --production`. The checker follows site navigation, so
copy the unchanged image, font, and video folders into that temporary directory too.
