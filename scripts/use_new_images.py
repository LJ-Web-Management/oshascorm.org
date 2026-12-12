#!/usr/bin/env python3
"""Point the site at newly generated images dropped into docs/images/<folder>/.

    python3 scripts/use_new_images.py          # wire every new image, then run build.py yourself
    python3 scripts/use_new_images.py --check  # only report what would change

Folders and file names (WebP, named exactly as IMAGE_PROMPTS.md says):
  docs/images/courses/<library handle>.webp      -> catalog.json library[].image
  docs/images/products/<product handle>.webp     -> catalog.json products[].images[0]
  docs/images/collections/<collection handle>.webp -> catalog.json collections[].image
  docs/images/home/<name>.webp                   -> a fixed home-page image (HOME below)

A catalog image is a key in images.json (URL -> /images/<file>); build.py looks every image up
there. This script sets the item's image key to its new local path and maps that path to itself,
so items that shared one picture each get their own and nothing else changes.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
IMG_DIR = os.path.join(ROOT, "docs", "images")
CATALOG = os.path.join(HERE, "catalog.json")
MAP = os.path.join(HERE, "images.json")

# docs/images/home/<name>.webp replaces this fixed home-page image (keys as in build.py).
HOME = {
    "hero-background": "https://oshascorm.org/cdn/shop/files/AdobeStock_867181340_copy.webp?v=1779201340",
    "hero-feature": "https://oshascorm.org/cdn/shop/files/safety_scorm_d24e94bd-7610-4bf9-8c33-40e88916285f_1.webp?v=1749627612",
    "band-background": "https://oshascorm.org/cdn/shop/files/AdobeStock_924889218_copy.jpg?v=1737952306",
}


def files(folder):
    d = os.path.join(IMG_DIR, folder)
    if not os.path.isdir(d):
        return {}
    return {f[:-5]: "/images/%s/%s" % (folder, f) for f in sorted(os.listdir(d)) if f.endswith(".webp")}


def main():
    check = "--check" in sys.argv
    cat = json.load(open(CATALOG, encoding="utf-8"))
    images = json.load(open(MAP, encoding="utf-8"))
    changed, unknown = [], []

    def use(kind, handle, path, get, put):
        if get() != path:
            changed.append("%s %s" % (kind, handle))
            put(path)
        images[path] = path

    for kind, items, folder in (("library", cat["library"], "courses"), ("product", cat["products"], "products"),
                                ("collection", cat["collections"], "collections")):
        by = {x["handle"]: x for x in items}
        for handle, path in files(folder).items():
            x = by.get(handle)
            if not x:
                unknown.append("%s/%s.webp" % (folder, handle))
            elif kind == "product":
                use(kind, handle, path, lambda: x["images"][0] if x["images"] else None,
                    lambda p: x["images"].insert(0, p) if not x["images"] else x["images"].__setitem__(0, p))
            else:
                use(kind, handle, path, lambda: x.get("image"), lambda p: x.__setitem__("image", p))
    for name, path in files("home").items():
        if name not in HOME:
            unknown.append("home/%s.webp" % name)
        elif images.get(HOME[name]) != path:
            changed.append("home %s" % name)
            images[HOME[name]] = path

    for line in changed:
        print("uses new image:", line)
    for f in unknown:
        print("NO MATCH (check the file name):", f)
    print("%d changed, %d unmatched" % (len(changed), len(unknown)))
    if not check and changed:
        with open(CATALOG, "w", encoding="utf-8") as f:
            json.dump(cat, f, ensure_ascii=False, indent=1)
        with open(MAP, "w", encoding="utf-8") as f:
            json.dump(images, f, indent=1, sort_keys=True)
    sys.exit(1 if unknown else 0)


if __name__ == "__main__":
    main()
