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

export function renderPrint({ date, note, widthPx = 2400, data = null, history, compact = false }) {
  const { fonts, data: local } = load();
  const { svg, title } = keepsake({ date, note, fonts, data: data || local,
                                    history: history === undefined ? historyFor(date) : history, compact });
  const img = new Resvg(svg, { fitTo: { mode: "width", value: widthPx }, background: "#FBF5EA" }).render();
  const jpg = jpeg.encode({ data: img.pixels, width: img.width, height: img.height }, 92).data;
  return { svg, jpg, title, width: img.width, height: img.height };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const [date, note = "", out = "print.jpg", w = "3600"] = process.argv.slice(2);
  const { svg, jpg, width, height } = renderPrint({ date, note, widthPx: +w });
  fs.writeFileSync(out, jpg);
  fs.writeFileSync(out.replace(/\.\w+$/, ".svg"), svg);
  console.log("wrote", out, `${width}x${height}`, jpg.length, "bytes");
}
