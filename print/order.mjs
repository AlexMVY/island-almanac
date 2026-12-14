// Send paid framed-print orders to the print lab (Prodigi). Runs hourly from GitHub Actions.
//
// For each paid Stripe Checkout session from the last 10 days that has no lab order yet:
//   1. render the print from the live site's data (exactly what the customer previewed),
//   2. store the file on the shop worker under an unguessable name,
//   3. create the Prodigi order (the Stripe session id is the idempotency key, so a re-run
//      can never order twice),
//   4. write the lab's order id back onto the Stripe payment so it is skipped next time.
// Problems open a GitHub issue. This repo is public, so nothing about the customer (name,
// address, email, their line of text) is ever logged or put in an issue.
import crypto from "node:crypto";
import { execFileSync } from "node:child_process";
import os from "node:os";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { renderPrint, renderCard } from "./render.mjs";

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), "..");
const SHOP = JSON.parse(fs.readFileSync(path.join(ROOT, "site", "shop.json"), "utf8"));
const env = process.env;
const STRIPE = env.STRIPE_SECRET_KEY, PRODIGI = env.PRODIGI_API_KEY;
const ASSET_TOKEN = STRIPE ? crypto.createHash("sha256").update("asset:" + STRIPE).digest("hex") : "";   // same as the worker
const SHOP_API = (env.SHOP_API || "").replace(/\/$/, "");
const SITE = (env.SITE_URL || "https://islandalmanac.com").replace(/\/$/, "");
const PRODIGI_URL = env.PRODIGI_URL || (env.PRODIGI_ENV === "live" ? "https://api.prodigi.com/v4.0" : "https://api.sandbox.prodigi.com/v4.0");
const DRY = process.argv.includes("--dry-run");
const tail = id => "…" + String(id).slice(-8);

async function stripe(method, p, form) {
  const r = await fetch((env.STRIPE_API || "https://api.stripe.com/v1/") + p, {
    method, body: form ? new URLSearchParams(form) : undefined,
    headers: { authorization: `Bearer ${STRIPE}`, ...(form ? { "content-type": "application/x-www-form-urlencoded" } : {}) },
  });
  const j = await r.json();
  if (!r.ok) throw new Error(`Stripe ${r.status}: ${(j.error && j.error.message) || "error"}`);
  return j;
}

async function paidSessions() {
  const since = Math.floor(Date.now() / 1000) - 10 * 86400;
  const out = [];
  let after = "";
  for (;;) {
    const q = `checkout/sessions?limit=100&status=complete&created[gte]=${since}&expand[]=data.payment_intent.latest_charge` + (after ? `&starting_after=${after}` : "");
    const j = await stripe("GET", q);
    for (const s of j.data) if (s.metadata && (s.metadata.kind === "print" || s.metadata.kind === "calendar") && s.payment_status === "paid") out.push(s);
    if (!j.has_more) break;
    after = j.data[j.data.length - 1].id;
  }
  return out;
}

function recipient(s) {
  const ship = (s.collected_information && s.collected_information.shipping_details) || s.shipping_details;
  if (!ship || !ship.address) throw new Error("no shipping address on the session");
  const a = ship.address, c = s.customer_details || {};
  const rec = { name: ship.name || c.name, address: { line1: a.line1, line2: a.line2 || undefined,
    postalOrZipCode: a.postal_code, countryCode: a.country, townOrCity: a.city, stateOrCounty: a.state || undefined } };
  if (c.email) rec.email = c.email;
  if (c.phone) rec.phoneNumber = c.phone;
  return rec;
}

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
  "September", "October", "November", "December"];
const longDate = d => `${MONTHS[+d.slice(5, 7) - 1]} ${+d.slice(8, 10)}, ${d.slice(0, 4)}`;

async function getJSON(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${r.status} for ${url.replace(SITE, "site")}`);
  return r.json();
}

async function fulfil(s, liveData) {
  const m = s.metadata, size = SHOP.sizes[m.size], frame = m.frame;
  if (!size || !SHOP.frames[frame]) throw new Error("unknown size or frame on the session");
  const history = await getJSON(`${SITE}/history/${m.date.slice(5)}.json`).catch(() => null);
  const { jpg } = renderPrint({ date: m.date, note: m.note || "", widthPx: size.px, data: liveData, history, compact: !!size.compact });
  const key = crypto.createHash("sha256").update(s.id + ":" + ASSET_TOKEN).digest("hex").slice(0, 40) + ".jpg";
  const url = `${SHOP_API}/asset/${key}`;
  if (DRY) { fs.writeFileSync(path.join(ROOT, "out", `order-${s.id.slice(-8)}.jpg`), jpg); return "dry-run"; }
  const up = await fetch(url, { method: "PUT", body: jpg, headers: { authorization: `Bearer ${ASSET_TOKEN}`, "content-type": "image/jpeg" } });
  if (!up.ok) throw new Error(`storing the print file failed (${up.status})`);

  // The card in the box: the date, plus the buyer's gift note if they wrote one at checkout.
  let cardUrl = null;
  try {
    const gift = ((s.custom_fields || []).find(c => c.key === "giftnote") || {}).text;
    const card = renderCard({ title: longDate(m.date), giftNote: (gift && gift.value) || "" });
    const ckey = crypto.createHash("sha256").update(s.id + ":card:" + ASSET_TOKEN).digest("hex").slice(0, 40) + ".jpg";
    const cu = await fetch(`${SHOP_API}/asset/${ckey}`, { method: "PUT", body: card,
      headers: { authorization: `Bearer ${ASSET_TOKEN}`, "content-type": "image/jpeg" } });
    if (cu.ok) cardUrl = `${SHOP_API}/asset/${ckey}`;
  } catch (e) { console.log(`card for ${tail(s.id)} skipped: ${e.message}`); }

  const order = {
    merchantReference: s.id, idempotencyKey: s.id, shippingMethod: "Standard", recipient: recipient(s),
    items: [{ merchantReference: `${m.date}-${m.size}`, sku: size.sku, copies: 1, sizing: "fillPrintArea",
      attributes: { color: frame }, assets: [{ printArea: "default", url }] }],
    metadata: { date: m.date },
  };
  return await placeOrder(s, order, cardUrl);
}

// The calendar PDF is drawn by tools/calendar_pdf.py in headless Chromium. Its tools are only
// installed when there is a calendar to send, so print-only runs stay quick.
let pyReady = false;
function pySetup() {
  if (pyReady) return;
  execFileSync("bash", ["-c", "python3 -m pip install -q Pillow playwright pypdf && python3 -m playwright install --with-deps chromium >/dev/null"],
    { stdio: ["ignore", "ignore", "inherit"], cwd: ROOT });
  pyReady = true;
}

async function putAsset(key, body, type) {
  const r = await fetch(`${SHOP_API}/asset/${key}`, { method: "PUT", body,
    headers: { authorization: `Bearer ${ASSET_TOKEN}`, "content-type": type } });
  if (!r.ok) throw new Error(`storing the file failed (${r.status})`);
  return `${SHOP_API}/asset/${key}`;
}

async function fulfilCalendar(s) {
  const m = s.metadata, C = SHOP.calendar;
  if (!C || !/^\d{4}-\d{2}$/.test(m.start || "")) throw new Error("calendar session is missing its start month");
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "cal-"));
  const out = path.join(dir, "calendar.pdf");
  try {
    pySetup();
    execFileSync("python3", ["tools/calendar_pdf.py", "--start", m.start, "--out", out],
      { cwd: ROOT, stdio: ["ignore", "ignore", "inherit"] });
    const pdf = fs.readFileSync(out);
    if (DRY) { fs.mkdirSync(path.join(ROOT, "out"), { recursive: true }); fs.writeFileSync(path.join(ROOT, "out", `calendar-${s.id.slice(-8)}.pdf`), pdf); return "dry-run"; }
    const key = crypto.createHash("sha256").update(s.id + ":" + ASSET_TOKEN).digest("hex").slice(0, 40) + ".pdf";
    const url = await putAsset(key, pdf, "application/pdf");

    let cardUrl = null;
    try {
      const gift = ((s.custom_fields || []).find(c => c.key === "giftnote") || {}).text;
      const [y, mo] = m.start.split("-").map(Number);
      const card = renderCard({ title: mo === 1 ? `A year on the island, ${y}` : `A year on the island from ${MONTHS[mo - 1]} ${y}`,
        giftNote: (gift && gift.value) || "" });
      const ckey = crypto.createHash("sha256").update(s.id + ":card:" + ASSET_TOKEN).digest("hex").slice(0, 40) + ".jpg";
      cardUrl = await putAsset(ckey, card, "image/jpeg");
    } catch (e) { console.log(`card for ${tail(s.id)} skipped: ${e.message}`); }

    const order = {
      merchantReference: s.id, idempotencyKey: s.id, shippingMethod: "Standard", recipient: recipient(s),
      items: [{ merchantReference: `calendar-${m.start}`, sku: C.sku, copies: 1, sizing: "fillPrintArea",
        attributes: {}, assets: [{ printArea: "default", url }] }],
      metadata: { calendar: m.start },
    };
    return await placeOrder(s, order, cardUrl);
  } finally { fs.rmSync(dir, { recursive: true, force: true }); }
}

async function placeOrder(s, order, cardUrl) {
  if (cardUrl) order.branding = { postcard: { url: cardUrl } };
  const send = o => fetch(`${PRODIGI_URL}/Orders`, { method: "POST", body: JSON.stringify(o),
    headers: { "X-API-Key": PRODIGI, "content-type": "application/json" } });
  let r = await send(order), j = await r.json().catch(() => ({}));
  if ((!r.ok || !(j.order && j.order.id)) && order.branding) {   // a lab that can't add inserts: send the item alone
    console.log(`order ${tail(s.id)}: card not accepted (${j.outcome || r.status}); sending without it`);
    delete order.branding;
    r = await send(order); j = await r.json().catch(() => ({}));
  }
  const id = j.order && j.order.id;
  if (!r.ok || !id) {
    const why = (j.failures && JSON.stringify(Object.keys(j.failures))) || j.outcome || r.status;
    throw new Error(`Prodigi did not accept the order (${why})`);
  }
  await stripe("POST", `payment_intents/${s.payment_intent.id}`, { "metadata[prodigi_order]": id });
  await orderEmail(s).catch(e => console.log(`order email for ${tail(s.id)} failed: ${e.message}`));
  return id;
}

// "We've got your order": a short note from hello@ once the order is with the print lab.
let MAILER = null;
async function mailer() {
  if (!env.SMTP_USER || !env.SMTP_PASS) return null;
  if (!MAILER) {
    const nodemailer = (await import("nodemailer")).default;
    MAILER = nodemailer.createTransport({ host: env.SMTP_HOST || "smtp.gmail.com", port: 465, secure: true,
      auth: { user: env.SMTP_USER, pass: env.SMTP_PASS } });
  }
  return MAILER;
}
async function orderEmail(s) {
  const to = s.customer_details && s.customer_details.email, mail = await mailer();
  if (!to || !mail || DRY) return;
  const cal = s.metadata.kind === "calendar";
  const what = cal ? "Island Almanac calendar" : "framed almanac page";
  let detail;
  if (cal) {
    const [y, mo] = s.metadata.start.split("-").map(Number);
    detail = mo === 1 ? ` for ${y}` : ` starting ${MONTHS[mo - 1]} ${y}`;
  } else detail = ` for ${longDate(s.metadata.date)}`;
  const text = `Thank you for your order!\n\nYour ${what}${detail} is now with our print studio. `
    + (cal ? "It's printed to order, wire-bound and packed, and usually ships within about a week."
           : "It's printed, framed and packed to order, and usually ships within about a week.")
    + `\n\nWe'll email you again with tracking as soon as it's on its way. Your payment receipt comes separately from Stripe.`
    + `\n\nWhile you wait, there's a new island story every morning on Instagram: https://www.instagram.com/island_almanac/`
    + `\n\nIsland Almanac\nislandalmanac.com\nQuestions? Just reply to this email.`;
  await mail.sendMail({ from: MAIL_FROM, replyTo: "hello@islandalmanac.com", to, subject: `We've got your order: your ${what}`, text });
  await stripe("POST", `payment_intents/${s.payment_intent.id}`, { "metadata[order_email]": new Date().toISOString().slice(0, 10) });
  console.log(`order email for ${tail(s.id)} sent`);
}

// ---- "Your order is on its way": once Prodigi reports a shipment with tracking, email the buyer once.
// Sent from the shop's Google Workspace mailbox (SMTP_USER / SMTP_PASS app password). Without them this does nothing.
const MAIL_FROM = env.MAIL_FROM || "Island Almanac <hello@islandalmanac.com>";
async function shippedEmails() {
  const mail = await mailer();
  if (!mail) { console.log("Shipping emails not set up yet; skipping."); return; }
  try { await mail.verify(); console.log("Mailbox sign-in OK."); }
  catch (e) { console.log("Mailbox sign-in failed: " + String(e.message).slice(0, 120)); return; }
  const since = Math.floor(Date.now() / 1000) - 30 * 86400;
  let after = "", sent = 0;
  for (;;) {
    const j = await stripe("GET", `checkout/sessions?limit=100&status=complete&created[gte]=${since}&expand[]=data.payment_intent.latest_charge` + (after ? `&starting_after=${after}` : ""));
    for (const s of j.data) {
      const pi = s.payment_intent, md = (pi && pi.metadata) || {};
      if (!md.prodigi_order || md.shipped_email || !s.metadata || !["print", "calendar"].includes(s.metadata.kind)) continue;
      const to = s.customer_details && s.customer_details.email;
      if (!to) continue;
      try {
        const r = await fetch(`${PRODIGI_URL}/Orders/${md.prodigi_order}`, { headers: { "X-API-Key": PRODIGI } });
        const o = (await r.json()).order;
        const sh = o && (o.shipments || []).find(x => x.tracking && (x.tracking.url || x.tracking.number));
        if (!sh) { await delayAlert(mail, s, pi, md, o); continue; }
        const what = s.metadata.kind === "calendar" ? "Island Almanac calendar" : "framed almanac page";
        const track = sh.tracking.url || "";
        const carrier = (sh.carrier && sh.carrier.name) || "the carrier";
        const text = `Good news: your ${what} has shipped with ${carrier}.\n\n`
          + (track ? `Track it here: ${track}\n` : `Tracking number: ${sh.tracking.number}\n`)
          + `\nIt usually arrives within a week of shipping. Thank you for your order, and for following along with the island's stories.\n\n`
          + `Island Almanac\nislandalmanac.com · @island_almanac on Instagram\nQuestions? Just reply to this email.`;
        if (!DRY) await mail.sendMail({ from: MAIL_FROM, replyTo: "hello@islandalmanac.com", to,
          subject: `Your ${what} is on its way`, text });
        if (!DRY) await stripe("POST", `payment_intents/${pi.id}`, { "metadata[shipped_email]": new Date().toISOString().slice(0, 10) });
        sent++;
        console.log(`shipping email for ${tail(s.id)}${DRY ? " (dry run)" : ""}`);
      } catch (e) { console.log(`shipping email for ${tail(s.id)} failed: ${e.message}`); }
    }
    if (!j.has_more) break;
    after = j.data[j.data.length - 1].id;
  }
  console.log(`${sent} shipping emails sent.`);
}

// ---- Delay alert: the site promises delivery in 6-10 business days (prints) or 8-14 (calendars). If an
// order still hasn't shipped three business days before that promise runs out, email the owner once
// (SMTP_USER, or ALERT_TO) so the buyer can be told of the delay and offered a refund, as the FTC's
// mail-order rule requires. The email carries no customer details: look the order up in Stripe.
const PROMISE = { print: 10, calendar: 14 };            // business days, as on the site and checkout
const businessDaysSince = (t0, now = Date.now()) => {
  let n = 0;
  for (let d = new Date(t0 * 1000); ; ) {
    d.setUTCDate(d.getUTCDate() + 1);
    if (d.getTime() > now) return n;
    const w = d.getUTCDay();
    if (w !== 0 && w !== 6) n++;
  }
};
async function delayAlert(mail, s, pi, md, o) {
  const kind = s.metadata.kind, max = PROMISE[kind] || 10;
  const days = businessDaysSince(s.created);
  if (md.delay_alert || days < max - 3) return;
  const to = env.ALERT_TO || env.SMTP_USER;
  if (!to) return;
  const what = kind === "calendar" ? "wall calendar" : "framed print";
  const stage = (o && o.status && o.status.stage) || "unknown";
  const text = `A ${what} order has not shipped yet, ${days} business days after it was paid.\n\n`
    + `The site promises delivery within ${max} business days. If it won't make that, the buyer needs to hear `
    + `before then, with a new expected date and the choice of a full refund.\n\n`
    + `- Stripe checkout session ending ${s.id.slice(-8)} (Stripe dashboard > Payments)\n`
    + `- Prodigi order ${md.prodigi_order}, status: ${stage}\n\n`
    + `Next steps: check the order in the Prodigi dashboard, then email the buyer from hello@islandalmanac.com. `
    + `If they want a refund, refund it in Stripe and cancel it in Prodigi if it hasn't printed.\n\n`
    + `This alert is sent once per order.`;
  if (!DRY) await mail.sendMail({ from: MAIL_FROM, to, subject: `Order running late: ${what} ${s.id.slice(-8)}`, text });
  if (!DRY) await stripe("POST", `payment_intents/${pi.id}`, { "metadata[delay_alert]": new Date().toISOString().slice(0, 10) });
  console.log(`delay alert for ${tail(s.id)} (${days} business days)${DRY ? " (dry run)" : ""}`);
}

async function openIssue(s, err) {
  if (!env.GITHUB_TOKEN || !env.GITHUB_REPOSITORY) return;
  const title = `Print order needs attention: ${tail(s.id)}`;
  const api = `https://api.github.com/repos/${env.GITHUB_REPOSITORY}`;
  const h = { authorization: `Bearer ${env.GITHUB_TOKEN}`, accept: "application/vnd.github+json" };
  const open = await (await fetch(`${api}/issues?state=open&labels=print-order&per_page=100`, { headers: h })).json();
  if (Array.isArray(open) && open.some(i => i.title === title)) return;
  await fetch(`${api}/issues`, { method: "POST", headers: h, body: JSON.stringify({ title, labels: ["print-order"],
    body: `A paid print order could not be sent to the print lab.\n\n- Stripe checkout session ending **${s.id.slice(-8)}** (find it in the Stripe dashboard under Payments)\n- Problem: ${String(err.message).slice(0, 300)}\n\nThe hourly job keeps retrying. Close this issue once it's sorted.` }) });
}

async function main() {
  if (!STRIPE || !PRODIGI || !ASSET_TOKEN || !SHOP_API) { console.log("Shop not set up yet; nothing to do."); return; }
  const sessions = await paidSessions();
  await shippedEmails().catch(e => console.log("shipping emails:", e.message));
  // Orders wait two hours before going to the printer, so a buyer can email to cancel; an order
  // refunded in Stripe during that time (fully or partly) is never sent.
  const HOLD_S = 2 * 3600, now = Date.now() / 1000;
  const refunded = s => { const c = s.payment_intent && s.payment_intent.latest_charge; return !!(c && typeof c === "object" && (c.refunded || c.amount_refunded > 0)); };
  const unsent = sessions.filter(s => !(s.payment_intent && s.payment_intent.metadata && s.payment_intent.metadata.prodigi_order));
  const held = unsent.filter(s => now - s.created < HOLD_S).length, cancelled = unsent.filter(refunded).length;
  const todo = unsent.filter(s => now - s.created >= HOLD_S && !refunded(s));
  console.log(`${sessions.length} paid orders in the last 10 days, ${todo.length} to send, ${held} in the two-hour hold, ${cancelled} refunded.`);
  if (!todo.length) return;
  const liveData = todo.some(s => s.metadata.kind === "print") ? await getJSON(`${SITE}/data.json`) : null;
  let failed = 0;
  for (const s of todo) {
    try { console.log(`sent ${s.metadata.kind} ${tail(s.id)} -> ${s.metadata.kind === "calendar" ? await fulfilCalendar(s) : await fulfil(s, liveData)}`); }
    catch (e) { failed++; console.log(`FAILED ${tail(s.id)}: ${e.message}`); await openIssue(s, e).catch(() => {}); }
  }
  if (failed) process.exitCode = 1;
}

main().catch(e => { console.log("order job error:", e.message); process.exitCode = 1; });
