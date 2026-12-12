# Codex task: generate and add the oshascorm.org images

Paste this file into Codex (or point Codex at it in the repo) with the **GitHub plugin** enabled.
It tells Codex how to generate the site's images from `IMAGE_PROMPTS.md`, wire them in and open
pull requests for review. Codex must not merge anything: a merge to `main` is a live deploy.

---

## Instructions for Codex

You are working in the GitHub repository **LJ-Web-Management/oshascorm.org**: a static site
generated from `scripts/` into `docs/`, published by GitHub Pages from `main`. Use the GitHub
plugin for every repository action (reading files, creating branches, committing, opening pull
requests). Use your image generation tool to make the images.

### Rules

1. **Never push to `main` or merge a pull request.** Work on a new branch per batch, named
   `codex/images-<section>-<n>` (for example `codex/images-courses-1`), branched from the
   latest `main`, and open one pull request per batch against `main`.
2. Edit only these paths: `docs/images/courses/`, `docs/images/products/`,
   `docs/images/collections/`, `docs/images/home/`, `scripts/catalog.json`,
   `scripts/images.json`, and the rebuilt `docs/` output. Do not hand-edit other files in
   `docs/`; `scripts/build.py` regenerates them.
3. Use each prompt from `IMAGE_PROMPTS.md` **exactly as written**. Do not add brand names,
   logos, text or real people.
4. Keep batches to **at most 50 images** per pull request so each one can be reviewed.

### Image specifications

| Section in IMAGE_PROMPTS.md | Save as | Size |
|---|---|---|
| Course library pages | `docs/images/courses/<handle>.webp` | 1400x940 |
| Product pages | `docs/images/products/<handle>.webp` | 1400x940 |
| Collection banners | `docs/images/collections/<collection handle>.webp` | 1400x934 |
| Home page: Hero background | `docs/images/home/hero-background.webp` | 2400x1000 |
| Home page: Hero feature image | `docs/images/home/hero-feature.webp` | 1400x1050 |
| Home page: Band background | `docs/images/home/band-background.webp` | 2400x800 |

- `<handle>` is the name in the entry's **File** line (`courses/<handle>.webp` or
  `products/<handle>.webp`). For collections, it is the handle in the `/collections/<handle>` path.
- WebP, quality about 80, each file under 250 KB. Crop to the exact size; do not stretch.
- Skip the other home-page entries (How it works, LMS compatibility, Customization), the
  "Pages and social sharing", "Regulation hubs" and "Resource guides" sections: the site has no
  image slot for them yet, so they need template work first.

### Order of work

1. **Batch 1:** every course and product entry marked **shared** (54 entries; split into two
   batches of 27).
2. **Batch 2:** the three home-page images listed above, plus all 23 collection banners.
3. **Batches 3 and later:** the remaining course library entries, in the order they appear in
   `IMAGE_PROMPTS.md` (by category), then the product pages, 50 per batch.

### Steps for each batch

1. Create the branch from the latest `main` with the GitHub plugin.
2. For each entry in the batch: generate the image from its prompt, then look at the result and
   regenerate if any of these fail:
   - it is photorealistic and clearly shows the course topic;
   - the protective equipment is right for the task and worn correctly (hard hats on heads,
     harnesses tied off, gloves and eye protection where the task needs them);
   - nothing unsafe is shown as normal practice;
   - no readable text, logos, watermarks or distorted hands and faces.
3. Save the files at the paths and sizes above.
4. Wire the images in and rebuild:

   ```bash
   python3 scripts/use_new_images.py --check   # every file must match; fix any "NO MATCH" names
   python3 scripts/use_new_images.py
   python3 scripts/build.py
   python3 scripts/check_content.py
   ```

   `use_new_images.py` points each course, product, collection or home image at its new file
   in `scripts/catalog.json` and `scripts/images.json`. It exits with an error if a file name
   matches nothing. `build.py` must finish without errors and `check_content.py` must print `PASS`.
5. Commit the new images, `scripts/catalog.json`, `scripts/images.json` and the rebuilt `docs/`
   in one commit: `Add generated images: <section>, batch <n>`.
6. Open a pull request against `main` with the GitHub plugin:
   - Title: `Generated images: <section>, batch <n>`
   - Body: the number of images, the list of handles, any prompts that needed several attempts,
     and the output line from `use_new_images.py` (`N changed, 0 unmatched`).
   - Leave it open for review. Do not merge it.
7. Start the next batch from the latest `main` only after the previous pull request has been
   merged by a person, so the batches do not conflict in `scripts/catalog.json`.

### If something goes wrong

- If `use_new_images.py` prints `NO MATCH`, the file name does not match a handle: rename the
  file to the handle in `IMAGE_PROMPTS.md` and run it again.
- If `build.py` fails, do not commit; report the error in the pull request instead.
- If an image cannot be made to pass the checks after three attempts, leave it out of the batch
  and list it in the pull request body.
