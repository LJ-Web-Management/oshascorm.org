"use strict";
// Tables and charts for posts, drawn at build time as plain HTML and SVG.
// No dependencies and no browser JavaScript. Colors and fonts come from
// figures.css, so every table and chart matches the site.
//
// This file is the same on every site; only the theme block at the top of
// figures.css changes. What a writer types (each part on its own line):
//
//   [bar chart: Median pay by trade]        or [table: Title], [column chart: Title],
//   Trade | Median pay                         [stacked chart: Title], [line chart: Title],
//   Electrician | $62,350                      [donut chart: Title]
//   Plumber | $61,550
//   Highlight: Electrician                  optional: row(s) to emphasize
//   Note: Full-time workers only.           optional
//   Source: BLS, May 2025                   optional
//   [/chart]
//
// The first row holds the column names, the first column holds the labels, and
// every other column is one series. Tabs work in place of "|", so rows pasted
// from a spreadsheet work too. A chart that cannot be drawn from its data is
// published as a table, with a warning in the build log, so nothing is lost.
//
// For a hand-written page, print the HTML and paste it in:
//   node figures.cjs my-chart.txt

const MAX_SERIES = 6; // figures.css has six colors that stay distinct for color-blind readers
const OPEN = /^\[\s*(?:(?:(stacked bar|stacked column|stacked|bar|column|line|area|pie|donut|doughnut)\s+)?(?:chart|graph)|(table))\s*(?::\s*(.*?))?\s*\]$/i;
const CLOSE = /^\[\s*\/\s*(?:[a-z]+\s+)*(?:chart|graph|table)\s*\]$/i;
const OPTION = /^(source|note|highlight)\s*:\s*(\S.*)$/i;
const RULE_ROW = /^[\s|:\-]*-{2,}[\s|:\-]*$/;
const KINDS = { "stacked bar": "stacked", "stacked column": "stacked", area: "line", pie: "donut", doughnut: "donut" };

const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const unesc = (s) => s.replace(/&nbsp;/g, " ").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, "&");
const strip = (html) => unesc(html.replace(/<[^>]+>/g, "")).trim();
const r1 = (n) => Math.round(n * 10) / 10;
const isRow = (t) => t.includes("|") || t.includes("\t");

// ---------------------------------------------------------------------------
// Reading the data
// ---------------------------------------------------------------------------

function splitRow(line) {
  if (!line.includes("|")) return line.split("\t").map((c) => c.trim());
  return line.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
}

// "$62,350", "-4.5%", "1.2M", "40 hours" -> { n, pre, post }. Anything else,
// ranges such as "5-7" included, is null.
function parseNum(text) {
  const t = String(text).normalize("NFKC").replace(/\*/g, "").replace(/\u2212/g, "-").trim();
  const m = t.match(/^([-+]?)\s*([$€£]?)\s*([-+]?)(\d[\d,]*(?:\.\d+)?|\.\d+)\s*(?:([KMBT])(?![A-Za-z]))?(\D*)$/i);
  if (!m) return null;
  let n = parseFloat(m[4].replace(/,/g, ""));
  if (m[5]) n *= { k: 1e3, m: 1e6, b: 1e9, t: 1e12 }[m[5].toLowerCase()];
  if (m[1] === "-" || m[3] === "-") n = -n;
  return { n, pre: m[2], post: m[6].trim() };
}

function rowsFromHtmlTable(html) {
  return (html.match(/<tr[\s\S]*?<\/tr>/gi) || []).map((tr) => (tr.match(/<t[dh][\s\S]*?<\/t[dh]>/gi) || []).map(strip));
}

// ---------------------------------------------------------------------------
// Tables
// ---------------------------------------------------------------------------

function tableHtml(rows, inline, highlight, title) {
  const width = Math.max(...rows.map((r) => r.length));
  const [head, ...body] = rows.map((r) => Array.from({ length: width }, (_, i) => r[i] || ""));
  const numeric = head.map((_, i) => {
    const cells = body.map((r) => r[i]).filter((c) => c && !/^(n\/?a|-|\u2013)$/i.test(c));
    return i > 0 && cells.length > 0 && cells.every((c) => parseNum(c));
  });
  const cls = (i) => (numeric[i] ? ' class="fig-num"' : "");
  return (
    '<div class="fig-scroll" tabindex="0" role="region" aria-label="' + esc(title || "Table") + '"><table class="fig-table' + (width > 3 ? " fig-table-wide" : "") + '"><thead><tr>' +
    head.map((c, i) => '<th scope="col"' + cls(i) + ">" + inline(c) + "</th>").join("") +
    "</tr></thead><tbody>" +
    body
      .map((r) => {
        const on = highlight.has(r[0].toLowerCase()) ? ' class="fig-on"' : "";
        return "<tr" + on + ">" + r.map((c, i) => (i ? "<td" + cls(i) + ">" + inline(c) + "</td>" : '<th scope="row">' + inline(c) + "</th>")).join("") + "</tr>";
      })
      .join("") +
    "</tbody></table></div>"
  );
}

// A table made in Word keeps its own cells (merged ones too) and takes the site's look.
function wordTableHtml(html, title) {
  let t = html.replace(/\s*\n\s*/g, " ").replace(/<\/p>\s*<p[^>]*>/gi, "<br>").replace(/<\/?p[^>]*>/gi, "");
  if (!/<th[\s>]/i.test(t)) {
    t = t.replace(/<tr[\s\S]*?<\/tr>/i, (row) => row.replace(/<td/gi, '<th scope="col"').replace(/<\/td>/gi, "</th>"));
  }
  const width = ((t.match(/<tr[\s\S]*?<\/tr>/i) || [""])[0].match(/<t[dh][\s>]/gi) || []).length;
  t = t.replace(/^<table[^>]*>/i, '<table class="fig-table' + (width > 3 ? " fig-table-wide" : "") + '">');
  return '<div class="fig-scroll" tabindex="0" role="region" aria-label="' + esc(title || "Table") + '">' + t + "</div>";
}

// ---------------------------------------------------------------------------
// Chart helpers
// ---------------------------------------------------------------------------

const textWidth = (s, size) => String(s).length * size * 0.56;

function niceTicks(lo, hi, count) {
  if (lo === hi) hi = lo + 1;
  const raw = (hi - lo) / count;
  const mag = Math.pow(10, Math.floor(Math.log10(raw)));
  const step = [1, 2, 2.5, 5, 10].map((s) => s * mag).find((s) => s >= raw - 1e-12);
  const ticks = [];
  for (let i = Math.floor(lo / step + 1e-9); ; i++) {
    ticks.push(parseFloat((i * step).toPrecision(12)));
    if (i * step >= hi - step * 1e-9) return ticks;
  }
}

// One number style for a whole axis, in the units of the data.
function axisFormat(ticks, d) {
  const max = Math.max(...ticks.map(Math.abs));
  const [div, unit] = max >= 1e9 ? [1e9, "B"] : max >= 1e6 ? [1e6, "M"] : max >= 1e4 ? [1e3, "K"] : [1, ""];
  const post = d.post.length <= 2 ? d.post : "";
  return (n) => {
    if (n === 0) return d.pre + "0" + (post === "%" ? post : "");
    return (n < 0 ? "-" : "") + d.pre + parseFloat((Math.abs(n) / div).toPrecision(6)).toLocaleString("en-US") + unit + post;
  };
}

function wrapLabel(text, width, size, maxLines) {
  const lines = [];
  for (const word of text.split(/\s+/)) {
    if (textWidth(word, size) > width) return null;
    const last = lines.length - 1;
    if (last >= 0 && textWidth(lines[last] + " " + word, size) <= width) lines[last] += " " + word;
    else lines.push(word);
  }
  return lines.length > maxLines ? null : lines;
}

const color = (i) => "fig-c" + (i + 1);

function legend(d, shape) {
  if (d.series.length < 2) return "";
  return '<ul class="fig-legend">' + d.series.map((s, i) => '<li><i class="' + shape + " " + color(i) + '"></i>' + esc(s.name) + "</li>").join("") + "</ul>";
}

// The box shown while the pointer is over a column or a point on a line.
function svgTip(x, top, width, title, d, row) {
  const items = d.series.map((s, i) => ({ s, i, v: s.text[row] })).filter((t) => t.v);
  const w = Math.max(textWidth(title, 13), ...items.map((t) => textWidth(t.v, 13) + (d.series.length > 1 ? textWidth(t.s.name, 12) + 28 : 0))) + 28;
  const h = 30 + items.length * 19;
  const left = Math.min(Math.max(x + 12 + w > width ? x - 12 - w : x + 12, 2), Math.max(2, width - w - 2));
  const many = d.series.length > 1;
  return (
    '<g class="fig-tip"><rect class="fig-tip-box" x="' + r1(left) + '" y="' + top + '" width="' + r1(w) + '" height="' + h + '" rx="8"/>' +
    '<text class="fig-tip-title" x="' + r1(left + 12) + '" y="' + (top + 19) + '">' + esc(title) + "</text>" +
    items
      .map((t, k) => {
        const y = top + 38 + k * 19;
        const tx = left + 12 + (many ? 18 : 0);
        return (
          (many ? '<line class="fig-key ' + color(t.i) + '" x1="' + r1(left + 12) + '" x2="' + r1(left + 24) + '" y1="' + (y - 4) + '" y2="' + (y - 4) + '"/>' : "") +
          '<text x="' + r1(tx) + '" y="' + y + '"><tspan class="fig-tip-value">' + esc(t.v) + "</tspan>" + (many ? '<tspan dx="6">' + esc(t.s.name) + "</tspan>" : "") + "</text>"
        );
      })
      .join("") +
    "</g>"
  );
}

// ---------------------------------------------------------------------------
// Charts
// ---------------------------------------------------------------------------

// Horizontal bars, in HTML so long labels wrap and text never shrinks on phones.
function barChart(d) {
  const all = d.series.flatMap((s) => s.nums).filter((n) => n !== null);
  const lo = Math.min(0, ...all);
  const span = Math.max(0, ...all) - lo || 1;
  const zero = (-lo / span) * 100;
  const pad = Math.max(...d.series.flatMap((s) => s.text.map((t) => t.length))) + 1;
  return (
    legend(d, "fig-swatch") +
    '<div class="fig-bars" style="--fig-pad:' + pad + 'ch">' +
    d.labels
      .map((label, r) => {
        const rest = d.highlight.size && !d.highlight.has(label.toLowerCase());
        return (
          '<div class="fig-row"><div class="fig-label">' + esc(label) + '</div><div class="fig-track">' +
          d.series
            .map((s, i) => {
              const n = s.nums[r];
              if (n === null) return d.series.length > 1 ? "" : '<div class="fig-line"><span class="fig-value" style="left:' + r1(zero) + '%">' + esc(s.text[r] || "No data") + "</span></div>";
              const w = (Math.abs(n) / span) * 100;
              const left = n < 0 ? zero - w : zero;
              return (
                '<div class="fig-line"><span class="fig-bar ' + (rest && d.series.length === 1 ? "fig-rest" : color(i)) + (n < 0 ? " fig-neg" : "") +
                '" style="left:' + r1(left) + "%;width:" + r1(w) + '%"></span><span class="fig-value" style="left:' + r1(n < 0 ? zero : zero + w) + '%">' + esc(s.text[r]) + "</span></div>"
              );
            })
            .join("") +
          "</div></div>"
        );
      })
      .join("") +
    "</div>"
  );
}

function stackedChart(d) {
  const totals = d.labels.map((_, r) => d.series.reduce((sum, s) => sum + (s.nums[r] || 0), 0));
  const max = Math.max(...totals) || 1;
  const post = d.post === "%" || d.post.length <= 2 ? d.post : " " + d.post;
  const total = (n) => d.pre + parseFloat(n.toFixed(2)).toLocaleString("en-US") + post;
  // When every row adds up to 100%, the total says nothing new.
  const showTotal = !(d.post === "%" && totals.every((t) => Math.abs(t - 100) < 1.5));
  const pad = showTotal ? Math.max(...totals.map((t) => total(t).length)) + 1 : 0;
  return (
    legend(d, "fig-swatch") +
    '<div class="fig-bars" style="--fig-pad:' + pad + 'ch">' +
    d.labels
      .map((label, r) => {
        let at = 0;
        const segs = d.series
          .map((s, i) => {
            const n = s.nums[r] || 0;
            if (!n) return "";
            const mid = (at + n / 2) / max;
            at += n;
            return '<span class="fig-seg ' + color(i) + (mid > 0.5 ? " fig-tip-end" : "") + '" style="flex-grow:' + n + '" data-tip="' + esc(s.name + ": " + s.text[r]) + '"></span>';
          })
          .join("");
        return (
          '<div class="fig-row"><div class="fig-label">' + esc(label) + '</div><div class="fig-track"><div class="fig-line"><span class="fig-stack" style="width:' + r1((totals[r] / max) * 100) + '%">' + segs + "</span>" +
          (showTotal ? '<span class="fig-value" style="left:' + r1((totals[r] / max) * 100) + '%">' + esc(total(totals[r])) + "</span>" : "") +
          "</div></div></div>"
        );
      })
      .join("") +
    "</div>"
  );
}

function yAxis(d, ticks, box) {
  const fmt = axisFormat(ticks, d);
  const left = Math.ceil(Math.max(...ticks.map((t) => textWidth(fmt(t), 12)))) + 14;
  const lo = ticks[0];
  const hi = ticks[ticks.length - 1];
  const y = (n) => box.top + (1 - (n - lo) / (hi - lo)) * (box.bottom - box.top);
  const svg = ticks
    .map((t) => '<line class="' + (t === 0 || (t === lo && lo > 0) ? "fig-base" : "fig-grid") + '" x1="' + left + '" x2="' + box.right + '" y1="' + r1(y(t)) + '" y2="' + r1(y(t)) + '"/><text class="fig-tick" x="' + (left - 8) + '" y="' + r1(y(t) + 4) + '" text-anchor="end">' + esc(fmt(t)) + "</text>")
    .join("");
  return { left, y, svg };
}

const svgOpen = (cls, w, h) => '<svg class="fig-svg ' + cls + '" viewBox="0 0 ' + w + " " + h + '" width="' + w + '" height="' + h + '" focusable="false">';

// Vertical columns on wide screens. Phones get the same data as horizontal
// bars, and so does every screen when the labels do not fit under the columns.
function columnChart(d) {
  const W = 720;
  const all = d.series.flatMap((s) => s.nums).filter((n) => n !== null);
  const ticks = niceTicks(Math.min(0, ...all), Math.max(0, ...all), 5);
  const axis = yAxis(d, ticks, { top: 26, bottom: 270, right: W });
  const band = (W - axis.left) / d.labels.length;
  const labels = d.labels.map((l) => wrapLabel(l, band - 8, 13, 3));
  const gap = 2;
  const bw = Math.min(d.series.length === 1 ? 40 : 24, (band * 0.72 - gap * (d.series.length - 1)) / d.series.length);
  if (labels.some((l) => !l) || bw < 5) return barChart(d);
  const H = 270 + 12 + Math.max(...labels.map((l) => l.length)) * 17 + 6;
  const group = bw * d.series.length + gap * (d.series.length - 1);
  const caps = d.series.every((s) => s.text.every((t) => textWidth(t, 13) <= (d.series.length === 1 ? band - 6 : bw + gap)));
  let marks = "";
  let hits = "";
  d.labels.forEach((label, r) => {
    const cx = axis.left + band * (r + 0.5);
    const rest = d.series.length === 1 && d.highlight.size && !d.highlight.has(label.toLowerCase());
    d.series.forEach((s, i) => {
      const n = s.nums[r];
      if (n === null) return;
      const x = cx - group / 2 + i * (bw + gap);
      const y0 = axis.y(0);
      const y1 = axis.y(n);
      const k = Math.min(4, Math.abs(y1 - y0), bw / 2) * (n < 0 ? -1 : 1);
      marks += '<path class="fig-fill ' + (rest ? "fig-rest" : color(i)) + '" d="M' + r1(x) + " " + r1(y0) + "V" + r1(y1 + k) + "Q" + r1(x) + " " + r1(y1) + " " + r1(x + Math.abs(k)) + " " + r1(y1) + "H" + r1(x + bw - Math.abs(k)) + "Q" + r1(x + bw) + " " + r1(y1) + " " + r1(x + bw) + " " + r1(y1 + k) + "V" + r1(y0) + 'Z"/>';
      if (caps) marks += '<text class="fig-cap" x="' + r1(x + bw / 2) + '" y="' + r1(n < 0 ? y1 + 16 : y1 - 7) + '" text-anchor="middle">' + esc(s.text[r]) + "</text>";
    });
    marks += labels[r].map((l, k) => '<text class="fig-tick" x="' + r1(cx) + '" y="' + (290 + k * 17) + '" text-anchor="middle">' + esc(l) + "</text>").join("");
    hits += '<g class="fig-hit"><rect x="' + r1(cx - band / 2) + '" y="0" width="' + r1(band) + '" height="' + H + '"/>' + (caps ? "" : svgTip(cx + group / 2 - 6, 4, W, label, d, r)) + "</g>";
  });
  return '<div class="fig-wide">' + legend(d, "fig-swatch") + svgOpen("", W, H) + axis.svg + marks + hits + '</svg></div><div class="fig-narrow">' + barChart(d) + "</div>";
}

function lineSvg(d, W, H, cls) {
  const all = d.series.flatMap((s) => s.nums).filter((n) => n !== null);
  const min = Math.min(...all);
  const max = Math.max(...all);
  // Start at zero unless that would flatten the line into the top of the chart.
  const ticks = niceTicks(min >= 0 && min < max * 0.6 ? 0 : min, max <= 0 ? 0 : max, 4);
  const lastRow = d.labels.length - 1;
  const ends = d.series.map((s) => (s.nums[lastRow] === null ? "" : s.text[lastRow]));
  const box = { top: 14, bottom: H - 34, right: W - Math.min(W * 0.24, Math.max(14, ...ends.map((t) => textWidth(t, 13) + 14))) };
  const axis = yAxis(d, ticks, box);
  // Years keep their real spacing; other labels are spaced evenly.
  const years = d.labels.map((l) => (/^\d{4}$/.test(l) ? +l : NaN));
  const timed = years.every((v, i) => v === v && (i === 0 || v > years[i - 1]));
  const x0 = axis.left + 10;
  const x = (r) => x0 + (box.right - x0) * (lastRow === 0 ? 0.5 : timed ? (years[r] - years[0]) / (years[lastRow] - years[0]) : r / lastRow);
  let lines = "";
  let dots = "";
  d.series.forEach((s, i) => {
    let path = "";
    let pen = false;
    s.nums.forEach((n, r) => {
      if (n === null) { pen = false; return; }
      path += (pen ? "L" : "M") + r1(x(r)) + " " + r1(axis.y(n));
      pen = true;
      const alone = (r === 0 || s.nums[r - 1] === null) && (r === lastRow || s.nums[r + 1] === null);
      if (r === lastRow || alone) dots += '<circle class="fig-dot ' + color(i) + '" cx="' + r1(x(r)) + '" cy="' + r1(axis.y(n)) + '" r="4.5"/>';
    });
    lines += '<path class="fig-stroke ' + color(i) + '" d="' + path + '"/>';
  });
  // End values only when none of them would touch; the pop-up and the data table have the rest.
  const ys = d.series.map((s) => (s.nums[lastRow] === null ? null : axis.y(s.nums[lastRow])));
  const sorted = ys.filter((v) => v !== null).sort((a, b) => a - b);
  if (sorted.every((v, i) => i === 0 || v - sorted[i - 1] >= 16)) {
    ys.forEach((v, i) => {
      if (v !== null) dots += '<text class="fig-cap" x="' + r1(x(lastRow) + 9) + '" y="' + r1(v + 4.5) + '">' + esc(ends[i]) + "</text>";
    });
  }
  // Skip x labels that would run into the one before; always keep the last.
  const half = (r) => textWidth(d.labels[r], 12) / 2;
  const anchor = (r) => Math.min(Math.max(x(r), half(r) + 1), W - half(r) - 1);
  let edge = -Infinity;
  let xText = "";
  d.labels.forEach((l, r) => {
    const free = r === lastRow || anchor(r) + half(r) + 10 <= anchor(lastRow) - half(lastRow);
    if (!free || anchor(r) - half(r) < edge + 10) return;
    edge = anchor(r) + half(r);
    xText += '<text class="fig-tick" x="' + r1(anchor(r)) + '" y="' + (H - 12) + '" text-anchor="middle">' + esc(l) + "</text>";
  });
  const hits = d.labels
    .map((l, r) => {
      const a = r ? (x(r - 1) + x(r)) / 2 : axis.left;
      const b = r < lastRow ? (x(r) + x(r + 1)) / 2 : W;
      return (
        '<g class="fig-hit"><rect x="' + r1(a) + '" y="0" width="' + r1(b - a) + '" height="' + H + '"/><g class="fig-tip"><line class="fig-cross" x1="' + r1(x(r)) + '" x2="' + r1(x(r)) + '" y1="' + box.top + '" y2="' + box.bottom + '"/>' +
        d.series.map((s, i) => (s.nums[r] === null ? "" : '<circle class="fig-dot ' + color(i) + '" cx="' + r1(x(r)) + '" cy="' + r1(axis.y(s.nums[r])) + '" r="4.5"/>')).join("") + "</g>" +
        svgTip(x(r), box.top, W, l, d, r) + "</g>"
      );
    })
    .join("");
  return svgOpen(cls, W, H) + axis.svg + xText + lines + dots + hits + "</svg>";
}

function lineChart(d) {
  return legend(d, "fig-stroke-key") + lineSvg(d, 720, 330, "fig-wide") + lineSvg(d, 360, 270, "fig-narrow");
}

function donutChart(d) {
  const nums = d.series[0].nums.map((n) => n || 0);
  const total = nums.reduce((a, b) => a + b, 0);
  const R = 70;
  const C = 2 * Math.PI * R;
  let at = 0;
  const arcs = nums
    .map((n, i) => {
      const len = (n / total) * C;
      const gap = nums.filter(Boolean).length > 1 ? Math.min(2, len / 2) : 0;
      const arc = n ? '<circle class="fig-arc ' + color(i) + '" cx="100" cy="100" r="' + R + '" stroke-dasharray="' + r1(len - gap) + " " + r1(C - len + gap) + '" stroke-dashoffset="' + r1(-at) + '"/>' : "";
      at += len;
      return arc;
    })
    .join("");
  const shares = d.post === "%";
  return (
    '<div class="fig-donut"><svg class="fig-ring" viewBox="0 0 200 200" width="200" height="200" focusable="false"><g transform="rotate(-90 100 100)">' + arcs + "</g></svg>" +
    '<ul class="fig-parts">' +
    d.labels
      .map((l, i) => '<li><i class="fig-swatch ' + color(i) + '"></i><span>' + esc(l) + "</span><b>" + esc(d.series[0].text[i] || "0") + "</b>" + (shares ? "" : "<small>" + Math.round((nums[i] / total) * 100) + "%</small>") + "</li>")
      .join("") +
    "</ul></div>"
  );
}

// Returns { html } or { problem } when the data cannot be drawn as asked.
function chartHtml(kind, rows, highlight) {
  const [head, ...body] = rows;
  if (!body.length || head.length < 2) return { problem: "it needs a row of column names and at least one row of data" };
  if (head.length - 1 > MAX_SERIES) return { problem: "it has more than " + MAX_SERIES + " data columns" };
  let bad = "";
  const units = [];
  const series = head.slice(1).map((name, i) => {
    const text = body.map((r) => (r[i + 1] || "").replace(/\*/g, ""));
    const nums = text.map((t) => {
      if (!t || /^(n\/?a|-|\u2013)$/i.test(t)) return null;
      const v = parseNum(t);
      if (!v) { bad = bad || t; return null; }
      units.push(v);
      return v.n;
    });
    return { name, text, nums };
  });
  if (bad) return { problem: '"' + bad + '" is not a single number' };
  if (!units.length) return { problem: "it has no numbers" };
  const same = (k) => (units.every((u) => u[k] === units[0][k]) ? units[0][k] : "");
  if (new Set(units.map((u) => u.pre + (u.post === "%" ? "%" : ""))).size > 1) return { problem: "it mixes units (such as $ and %), which one scale cannot show" };
  const d = { series, labels: body.map((r) => r[0].replace(/\*/g, "")), pre: same("pre"), post: same("post"), highlight };
  const negative = units.some((u) => u.n < 0);
  if (kind === "line" && body.length > 1) return { html: lineChart(d) };
  if (kind === "column") return { html: columnChart(d) };
  if (kind === "stacked" && !negative && series.length > 1) return { html: stackedChart(d) };
  if (kind === "donut" && !negative && series.length === 1 && body.length <= MAX_SERIES && units.some((u) => u.n > 0)) return { html: donutChart(d) };
  return { html: barChart(d), changed: kind !== "bar" };
}

// ---------------------------------------------------------------------------
// One figure
// ---------------------------------------------------------------------------

// spec: { kind, title, rows, wordTable, source, note, highlight }
// opts.inline turns a cell's text into safe HTML (defaults to escaping it).
function renderFigure(spec, opts) {
  const inline = (opts && opts.inline) || esc;
  const warn = (opts && opts.warn) || ((m) => console.warn("  ! " + m));
  const name = spec.kind + (spec.kind === "table" ? "" : " chart") + (spec.title ? ' "' + spec.title + '"' : "");
  const rows = spec.rows.filter((r) => r.some(Boolean));
  // An empty corner cell is often lost when rows are pasted from a spreadsheet.
  if (rows.length > 1 && rows.slice(1).every((r) => r.length === rows[0].length + 1)) rows[0] = [""].concat(rows[0]);
  const highlight = new Set((spec.highlight || "").split(/\s*[,;|]\s*/).filter(Boolean).map((s) => s.toLowerCase()));
  if (!rows.length) {
    warn(name + ": no rows found, nothing was drawn");
    return "";
  }
  let main;
  let data = "";
  if (spec.kind !== "table") {
    const chart = chartHtml(spec.kind, rows, highlight);
    if (chart.problem) warn(name + ": published as a table because " + chart.problem);
    else {
      if (chart.changed) warn(name + ": published as a bar chart, which fits this data");
      // The table under each chart gives screen readers, search engines and anyone who wants exact numbers the same data.
      main = '<div class="fig-chart" aria-hidden="true">' + chart.html + "</div>";
      data = '<details class="fig-data"><summary>View the data</summary>' + tableHtml(rows, inline, highlight, spec.title) + "</details>";
    }
  }
  if (!main) main = spec.wordTable ? wordTableHtml(spec.wordTable, spec.title) : tableHtml(rows, inline, highlight, spec.title);
  const foot = [spec.note ? inline(spec.note) : "", spec.source ? "Source: " + inline(spec.source) : ""].filter(Boolean).map((t) => "<span>" + t + "</span>").join(" ");
  return (
    '<figure class="fig">' + (spec.title ? '<figcaption class="fig-title">' + inline(spec.title) + "</figcaption>" : "") + main + data +
    (foot ? '<div class="fig-foot">' + foot + "</div>" : "") + "</figure>"
  ).replace(/\s*\n\s*/g, " ");
}

// ---------------------------------------------------------------------------
// Finding figures in a document
// ---------------------------------------------------------------------------

// items: strings (lines) or converter blocks ({ type: "text", text } or
// { type: "raw", html }). Returns the same list with each table or chart
// replaced by make(html).
function replaceFigures(items, opts, make) {
  const textOf = (it) => (typeof it === "string" ? it : it.html !== undefined ? (/^<(p|h[1-6])[\s>]/i.test(it.html) ? strip(it.html) : "") : it.text || "").trim();
  const wordTable = (it) => (it && typeof it !== "string" && /^<table[\s>]/i.test(it.html || "") ? it.html : "");
  const blank = (it) => !textOf(it) && !(typeof it !== "string" && it.html);
  const out = [];
  const add = (spec) => {
    const html = renderFigure(spec, opts);
    if (html) out.push(make(html));
  };
  let i = 0;
  while (i < items.length) {
    const text = textOf(items[i]);
    const open = text.match(OPEN);
    if (open) {
      const kind = open[2] ? "table" : (open[1] || "bar").toLowerCase();
      const spec = { kind: KINDS[kind] || kind, title: (open[3] || "").trim(), rows: [] };
      i++;
      while (i < items.length) {
        // Blank lines inside a figure are fine as long as more of it follows.
        let j = i;
        while (j < items.length && blank(items[j])) j++;
        if (j >= items.length) break;
        const line = textOf(items[j]);
        const option = line.match(OPTION);
        if (CLOSE.test(line)) { i = j + 1; break; }
        else if (option) spec[option[1].toLowerCase()] = option[2].trim();
        else if (wordTable(items[j]) && !spec.rows.length) { spec.wordTable = items[j].html; spec.rows = rowsFromHtmlTable(items[j].html); }
        else if (isRow(line)) { if (!RULE_ROW.test(line)) spec.rows.push(splitRow(line)); }
        else break;
        i = j + 1;
      }
      add(spec);
      continue;
    }
    if (CLOSE.test(text)) { i++; continue; }
    if (wordTable(items[i])) {
      add({ kind: "table", title: "", rows: rowsFromHtmlTable(items[i].html), wordTable: items[i].html });
      i++;
      continue;
    }
    // A Markdown table: | rows | with a |---|---| line under the first one.
    if (!(opts && opts.markdownTables === false) && text.startsWith("|") && i + 1 < items.length && RULE_ROW.test(textOf(items[i + 1])) && textOf(items[i + 1]).includes("|")) {
      const rows = [];
      for (; i < items.length && textOf(items[i]).startsWith("|"); i++) if (!RULE_ROW.test(textOf(items[i]))) rows.push(splitRow(textOf(items[i])));
      add({ kind: "table", title: "", rows });
      continue;
    }
    out.push(items[i++]);
  }
  return out;
}

module.exports = { renderFigure, replaceFigures, parseNum };

if (require.main === module) {
  const file = process.argv[2];
  if (!file) {
    console.error("Usage: node " + require("path").basename(__filename) + " my-chart.txt   (prints the HTML to paste into a page)");
    process.exit(1);
  }
  const lines = require("fs").readFileSync(file, "utf8").replace(/^\uFEFF/, "").split(/\r?\n/);
  const found = [];
  replaceFigures(lines, {}, (html) => (found.push(html), html));
  if (!found.length) {
    console.error("No [table: ...] or [... chart: ...] block found in " + file);
    process.exit(1);
  }
  console.log(found.join("\n"));
}
