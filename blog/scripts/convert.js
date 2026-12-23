// Turns the documents in blog/uploads/ into blog posts:
//   scripts/content/blog/<slug>.json (text) and docs/images/blog/<slug>* (images).
// Run "python3 scripts/build.py" afterwards to draw the pages. See "Blog" in README.md.
const fs = require("fs");
const path = require("path");
const mammoth = require("mammoth");
const AdmZip = require("adm-zip");
const sharp = require("sharp");
const { replaceFigures } = require("../../scripts/figures.cjs");

const ROOT = path.join(__dirname, "..", "..");
const UPLOADS_DIR = path.join(ROOT, "blog", "uploads");
const PROCESSED_DIR = path.join(UPLOADS_DIR, "processed");
// One JSON file per post, read by scripts/build.py, which draws the pages.
const POSTS_DIR = path.join(ROOT, "scripts", "content", "blog");
// The build keeps docs/images, so the converter writes post images there.
const IMAGES_DIR = path.join(ROOT, "docs", "images", "blog");
const IMAGES_URL = "/images/blog/";

const SUPPORTED_EXTENSIONS = [".docx", ".txt", ".zip"];
const DOC_EXTENSIONS = [".docx", ".txt"];
const IMAGE_EXTENSIONS = [".jpg", ".jpeg", ".png", ".webp", ".gif"];

// ---------------------------------------------------------------------------
// "Styled text" detection.
//
// Many AI-generated / social-style posts fake bold and headings using the
// Unicode Mathematical Alphanumeric Symbols block (e.g. "𝐎𝐩𝐞𝐧𝐀𝐈") instead of
// real formatting, use a line of box-drawing characters ("━━━━") as a section
// divider, "•" for bullets, and a "Sources" section listing a name followed
// by its URL on the next line. This parser recognises that shape (from a
// .docx OR a plain .txt) and turns it into real HTML headings/lists/links.
// ---------------------------------------------------------------------------

function isStyledChar(ch) {
  const cp = ch.codePointAt(0);
  return cp >= 0x1d400 && cp <= 0x1d7ff;
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function decodeEntities(str) {
  return String(str)
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'");
}

// Normalizes styled Unicode text back to plain characters, wrapping runs
// that were styled in <strong> so the "boldness" survives as real HTML.
function normalizeAndMarkBold(text) {
  const chars = Array.from(text);
  let html = "";
  let i = 0;
  while (i < chars.length) {
    const bold = isStyledChar(chars[i]);
    let j = i;
    while (j < chars.length && isStyledChar(chars[j]) === bold) j++;
    const run = chars.slice(i, j).join("").normalize("NFKC");
    const escaped = escapeHtml(run);
    html += bold ? "<strong>" + escaped + "</strong>" : escaped;
    i = j;
  }
  return html;
}

function plainNormalize(text) {
  return text.normalize("NFKC").trim();
}

function styledRatio(text) {
  const letters = Array.from(text).filter((c) => /[\p{L}\p{N}]/u.test(c));
  if (letters.length === 0) return 0;
  const styled = letters.filter(isStyledChar).length;
  return styled / letters.length;
}

function isMostlyStyled(text) {
  return styledRatio(text) > 0.6;
}

function isDividerLine(text) {
  const t = text.trim();
  if (/^(-{3,}|\*{3,}|_{3,})$/.test(t)) return true;
  if (t.length < 5) return false;
  return /^[─-╿—–\-=_~*]+$/.test(t);
}

function isBulletLine(text) {
  return /^[•‣◦▪●·]\s+/.test(text.trim()) || /^[*-]\s+\S/.test(text.trim());
}

function stripBullet(text) {
  return text.trim().replace(/^[•‣◦▪●·*-]\s+/, "");
}

function isUrlLine(text) {
  return /^https?:\/\/\S+$/i.test(text.trim());
}

function isSourcesHeading(text) {
  return /^(sources?|references?)$/i.test(plainNormalize(text));
}

function linkifyUrls(html) {
  return html.replace(
    /(https?:\/\/[^\s<]+)/g,
    '<a href="$1" target="_blank" rel="noopener noreferrer">$1</a>'
  );
}

// ---------------------------------------------------------------------------
// Manual formatting shortcuts.
//
// Typed directly into the source .docx/.txt, these give the writer control
// over formatting without needing real Word styling:
//   **bold**              -> <strong>
//   *italic*  or _italic_ -> <em>
//   ## Heading            -> <h2>   (### -> <h3>)
//   > quoted text         -> indented pull-quote / blockquote
//   ((small print))       -> smaller caption-style text
//   [space]  (own line)   -> extra vertical gap
//   1. item / 2. item     -> numbered list
// A line of repeated dashes/underscores/box-drawing characters (e.g. "---" or
// "━━━━━━━━━━", already how AI drafts mark section breaks) becomes a real
// horizontal-rule divider instead of being silently discarded.
// ---------------------------------------------------------------------------

function applyMarkdownEmphasis(html) {
  html = html.replace(/\*\*([^\n*]+?)\*\*/g, "<strong>$1</strong>");
  html = html.replace(/\*([^\n*]+?)\*/g, "<em>$1</em>");
  html = html.replace(/(^|[^\w])_([^\n_]+?)_(?!\w)/g, "$1<em>$2</em>");
  return html;
}

function formatInline(text) {
  return linkifyUrls(applyMarkdownEmphasis(normalizeAndMarkBold(text)));
}

function headingShortcutMatch(text) {
  const m = text.trim().match(/^(#{1,3})\s+(\S.*)$/);
  if (!m) return null;
  return { level: m[1].length >= 3 ? 3 : 2, text: m[2].trim() };
}

function isBlockquoteShortcut(text) {
  return /^>\s?\S/.test(text.trim());
}

function stripBlockquote(text) {
  return text.trim().replace(/^>\s?/, "");
}

function isSpacerShortcut(text) {
  return /^\[space\]$/i.test(text.trim());
}

function captionShortcutMatch(text) {
  const m = text.trim().match(/^\(\((.+)\)\)$/);
  return m ? m[1].trim() : null;
}

function isOrderedListLine(text) {
  return /^\d+[.)]\s+\S/.test(text.trim());
}

function stripOrderedMarker(text) {
  return text.trim().replace(/^\d+[.)]\s+/, "");
}

// ---------------------------------------------------------------------------
// Extracting an ordered list of paragraph "blocks" from either a mammoth
// HTML conversion (.docx) or plain text (.txt), so both file types can be
// run through the exact same structural parser below.
// ---------------------------------------------------------------------------

function blocksFromMammothHtml(html) {
  const matches = html.match(/<(h[1-6]|p|ul|ol|table|blockquote)[^>]*>[\s\S]*?<\/\1>/gi) || [];
  return matches.map((block) => {
    const tagMatch = block.match(/^<([a-z0-9]+)/i);
    const tag = tagMatch[1].toLowerCase();
    if (tag === "p") {
      const inner = block.replace(/^<p[^>]*>/i, "").replace(/<\/p>$/i, "");
      if (/<[a-z]/i.test(inner)) {
        // Contains real formatting (bold/italic/link/image) - leave untouched.
        return { type: "raw", html: block };
      }
      return { type: "text", text: decodeEntities(inner) };
    }
    if (tag === "h1" || tag === "h2") {
      const text = decodeEntities(block.replace(/<[^>]+>/g, ""));
      return { type: "heading", tag, text, html: block };
    }
    return { type: "raw", html: block };
  });
}

function blocksFromPlainText(text) {
  return text
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter((line) => line.length > 0)
    .map((line) => ({ type: "text", text: line }));
}

// ---------------------------------------------------------------------------
// Title + body building
// ---------------------------------------------------------------------------

function titleFromFilename(filename) {
  const base = filename.replace(/\.(docx|txt)$/i, "");
  const words = base.replace(/[_-]+/g, " ").trim();
  return words.replace(/\w\S*/g, function (w) {
    return w.charAt(0).toUpperCase() + w.slice(1).toLowerCase();
  });
}

function extractTitle(blocks, fallbackTitle) {
  if (blocks.length === 0) return { title: fallbackTitle, rest: blocks };
  const first = blocks[0];
  if (first.type === "heading") {
    return { title: plainNormalize(first.text) || fallbackTitle, rest: blocks.slice(1) };
  }
  if (first.type === "text" && first.text.trim()) {
    return { title: plainNormalize(first.text) || fallbackTitle, rest: blocks.slice(1) };
  }
  return { title: fallbackTitle, rest: blocks };
}

// Older automation prompts opened every post with an SEO-brief label line
// ("Search Intent" / "The Compliance Question") and a divider before the
// first paragraph. Neither belongs on the page, so drop them if present.
function stripLeadingLabels(blocks) {
  const out = blocks.slice();
  const isText = (b) => b && b.type === "text";
  while (isText(out[0]) && isDividerLine(out[0].text)) out.shift();
  if (isText(out[0])) {
    const t = plainNormalize(out[0].text);
    if (/^(search intent|the compliance question)$/i.test(t)) {
      out.shift();
      while (isText(out[0]) && isDividerLine(out[0].text)) out.shift();
    } else if (/^search intent\s*:\s*/i.test(t)) {
      out[0] = { type: "text", text: out[0].text.replace(/^\s*search intent\s*:\s*/i, "") };
    }
  }
  return out;
}

function buildBodyHtml(blocks) {
  // Tables and charts ([table: ...], [bar chart: ...]) become finished HTML first; see scripts/figures.cjs.
  blocks = replaceFigures(blocks, { inline: formatInline }, (html) => ({ type: "raw", html }));
  const output = [];
  let bulletBuffer = [];
  let orderedBuffer = [];
  let sourcesMode = false;
  let sourcesBuffer = [];
  let pendingSourceName = null;

  function flushBullets() {
    if (bulletBuffer.length) {
      output.push(
        "<ul>" + bulletBuffer.map((t) => "<li>" + formatInline(t) + "</li>").join("") + "</ul>"
      );
      bulletBuffer = [];
    }
  }

  function flushOrdered() {
    if (orderedBuffer.length) {
      output.push(
        "<ol>" + orderedBuffer.map((t) => "<li>" + formatInline(t) + "</li>").join("") + "</ol>"
      );
      orderedBuffer = [];
    }
  }

  function flushSources() {
    if (sourcesBuffer.length) {
      output.push(
        '<ul class="sources-list">' +
          sourcesBuffer
            .map(
              (s) =>
                '<li><a href="' +
                escapeHtml(s.url) +
                '" target="_blank" rel="noopener noreferrer">' +
                escapeHtml(s.name) +
                "</a></li>"
            )
            .join("") +
          "</ul>"
      );
      sourcesBuffer = [];
    }
    if (pendingSourceName) {
      output.push("<p>" + escapeHtml(pendingSourceName) + "</p>");
      pendingSourceName = null;
    }
  }

  for (const block of blocks) {
    if (block.type === "raw" || block.type === "heading") {
      flushBullets();
      flushOrdered();
      flushSources();
      sourcesMode = false;
      output.push(block.html);
      continue;
    }

    const text = block.text.trim();
    if (!text) continue;

    if (isDividerLine(text)) {
      flushBullets();
      flushOrdered();
      output.push('<hr class="post-divider">');
      continue;
    }

    if (sourcesMode && isUrlLine(text)) {
      sourcesBuffer.push({ name: pendingSourceName || text, url: text.trim() });
      pendingSourceName = null;
      continue;
    }

    if (isSourcesHeading(text)) {
      flushBullets();
      flushOrdered();
      flushSources();
      output.push("<h2>" + escapeHtml(plainNormalize(text)) + "</h2>");
      sourcesMode = true;
      continue;
    }

    const heading = headingShortcutMatch(text);
    if (heading) {
      flushBullets();
      flushOrdered();
      flushSources();
      sourcesMode = false;
      const tag = "h" + heading.level;
      output.push("<" + tag + ">" + formatInline(heading.text) + "</" + tag + ">");
      continue;
    }

    if (isMostlyStyled(text)) {
      flushBullets();
      flushOrdered();
      flushSources();
      sourcesMode = false;
      output.push("<h2>" + escapeHtml(plainNormalize(text)) + "</h2>");
      continue;
    }

    if (sourcesMode) {
      if (pendingSourceName) {
        output.push("<p>" + escapeHtml(pendingSourceName) + "</p>");
      }
      pendingSourceName = plainNormalize(text);
      continue;
    }

    if (isSpacerShortcut(text)) {
      flushBullets();
      flushOrdered();
      output.push('<div class="post-spacer" aria-hidden="true"></div>');
      continue;
    }

    const caption = captionShortcutMatch(text);
    if (caption !== null) {
      flushBullets();
      flushOrdered();
      output.push('<p class="post-caption">' + formatInline(caption) + "</p>");
      continue;
    }

    if (isBlockquoteShortcut(text)) {
      flushBullets();
      flushOrdered();
      output.push("<blockquote><p>" + formatInline(stripBlockquote(text)) + "</p></blockquote>");
      continue;
    }

    if (isOrderedListLine(text)) {
      flushBullets();
      orderedBuffer.push(stripOrderedMarker(text));
      continue;
    }

    if (isBulletLine(text)) {
      flushOrdered();
      bulletBuffer.push(stripBullet(text));
      continue;
    }

    flushBullets();
    flushOrdered();
    output.push("<p>" + formatInline(text) + "</p>");
  }

  flushBullets();
  flushOrdered();
  flushSources();

  return output.join("\n");
}

// The source docs open with an SEO brief ("Search Intent" on its own line or
// "Search Intent: <query>") and short section labels that come through as
// plain <p>s, so the first <p> is rarely the article's opening. Use the first
// paragraph that reads like prose instead. Hard-wrapped docs turn each line
// into its own <p>, so keep joining lines until one ends a sentence.
function isExcerptCandidate(text) {
  if (/^search intent\b/i.test(text)) return false;
  return text.length >= 60 && /^[A-Z"“]/.test(text);
}

function excerptFromHtml(html, maxLen) {
  html = html.replace(/<figure class="fig">[\s\S]*?<\/figure>/g, " "); // no table or chart text
  const paragraphs = (html.match(/<p[^>]*>[\s\S]*?<\/p>/gi) || []).map((p) =>
    decodeEntities(p.replace(/<[^>]+>/g, " "))
      .replace(/\s+/g, " ")
      .trim()
  );
  let start = paragraphs.findIndex(isExcerptCandidate);
  if (start === -1) start = paragraphs.findIndex((p) => p && !/^search intent\b/i.test(p));
  let text;
  if (start === -1) {
    text = decodeEntities(html.replace(/<[^>]+>/g, " ")).replace(/\s+/g, " ").trim();
  } else {
    text = paragraphs[start];
    for (let i = start + 1; i < paragraphs.length && text.length <= maxLen; i++) {
      if (/[.!?]["”’)]?$/.test(text)) break;
      text += " " + paragraphs[i];
    }
  }
  if (text.length <= maxLen) return text;
  return text.slice(0, maxLen).replace(/\s+\S*$/, "") + "…";
}

// ---------------------------------------------------------------------------
// Post files
// ---------------------------------------------------------------------------

function slugify(text) {
  return (
    text
      .toLowerCase()
      .trim()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "") || "post"
  );
}

function postFile(slug) {
  return path.join(POSTS_DIR, slug + ".json");
}

function uniqueSlug(baseSlug) {
  let slug = baseSlug;
  for (let n = 2; fs.existsSync(postFile(slug)); n++) slug = baseSlug + "-" + n;
  return slug;
}

// Three copies of the featured image: the post's own (1200px WebP), the card
// on /blog (720px WebP) and the social share image (1200x630 JPEG, because
// several platforms don't show WebP in link previews).
async function writeImages(buffer, slug) {
  const source = await sharp(buffer).rotate().toBuffer();
  fs.mkdirSync(IMAGES_DIR, { recursive: true });
  const file = (suffix) => path.join(IMAGES_DIR, slug + suffix);
  const { width, height } = await sharp(source).resize({ width: 1200, withoutEnlargement: true }).webp({ quality: 78 }).toFile(file(".webp"));
  await sharp(source).resize({ width: 720, withoutEnlargement: true }).webp({ quality: 70 }).toFile(file("-card.webp"));
  await sharp(source)
    .resize({ width: 1200, height: 630, fit: "cover", position: "attention" })
    .flatten({ background: "#ffffff" })
    .jpeg({ quality: 80, mozjpeg: true, progressive: true })
    .toFile(file("-share.jpg"));
  return {
    image: IMAGES_URL + slug + ".webp",
    image_width: width,
    image_height: height,
    card_image: IMAGES_URL + slug + "-card.webp",
    share_image: IMAGES_URL + slug + "-share.jpg",
  };
}

// ---------------------------------------------------------------------------
// Per-file conversion
// ---------------------------------------------------------------------------

// A zip upload may contain OS cruft alongside the real document/image
// (e.g. "__MACOSX/" entries or ".DS_Store" from a Mac zip) - ignore those.
function isJunkEntry(entryName) {
  const base = path.basename(entryName);
  return entryName.startsWith("__MACOSX/") || base === ".DS_Store" || base.startsWith("._");
}

function convertZip(filePath) {
  const zip = new AdmZip(filePath);
  const entries = zip.getEntries().filter((e) => !e.isDirectory && !isJunkEntry(e.entryName));

  const docEntry = entries.find((e) =>
    DOC_EXTENSIONS.includes(path.extname(e.entryName).toLowerCase())
  );
  const imageEntry = entries.find((e) =>
    IMAGE_EXTENSIONS.includes(path.extname(e.entryName).toLowerCase())
  );

  if (!docEntry) {
    return Promise.reject(
      new Error("Zip file does not contain a .docx or .txt document: " + filePath)
    );
  }

  const docExt = path.extname(docEntry.entryName).toLowerCase();
  const docBuffer = docEntry.getData();

  const blocksPromise =
    docExt === ".docx"
      ? mammoth.convertToHtml({ buffer: docBuffer }).then((result) => {
          if (result.messages && result.messages.length) {
            result.messages.forEach((m) => console.log("  [mammoth] " + m.type + ": " + m.message));
          }
          return blocksFromMammothHtml(result.value);
        })
      : Promise.resolve(blocksFromPlainText(docBuffer.toString("utf8")));

  return blocksPromise.then((blocks) => {
    const image = imageEntry
      ? { buffer: imageEntry.getData(), ext: path.extname(imageEntry.entryName).toLowerCase() }
      : null;
    return { blocks, image };
  });
}

function convertFile(filePath, filename) {
  const ext = path.extname(filename).toLowerCase();

  if (ext === ".zip") {
    return convertZip(filePath);
  }

  if (ext === ".docx") {
    return mammoth.convertToHtml({ path: filePath }).then((result) => {
      if (result.messages && result.messages.length) {
        result.messages.forEach((m) => console.log("  [mammoth] " + m.type + ": " + m.message));
      }
      const blocks = blocksFromMammothHtml(result.value);
      return { blocks, image: null };
    });
  }

  if (ext === ".txt") {
    const text = fs.readFileSync(filePath, "utf8");
    return Promise.resolve({ blocks: blocksFromPlainText(text), image: null });
  }

  return Promise.reject(new Error("Unsupported file type: " + ext));
}

async function main() {
  fs.mkdirSync(PROCESSED_DIR, { recursive: true });
  fs.mkdirSync(POSTS_DIR, { recursive: true });

  const files = fs
    .readdirSync(UPLOADS_DIR)
    .filter((f) => SUPPORTED_EXTENSIONS.includes(path.extname(f).toLowerCase()))
    .sort();
  if (files.length === 0) {
    console.log("No new documents to convert.");
    return;
  }

  for (const filename of files) {
    const filePath = path.join(UPLOADS_DIR, filename);
    console.log("Converting " + filename + " ...");
    const { blocks, image } = await convertFile(filePath, filename);
    const { title, rest } = extractTitle(blocks, titleFromFilename(filename));
    const html = buildBodyHtml(stripLeadingLabels(rest));
    const slug = uniqueSlug(slugify(title));
    const post = {
      slug,
      title,
      published: new Date().toISOString().replace(/\.\d+Z$/, "Z"),
      description: excerptFromHtml(html, 160) || title,
      ...(image ? await writeImages(image.buffer, slug) : {}),
      html,
    };
    fs.writeFileSync(postFile(slug), JSON.stringify(post, null, 2) + "\n");
    // Zips are not archived: they bloat the repo, and git history keeps them.
    if (path.extname(filename).toLowerCase() === ".zip") {
      fs.unlinkSync(filePath);
    } else {
      fs.renameSync(filePath, path.join(PROCESSED_DIR, filename));
    }
    console.log("  -> /blog/" + slug);
  }
  console.log("Done. " + files.length + " post(s) converted. Next: python3 scripts/build.py");
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
