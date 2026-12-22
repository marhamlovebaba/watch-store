const $ = (id) => document.getElementById(id);
const esc = (v) => String(v).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const store = await (await fetch("products.json")).json();
const money = (c) => new Intl.NumberFormat("en", { style: "currency", currency: store.currency }).format(c / 100);
const byId = (id) => store.products.find((p) => p.id === id);

let cart = {};
try { cart = JSON.parse(localStorage.getItem("cart")) || {}; } catch {}
for (const id of Object.keys(cart)) if (!byId(id)?.inStock) delete cart[id];

document.title = store.storeName;
$("brand").textContent = store.storeName;
$("tagline").textContent = store.tagline;
$("email").textContent = store.contactEmail;
for (const c of new Set(store.products.map((p) => p.category))) $("category").add(new Option(c, c));

const picture = (p) => p.image
  ? `<img src="${esc(p.image)}" alt="${esc(p.name)}">`
  : `<svg viewBox="0 0 140 200" role="img" aria-label="Illustration of ${esc(p.name)}">
<path d="M46 0h48l5 58H41zM41 142h58l-5 58H46z" fill="${esc(p.strapColor)}"/>
<rect x="121" y="94" width="9" height="12" rx="2" fill="${esc(p.caseColor)}"/>
<circle cx="70" cy="100" r="54" fill="${esc(p.caseColor)}"/><circle cx="70" cy="100" r="45" fill="${esc(p.dialColor)}"/>
${Array.from({ length: 12 }, (_, i) => `<path d="M70 60v${i % 3 ? 5 : 9}" stroke="#9aa6b2" stroke-width="${i % 3 ? 1.5 : 3}" transform="rotate(${i * 30} 70 100)"/>`).join("")}
<path d="M70 100L52 82M70 100L95 78" stroke="#c4ccd5" stroke-width="4" stroke-linecap="round"/><circle cx="70" cy="100" r="4" fill="#d9822b"/></svg>`;

function showProducts() {
  const q = $("search").value.trim().toLowerCase();
  const list = store.products.filter((p) => (!$("category").value || p.category === $("category").value)
    && `${p.name} ${p.description} ${p.category}`.toLowerCase().includes(q));
  const sort = $("sort").value;
  if (sort) list.sort((a, b) => (a.priceCents - b.priceCents) * (sort === "low" ? 1 : -1));
  $("grid").innerHTML = list.map((p) => `<article class="card"><div class="photo">${picture(p)}</div>
<div class="info"><h2>${esc(p.name)}</h2><p>${esc(p.description)}</p><div class="buy"><strong>${money(p.priceCents)}</strong>
<button class="btn" data-add="${esc(p.id)}" aria-label="Add ${esc(p.name)} to cart" ${p.inStock ? "" : "disabled"}>${p.inStock ? "Add to cart" : "Sold out"}</button></div></div></article>`).join("")
    || "<p>No watches match your search.</p>";
}

function showCart() {
  localStorage.setItem("cart", JSON.stringify(cart));
  const rows = Object.entries(cart).map(([id, qty]) => ({ ...byId(id), qty }));
  $("count").textContent = rows.reduce((n, r) => n + r.qty, 0);
  $("pay").disabled = !rows.length;
  const total = rows.reduce((n, r) => n + r.qty * r.priceCents, store.shippingCents);
  $("lines").innerHTML = rows.length ? rows.map((r) => `<div class="row"><span>${esc(r.name)}<small>${money(r.priceCents * r.qty)}</small></span>
<span class="qty"><button data-step="-1" data-id="${esc(r.id)}" aria-label="Remove one ${esc(r.name)}">&minus;</button>${r.qty}
<button data-step="1" data-id="${esc(r.id)}" aria-label="Add one ${esc(r.name)}">+</button></span></div>`).join("")
    + `<div class="row"><span>Shipping</span><span>${money(store.shippingCents)}</span></div>
<div class="row"><strong>Total</strong><strong>${money(total)}</strong></div>` : "<p>Your cart is empty.</p>";
}

function change(id, step) {
  const qty = Math.min(10, (cart[id] || 0) + step);
  if (qty > 0) cart[id] = qty; else delete cart[id];
  $("error").textContent = "";
  showCart();
}

$("grid").addEventListener("click", (e) => {
  const id = e.target.dataset.add;
  if (id) { change(id, 1); $("cart").showModal(); }
});
$("lines").addEventListener("click", (e) => {
  if (e.target.dataset.id) change(e.target.dataset.id, Number(e.target.dataset.step));
});
$("openCart").onclick = () => $("cart").showModal();
$("closeCart").onclick = () => $("cart").close();
$("cart").addEventListener("click", (e) => { if (e.target === $("cart")) $("cart").close(); });
for (const id of ["search", "category", "sort"]) $(id).addEventListener("input", showProducts);

$("pay").onclick = async () => {
  $("pay").disabled = true;
  $("error").textContent = "";
  try {
    const res = await fetch("/api/checkout", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ items: Object.entries(cart).map(([id, qty]) => ({ id, qty })) }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error);
    location.href = data.url;
  } catch (err) {
    $("error").textContent = err.message || "Checkout is unavailable right now.";
    $("pay").disabled = false;
  }
};
addEventListener("pageshow", showCart);
showProducts();
showCart();
