// Render a keepsake print to PNG/JPEG with the same code the website preview uses.
//   node print/render.mjs 1986-06-14 "For Sarah & Tom" out.png [widthPx]
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import opentype from "opentype.js";
import { Resvg } from "@resvg/resvg-js";
import jpeg from "jpeg-js";
import { keepsake, FONT_FILES } from "../site/keepsake.js";

const SITE = path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "site");

let cache = null;
function load() {
  if (cache) return cache;
  const fonts = {};
  for (const [k, f] of Object.entries(FONT_FILES)) {
    const b = fs.readFileSync(path.join(SITE, "fonts", f));
    fonts[k] = opentype.parse(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength));
  }
  const data = JSON.parse(fs.readFileSync(path.join(SITE, "data.json"), "utf8"));
  cache = { fonts, data };
  return cache;
}

export function historyFor(date) {
  const p = path.join(SITE, "history", date.slice(5) + ".json");
  return fs.existsSync(p) ? JSON.parse(fs.readFileSync(p, "utf8")) : null;
}

export function renderPrint({ date, note, widthPx = 2400, data = null, history, compact = false, canvasH }) {
  const { fonts, data: local } = load();
  const { svg, title } = keepsake({ date, note, fonts, data: data || local,
                                    history: history === undefined ? historyFor(date) : history, compact, canvasH });
  const img = new Resvg(svg, { fitTo: { mode: "width", value: widthPx }, background: "#FBF5EA" }).render();
  const jpg = jpeg.encode({ data: img.pixels, width: img.width, height: img.height }, 92).data;
  return { svg, jpg, title, width: img.width, height: img.height };
}

// ---- the card that goes in the box (Prodigi A6 postcard insert, 105 x 148 mm) ----
const esc = t => String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

function wrapLines(text, font, size, maxW, maxLines) {
  const words = String(text).split(/\s+/).filter(Boolean), lines = [];
  let cur = "";
  for (const w of words) {
    const t = cur ? cur + " " + w : w;
    if (font.getAdvanceWidth(t, size) <= maxW || !cur) cur = t;
    else { lines.push(cur); cur = w; }
  }
  if (cur) lines.push(cur);
  if (lines.length > maxLines) { lines.length = maxLines; lines[maxLines - 1] += "…"; }
  return lines;
}

// Text drawn as outlines from the site's own fonts, so it looks the same everywhere.
function textPath(font, str, x, y, size, fill, anchor = "middle") {
  const w = font.getAdvanceWidth(str, size);
  const x0 = anchor === "middle" ? x - w / 2 : x;
  return `<path fill="${fill}" d="${font.getPath(str, x0, y, size).toPathData(2)}"/>`;
}

export function renderCard({ title, giftNote = "" }) {
  const { fonts, data } = load();
  const W = 1240, H = 1748, cx = W / 2, NAVY = "#042C53", GOLD = "#B7862B", SAND = "#FBF5EA";
  const sealVB = ((data.seal || "").match(/viewBox="([^"]+)"/) || [, "0 0 400 400"])[1];
  const seal = (data.seal || "").replace(/^[\s\S]*?<svg[^>]*>|<\/svg>\s*$/g, "");
  const out = [`<rect width="${W}" height="${H}" fill="${SAND}"/>`,
    `<rect x="60" y="60" width="${W - 120}" height="${H - 120}" fill="none" stroke="${GOLD}" stroke-width="3"/>`];
  if (seal) out.push(`<svg x="${cx - 110}" y="170" width="220" height="220" viewBox="${sealVB}">${seal}</svg>`);
  out.push(textPath(fonts.lora600, "Island Almanac", cx, 500, 88, NAVY));
  out.push(textPath(fonts.inter600, "MARTHA'S VINEYARD, ONE DAY AT A TIME", cx, 560, 26, GOLD));
  out.push(`<line x1="${cx - 160}" y1="640" x2="${cx + 160}" y2="640" stroke="${GOLD}" stroke-width="3"/>`);
  out.push(textPath(fonts.lora400i, "A day on Martha's Vineyard", cx, 760, 52, NAVY));
  out.push(textPath(fonts.lora600, title, cx, 860, 74, NAVY));
  const note = String(giftNote || "").replace(/\s+/g, " ").trim();
  const body = note || "Thank you for keeping a piece of island history.";
  const f = note ? fonts.lora400i : fonts.lora400, size = note ? 52 : 46;
  let y = 1040;
  for (const ln of wrapLines(note ? `“${body}”` : body, f, size, W - 280, 6)) {
    out.push(textPath(f, ln, cx, y, size, NAVY)); y += size * 1.38;
  }
  out.push(textPath(fonts.inter500, "islandalmanac.com  ·  @island_almanac", cx, H - 150, 30, NAVY));
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}">${out.join("")}</svg>`;
  const img = new Resvg(svg, { fitTo: { mode: "width", value: W }, background: SAND }).render();
  return jpeg.encode({ data: img.pixels, width: img.width, height: img.height }, 92).data;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const [date, note = "", out = "print.jpg", w = "3600"] = process.argv.slice(2);
  const { svg, jpg, width, height } = renderPrint({ date, note, widthPx: +w });
  fs.writeFileSync(out, jpg);
  fs.writeFileSync(out.replace(/\.\w+$/, ".svg"), svg);
  console.log("wrote", out, `${width}x${height}`, jpg.length, "bytes");
}
