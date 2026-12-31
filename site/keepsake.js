// Island Almanac keepsake print: one page for any date, as an SVG made only of shapes.
// The same file draws the preview on islandalmanac.com and the print-ready file for orders,
// so what a customer sees is exactly what gets framed. Text is turned into outlines with
// opentype.js, which means no fonts are needed wherever the SVG is rendered.

export const W = 800, H = 1067;                 // 3:4 page (12x16 or 18x24 in)
export const FIRST_YEAR = 1600;              // the oldest dated island stories are from the 1600s
export const NOTE_MAX = 60;

const C = {
  paper: "#FBF5EA", ink: "#042C53", label: "#2563A6", accent: "#EF9F27",
  muted: "#55657A", rule: "#D9CBB2", disc: "#F0E8DB",
};
const LAT = 41.389, LON = -70.513;              // Edgartown
const TZ = "America/New_York";
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
  "September", "October", "November", "December"];
const WEEKDAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

// ------------------------------------------------------------------ dates
export function parseDate(s) {
  const r = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(s || ""));
  if (!r) return null;
  const y = +r[1], m = +r[2], d = +r[3];
  const t = new Date(Date.UTC(y, m - 1, d));
  if (t.getUTCFullYear() !== y || t.getUTCMonth() !== m - 1 || t.getUTCDate() !== d) return null;
  if (y < FIRST_YEAR || t.getTime() > Date.now() + 864e5) return null;
  return { y, m, d, t };
}

export function cleanNote(s) {
  return String(s || "").normalize("NFC").replace(/[‘’]/g, "'").replace(/[“”]/g, '"')
    .replace(/[^\x20-\x7E -ÿ–—…&]/g, "").replace(/[<>{}]/g, "").replace(/\s+/g, " ").trim().slice(0, NOTE_MAX);
}

// Britain and its colonies kept the Julian (Old Style) calendar until September 14, 1752.
// Dates before then are printed as recorded, without a weekday, sun or moon, which would be
// worked out on the modern calendar and come out 10 or 11 days wrong.
export function oldStyle(y, m, d) { return y < 1752 || (y === 1752 && (m < 9 || (m === 9 && d < 14))); }

// ------------------------------------------------------------------ sun and moon
const rad = Math.PI / 180;
function sunTimes(y, m, d) {
  const J = Date.UTC(y, m - 1, d, 12) / 864e5 + 2440587.5;
  const n = Math.round(J - 2451545.0 + 0.0008);
  const Js = n - LON / 360;
  const M = (357.5291 + 0.98560028 * Js) % 360;
  const Cc = 1.9148 * Math.sin(M * rad) + 0.02 * Math.sin(2 * M * rad) + 0.0003 * Math.sin(3 * M * rad);
  const L = (M + Cc + 180 + 102.9372) % 360;
  const Jt = 2451545 + Js + 0.0053 * Math.sin(M * rad) - 0.0069 * Math.sin(2 * L * rad);
  const sd = Math.sin(L * rad) * Math.sin(23.4397 * rad), cd = Math.cos(Math.asin(sd));
  const w = Math.acos((Math.sin(-0.833 * rad) - Math.sin(LAT * rad) * sd) / (Math.cos(LAT * rad) * cd)) / rad;
  const toDate = j => new Date((j - 2440587.5) * 864e5);
  return { rise: toDate(Jt - w / 360), set: toDate(Jt + w / 360) };
}
function clock(date) {
  return new Intl.DateTimeFormat("en-US", { timeZone: TZ, hour: "numeric", minute: "2-digit" })
    .format(date).replace(/\s?([AP])M/, (_, a) => " " + a.toLowerCase() + "m");
}
function moon(y, m, d) {
  const jd = Date.UTC(y, m - 1, d, 21) / 864e5 + 2440587.5;      // evening on the island
  const p = (((jd - 2451550.1) / 29.530588853) % 1 + 1) % 1;
  const names = ["New moon", "Waxing crescent", "First quarter", "Waxing gibbous", "Full moon",
    "Waning gibbous", "Last quarter", "Waning crescent"];
  return { p, name: names[Math.floor(p * 8 + 0.5) % 8] };
}
function moonIcon(cx, cy, r, p) {
  const k = Math.cos(2 * Math.PI * p);              // 1 new, -1 full
  const waxing = p < 0.5;
  const rx = Math.abs(k) * r;
  const outer = waxing ? 1 : 0;                     // lit limb on the right while waxing
  const inner = (waxing ? k > 0 : k < 0) ? 0 : 1;
  let s = `<circle cx="${cx}" cy="${cy}" r="${r}" fill="${C.disc}"/>`;
  if (p >= 0.48 && p <= 0.52) s += `<circle cx="${cx}" cy="${cy}" r="${r}" fill="${C.accent}"/>`;
  else if (p > 0.02 && p < 0.98)
    s += `<path d="M${cx} ${cy - r}A${r} ${r} 0 0 ${outer} ${cx} ${cy + r}A${rx.toFixed(2)} ${r} 0 0 ${inner} ${cx} ${cy - r}Z" fill="${C.accent}"/>`;
  return s + `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${C.ink}" stroke-width="1.6"/>`;
}

// ------------------------------------------------------------------ text as outlines
function makeText(fonts) {
  const width = (f, s, size, tr = 0) =>
    tr ? [...s].reduce((a, ch) => a + fonts[f].getAdvanceWidth(ch, size) + tr * size, -tr * size)
      : fonts[f].getAdvanceWidth(s, size, { kerning: true });
  function text(f, s, x, y, size, o = {}) {
    if (!s) return "";
    const tr = o.tracking || 0, w = width(f, s, size, tr);
    let x0 = o.anchor === "middle" ? x - w / 2 : o.anchor === "end" ? x - w : x;
    let d;
    if (tr) {
      d = "";
      for (const ch of s) {
        d += fonts[f].getPath(ch, x0, y, size).toPathData(2);
        x0 += fonts[f].getAdvanceWidth(ch, size) + tr * size;
      }
    } else d = fonts[f].getPath(s, x0, y, size, { kerning: true }).toPathData(2);
    return `<path d="${d}" fill="${o.fill || C.ink}"/>`;
  }
  function wrap(f, s, size, maxW) {
    const words = s.split(/\s+/), lines = [];
    let cur = "";
    for (const w of words) {
      const t = cur ? cur + " " + w : w;
      if (cur && width(f, t, size) > maxW) { lines.push(cur); cur = w; } else cur = t;
    }
    if (cur) lines.push(cur);
    return lines;
  }
  return { text, wrap, width };
}

// ------------------------------------------------------------------ content
// The page's main story, most specific first:
//   1. an island event that happened on this calendar date (any year)  -> "On this day in 1878"
//   2. an island event from the customer's own year                     -> "On the island in 1986"
//   3. the almanac's entry for this calendar date                        -> "From the almanac for June 14"
function storyFor(data, y, m, d) {
  const base = factFor(data, m, d);
  const sameDay = (data.dated || []).filter(e => e[0] === m && e[1] === d)
    .sort((a, b) => Math.abs(a[2] - y) - Math.abs(b[2] - y));
  const info = t => (data.years || []).find(e => e[1] === t) || [];
  if (sameDay.length) { const e = sameDay[0], i = info(e[3]);
    return { ...base, text: e[3], year: e[2], kind: "dated", town: i[4] || base.town, art: i[5] || base.art,
      kicker: `On this day in ${e[2]}`, src: base.text === e[3] ? base.source : "", match: e[2] === y ? "exact" : "day" }; }
  const sameYear = (data.years || []).filter(e => e[0] === y);
  if (sameYear.length) { const e = sameYear[0];
    return { ...base, text: e[1], year: y, kind: "year", town: e[4] || base.town, art: e[5] || base.art,
      kicker: `On the island in ${y}`, src: "", match: "year" }; }
  return { ...base, kicker: `From the almanac for ${MONTHS[m - 1]} ${d}`, src: base.source, match: "fact" };
}
// One line for the shopper saying what kind of story their page carries.
export function matchNote(fact, y, m, d) {
  const md = `${MONTHS[m - 1]} ${d}`;
  switch (fact.match) {
    case "exact": return { tone: "hit", text: `Something happened on the island on ${md}, ${y}. It leads your page.` };
    case "day": return { tone: "near", text: `Nothing's on record for ${md}, ${y}, so your page tells what happened on ${md} in ${fact.year}.` };
    case "year": return { tone: "near", text: `Nothing's on record for ${md}, so your page tells another island story from ${y}.` };
    default: return { tone: "near", text: `Nothing's on record for ${md} or ${y}, so your page carries an island fact instead.` };
  }
}
// Another island story from the same calendar date, for pages from before the weather records.
function alsoThisDay(data, y, m, d, used) {
  const pool = (data.dated || []).filter(e => e[0] === m && e[1] === d && e[3] !== used)
    .sort((a, b) => Math.abs(a[2] - y) - Math.abs(b[2] - y));
  return pool.length ? { year: pool[0][2], text: pool[0][3] } : null;
}
function nearbyYear(data, y, used) {
  const pool = (data.years || []).filter(e => !used.includes(e[1]));
  const exact = pool.find(e => e[0] === y);
  if (exact) return { head: `Also in ${y}`, text: exact[1] };
  const near = pool.filter(e => Math.abs(e[0] - y) <= 5).sort((a, b) => Math.abs(a[0] - y) - Math.abs(b[0] - y) || a[0] - b[0])[0];
  return near ? { head: `Around then \u00B7 ${near[0]}`, text: near[1] } : null;
}

function factFor(data, m, d) {
  const md = String(m).padStart(2, "0") + "-" + String(d).padStart(2, "0");
  let e = data.days[md];
  if (!e) return null;
  if (e.kind === "weather" && e.alt) e = { ...e, ...e.alt, kind: "fact" };
  const year = e.kind === "dated" ? (/\d{4}/.exec(e.big) || [])[0] : null;
  return { ...e, year };
}
function fmtNum(v, unit) {
  if (v === "T") return "a trace";
  return (+v).toFixed(2).replace(/0$/, "") + unit;
}
function weatherThatDay(hist, y) {
  const r = hist && hist.y && hist.y[String(y)];
  if (!r || (r[0] == null && r[1] == null)) return null;
  const [hi, lo, rain, snow] = r;
  let wet = "No rain";
  if (snow && snow !== "T" && snow > 0) wet = "Snow " + fmtNum(snow, " in");
  else if (rain === "T") wet = "A trace of rain";
  else if (rain > 0) wet = "Rain " + fmtNum(rain, " in");
  return { hi, lo, wet };
}
function recordsFor(hist, y) {
  if (!hist || !hist.y) return null;
  let hi = null, lo = null;
  for (const [yr, r] of Object.entries(hist.y)) {
    if (r[0] != null && (!hi || r[0] > hi.v || (r[0] === hi.v && +yr > hi.y))) hi = { v: r[0], y: +yr };
    if (r[1] != null && (!lo || r[1] < lo.v || (r[1] === lo.v && +yr > lo.y))) lo = { v: r[1], y: +yr };
  }
  const years = Object.keys(hist.y).map(Number);
  return hi && lo ? { hi, lo, since: Math.min(...years) } : null;
}

// ------------------------------------------------------------------ the page
export function keepsake({ date, note, fonts, data, history, drawingCss = true, compact = false }) {
  const D = parseDate(date);
  if (!D) throw new Error("bad date");
  const { y, m, d } = D;
  const T = makeText(fonts);
  const fact = storyFor(data, y, m, d);
  const M = 56, CW = W - 2 * M;
  const out = [];
  const rule = (yy, sw = 1, col = C.ink) => out.push(`<rect x="${M}" y="${yy - sw / 2}" width="${CW}" height="${sw}" fill="${col}"/>`);

  out.push(`<rect width="${W}" height="${H}" fill="${C.paper}"/>`);

  // masthead
  rule(64, 3); rule(71, 1);
  const seal = (data.seal || "").replace(/^[\s\S]*?<svg[^>]*>|<\/svg>\s*$/g, "");
  if (seal) {   // the Island Almanac mark beside the title, the pair centered on the page
    const ts = 58, r = 36, gap = 20, tw = T.width("lora600", "The Island Almanac", ts);
    const x0 = (W - (2 * r + gap + tw)) / 2;
    out.push(`<g transform="translate(${(x0 + r).toFixed(2)} 122) scale(${(r / 198).toFixed(4)}) translate(-200 -200)">${seal}</g>`);
    out.push(T.text("lora600", "The Island Almanac", x0 + 2 * r + gap, 146, ts));
  } else out.push(T.text("lora600", "The Island Almanac", W / 2, 146, 66, { anchor: "middle" }));
  out.push(T.text("inter600", "MARTHA'S VINEYARD · MASSACHUSETTS", W / 2, 176, 12, { anchor: "middle", tracking: 0.24, fill: C.label }));
  rule(198, 1);
  const os = oldStyle(y, m, d);
  const dateLine = (os ? "" : WEEKDAYS[D.t.getUTCDay()] + ", ") + `${MONTHS[m - 1]} ${d}, ${y}`;
  out.push(T.text("inter600", dateLine.toUpperCase(), W / 2, 225, 15, { anchor: "middle", tracking: 0.16 }));
  rule(242, 1); rule(249, 3);

  // story (left) and drawing (right)
  const colW = 372, top = 322;
  const kick = fact.kicker;
  out.push(T.text("inter600", kick.toUpperCase(), M, top, 14, { tracking: 0.12, fill: C.label }));
  let size = 36, lines;
  for (; size >= 20; size -= 1) {
    lines = T.wrap("lora500", fact.text, size, colW);
    if (lines.length * size * 1.3 <= 320) break;
  }
  let yy = top + 22 + size;
  for (const ln of lines) { out.push(T.text("lora500", ln, M, yy, size)); yy += size * 1.3; }
  const src = [fact.town && fact.town !== "Island-wide" ? fact.town : "", fact.src ? "Source: " + fact.src.replace(/^Wikipedia: .*/, "Wikipedia") : ""].filter(Boolean).join("  ·  ");
  out.push(T.text("inter500", src, M, yy - size * 1.3 + (compact ? 36 : 30), compact ? 16 : 12.5, { fill: C.muted }));

  const R = 152, cx = W - M - R, cy = 484;
  out.push(`<circle cx="${cx}" cy="${cy}" r="${R}" fill="${C.disc}"/>`);
  const body = (data.drawings[fact.art] || data.drawings.island);
  const sc = (R * 2 * 0.84) / 400;
  out.push(`<g class="art" transform="translate(${(cx - 200 * sc).toFixed(2)} ${(cy - 200 * sc).toFixed(2)}) scale(${sc.toFixed(4)})">${body}</g>`);

  // dedication
  const n = cleanNote(note);
  let panelTop = compact ? 728 : 738;
  if (n) {
    let ns = 30;
    while (ns > 18 && T.width("lora400i", n, ns) > CW - 120) ns -= 1;
    const nw = T.width("lora400i", n, ns);
    out.push(T.text("lora400i", n, W / 2, 702, ns, { anchor: "middle" }));
    out.push(`<rect x="${W / 2 - nw / 2 - 52}" y="692" width="30" height="2" fill="${C.accent}"/>`);
    out.push(`<rect x="${W / 2 + nw / 2 + 22}" y="692" width="30" height="2" fill="${C.accent}"/>`);
    panelTop = compact ? 744 : 752;
  }

  // three columns: weather, sun and moon, records / same year
  rule(panelTop, 1.5);
  // Small prints (6x8) keep all three columns, with type a little larger.
  const ncol = 3, k = compact ? 1.1 : 1;
  const colX = Array.from({ length: ncol }, (_, i) => M + i * CW / ncol), cw = CW / ncol, py = panelTop + 34 * k;
  for (const x of colX.slice(1)) out.push(`<rect x="${x - 0.5}" y="${panelTop + 18}" width="1" height="${948 - panelTop - 18}" fill="${C.rule}"/>`);
  const head = (i, s) => out.push(T.text("inter600", s.toUpperCase(), colX[i] + (i ? 22 : 0), py, 11.5 * k, { tracking: 0.12, fill: C.label }));
  const line = (i, s, yy, f = "inter500", sz = 15, fill = C.ink) => out.push(T.text(f, s, colX[i] + (i ? 22 : 0), py + (yy - py) * k, sz * k, { fill }));

  // Before Edgartown's weather records (1946), the first column tells another story from this date.
  const also = y < 1946 ? alsoThisDay(data, y, m, d, fact.text) : null;
  const wrapCol = (i, s, max) => {
    const all = T.wrap("lora400", s, 14.5 * k, cw - 30), ls = all.slice(0, max);
    if (all.length > max) ls[max - 1] = ls[max - 1].replace(/\W*\s*\S*$/, "\u2026");
    ls.forEach((s, j) => line(i, s, py + 30 + j * 20, "lora400", 14.5));
  };
  const wx = also ? null : weatherThatDay(history, y);
  if (also) {
    head(0, `Also on ${MONTHS[m - 1].slice(0, 3)} ${d} \u00B7 ${also.year}`);
    wrapCol(0, also.text, 5);
  } else if (wx) {
    head(0, "The weather that day");
    const hiS = wx.hi != null ? wx.hi + "°" : "–";
    out.push(T.text("lora500", hiS, colX[0], py + 64 * k, 54 * k));
    const hw = T.width("lora500", hiS, 54 * k);
    if (wx.lo != null) out.push(T.text("lora400", "/ " + wx.lo + "°", colX[0] + hw + 10, py + 64 * k, 28 * k, { fill: C.muted }));
    line(0, wx.wet, py + 98);
    line(0, "Edgartown station, NOAA", py + 124, "inter500", 12, C.muted);
  } else {
    head(0, "The weather that day");
    const msg = y < 1946 ? ["Edgartown's daily weather", "records begin in 1946."] : ["No reading was recorded", "at Edgartown that day."];
    line(0, msg[0], py + 40, "lora400", 17); line(0, msg[1], py + 64, "lora400", 17);
  }

  if (os) {
    head(1, "Old Style date");
    wrapCol(1, "The colonies kept the old Julian calendar until 1752, so this date is printed as it was recorded.", 5);
  } else {
    head(1, "Sun & moon");
    const sun = sunTimes(y, m, d), mo = moon(y, m, d);
    line(1, "Sunrise  " + clock(sun.rise), py + 38, "inter500", 16);
    line(1, "Sunset  " + clock(sun.set), py + 64, "inter500", 16);
    out.push(moonIcon(colX[1] + 22 + 12 * k, py + 99 * k, 12 * k, mo.p));
    out.push(T.text("inter500", mo.name, colX[1] + 22 + 34 * k, py + 104 * k, 15 * k));
  }

  const near = nearbyYear(data, y, [fact.text, also && also.text]);
  if (near) {
    head(2, near.head);
    const all = T.wrap("lora400", near.text, 14.5 * k, cw - 30), ls = all.slice(0, 5);
    if (all.length > 5) ls[4] = ls[4].replace(/\W*\s*\S*$/, "\u2026");
    ls.forEach((s, i) => line(2, s, py + 30 + i * 20, "lora400", 14.5));
  } else {
    const rec = recordsFor(history, y);
    head(2, `Records for ${MONTHS[m - 1].slice(0, 3)} ${d}`);
    if (rec) {
      line(2, `High  ${rec.hi.v}° in ${rec.hi.y}`, py + 38, "inter500", 16);
      line(2, `Low  ${rec.lo.v}° in ${rec.lo.y}`, py + 64, "inter500", 16);
      line(2, `Edgartown records since ${rec.since}`, py + 124, "inter500", 12, C.muted);
    }
  }

  // footer
  rule(964, 1.5);
  out.push(T.text("lora600", "Island Almanac", M, 997, 18));
  out.push(T.text("inter500", compact ? "islandalmanac.com" : "islandalmanac.com  ·  @island_almanac", W - M, 996, compact ? 16 : 12.5, { anchor: "end", fill: C.muted }));
  rule(1014, 1); rule(1021, 3);

  const css = drawingCss ? `<style>.art path,.art circle,.art rect,.art ellipse,.art polyline,.art line{fill:none;stroke:${C.ink};stroke-width:7;stroke-linecap:round;stroke-linejoin:round}.art .thin{stroke-width:4}.art .bold{stroke-width:12}.art .a{fill:${C.accent};stroke-width:5}.art .dot{fill:${C.ink}}.art .island{fill:${C.disc}}.art .gull{fill:#fff}.art .accentline{stroke:${C.accent};stroke-width:12}</style>` : "";
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}">${css}${out.join("")}</svg>`;
  return { svg, title: `${MONTHS[m - 1]} ${d}, ${y}`, fact };
}

export const FONT_FILES = {
  lora400: "Lora-Regular.ttf", lora500: "Lora-Medium.ttf", lora600: "Lora-SemiBold.ttf",
  lora400i: "Lora-Italic.ttf", inter500: "Inter-Medium.otf", inter600: "Inter-SemiBold.otf",
};
