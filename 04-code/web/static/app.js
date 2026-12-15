// Pike Quote Builder screen.
// This file only collects inputs and shows what the server returns.
// It holds no prices, rules or formulas (FR-54). Options come from /api/v1/options (FR-15).

"use strict";

// Finish thumbnails and edge icons from the UI design (FR-06, FR-08).
const ICONS = {
  "covers": {
    "plain_board": "<svg width=\"48\" height=\"48\" viewBox=\"0 0 48 48\" fill=\"none\" xmlns=\"http://www.w3.org/2000/svg\"> <defs> <linearGradient id=\"plain_board-k\" x1=\"0\" y1=\"0\" x2=\"48\" y2=\"48\" gradientUnits=\"userSpaceOnUse\"><stop stop-color=\"#D9C4A1\"/><stop offset=\"1\" stop-color=\"#C7AE86\"/></linearGradient> <clipPath id=\"plain_board-c\"><rect width=\"48\" height=\"48\" rx=\"6\"/></clipPath> </defs> <g clip-path=\"url(#plain_board-c)\"> <rect width=\"48\" height=\"48\" fill=\"url(#plain_board-k)\"/> <g stroke=\"#8F7550\" stroke-opacity=\"0.22\" stroke-width=\"0.6\"> <path d=\"M0 6h48M0 11h48M0 17h48M0 23h48M0 29h48M0 35h48M0 41h48\"/> <path d=\"M5 0v48M12 0v48M19 0v48M26 0v48M33 0v48M40 0v48\" stroke-opacity=\"0.12\"/> </g> <g fill=\"#7A6141\" fill-opacity=\"0.35\"><circle cx=\"9\" cy=\"14\" r=\"0.7\"/><circle cx=\"31\" cy=\"8\" r=\"0.6\"/><circle cx=\"22\" cy=\"31\" r=\"0.8\"/><circle cx=\"38\" cy=\"26\" r=\"0.6\"/><circle cx=\"14\" cy=\"40\" r=\"0.6\"/><circle cx=\"41\" cy=\"42\" r=\"0.7\"/></g> <path d=\"M30 48 48 30v18H30Z\" fill=\"#F8F6F1\"/> <path d=\"M30 48 48 30\" stroke=\"#8F7550\" stroke-opacity=\"0.45\" stroke-width=\"1\"/> </g> <rect x=\"0.5\" y=\"0.5\" width=\"47\" height=\"47\" rx=\"5.5\" stroke=\"#1E2D3D\" stroke-opacity=\"0.18\"/> </svg>",
    "printed": "<svg width=\"48\" height=\"48\" viewBox=\"0 0 48 48\" fill=\"none\" xmlns=\"http://www.w3.org/2000/svg\"> <defs> <pattern id=\"printed-p\" width=\"8\" height=\"8\" patternUnits=\"userSpaceOnUse\"><path d=\"M4 0 8 4 4 8 0 4Z\" fill=\"#1E2D3D\" fill-opacity=\"0.85\"/></pattern> <clipPath id=\"printed-c\"><rect width=\"48\" height=\"48\" rx=\"6\"/></clipPath> </defs> <g clip-path=\"url(#printed-c)\"> <rect width=\"48\" height=\"48\" fill=\"#F1ECE2\"/> <rect width=\"48\" height=\"22\" fill=\"url(#printed-p)\"/> <rect y=\"22\" width=\"48\" height=\"4\" fill=\"#C85A32\"/> <path d=\"M9 40.5 13.4 29h2.2l4.4 11.5h-2.4l-1-2.8h-4.3l-1 2.8H9Zm4-4.7h3l-1.5-4.3-1.5 4.3Z\" fill=\"#1E2D3D\"/> <path d=\"M24.8 40.7c-2.1 0-3.4-1.5-3.4-4.3s1.4-4.3 3.4-4.3c1 0 1.8.4 2.3 1.1v-.9h2.1v8.2h-2.1v-.9c-.5.7-1.3 1.1-2.3 1.1Zm.6-1.8c1.1 0 1.8-.9 1.8-2.5s-.7-2.5-1.8-2.5-1.8.9-1.8 2.5.7 2.5 1.8 2.5Z\" fill=\"#1E2D3D\"/> <path d=\"M33 34h8M33 37.5h6M33 41h8\" stroke=\"#3D6B5E\" stroke-width=\"1.4\" stroke-linecap=\"round\"/> </g> <rect x=\"0.5\" y=\"0.5\" width=\"47\" height=\"47\" rx=\"5.5\" stroke=\"#1E2D3D\" stroke-opacity=\"0.18\"/> </svg>",
    "foil_blocked": "<svg width=\"48\" height=\"48\" viewBox=\"0 0 48 48\" fill=\"none\" xmlns=\"http://www.w3.org/2000/svg\"> <defs> <linearGradient id=\"foil_blocked-g\" x1=\"12\" y1=\"12\" x2=\"36\" y2=\"36\" gradientUnits=\"userSpaceOnUse\"><stop stop-color=\"#A87B2E\"/><stop offset=\"0.45\" stop-color=\"#F1D38A\"/><stop offset=\"0.6\" stop-color=\"#D9AE5A\"/><stop offset=\"1\" stop-color=\"#8E6424\"/></linearGradient> <linearGradient id=\"foil_blocked-b\" x1=\"0\" y1=\"0\" x2=\"48\" y2=\"48\" gradientUnits=\"userSpaceOnUse\"><stop stop-color=\"#24364A\"/><stop offset=\"1\" stop-color=\"#1A2735\"/></linearGradient> <clipPath id=\"foil_blocked-c\"><rect width=\"48\" height=\"48\" rx=\"6\"/></clipPath> </defs> <g clip-path=\"url(#foil_blocked-c)\"> <rect width=\"48\" height=\"48\" fill=\"url(#foil_blocked-b)\"/> <circle cx=\"24\" cy=\"24\" r=\"13.5\" fill=\"#000\" fill-opacity=\"0.28\"/> <circle cx=\"24\" cy=\"24.6\" r=\"12.5\" stroke=\"#FFFFFF\" stroke-opacity=\"0.08\" stroke-width=\"1\"/> <circle cx=\"24\" cy=\"24\" r=\"12\" stroke=\"url(#foil_blocked-g)\" stroke-width=\"1.6\"/> <path d=\"M24 15.5 26.2 21.6 32.5 22 27.6 26 29.2 32.2 24 28.7 18.8 32.2 20.4 26 15.5 22 21.8 21.6Z\" fill=\"url(#foil_blocked-g)\"/> </g> <rect x=\"0.5\" y=\"0.5\" width=\"47\" height=\"47\" rx=\"5.5\" stroke=\"#FFFFFF\" stroke-opacity=\"0.12\"/> </svg>"
  },
  "edges": {
    "straight_cut": "<svg width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" xmlns=\"http://www.w3.org/2000/svg\"> <rect x=\"4\" y=\"4\" width=\"14\" height=\"16\" fill=\"#DCE8E2\"/> <path d=\"M4 4h14v16H4\" stroke=\"#1E2D3D\" stroke-width=\"1.5\" stroke-linejoin=\"round\"/> <path d=\"M18 2.5v19\" stroke=\"#C85A32\" stroke-width=\"1.5\" stroke-linecap=\"round\"/> </svg>",
    "pinked": "<svg width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" xmlns=\"http://www.w3.org/2000/svg\"> <path d=\"M3 4h14l3 2-3 2 3 2-3 2 3 2-3 2 3 2-3 2H3V4Z\" fill=\"#DCE8E2\"/> <path d=\"M3 4h14l3 2-3 2 3 2-3 2 3 2-3 2 3 2-3 2H3\" stroke=\"#1E2D3D\" stroke-width=\"1.5\" stroke-linejoin=\"round\"/> </svg>",
    "overlocked": "<svg width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" xmlns=\"http://www.w3.org/2000/svg\"> <rect x=\"3\" y=\"4\" width=\"15\" height=\"16\" fill=\"#DCE8E2\"/> <path d=\"M3 4h15v16H3\" stroke=\"#1E2D3D\" stroke-width=\"1.5\" stroke-linejoin=\"round\"/> <path d=\"M14 5.5 20.5 7M14 8 20.5 9.5M14 10.5 20.5 12M14 13 20.5 14.5M14 15.5 20.5 17M14 18 20.5 19.5\" stroke=\"#C85A32\" stroke-width=\"1.1\" stroke-linecap=\"round\"/> <path d=\"M20.5 4.5v16\" stroke=\"#C85A32\" stroke-width=\"1.1\" stroke-linecap=\"round\"/> </svg>",
    "sealed": "<svg width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" xmlns=\"http://www.w3.org/2000/svg\"> <path d=\"M3 4h12.5a3.5 3.5 0 0 1 3.5 3.5v9a3.5 3.5 0 0 1-3.5 3.5H3V4Z\" fill=\"#DCE8E2\"/> <path d=\"M14 4h1.5a3.5 3.5 0 0 1 3.5 3.5v9a3.5 3.5 0 0 1-3.5 3.5H14V4Z\" fill=\"#3D6B5E\"/> <path d=\"M14 4v16\" stroke=\"#1E2D3D\" stroke-opacity=\"0.35\" stroke-width=\"1\" stroke-dasharray=\"1.5 1.5\"/> <path d=\"M3 4h12.5a3.5 3.5 0 0 1 3.5 3.5v9a3.5 3.5 0 0 1-3.5 3.5H3\" stroke=\"#1E2D3D\" stroke-width=\"1.5\" stroke-linejoin=\"round\"/> </svg>",
    "blank": "<svg width=\"24\" height=\"24\" viewBox=\"0 0 24 24\" fill=\"none\" xmlns=\"http://www.w3.org/2000/svg\"><rect x=\"4\" y=\"4\" width=\"16\" height=\"16\" rx=\"2\" stroke=\"#C8C1B3\" stroke-dasharray=\"2 2\"/></svg>"
  }
};

// Colours for each material line in the slot meter.
const LINE_COLOURS = ["#1E2D3D", "#3D6B5E", "#C85A32", "#B45309", "#5B2C4F", "#1F5F63"];

let options = null;      // everything from /api/v1/options
let lines = [];          // material lines: {material_id, colours: [codes], edge}
let swatchSize = null;   // nothing chosen until the designer picks
let cover = null;
let lastQuote = null;    // the last calculated quote
let quotedOrder = null;  // the order (as text) that the quote was made from (FR-64)
let validateTimer = null;

const $ = (id) => document.getElementById(id);
const form = $("order-form");
const money = (text) => "£" + Number(text).toLocaleString("en-GB", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const niceDate = (iso) => new Date(iso + "T12:00:00").toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", year: "numeric" });
const longDate = (iso) => new Date(iso + "T12:00:00").toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });

// Safe text for HTML (the screen never trusts typed text as HTML).
function esc(text) {
  const div = document.createElement("div");
  div.textContent = text == null ? "" : String(text);
  return div.innerHTML;
}

// ---------------------------------------------------------------- start-up

// Load options and build an empty form. Nothing is pre-selected.
async function start() {
  options = await (await fetch("/api/v1/options")).json();
  $("versions").innerHTML = "Data in use " + Object.entries(options.versions)
    .map(([name, v]) => `<span class="pill">${esc(name[0].toUpperCase() + name.slice(1))} ${esc(v)}</span>`).join("");
  buildDestinations();
  resetForm();
  form.addEventListener("input", orderChanged);
  form.addEventListener("change", orderChanged);
  $("add-line").addEventListener("click", () => { lines.push({ material_id: "", colours: [], edge: "" }); renderLines(); orderChanged(); });
  $("reset").addEventListener("click", resetForm);
  $("calculate").addEventListener("click", calculate);
  $("preview").addEventListener("click", () => openPreview("customer"));
  $("copy-customer").addEventListener("click", () => openPreview("customer"));
  $("copy-internal").addEventListener("click", () => openPreview("internal"));
  $("close-preview").addEventListener("click", () => { $("preview-backdrop").hidden = true; });
  $("print").addEventListener("click", () => window.print());
}

// Start-up and Reset / New quote: an empty form with one blank material line.
// No check runs until the designer changes something, so no errors show on an empty form.
function resetForm() {
  form.reset();
  lines = [{ material_id: "", colours: [], edge: "" }];
  swatchSize = null; cover = null;
  buildServices();
  lastQuote = null; quotedOrder = null;
  $("quote-area").hidden = true; $("stale").hidden = true; setPrintButtons(false);
  renderAll(); renderSlots(null); renderRules([]);
  setDateLimit(null);
}

// Redraw every part of the form from the current state.
function renderAll() { renderSizes(); renderCovers(); renderLines(); updateNotesCount(); }

// ---------------------------------------------------------------- form parts

// FR-07: swatch size cards, with a small scale preview.
function renderSizes() {
  $("sizes").innerHTML = Object.entries(options.swatch_sizes).map(([id, s]) => {
    const w = Math.round(s.width_cm * 1.8), h = Math.round(s.height_cm * 1.8);
    return `<button type="button" class="size-card ${id === swatchSize ? "selected" : ""}" data-size="${id}" aria-pressed="${id === swatchSize}">
      <span class="preview"><i style="width:${w}px;height:${h}px"></i></span>
      <span><b>${esc(s.label)}</b><small>${s.width_cm} × ${s.height_cm} cm</small><em>${s.capacity_slots} slots per book</em></span></button>`;
  }).join("");
  $("sizes").querySelectorAll("button").forEach((b) => b.addEventListener("click", () => { swatchSize = b.dataset.size; renderSizes(); orderChanged(); }));
}

// FR-08: cover type, with finish thumbnails.
function renderCovers() {
  $("covers").innerHTML = Object.entries(options.covers).map(([id, c]) => {
    const extra = c.preparation_days ? `+${c.preparation_days} days · ${money(c.tooling_cost)} tooling` : "No tooling";
    return `<button type="button" class="${id === cover ? "selected" : ""}" data-cover="${id}" aria-pressed="${id === cover}">
      ${ICONS.covers[id] || ""}<span><b>${esc(c.label)}</b><small>${extra}</small></span></button>`;
  }).join("");
  $("covers").querySelectorAll("button").forEach((b) => b.addEventListener("click", () => { cover = b.dataset.cover; renderCovers(); orderChanged(); }));
}

// FR-11: destinations, and the services offered for the chosen destination.
function buildDestinations() {
  $("destination").innerHTML = `<option value="">Choose destination</option>` + Object.entries(options.destinations)
    .map(([id, d]) => `<option value="${id}">${esc(d.label)}</option>`).join("");
  $("destination").addEventListener("change", buildServices);
}
// FR-11: shipping services offered for the chosen destination.
function buildServices() {
  const dest = options.destinations[form.elements.destination.value];
  $("service").innerHTML = `<option value="">${dest ? "Choose service" : "Choose a destination first"}</option>` + (dest ? dest.services : []).map((id) => {
    const s = options.services[id];
    return `<option value="${id}">${esc(s.label)} (${s.transit_working_days} day${s.transit_working_days > 1 ? "s" : ""})</option>`;
  }).join("");
}

// FR-02 to FR-06: material lines with colour chips and allowed edge treatments.
function renderLines() {
  const max = options.max_materials_per_book;
  $("material-count").textContent = `${lines.filter((l) => l.material_id).length} of ${max} materials`;
  $("lines").innerHTML = lines.map((line, i) => {
    const m = options.materials.find((x) => x.id === line.material_id);
    const materialOptions = `<option value="">Choose material</option>` + options.materials
      .map((x) => `<option value="${x.id}" ${x.id === line.material_id ? "selected" : ""}>${esc(x.name)}</option>`).join("");
    const allowed = m ? m.allowed_edges : [];
    const edgeOptions = `<option value="">Choose edge</option>` + allowed
      .map((e) => `<option value="${e}" ${e === line.edge ? "selected" : ""}>${esc(options.edge_treatments[e])}</option>`).join("");
    const chips = m ? m.colours.map((c) => `
      <button type="button" class="chip ${line.colours.includes(c.code) ? "selected" : ""}" data-line="${i}" data-code="${c.code}" aria-pressed="${line.colours.includes(c.code)}">
        <span class="sw" style="background:${c.hex}"></span><span><b>${esc(c.name)}</b><small>${c.code} · ${c.hex}</small></span></button>`).join("") : "";
    const slots = m ? (line.colours.length * Number(m.slot_weight)).toFixed(1) : "0.0";
    return `<div class="line">
      <div class="line-top">
        <label>Material ${i + 1}<select data-line="${i}" data-field="material_id">${materialOptions}</select></label>
        <label>Handling class (from catalogue)<span class="tag ${m && Number(m.slot_weight) > 1 ? "heavy" : ""}">${m ? `${esc(m.handling_label)} · ${Number(m.slot_weight).toFixed(1)} slots per swatch` : "Choose a material"}</span></label>
        <label>Edge treatment<span class="edge-row">${ICONS.edges[line.edge] || ICONS.edges.blank}<select data-line="${i}" data-field="edge">${edgeOptions}</select></span></label>
        <button type="button" class="remove" data-remove="${i}">Remove</button>
      </div>
      ${m ? `<p class="hint">Allowed for ${esc(m.handling_label.toLowerCase())}: ${allowed.map((e) => esc(options.edge_treatments[e].toLowerCase())).join(", ")}. Colour chips are an indicator only.</p>` : ""}
      <div class="chips">${chips}</div>
      <div class="line-foot">${line.colours.length} colour${line.colours.length === 1 ? "" : "s"} · ${slots} slots</div>
    </div>`;
  }).join("");
  $("add-line").disabled = lines.length >= max;

  $("lines").querySelectorAll("select").forEach((s) => s.addEventListener("change", (e) => {
    e.stopPropagation();
    const line = lines[Number(s.dataset.line)];
    line[s.dataset.field] = s.value;
    if (s.dataset.field === "material_id") {
      line.colours = [];
      const m = options.materials.find((x) => x.id === s.value);
      if (m && !m.allowed_edges.includes(line.edge)) line.edge = m.allowed_edges.length === 1 ? m.allowed_edges[0] : "";
    }
    renderLines(); orderChanged();
  }));
  $("lines").querySelectorAll(".chip").forEach((c) => c.addEventListener("click", () => {
    const line = lines[Number(c.dataset.line)];
    const code = c.dataset.code;
    line.colours = line.colours.includes(code) ? line.colours.filter((x) => x !== code) : [...line.colours, code];
    renderLines(); orderChanged();
  }));
  $("lines").querySelectorAll("[data-remove]").forEach((b) => b.addEventListener("click", () => {
    lines.splice(Number(b.dataset.remove), 1); renderLines(); orderChanged();
  }));
}

// FR-12: live character count for the notes box.
function updateNotesCount() {
  $("notes-count").textContent = `${$("notes").value.length} / ${options.notes_max_characters}`;
}

// ---------------------------------------------------------------- order and validation

// Collect the order exactly as the API expects it.
function collectOrder() {
  const el = form.elements;
  return {
    customer: {
      name: el["customer.name"].value, company: el["customer.company"].value, email: el["customer.email"].value,
      phone: el["customer.phone"].value, customer_ref: el["customer.customer_ref"].value, job_ref: el["customer.job_ref"].value,
    },
    lines: lines.filter((l) => l.material_id).map((l) => ({ material_id: l.material_id, colours: l.colours, edge: l.edge })),
    swatch_size: swatchSize, cover: cover, books: el.books.value,
    destination: el.destination.value, service: el.service.value, required_date: el.required_date.value,
    notes: el.notes.value, manual_review: el.manual_review.checked,
  };
}

// FR-64: any change makes an existing quote out of date. Then re-check after a short pause.
function orderChanged() {
  updateNotesCount();
  const stale = lastQuote && JSON.stringify(collectOrder()) !== quotedOrder;
  $("stale").hidden = !stale;
  setPrintButtons(!stale);
  clearTimeout(validateTimer);
  validateTimer = setTimeout(validate, 250);
}

// FR-13, FR-27: ask the server for slot usage and rule results.
async function validate() {
  const res = await fetch("/api/v1/validations", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(collectOrder()) });
  const body = await res.json();
  renderSlots(body.slots);
  renderRules(body.results);
  setDateLimit(body.lead_time);
}

// FR-10, FR-22: the date picker cannot go below the earliest possible delivery date.
// The server works the date out from the cover and service; the screen only uses it.
// Before both are chosen, the limit is tomorrow. The server still checks every date.
function setDateLimit(lead) {
  const tomorrow = new Date(); tomorrow.setDate(tomorrow.getDate() + 1);
  const input = form.elements.required_date;
  input.min = lead ? lead.earliest_rush_delivery : tomorrow.toISOString().slice(0, 10);
  if (input.value && input.value < input.min) { input.value = ""; orderChanged(); }  // drop a date that is no longer possible
}

// Live slot meter (FR-13, FR-17 to FR-19).
function renderSlots(slots) {
  if (!slots) {  // no swatch size yet: show an empty meter
    $("slots-used").textContent = "0.0"; $("slots-cap").textContent = "/ – slots used"; $("slots-pill").hidden = true;
    $("meter").innerHTML = ""; $("legend").innerHTML = "";
    ["stat-remaining", "stat-per-book", "stat-total"].forEach((id) => { $(id).textContent = "0"; });
    return;
  }
  const used = Number(slots.used), capacity = Number(slots.capacity);
  $("slots-used").textContent = used.toFixed(1);
  $("slots-cap").textContent = `/ ${capacity} slots used`;
  const over = used > capacity;
  $("slots-pill").textContent = over ? `Over by ${(used - capacity).toFixed(1)}` : `${options.swatch_sizes[swatchSize].label} · fits`;
  $("slots-pill").className = "pill " + (over ? "bad" : "ok");
  $("slots-pill").hidden = false;
  // Paint each slot with the colour of the material line that uses it.
  const fills = [];
  slots.by_material.forEach((m, i) => { for (let k = 0; k < Number(m.slots) * 2; k++) fills.push(LINE_COLOURS[i % LINE_COLOURS.length]); });
  let html = "";
  for (let s = 0; s < capacity; s++) {
    const a = fills[s * 2] || "#E9E4DA", b = fills[s * 2 + 1] || "#E9E4DA";
    html += `<i style="background:linear-gradient(90deg, ${a} 50%, ${b} 50%)"></i>`;
  }
  $("meter").innerHTML = html;
  $("meter").classList.toggle("over", over);
  $("legend").innerHTML = slots.by_material.map((m, i) =>
    `<span style="--c:${LINE_COLOURS[i % LINE_COLOURS.length]}">${esc(m.material)} ${Number(m.slots).toFixed(1)}</span>`).join("")
    + (over ? "" : `<span style="--c:#E9E4DA">Free ${(capacity - used).toFixed(1)}</span>`);
  $("stat-remaining").textContent = (capacity - used).toFixed(1);
  $("stat-per-book").textContent = slots.swatches_per_book;
  $("stat-total").textContent = slots.total_swatches;
}

// Rule results with a text status, never colour alone (FR-27, NFR-15).
function renderRules(results) {
  const order = { block: 0, warn: 1, ok: 2 };
  const label = { block: "BLOCKED", warn: "WARN", ok: "OK" };
  const sorted = [...results].sort((a, b) => order[a.severity] - order[b.severity]);
  $("rules").innerHTML = sorted.length ? sorted.map((r) => `
    <div class="notice ${r.severity}"><span class="badge">${label[r.severity]}</span>
      <div><b>${esc(r.message)}</b>${r.suggested_fix ? `<span class="fix">${esc(r.suggested_fix)}</span>` : ""}</div></div>`).join("")
    : `<p class="empty">No checks yet.</p>`;
  // Highlight fields with blocking problems.
  form.querySelectorAll(".invalid").forEach((el) => el.classList.remove("invalid"));
  form.querySelectorAll(".field-msg").forEach((el) => el.remove());
  results.filter((r) => r.severity === "block" && r.field && form.elements[r.field]).forEach((r) => {
    const input = form.elements[r.field];
    input.classList.add("invalid");
    // Customer details also show the message right under the box.
    if (r.field.startsWith("customer.") && !input.parentElement.querySelector(".field-msg")) {
      const msg = document.createElement("small");
      msg.className = "field-msg";
      msg.textContent = r.message + (r.suggested_fix ? " " + r.suggested_fix : "");
      input.insertAdjacentElement("afterend", msg);
    }
  });
}

// ---------------------------------------------------------------- quote

// Calculate the quote (FR-43 to FR-47).
async function calculate() {
  const order = collectOrder();
  $("calculate").disabled = true;
  try {
    const res = await fetch("/api/v1/quotes", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(order) });
    const q = await res.json();
    renderRules(q.results);
    if (q.slots) renderSlots(q.slots);
    if (!q.ok) { lastQuote = null; $("quote-area").hidden = true; $("stale").hidden = true; return; }
    lastQuote = q; quotedOrder = JSON.stringify(order);
    renderQuote(q);
    $("stale").hidden = true; setPrintButtons(true);
  } finally {
    $("calculate").disabled = false;
  }
}

// Headline figures, delivery check and the collapsed internal breakdown (FR-44, FR-46).
function renderQuote(q) {
  const c = q.internal_costing, d = q.delivery;
  $("quote-area").hidden = false;
  $("q-total").textContent = money(c.total);
  $("q-perbook").textContent = money(c.price_per_book);
  $("q-books").textContent = `${q.customer_quote.specification.books} books`;
  $("q-id").textContent = q.quote_id;
  $("q-issued").textContent = niceDate(q.issued);
  $("q-valid").textContent = `${niceDate(q.valid_until)} (30 days)`;
  $("q-delivery").className = "delivery" + (d.achievable ? "" : " late");
  $("q-delivery").innerHTML = `<div><small>Estimated delivery</small><b>${niceDate(d.estimated_delivery)}</b></div>
    <div><small>Required by</small><b>${niceDate(d.required)}</b></div>
    <p>${d.achievable ? `ACHIEVABLE · ${d.working_days_spare} working days to spare` : "NOT ACHIEVABLE"}${q.rush ? " · rush production" : ""} · ${esc(d.service)}, ${d.parcels} parcel${d.parcels > 1 ? "s" : ""}</p>`;
  const row = (label, value, cls = "") => `<tr class="${cls}"><td>${esc(label)}</td><td>${value}</td></tr>`;
  let html = row("Materials (incl. waste)", money(c.materials));
  c.lines.forEach((l) => { html += row(`${l.material}: ${l.total_swatches} swatches`, money(l.materials), "sub"); });
  html += row("Cutting", money(c.cutting)) + row("Edge finishing", money(c.edge_finishing)) + row("Assembly", money(c.assembly))
    + row("Covers and tooling", money(c.covers_and_tooling)) + row("Quality check", money(c.quality_check))
    + row(`Complexity (× ${Number(c.complexity_multiplier).toFixed(2)})`, money(c.complexity))
    + row(`Volume efficiency (${(Number(c.volume_reduction_rate) * 100).toFixed(0)}%)`, (Number(c.volume_reduction) > 0 ? "−" : "") + money(c.volume_reduction))
    + row(c.rush_applied ? `Rush surcharge (${(Number(c.rush_rate) * 100).toFixed(0)}%)` : "Rush surcharge (not needed)", money(c.rush_surcharge))
    + row("Manufacturing base cost", money(c.base_cost), "strong")
    + row(`Gross margin (${(Number(c.margin) * 100).toFixed(0)}%)`, money(c.gross_profit))
    + row("Selling price", money(c.selling_price), "strong")
    + row(`Shipping · ${c.shipping.service_label}, ${c.shipping.parcels} parcel(s)`, money(c.shipping.charge))
    + row("Customs fee", money(c.shipping.customs_fee))
    + row("Proposed total (excl. VAT)", money(c.total), "strong");
  $("q-costs").innerHTML = html;
}

// Preview and print work only for a current quote (FR-64).
function setPrintButtons(on) { $("preview").disabled = !on; }

// Frame 2: the printable quote, in one of two copies (FR-49).
// "customer": price lines at selling prices (margin already inside each line), no costs or margin.
// "internal": the same quote with the true costs, the margin and the total, for the designer only.
// (assumptions are left out of it so it fits on one A4 page).
// The two buttons in the preview bar switch between the copies.
function openPreview(mode) {
  if (!lastQuote || JSON.stringify(collectOrder()) !== quotedOrder) return;
  const q = lastQuote.customer_quote, s = q.specification, d = q.delivery, cu = q.customer;
  const internal = mode === "internal";
  const kv = (k, v) => v ? `<div><span class="k">${k}</span><span class="v">${esc(v)}</span></div>` : "";
  $("customer-quote").innerHTML = `
    <div class="lh"><div><div class="word">PIKE TEXTILES</div><div class="sub">Sampling solutions for upholstery · Wisbech, Cambridgeshire</div></div>
      <div><h1>${internal ? "Internal costing sheet" : "Proposed quotation"}</h1><div class="sub" style="text-align:right">Prices exclude VAT</div></div></div>
    <div class="two">
      <div class="kv"><div class="cap">Quotation</div>${kv("Quote ID", q.quote_id)}${kv("Issued", longDate(q.issued))}${kv("Valid until", longDate(q.valid_until))}${kv("Your reference", cu.customer_ref)}</div>
      <div class="kv"><div class="cap">Prepared for</div>${kv("Contact", cu.name)}${kv("Company", cu.company)}${kv("Email", cu.email)}${kv("Job reference", cu.job_ref)}</div>
    </div>
    <div><h3>Sample book specification</h3>
      <div class="sum"><div><small>Books</small>${s.books} identical</div><div><small>Swatch size</small>${esc(s.swatch_size)}</div><div><small>Swatches per book</small>${s.swatches_per_book}</div><div><small>Cover</small>${esc(s.cover)}</div></div>
      <table><tr><th>MATERIAL</th><th>COLOUR</th><th>CODE</th><th>SIZE</th><th>EDGE TREATMENT</th></tr>
        ${s.swatches.map((w) => `<tr><td><b>${esc(w.material)}</b></td><td><span class="dot" style="background:${w.hex}"></span>${esc(w.colour)}</td><td>${w.code}</td><td>${esc(w.size)}</td><td><span class="edge-cell">${ICONS.edges[w.edge_id] || ""}${esc(w.edge)}</span></td></tr>`).join("")}
      </table><div class="note">Colour chips are a screen guide only. Physical swatches are the colour reference.</div></div>
    ${internal
      ? `<div class="breakdown"><h3>Internal costing breakdown (not for the customer)</h3><table class="costs">${$("q-costs").innerHTML}</table></div>`
      : `<div class="breakdown"><h3>Price breakdown</h3><table><tr><th>ITEM</th><th class="r">PRICE</th></tr>
          ${q.price.lines.map((l) => `<tr><td>${esc(l.label)}</td><td class="r">${money(l.amount)}</td></tr>`).join("")}
          <tr class="tot"><td>Total (excl. VAT)</td><td class="r">${money(q.price.total_excl_vat)}</td></tr></table></div>`}
    <div class="dp">
      <div class="del"><div class="cap">Delivery</div><b>Estimated delivery: ${niceDate(d.estimated_delivery)}</b>Requested by ${niceDate(d.required)}. ${esc(d.service)}, ${d.parcels}&nbsp;parcel${d.parcels > 1 ? "s" : ""} to the customer.</div>
      <div class="price"><div class="cap">Total (excl. VAT)</div><div class="amt">${money(q.price.total_excl_vat)}</div><div class="pb"><b>${money(q.price.per_book)}</b>per book, including delivery</div></div>
    </div>
    ${internal ? "" : `<div><h3>Assumptions and exclusions</h3><ul>${q.assumptions.map((a) => `<li>${esc(a)}</li>`).join("")}</ul></div>`}
    <div class="spacer"></div>
    <div class="ft"><span>Prototype quotation for review. Generated by Pike Quote Builder from Catalogue, Rules and Costing data ${esc(lastQuote.data_versions.costing)}. ${internal ? "INTERNAL COPY: contains costs and margin. Do not send to the customer." : "Prices include production and delivery."}</span></div>`;
  $("copy-customer").classList.toggle("active", !internal);
  $("copy-internal").classList.toggle("active", internal);
  $("preview-backdrop").hidden = false;
}

start();
