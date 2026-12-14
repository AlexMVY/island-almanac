"""Policy pages: /privacy/, /terms/ and /shipping-returns/, built with the site's page template.

Called from build_pages.build(). Plain language; the owner's name and address stay off these pages
(hello@islandalmanac.com is the contact). Keep the facts here in step with how the shop actually works:
print/order.mjs (two-hour hold, order and tracking emails), worker/index.js (US shipping, delivery
estimates, checkout note) and site/shop.json (prices).
"""
from __future__ import annotations

EFFECTIVE = "December 14, 2026"
CONTACT = '<a href="mailto:hello@islandalmanac.com">hello@islandalmanac.com</a>'

PRIVACY = f"""
<p class="kick">Island Almanac</p>
<h1>Privacy policy</h1>
<p class="lede">Effective {EFFECTIVE}. Island Almanac collects as little as it can: nothing when you browse, and only
what's needed to print and ship an order when you buy one.</p>

<h2>When you browse</h2>
<p>The site has no accounts, no ads, no analytics and no tracking. It sets no cookies and stores nothing in your browser,
and its fonts and pictures are served from this site rather than from other companies. The site is hosted on GitHub Pages;
like any web host, GitHub briefly keeps standard server logs, including IP addresses, for security
(<a href="https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement">GitHub's privacy statement</a>).</p>
<p>Share buttons use your own device's share sheet; nothing about what you share is sent to us. Links to Instagram,
Wikipedia and other sources take you to sites with their own privacy policies.</p>

<h2>When you place an order</h2>
<p>Checkout is run by <a href="https://stripe.com/privacy">Stripe</a>. Stripe collects your payment details; we never see or
store your card number. From Stripe we receive what's needed to fill the order: your name, email address, shipping address,
what you ordered, and anything you add to it, such as a date, a line of text or a gift note.</p>
<p>We share that order information only with the companies that help us fill it:</p>
<ul>
<li><a href="https://www.prodigi.com/">Prodigi</a>, our print studio, which prints and ships your order;</li>
<li>Cloudflare, which briefly stores the print file for Prodigi (deleted within 60 days);</li>
<li>Google Workspace, which sends our order and shipping emails from hello@islandalmanac.com.</li>
</ul>
<p>We use your email only for messages about your order. We don't send marketing email, and we never sell, rent or share
your information for advertising. Order records stay in Stripe for as long as we need them for the order, taxes and
accounting.</p>

<h2>Your choices and rights</h2>
<p>Email {CONTACT} to ask what we hold about you, to correct it, or to delete it, and we'll do so unless the law requires us
to keep a record (for example, for taxes). Because we don't track visitors, browser \"Do Not Track\" signals don't change
anything here.</p>

<h2>Your California privacy rights</h2>
<p>This policy describes the personal information we collect, who we share it with and how to reach us, as California law
asks. We don't sell or share personal information as California's privacy laws define those terms.</p>

<h2>Children</h2>
<p>The site isn't directed at children under 13, and we don't knowingly collect their information.</p>

<h2>Changes and contact</h2>
<p>If this policy changes, we'll post the new version here with a new effective date. Questions: {CONTACT}.</p>
"""

TERMS = f"""
<p class="kick">Island Almanac</p>
<h1>Terms of use and sale</h1>
<p class="lede">Effective {EFFECTIVE}. These terms cover using islandalmanac.com and buying a framed print or wall calendar
from Island Almanac. By using the site or placing an order, you agree to them.</p>

<h2>The almanac</h2>
<p>Every story on the site comes from a cited source, and we work to get the history right. Even so, sources sometimes
disagree or contain mistakes; if you spot one, please tell us at {CONTACT}. The almanac is offered for enjoyment and general
information, as is.</p>
<p>The site's writing, drawings and designs belong to Island Almanac. You're welcome to share pages and pictures using the
site's share buttons, with credit to Island Almanac. Please ask before reusing them commercially. Linked sources belong to
their owners.</p>

<h2>Orders</h2>
<ul>
<li>Prices are in US dollars and include shipping. Any sales tax is shown at checkout before you pay.</li>
<li>We ship to addresses in the United States only.</li>
<li>Payment is handled by Stripe. Your order is accepted when we send it to our print studio, about two hours after you
pay.</li>
<li>Each print and calendar is made to order. You're responsible for the date, text and gift note you add; we may decline
an order with content that's offensive or infringes someone else's rights, and refund it in full.</li>
<li>If we can't fill an order for any reason, we'll refund it in full.</li>
</ul>
<p>Cancellations, damage, lost packages and refunds are covered by our <a href="/shipping-returns/">shipping and returns
policy</a>, which is part of these terms.</p>

<h2>Limits</h2>
<p>To the extent the law allows, our responsibility for any order is limited to the amount you paid for it. Nothing in
these terms limits rights you have under consumer protection law.</p>

<h2>Governing law, changes and contact</h2>
<p>These terms are governed by the laws of the Commonwealth of Massachusetts. If they change, we'll post the new version here
with a new effective date; orders placed earlier keep the terms in effect when they were placed. Questions: {CONTACT}.</p>
"""

SHIPPING = f"""
<p class="kick">Island Almanac</p>
<h1>Shipping and returns</h1>
<p class="lede">Effective {EFFECTIVE}. Every print and calendar is made to order for you, so we can't take returns for a
change of mind. If anything arrives damaged or wrong, we'll make it right.</p>

<h2>Shipping</h2>
<ul>
<li>We ship to US addresses only. Shipping is included in the price.</li>
<li>Framed prints usually arrive in 6 to 10 business days; wall calendars in 8 to 14 business days. Both are printed and
shipped from the US by our print studio.</li>
<li>We email you once your order is with the printer, and again with tracking when it ships.</li>
</ul>

<h2>Cancelling an order</h2>
<p>Orders wait two hours before they go to the printer. To cancel, email {CONTACT} within two hours of ordering and we'll
refund you in full. After that, printing has started and the order can't be cancelled.</p>

<h2>Damaged, misprinted or wrong items</h2>
<p>If your order arrives damaged, misprinted or different from what you ordered, email {CONTACT} within 15 days of delivery
with your order email address and a photo of the problem. We'll send a free replacement or give you a full refund, your
choice. You don't need to send anything back.</p>

<h2>Lost packages</h2>
<p>If your order hasn't arrived within 15 days after the last expected delivery date, email us and we'll check the tracking.
If it's lost, we'll send a replacement or refund you in full.</p>

<h2>Mistakes in what you entered</h2>
<p>We print exactly the date, text and gift note you enter, so please check them before you pay. If you notice a mistake,
email us within the two-hour window and we'll cancel and refund it so you can order again with the right details. We
can't replace an order for a mistake found after printing.</p>

<h2>Refunds</h2>
<p>Refunds go back to your original payment method through Stripe and usually appear within 5 to 10 business days.</p>
"""

PAGES = [
    ("/privacy/", "Privacy policy · Island Almanac",
     "Island Almanac sets no cookies and doesn't track visitors. What we collect when you order, and who helps fill it.",
     PRIVACY, "Privacy policy"),
    ("/terms/", "Terms of use and sale · Island Almanac",
     "Terms for using islandalmanac.com and ordering framed prints and wall calendars from Island Almanac.",
     TERMS, "Terms"),
    ("/shipping-returns/", "Shipping and returns · Island Almanac",
     "US shipping included. Cancel within two hours; damaged or misprinted items reported within 15 days are replaced or refunded.",
     SHIPPING, "Shipping and returns"),
]

CSS = ("<style>.legal h2{font:600 22px/1.3 Lora,Georgia,serif;margin:32px 0 8px}.legal p,.legal li{font-size:16px;"
       "line-height:1.65}.legal ul{padding-left:20px}.legal li{margin:4px 0}</style>")


def build_legal(site, page, urls, base):
    for path, title, desc, body, crumb in PAGES:
        out = site / path.strip("/") / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page(path, title, desc, f'{CSS}<div class="legal">{body}</div>',
                            [("Island Almanac", "/"), (crumb, path)]))
        urls.append((f"{base}{path}", "0.3"))
