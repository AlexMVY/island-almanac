// Print Prodigi's current cost (item + US shipping) for each size in site/shop.json,
// plus any extra SKUs given on the command line.
import fs from "node:fs";
const SHOP = JSON.parse(fs.readFileSync(new URL("../site/shop.json", import.meta.url)));
const k = (process.env.PRODIGI_API_KEY || "").trim();
const base = process.env.PRODIGI_ENV === "live" ? "https://api.prodigi.com/v4.0" : "https://api.sandbox.prodigi.com/v4.0";
const skus = [...Object.values(SHOP.sizes).map(s => s.sku), ...process.argv.slice(2)];
for (const sku of skus) {
  const pr = await fetch(`${base}/products/${sku}`, { headers: { "X-API-Key": k } }).then(r => r.json()).catch(() => ({}));
  if (pr.product) console.log(`${sku}: ${pr.product.description} | attributes ${JSON.stringify(pr.product.attributes)} | size ${JSON.stringify(pr.product.printAreas)} | variant0 ${JSON.stringify((pr.product.variants||[])[0])}`);
  const r = await fetch(`${base}/quotes`, { method: "POST", headers: { "X-API-Key": k, "content-type": "application/json" },
    body: JSON.stringify({ shippingMethod: "Standard", destinationCountryCode: "US", currencyCode: "USD",
      items: [{ sku, copies: 1, attributes: sku.startsWith("CALENDAR") ? {} : { color: "black" }, assets: [{ printArea: "default" }] }] }) });
  const j = await r.json().catch(() => ({}));
  const q = j.quotes && j.quotes[0];
  if (!q) { console.log(`${sku}: not available (${r.status} ${j.outcome || ""}) ${JSON.stringify(j.failures || j).slice(0, 300)}`); continue; }
  const c = q.costSummary, ship = q.shipments && q.shipments[0];
  console.log(`${sku}: item ${c.items.amount} + shipping ${c.shipping.amount} = ${c.totalCost.amount} USD` + (ship ? ` from ${ship.fulfillmentLocation && ship.fulfillmentLocation.countryCode}` : ""));
}
