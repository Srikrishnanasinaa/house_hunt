const $ = (id) => document.getElementById(id);
const TYPES = ["apartment", "house", "villa", "plot", "commercial"];
let token = sessionStorage.getItem("token");
let editingId = null, page = 1, noticeTimer;

function el(tag, props = {}, ...kids) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids);
  return node;
}

async function api(path, options = {}) {
  const headers = token ? { Authorization: "Bearer " + token } : {};
  if (options.json) { headers["Content-Type"] = "application/json"; options.body = JSON.stringify(options.json); }
  const res = await fetch(path, { ...options, headers });
  const text = await res.text();
  let data = text;
  try { data = JSON.parse(text); } catch (e) { /* plain-text response */ }
  if (res.status === 401 && token) { logout(); }
  if (!res.ok) throw new Error(data.error || data || "Request failed.");
  return data;
}

function notify(message, ok = false) {
  const n = $("notice");
  n.textContent = message; n.className = "notice" + (ok ? " ok" : ""); n.hidden = false;
  clearTimeout(noticeTimer); noticeTimer = setTimeout(() => (n.hidden = true), 4000);
}

const guard = (fn) => (...args) => Promise.resolve(fn(...args)).catch((err) => notify(err.message));
const money = (p) => "\u20B9" + Number(p.price).toLocaleString("en-IN") + (p.listingType === "rent" ? " / month" : "");
const closedLabel = (p) => (p.listingType === "rent" ? "Rented" : "Sold");
const facts = (p) => [p.bedrooms != null && p.bedrooms + " bed", p.bathrooms != null && p.bathrooms + " bath",
  p.areaSqft && Number(p.areaSqft).toLocaleString("en-IN") + " sq ft"].filter(Boolean).join(", ");

function showTab(name) {
  document.querySelectorAll(".view").forEach((v) => (v.hidden = v.id !== name));
  document.querySelectorAll("[data-tab]").forEach((b) => b.classList.toggle("on", b.dataset.tab === name));
  ({ browse: loadBrowse, saved: loadSaved, mine: loadMine, inbox: loadInbox }[name] || (() => {}))();
}
const go = guard(showTab);

function syncAuthUi() {
  document.querySelectorAll("[data-auth]").forEach((b) => (b.hidden = !token));
  $("login-btn").hidden = !!token;
  $("logout").hidden = !token;
}

function logout() { token = null; sessionStorage.clear(); syncAuthUi(); showTab("browse"); }

function heart(p) {
  const b = el("button", { className: "heart" });
  const paint = () => { b.textContent = p.favorited ? "\u2665 Saved" : "\u2661 Save"; b.classList.toggle("on", p.favorited); };
  paint();
  b.onclick = guard(async (e) => {
    e.stopPropagation();
    await api("/api/favorites/" + p.id, { method: p.favorited ? "DELETE" : "POST" });
    p.favorited = !p.favorited; paint();
  });
  return b;
}

function card(p, mine) {
  const open = guard(() => openDetail(p.id));
  const img = p.imageUrl ? el("img", { src: p.imageUrl, alt: p.title }) : el("div", { className: "noimg" });
  img.onclick = open;
  const title = el("a", { href: "#", className: "title", textContent: p.title });
  title.onclick = (e) => { e.preventDefault(); open(); };
  const body = el("div", { className: "body" },
    el("div", { className: "badges" }, el("span", { className: "badge", textContent: p.listingType === "rent" ? "For rent" : "For sale" }),
      el("span", { className: "badge alt", textContent: p.propertyType }),
      ...(p.status === "closed" ? [el("span", { className: "badge closed", textContent: closedLabel(p) })] : [])),
    el("div", { className: "price", textContent: money(p) }), title,
    el("div", { className: "muted", textContent: p.location }), el("div", { className: "muted", textContent: facts(p) }));
  const actions = el("div", { className: "actions" });
  if (mine) {
    const edit = el("button", { className: "ghost", textContent: "Edit", onclick: () => openForm(p) });
    const del = el("button", { className: "ghost", textContent: "Delete" });
    del.onclick = guard(async () => {
      if (!confirm("Delete this listing?")) return;
      await api("/api/properties/" + p.id, { method: "DELETE" }); notify("Listing deleted.", true); loadMine();
    });
    const toggle = el("button", { className: "ghost", textContent: p.status === "closed" ? "Mark available" : "Mark as " + closedLabel(p).toLowerCase() });
    toggle.onclick = guard(async () => {
      await api("/api/properties/" + p.id + "/status", { method: "PATCH", json: { status: p.status === "closed" ? "available" : "closed" } });
      loadMine();
    });
    actions.append(edit, toggle, del, el("span", { className: "muted", textContent: p.views + " views, " + p.favoriteCount + " saves" }));
  } else if (token && !p.isOwner) {
    actions.append(heart(p));
  }
  body.append(actions);
  return el("div", { className: "listing" }, img, body);
}

function fill(box, items, mine, empty = "No listings found.") {
  box.replaceChildren(...(items.length ? items.map((p) => card(p, mine)) : [el("p", { className: "muted", textContent: empty })]));
}

async function loadBrowse() {
  const q = new URLSearchParams({ page, perPage: 9, sort: $("f-sort").value });
  [["location", "f-location"], ["maxPrice", "f-price"], ["bedrooms", "f-beds"], ["type", "f-type"], ["listing", "f-listing"]]
    .forEach(([key, id]) => { const v = $(id).value.trim(); if (v) q.set(key, v); });
  const d = await api("/api/properties?" + q);
  fill($("browse-list"), d.items, false, "No listings match your search.");
  $("pager-info").textContent = "Page " + d.page + " of " + d.pages + " (" + d.total + " listings)";
  $("prev").disabled = d.page <= 1; $("next").disabled = d.page >= d.pages;
}

async function loadSaved() { fill($("saved-list"), await api("/api/favorites"), false, "You have not saved any listings yet."); }

async function loadMine() {
  const [stats, items] = await Promise.all([api("/api/dashboard"), api("/api/properties/my-properties")]);
  const tiles = [["Listings", stats.listings], ["Total views", stats.views], ["Times saved", stats.saves], ["Messages", stats.messages]];
  $("tiles").replaceChildren(...tiles.map(([l, v]) => el("div", { className: "tile" }, el("b", { textContent: v }), el("span", { textContent: l }))));
  fill($("mine-list"), items, true, "You have no listings yet. Click Add listing.");
}

async function loadInbox() {
  const msgs = await api("/api/inquiries");
  $("inbox").replaceChildren(...(msgs.length ? msgs.map((m) => el("div", { className: "card msg" },
    el("strong", { textContent: m.propertyTitle }), el("p", { textContent: m.message }),
    el("span", { className: "muted", textContent: "From " + m.from.username + " (" + (m.from.email || "no email") + "), " + m.createdAt + " UTC" })))
    : [el("p", { className: "muted", textContent: "No messages yet." })]));
}

function emiBox(p) {
  const field = (label, value, min, max, step) => {
    const input = el("input", { type: "number", value, min, max, step });
    return [el("label", { textContent: label }, input), input];
  };
  const [downLabel, down] = field("Down payment (%)", 20, 0, 90, 1);
  const [rateLabel, rate] = field("Interest rate (% per year)", 8.5, 0, 30, 0.1);
  const [yearsLabel, years] = field("Loan term (years)", 20, 1, 40, 1);
  const out = el("p", { className: "price" });
  const calc = () => {
    const principal = Number(p.price) * (1 - Math.min(Math.max(Number(down.value) || 0, 0), 90) / 100);
    const r = (Number(rate.value) || 0) / 1200, n = Math.max(1, Number(years.value) || 1) * 12;
    const emi = r === 0 ? principal / n : (principal * r * Math.pow(1 + r, n)) / (Math.pow(1 + r, n) - 1);
    out.textContent = "Estimated EMI: \u20B9" + Math.round(emi).toLocaleString("en-IN") + " / month";
  };
  [down, rate, years].forEach((i) => (i.oninput = calc));
  calc();
  return el("div", { className: "card" }, el("h3", { textContent: "EMI calculator" }), el("div", { className: "row3" }, downLabel, rateLabel, yearsLabel), out);
}

async function openDetail(id) {
  const p = await api("/api/properties/" + id);
  const img = p.imageUrl ? el("img", { src: p.imageUrl, alt: p.title }) : el("div", { className: "noimg" });
  const info = el("div", {}, el("div", { className: "price", textContent: money(p) }), el("h2", { textContent: p.title }),
    el("p", { className: "muted", textContent: p.location + (facts(p) ? ", " + facts(p) : "") }),
    el("p", { textContent: p.description || "No description." }),
    el("p", { className: "muted", textContent: "Listed by " + (p.user ? p.user.username : "unknown") + ", " + p.views + " views" }));
  if (token && !p.isOwner) info.append(heart(p));
  if (!token) info.append(el("p", { className: "muted", textContent: "Log in to save this listing or message the seller." }));
  if (p.status === "closed") info.prepend(el("p", { className: "notice", textContent: "This property is " + closedLabel(p).toLowerCase() + "." }));
  if (token && !p.isOwner && p.status !== "closed") {
    const text = el("textarea", { rows: 3, placeholder: "Hi, is this still available?" });
    const send = el("button", { textContent: "Send message" });
    send.onclick = guard(async () => {
      const r = await api("/api/properties/" + p.id + "/inquiries", { method: "POST", json: { message: text.value } });
      text.value = ""; notify(r.message, true);
    });
    info.append(el("h3", { textContent: "Contact the seller" }), text, send);
  }
  const back = el("button", { className: "ghost", textContent: "Back to listings", onclick: () => go("browse") });
  const parts = [back, el("div", { className: "card detail" }, img, info)];
  if (p.listingType === "sale" && p.status !== "closed") parts.push(emiBox(p));
  const similar = await api("/api/properties/" + p.id + "/similar");
  if (similar.length) parts.push(el("h2", { textContent: "Similar listings" }), el("div", { className: "grid" }, ...similar.map((s) => card(s, false))));
  $("detail").replaceChildren(...parts);
  showTabOnly("detail");
}

function showTabOnly(name) {
  document.querySelectorAll(".view").forEach((v) => (v.hidden = v.id !== name));
  document.querySelectorAll("[data-tab]").forEach((b) => b.classList.remove("on"));
}

function openForm(p) {
  editingId = p ? p.id : null;
  $("form-title").textContent = p ? "Edit listing" : "Add a listing";
  const f = $("property-form");
  f.reset();
  const x = f.elements;
  if (p) {
    x.title.value = p.title; x.description.value = p.description || ""; x.price.value = p.price; x.location.value = p.location;
    x.bedrooms.value = p.bedrooms ?? ""; x.bathrooms.value = p.bathrooms ?? ""; x.area_sqft.value = p.areaSqft ?? "";
    x.property_type.value = p.propertyType; x.listing_type.value = p.listingType;
  }
  $("form-msg").textContent = "";
  showTab("form");
}

$("auth-form").onsubmit = async (e) => {
  e.preventDefault();
  const body = { username: $("username").value, email: $("email").value, password: $("password").value };
  try {
    if (e.submitter.dataset.mode === "register") await api("/api/auth/register", { method: "POST", json: body });
    const data = await api("/api/auth/login", { method: "POST", json: { username: body.username, password: body.password } });
    token = data.token; sessionStorage.setItem("token", token);
    $("auth-msg").textContent = ""; syncAuthUi(); showTab("browse");
  } catch (err) { $("auth-msg").textContent = err.message; }
};

$("property-form").onsubmit = async (e) => {
  e.preventDefault();
  try {
    await api(editingId ? "/api/properties/" + editingId : "/api/properties", { method: editingId ? "PUT" : "POST", body: new FormData(e.target) });
    notify("Listing saved.", true); showTab("mine");
  } catch (err) { $("form-msg").textContent = err.message; }
};

$("filters").onsubmit = (e) => { e.preventDefault(); page = 1; go("browse"); };
$("f-clear").onclick = () => { $("filters").reset(); page = 1; go("browse"); };
$("prev").onclick = () => { page -= 1; go("browse"); };
$("next").onclick = () => { page += 1; go("browse"); };
$("form-cancel").onclick = () => go("mine");
$("login-btn").onclick = () => showTabOnly("login");
$("logout").onclick = logout;
document.querySelectorAll("[data-tab]").forEach((b) => (b.onclick = () => (b.dataset.tab === "form" ? openForm(null) : go(b.dataset.tab))));

const typeOptions = TYPES.map((t) => el("option", { value: t, textContent: t[0].toUpperCase() + t.slice(1) }));
$("f-type").replaceChildren(el("option", { value: "", textContent: "All types" }), ...typeOptions.map((o) => o.cloneNode(true)));
$("property-form").elements.property_type.replaceChildren(...typeOptions);

syncAuthUi();
go("browse");
