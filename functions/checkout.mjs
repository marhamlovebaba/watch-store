import store from "../public/products.json" with { type: "json" };

const reply = (status, body) => Response.json(body, { status });

export default async (req) => {
  if (req.method !== "POST") return reply(405, { error: "Method not allowed." });

  let items;
  try {
    ({ items } = await req.json());
  } catch {
    return reply(400, { error: "Your cart could not be read." });
  }
  if (!Array.isArray(items) || !items.length || items.length > store.products.length) {
    return reply(400, { error: "Your cart is empty or invalid." });
  }

  const form = new URLSearchParams({ mode: "payment", "phone_number_collection[enabled]": "true" });
  const seen = new Set();
  for (const [n, item] of items.entries()) {
    const product = store.products.find((p) => p.id === item?.id);
    if (!product || seen.has(product.id) || !Number.isInteger(item.qty) || item.qty < 1 || item.qty > 10) {
      return reply(400, { error: "Your cart contains an invalid item." });
    }
    if (!product.inStock) return reply(409, { error: `${product.name} is sold out.` });
    seen.add(product.id);
    // The price always comes from products.json, never from the buyer's browser.
    form.set(`line_items[${n}][quantity]`, item.qty);
    form.set(`line_items[${n}][price_data][currency]`, store.currency);
    form.set(`line_items[${n}][price_data][unit_amount]`, product.priceCents);
    form.set(`line_items[${n}][price_data][product_data][name]`, product.name);
  }
  store.shipTo.forEach((c, n) => form.set(`shipping_address_collection[allowed_countries][${n}]`, c));
  const rate = "shipping_options[0][shipping_rate_data]";
  form.set(`${rate}[type]`, "fixed_amount");
  form.set(`${rate}[display_name]`, "Standard shipping");
  form.set(`${rate}[fixed_amount][amount]`, store.shippingCents);
  form.set(`${rate}[fixed_amount][currency]`, store.currency);

  const key = process.env.STRIPE_SECRET_KEY;
  if (!key) return reply(503, { error: "Payments are not switched on yet." });

  const site = process.env.URL || new URL(req.url).origin;
  form.set("success_url", `${site}/success.html`);
  form.set("cancel_url", `${site}/`);

  try {
    const res = await fetch("https://api.stripe.com/v1/checkout/sessions", {
      method: "POST",
      headers: { Authorization: `Bearer ${key}` },
      body: form,
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error?.message || `Stripe returned ${res.status}`);
    return reply(200, { url: data.url });
  } catch (err) {
    console.error("Checkout failed:", err.message);
    return reply(502, { error: "Checkout is unavailable right now. You have not been charged." });
  }
};

export const config = { path: "/api/checkout" };
