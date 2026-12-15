// Island Almanac shop: opens a Stripe Checkout page for a framed print, and briefly hosts
// finished print files so the print lab can download them. Orders themselves are sent to
// the lab by the GitHub job in .github/workflows/print-orders.yml.
import SHOP from "../site/shop.json";

const ORIGINS = /^https?:\/\/(www\.)?islandalmanac\.com$|^http:\/\/localhost(:\d+)?$/;
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
  "September", "October", "November", "December"];

function cors(req) {
  const o = req.headers.get("origin") || "";
  return ORIGINS.test(o) ? { "access-control-allow-origin": o, "vary": "origin",
    "access-control-allow-methods": "POST, OPTIONS", "access-control-allow-headers": "content-type" } : {};
}
const json = (req, body, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json", ...cors(req) } });

export function validDate(s, now = Date.now()) {
  const r = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(s || ""));
  if (!r) return null;
  const [y, m, d] = [+r[1], +r[2], +r[3]];
  const t = new Date(Date.UTC(y, m - 1, d));
  if (t.getUTCFullYear() !== y || t.getUTCMonth() !== m - 1 || t.getUTCDate() !== d) return null;
  if (y < 1850 || t.getTime() > now + 864e5) return null;
  return { y, m, d };
}
export function cleanNote(s) {
  return String(s || "").normalize("NFC").replace(/[‘’]/g, "'").replace(/[“”]/g, '"')
    .replace(/[^\x20-\x7E -ÿ–—…&]/g, "").replace(/[<>{}]/g, "").replace(/\s+/g, " ").trim().slice(0, 60);
}

// Text around the Pay button. Every policy fact here is also on /shipping-returns/; keep them in step.
export const POLICY = "**Made to order.** To cancel, email hello@islandalmanac.com within 2 hours. "
  + "Damage or misprints reported within 15 days are reprinted or refunded. "
  + "[Shipping and returns](https://islandalmanac.com/shipping-returns/)";
const GIFT = " Add a gift note below and it goes in the box on a card.";

// Delivery promise shown at checkout: Prodigi makes and frames in 2-4 business days, then US standard shipping.
export const DELIVERY = { min: 6, max: 10 };

export function sessionForm(body, env, previewUrl = null) {
  const D = validDate(body.date);
  const size = SHOP.sizes[body.size], frame = SHOP.frames[body.frame];
  if (!D || !size || !frame) return null;
  const note = cleanNote(body.note);
  const title = `${MONTHS[D.m - 1]} ${D.d}, ${D.y}`;
  const meta = { kind: "print", date: body.date, note, size: body.size, frame: body.frame };
  const f = new URLSearchParams({
    mode: "payment",
    success_url: `${env.SITE}/frame/?order=success#print`,
    cancel_url: `${env.SITE}/frame/#print-${body.date}`,
    "line_items[0][quantity]": "1",
    "line_items[0][price_data][currency]": "usd",
    "line_items[0][price_data][unit_amount]": String(size.price),
    "line_items[0][price_data][product_data][name]": `Framed almanac page: ${title}`,
    "line_items[0][price_data][product_data][description]":
      `Your day in island history, ${size.label}, in a ${frame.toLowerCase()} frame`
      + (note ? `. Your line: "${note}"` : ""),
    "shipping_address_collection[allowed_countries][0]": "US",
    "shipping_options[0][shipping_rate_data][type]": "fixed_amount",
    "shipping_options[0][shipping_rate_data][display_name]": "Free shipping",
    "shipping_options[0][shipping_rate_data][fixed_amount][amount]": "0",
    "shipping_options[0][shipping_rate_data][fixed_amount][currency]": "usd",
    "shipping_options[0][shipping_rate_data][delivery_estimate][minimum][unit]": "business_day",
    "shipping_options[0][shipping_rate_data][delivery_estimate][minimum][value]": String(DELIVERY.min),
    "shipping_options[0][shipping_rate_data][delivery_estimate][maximum][unit]": "business_day",
    "shipping_options[0][shipping_rate_data][delivery_estimate][maximum][value]": String(DELIVERY.max),
    "custom_text[shipping_address][message]": "Printed on archival fine-art paper, framed behind acrylic "
      + "and shipped free from our US print studio." + GIFT,
    "custom_text[submit][message]": POLICY,
    "custom_fields[0][key]": "giftnote",
    "custom_fields[0][label][type]": "custom",
    "custom_fields[0][label][custom]": "Gift note for the enclosed card (optional)",
    "custom_fields[0][type]": "text",
    "custom_fields[0][optional]": "true",
    "custom_fields[0][text][maximum_length]": "200",
    "phone_number_collection[enabled]": "true",
    "automatic_tax[enabled]": env.STRIPE_TAX === "on" ? "true" : "false",
  });
  if (previewUrl) f.set("line_items[0][price_data][product_data][images][0]", previewUrl);
  for (const [k, v] of Object.entries(meta)) {
    f.set(`metadata[${k}]`, v);
    f.set(`payment_intent_data[metadata][${k}]`, v);
  }
  return f;
}

// Wall calendar: 12 months from the chosen start month.
export const DELIVERY_CAL = { min: 8, max: 14 };
export function calendarStarts(now = new Date()) {
  const out = [], y0 = now.getUTCFullYear(), m0 = now.getUTCMonth();   // this month through the next 13
  for (let i = 0; i < 14; i++) {
    const y = y0 + Math.floor((m0 + i) / 12), m = (m0 + i) % 12 + 1;
    out.push(`${y}-${String(m).padStart(2, "0")}`);
  }
  return out;
}
export function calendarForm(body, env, now = new Date()) {
  const C = SHOP.calendar, start = String(body.start || "");
  if (!C || !calendarStarts(now).includes(start)) return null;
  const [y, m] = start.split("-").map(Number);
  const span = m === 1 ? String(y) : `${MONTHS[m - 1]} ${y} to ${MONTHS[(m + 10) % 12]} ${y + 1}`;
  const f = new URLSearchParams({
    mode: "payment",
    success_url: `${env.SITE}/?order=success#calendar`,
    cancel_url: `${env.SITE}/#calendar`,
    "line_items[0][quantity]": "1",
    "line_items[0][price_data][currency]": "usd",
    "line_items[0][price_data][unit_amount]": String(C.price),
    "line_items[0][price_data][product_data][name]": `Island Almanac wall calendar: ${span}`,
    "line_items[0][price_data][product_data][description]":
      "Twelve illustrated months, with a true Martha's Vineyard story in every day square",
    "line_items[0][price_data][product_data][images][0]": C.image,
    "shipping_address_collection[allowed_countries][0]": "US",
    "shipping_options[0][shipping_rate_data][type]": "fixed_amount",
    "shipping_options[0][shipping_rate_data][display_name]": "Free shipping",
    "shipping_options[0][shipping_rate_data][fixed_amount][amount]": "0",
    "shipping_options[0][shipping_rate_data][fixed_amount][currency]": "usd",
    "shipping_options[0][shipping_rate_data][delivery_estimate][minimum][unit]": "business_day",
    "shipping_options[0][shipping_rate_data][delivery_estimate][minimum][value]": String(DELIVERY_CAL.min),
    "shipping_options[0][shipping_rate_data][delivery_estimate][maximum][unit]": "business_day",
    "shipping_options[0][shipping_rate_data][delivery_estimate][maximum][value]": String(DELIVERY_CAL.max),
    "custom_text[shipping_address][message]": "Printed on heavy silk-matte paper, wire-bound "
      + "and shipped free from our US print studio." + GIFT,
    "custom_text[submit][message]": POLICY,
    "custom_fields[0][key]": "giftnote",
    "custom_fields[0][label][type]": "custom",
    "custom_fields[0][label][custom]": "Gift note for the enclosed card (optional)",
    "custom_fields[0][type]": "text",
    "custom_fields[0][optional]": "true",
    "custom_fields[0][text][maximum_length]": "200",
    "phone_number_collection[enabled]": "true",
    "automatic_tax[enabled]": env.STRIPE_TAX === "on" ? "true" : "false",
  });
  for (const [k, v] of Object.entries({ kind: "calendar", start })) {
    f.set(`metadata[${k}]`, v);
    f.set(`payment_intent_data[metadata][${k}]`, v);
  }
  return f;
}

async function checkout(req, env) {
  if (!env.STRIPE_SECRET_KEY) return json(req, { error: "not open yet" }, 503);
  let body;
  try { body = await req.json(); } catch { return json(req, { error: "bad request" }, 400); }
  let preview = null;   // the customer's own page, uploaded by the site a moment before
  if (/^[a-f0-9]{40}$/.test(String(body.preview || "")) && await env.ASSETS.get("p-" + body.preview, "stream"))
    preview = `${new URL(req.url).origin}/preview/${body.preview}.jpg`;
  const form = body.kind === "calendar" ? calendarForm(body, env) : sessionForm(body, env, preview);
  if (!form) return json(req, { error: "bad request" }, 400);
  const r = await fetch("https://api.stripe.com/v1/checkout/sessions", {
    method: "POST", body: form,
    headers: { authorization: `Bearer ${env.STRIPE_SECRET_KEY}`, "content-type": "application/x-www-form-urlencoded" },
  });
  const s = await r.json();
  if (!r.ok) { console.log("stripe error", s.error && s.error.message); return json(req, { error: "checkout failed" }, 502); }
  return json(req, { url: s.url });
}

// The site uploads a small JPEG of the customer's preview so Stripe Checkout can show it.
async function previewUpload(req, env) {
  const len = +(req.headers.get("content-length") || 0);
  if (!len || len > 500_000) return json(req, { error: "too large" }, 413);
  const buf = new Uint8Array(await req.arrayBuffer());
  if (buf.length > 500_000 || buf[0] !== 0xFF || buf[1] !== 0xD8) return json(req, { error: "not a jpeg" }, 400);
  const key = [...crypto.getRandomValues(new Uint8Array(20))].map(b => b.toString(16).padStart(2, "0")).join("");
  await env.ASSETS.put("p-" + key, buf, { expirationTtl: 60 * 60 * 24 * 3, metadata: { type: "image/jpeg" } });
  return json(req, { key });
}
async function previewGet(req, env, name) {
  const m = /^([a-f0-9]{40})\.jpg$/.exec(name);
  const v = m && await env.ASSETS.get("p-" + m[1], "stream");
  if (!v) return new Response("not found", { status: 404 });
  return new Response(v, { headers: { "content-type": "image/jpeg", "cache-control": "public, max-age=86400" } });
}

// The print job and this worker both hold the Stripe key, so the upload password is derived from it.
async function assetToken(env) {
  if (!env.STRIPE_SECRET_KEY) return null;
  const h = await crypto.subtle.digest("SHA-256", new TextEncoder().encode("asset:" + env.STRIPE_SECRET_KEY));
  return [...new Uint8Array(h)].map(b => b.toString(16).padStart(2, "0")).join("");
}

async function asset(req, env, key) {
  if (!/^[a-f0-9]{40}\.(jpg|pdf)$/.test(key)) return new Response("not found", { status: 404 });
  const type = key.endsWith(".pdf") ? "application/pdf" : "image/jpeg";
  if (req.method === "PUT") {
    const tok = await assetToken(env);
    if (!tok || req.headers.get("authorization") !== `Bearer ${tok}`)
      return new Response("forbidden", { status: 403 });
    await env.ASSETS.put(key, req.body, { expirationTtl: 60 * 60 * 24 * 60, metadata: { type } });
    return new Response("ok");
  }
  if (req.method === "GET" || req.method === "HEAD") {
    const v = await env.ASSETS.get(key, "stream");
    if (!v) return new Response("not found", { status: 404 });
    return new Response(req.method === "HEAD" ? null : v, { headers: { "content-type": type, "cache-control": "private, max-age=3600" } });
  }
  return new Response("method not allowed", { status: 405 });
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: cors(req) });
    if (url.pathname === "/checkout" && req.method === "POST") return checkout(req, env);
    if (url.pathname.startsWith("/asset/")) return asset(req, env, url.pathname.slice(7));
    if (url.pathname === "/preview" && req.method === "POST") return previewUpload(req, env);
    if (url.pathname.startsWith("/preview/") && req.method === "GET") return previewGet(req, env, url.pathname.slice(9));
    if (url.pathname === "/") return new Response("Island Almanac shop");
    return new Response("not found", { status: 404 });
  },
};
