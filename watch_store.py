import os

import stripe
from dotenv import load_dotenv
from flask import Flask, abort, redirect, render_template_string, request, session, url_for

load_dotenv()

# ---------- EDIT YOUR STORE HERE ----------
STORE_NAME = "My Watch Store"
CONTACT_EMAIL = "CHANGE-ME@example.com"
CURRENCY = "usd"
SHIP_TO = ["US"]  # two-letter country codes, e.g. ["US", "GB", "AE"]
SHIPPING_CENTS = 1000  # flat shipping per order: 1000 = 10.00
POLICY = "CHANGE ME: write your delivery times, returns and refund policy here."

# Prices are in cents: 12900 = 129.00
WATCHES = {
    "classic": {"name": "Classic Silver", "price": 12900, "color": "#cbd5e1", "about": "Steel case, leather strap."},
    "midnight": {"name": "Midnight Black", "price": 15900, "color": "#1e293b", "about": "Black case, mesh strap."},
    "ocean": {"name": "Ocean Diver", "price": 19900, "color": "#0369a1", "about": "Blue dial, rubber strap."},
}
# ------------------------------------------

MAX_QTY = 10
stripe.api_key = os.environ.get("STRIPE_SECRET_KEY", "")
PORT = int(os.environ.get("PORT", 5001))
BASE_URL = (
    os.environ.get("BASE_URL") or os.environ.get("RENDER_EXTERNAL_URL") or f"http://localhost:{PORT}"
).rstrip("/")

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or os.urandom(32)
app.config.update(
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=BASE_URL.startswith("https://"),
)

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{{ store }}</title>
<style>
*{box-sizing:border-box}body{margin:0;font:16px/1.5 system-ui,sans-serif;color:#0f172a;background:#f8fafc}
header,main,footer{max-width:1000px;margin:auto;padding:20px}
header{display:flex;justify-content:space-between;align-items:center}a{color:inherit}
header a{text-decoration:none;font-weight:700}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:20px}
.card{background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:20px}
.card svg{display:block;width:150px;margin:auto}h2{margin:.4em 0 0}
button{background:#0f172a;color:#fff;border:0;border-radius:8px;padding:11px 18px;font:inherit;cursor:pointer}
button.plain{background:none;color:#b91c1c;padding:4px}
.row{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:12px 0;border-bottom:1px solid #e2e8f0}
.error{background:#fee2e2;padding:12px;border-radius:8px}footer{color:#475569}
</style></head><body>
<header><a href="{{ url_for('home') }}">{{ store }}</a><a href="{{ url_for('cart') }}">Cart ({{ count }})</a></header>
<main>
{% if error %}<p class="error">{{ error }}</p>{% endif %}
{% if view == 'home' %}
<h1>Watches</h1><div class="grid">{% for id, w in watches.items() %}
<div class="card"><svg viewBox="0 0 100 140" aria-hidden="true">
<rect x="33" y="2" width="34" height="136" rx="6" fill="#64748b"/>
<circle cx="50" cy="70" r="38" fill="{{ w.color }}" stroke="#334155" stroke-width="4"/>
<circle cx="50" cy="70" r="29" fill="#fff"/>
<path d="M50 50V70L64 78" fill="none" stroke="#0f172a" stroke-width="3" stroke-linecap="round"/></svg>
<h2>{{ w.name }}</h2><p>{{ w.about }}</p><p><strong>{{ money(w.price) }}</strong></p>
<form method="post" action="{{ url_for('add', watch_id=id) }}"><button>Add to cart</button></form></div>
{% endfor %}</div>
{% elif view == 'cart' %}
<h1>Your cart</h1>{% if items %}<div class="card">{% for i in items %}
<div class="row"><span>{{ i.name }} x {{ i.qty }}</span><span>{{ money(i.price * i.qty) }}
<form method="post" action="{{ url_for('remove', watch_id=i.id) }}" style="display:inline">
<button class="plain" aria-label="Remove {{ i.name }}">Remove</button></form></span></div>{% endfor %}
<div class="row"><span>Shipping</span><span>{{ money(shipping) }}</span></div>
<div class="row"><strong>Total</strong><strong>{{ money(total) }}</strong></div>
<form method="post" action="{{ url_for('checkout') }}"><p><button>Pay securely</button></p></form></div>
{% else %}<p>Your cart is empty.</p>{% endif %}
{% elif view == 'success' %}
<h1>Thank you!</h1><p>Your payment was received and your order is confirmed.</p>
{% elif view == 'pending' %}
<h1>Payment not confirmed yet</h1><p>If you completed payment, contact us before trying again.</p>
{% elif view == 'policy' %}<h1>Shipping and returns</h1><p>{{ policy }}</p>{% endif %}
</main><footer><a href="{{ url_for('policy') }}">Shipping and returns</a> &middot; {{ email }}</footer>
</body></html>"""


def money(cents):
    return f"{cents / 100:,.2f} {CURRENCY.upper()}"


def cart_items():
    return [
        {"id": wid, "qty": qty, **WATCHES[wid]}
        for wid, qty in session.get("cart", {}).items()
        if wid in WATCHES
    ]


def page(view, status=200, error=None):
    items = cart_items()
    return render_template_string(
        PAGE, view=view, error=error, store=STORE_NAME, email=CONTACT_EMAIL, policy=POLICY,
        watches=WATCHES, items=items, count=sum(i["qty"] for i in items), money=money,
        shipping=SHIPPING_CENTS, total=sum(i["price"] * i["qty"] for i in items) + SHIPPING_CENTS,
    ), status


@app.get("/")
def home():
    return page("home")


@app.get("/cart")
def cart():
    return page("cart")


@app.get("/policy")
def policy():
    return page("policy")


@app.post("/add/<watch_id>")
def add(watch_id):
    if watch_id not in WATCHES:
        abort(404)
    contents = dict(session.get("cart", {}))
    contents[watch_id] = min(contents.get(watch_id, 0) + 1, MAX_QTY)
    session["cart"] = contents
    return redirect(url_for("cart"))


@app.post("/remove/<watch_id>")
def remove(watch_id):
    contents = dict(session.get("cart", {}))
    contents.pop(watch_id, None)
    session["cart"] = contents
    return redirect(url_for("cart"))


@app.post("/checkout")
def checkout():
    items = cart_items()
    if not items:
        return redirect(url_for("cart"))
    if not stripe.api_key:
        return page("cart", 503, "Payments are not set up yet. Add STRIPE_SECRET_KEY.")
    try:
        # Prices come from WATCHES on the server, so buyers cannot change them.
        checkout_session = stripe.checkout.Session.create(
            mode="payment",
            line_items=[{
                "quantity": i["qty"],
                "price_data": {
                    "currency": CURRENCY,
                    "unit_amount": i["price"],
                    "product_data": {"name": i["name"]},
                },
            } for i in items],
            shipping_address_collection={"allowed_countries": SHIP_TO},
            shipping_options=[{"shipping_rate_data": {
                "type": "fixed_amount",
                "display_name": "Standard shipping",
                "fixed_amount": {"amount": SHIPPING_CENTS, "currency": CURRENCY},
            }}],
            phone_number_collection={"enabled": True},
            success_url=BASE_URL + "/success?session_id={CHECKOUT_SESSION_ID}",
            cancel_url=BASE_URL + "/cart",
        )
    except stripe.StripeError:
        app.logger.exception("Stripe checkout failed")
        return page("cart", 502, "Checkout is unavailable right now. You have not been charged.")
    return redirect(checkout_session.url, code=303)


@app.get("/success")
def success():
    try:
        paid = stripe.checkout.Session.retrieve(request.args.get("session_id", "")).payment_status == "paid"
    except (stripe.StripeError, ValueError):
        paid = False
    if not paid:
        return page("pending")
    session.pop("cart", None)
    return page("success")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=PORT)
