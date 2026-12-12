# Framed prints: how the shop works and how to switch it on

**Flow:** islandalmanac.com preview → "Order framed print" → shop worker (Cloudflare) opens a
Stripe Checkout page → customer pays → the hourly **Print orders** GitHub job finds the paid
order, renders the print with `site/keepsake.js` (the same code as the preview), stores the
file on the worker, and places the order with Prodigi, which prints, frames and ships it.
If anything fails, the job opens a GitHub issue labelled `print-order` (no customer details).

Prices, sizes, Prodigi SKUs and frame colours live in `site/shop.json`.

## Accounts (owner does these; never paste keys into chat)

1. **Stripe**: create an account. In *test mode*, create a restricted key with
   Checkout Sessions: Write and PaymentIntents: Write. Save it as the GitHub secret
   `STRIPE_SECRET_KEY`. Turn on email receipts (Settings > Customer emails).
2. **Prodigi**: create an account and copy the *sandbox* API key into the GitHub secret
   `PRODIGI_API_KEY`. Before going live, add a payment card in Prodigi (it bills per order).
3. **Cloudflare** (free): open Workers & Pages once so a workers.dev subdomain is set up.
   Create an API token with Account > Workers Scripts: Edit, Account > Workers KV Storage: Edit,
   Account > Account Settings: Read. Save it as the GitHub secret `CLOUDFLARE_API_TOKEN`.

## Then (Claude can do these)

4. Run the **Shop worker** workflow. Its last line prints the worker address.
5. Put `https://island-almanac-shop.islandalmanac.workers.dev/checkout` in `site/shop.json` as `checkout`
   (the order job already points at the worker).
6. Test: order with Stripe's test card 4242 4242 4242 4242, run **Print orders**, and check
   the order appears in the Prodigi sandbox dashboard.
7. Go live: swap both secrets for live keys, set the repo variable `PRODIGI_ENV=live`,
   and re-run **Shop worker**.

## Wall calendar

The home page's calendar section sends `kind: "calendar"` to the worker, which opens a Stripe
Checkout page (price and SKU in `site/shop.json` under `calendar`). The hourly job draws the
buyer's 26-page PDF with `tools/calendar_pdf.py` (headless Chromium, installed only when a
calendar order is waiting), stores it on the worker and orders `CALENDAR-A4-L-UNDATED` from
Prodigi. The month pages come from `islandmorning/almanac_data/calendar_plan.json` and the
day squares from `calendar_hooks.py`. Preview a calendar locally with
`python tools/calendar_pdf.py --start 2027-01 --out calendar.pdf --png pages/`.
