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

export function sessionForm(body, env) {
  const D = validDate(body.date);
  const size = SHOP.sizes[body.size], frame = SHOP.frames[body.frame];
  if (!D || !size || !frame) return null;
  const note = cleanNote(body.note);
  const title = `${MONTHS[D.m - 1]} ${D.d}, ${D.y}`;
  const meta = { kind: "print", date: body.date, note, size: body.size, frame: body.frame };
  const f = new URLSearchParams({
    mode: "payment",
    success_url: `${env.SITE}/?order=success#print`,
    cancel_url: `${env.SITE}/#print-${body.date}`,
    "line_items[0][quantity]": "1",
    "line_items[0][price_data][currency]": "usd",
    "line_items[0][price_data][unit_amount]": String(size.price),
    "line_items[0][price_data][product_data][name]": `Framed almanac page: ${title}`,
    "line_items[0][price_data][product_data][description]":
      `${size.label}, ${frame.toLowerCase()} frame` + (note ? `. Your line: "${note}"` : ""),
    "shipping_address_collection[allowed_countries][0]": "US",
    "phone_number_collection[enabled]": "true",
    "automatic_tax[enabled]": env.STRIPE_TAX === "on" ? "true" : "false",
  });
  for (const [k, v] of Object.entries(meta)) {
    f.set(`metadata[${k}]`, v);
    f.set(`payment_intent_data[metadata][${k}]`, v);
  }
  return f;
}

async function checkout(req, env) {
  if (!env.STRIPE_SECRET_KEY) return json(req, { error: "not open yet" }, 503);
  let body;
  try { body = await req.json(); } catch { return json(req, { error: "bad request" }, 400); }
  const form = sessionForm(body, env);
  if (!form) return json(req, { error: "bad request" }, 400);
  const r = await fetch("https://api.stripe.com/v1/checkout/sessions", {
    method: "POST", body: form,
    headers: { authorization: `Bearer ${env.STRIPE_SECRET_KEY}`, "content-type": "application/x-www-form-urlencoded" },
  });
  const s = await r.json();
  if (!r.ok) { console.log("stripe error", s.error && s.error.message); return json(req, { error: "checkout failed" }, 502); }
  return json(req, { url: s.url });
}

// The print job and this worker both hold the Stripe key, so the upload password is derived from it.
async function assetToken(env) {
  if (!env.STRIPE_SECRET_KEY) return null;
  const h = await crypto.subtle.digest("SHA-256", new TextEncoder().encode("asset:" + env.STRIPE_SECRET_KEY));
  return [...new Uint8Array(h)].map(b => b.toString(16).padStart(2, "0")).join("");
}

async function asset(req, env, key) {
  if (!/^[a-f0-9]{40}\.jpg$/.test(key)) return new Response("not found", { status: 404 });
  if (req.method === "PUT") {
    const tok = await assetToken(env);
    if (!tok || req.headers.get("authorization") !== `Bearer ${tok}`)
      return new Response("forbidden", { status: 403 });
    await env.ASSETS.put(key, req.body, { expirationTtl: 60 * 60 * 24 * 60, metadata: { type: "image/jpeg" } });
    return new Response("ok");
  }
  if (req.method === "GET" || req.method === "HEAD") {
    const v = await env.ASSETS.get(key, "stream");
    if (!v) return new Response("not found", { status: 404 });
    return new Response(req.method === "HEAD" ? null : v, { headers: { "content-type": "image/jpeg", "cache-control": "private, max-age=3600" } });
  }
  return new Response("method not allowed", { status: 405 });
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: cors(req) });
    if (url.pathname === "/checkout" && req.method === "POST") return checkout(req, env);
    if (url.pathname.startsWith("/asset/")) return asset(req, env, url.pathname.slice(7));
    if (url.pathname === "/") return new Response("Island Almanac shop");
    return new Response("not found", { status: 404 });
  },
};
