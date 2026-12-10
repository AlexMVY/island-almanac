// Print Prodigi's current cost (item + US shipping) for each size in site/shop.json.
import fs from "node:fs";
const SHOP = JSON.parse(fs.readFileSync(new URL("../site/shop.json", import.meta.url)));
const live = process.env.PRODIGI_ENV === "live";
const base = live ? "https://api.prodigi.com/v4.0" : "https://api.sandbox.prodigi.com/v4.0";
for (const [size, s] of Object.entries(SHOP.sizes)) {
  for (const method of ["Budget", "Standard"]) {
    const r = await fetch(`${base}/quotes`, { method: "POST", headers: { "X-API-Key": process.env.PRODIGI_API_KEY, "content-type": "application/json" },
      body: JSON.stringify({ shippingMethod: method, destinationCountryCode: "US", currencyCode: "USD",
        items: [{ sku: s.sku, copies: 1, attributes: { color: "black" }, assets: [{ printArea: "default" }] }] }) });
    const j = await r.json().catch(() => ({}));
    const q = j.quotes && j.quotes[0];
    if (!q) { console.log(size, method, "no quote", r.status, j.outcome || ""); continue; }
    const c = q.costSummary;
    console.log(`${size} ${method}: item ${c.items.amount} + shipping ${c.shipping.amount} = ${c.totalCost.amount} ${c.totalCost.currency}` + (c.totalTax ? ` (tax ${c.totalTax.amount})` : ""));
  }
}
