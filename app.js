// app.js: home page (search UI). Search logic lives in engine.js.
(function () {
  if (typeof VEHICLES === "undefined" || !Array.isArray(VEHICLES)) {
    const status = document.querySelector("#data-error");
    if (status) status.hidden = false;
    console.error("Vehicle data is missing. Check that database.js loads before app.js.");
    return;
  }

  const E = window.WWEngine;
  E.buildIndex(VEHICLES);

  const $ = (s) => document.querySelector(s);
  const PAGE = 24;
  const FILTER_KEYS = ["make", "model", "yFrom", "yTo", "cfg", "fuel", "asp", "drive", "trans", "hpMin", "hpMax"];
  const FILTER_LABELS = { make: "Make", model: "Model", yFrom: "From", yTo: "To", cfg: "Engine", fuel: "Fuel", asp: "Air", drive: "Drive", trans: "Trans", hpMin: "Min hp", hpMax: "Max hp" };
  const state = { q: "", sort: "year-desc", shown: PAGE };
  FILTER_KEYS.forEach((k) => (state[k] = ""));

  // ---------- Build the dropdowns from the data ----------
  const uniq = (arr) => [...new Set(arr)];
  const fill = (id, values, label) => {
    const el = $("#" + id);
    el.innerHTML = `<option value="">${label}</option>` + values.map((v) => `<option>${esc(v)}</option>`).join("");
  };
  const makes = uniq(VEHICLES.map((v) => v.make)).sort();
  const modelsFor = (make) => uniq(VEHICLES.filter((v) => !make || v.make === make).map((v) => v.model)).sort();
  fill("f-make", makes, "Any make");
  fill("f-model", modelsFor(""), "Any model");
  fill("f-cfg", uniq(VEHICLES.map((v) => v.cfg)).sort().map((c) => c), "Any");
  fill("f-fuel", ["Gas", "Hybrid", "Plug-in Hybrid", "Diesel", "Electric"], "Any");
  fill("f-asp", ["Naturally Aspirated", "Turbo", "Twin-Turbo", "Supercharged"], "Any");
  fill("f-drive", ["FWD", "RWD", "AWD", "4WD"], "Any");
  fill("f-trans", ["Automatic", "Manual", "CVT"], "Any");
  const years = VEHICLES.map((v) => v.year);
  $("#f-yFrom").min = $("#f-yTo").min = Math.min(...years);
  $("#f-yFrom").max = $("#f-yTo").max = Math.max(...years);

  // ---------- Browse by make (shown when nothing is searched) ----------
  function renderMakes() {
    $("#makes").innerHTML = makes.map((mk) => {
      const list = VEHICLES.filter((v) => v.make === mk);
      const ys = list.map((v) => v.year);
      const models = modelsFor(mk);
      return `<article class="make-card">
        <div class="top">${phBox(`images/makes/${slug(mk)}.png`, "logo")}
          <div><h3>${esc(mk)}</h3><small>${models.length} models · ${Math.min(...ys)}–${Math.max(...ys)}</small></div></div>
        <div class="model-chips">${models.map((m) => `<button type="button" data-make="${esc(mk)}" data-model="${esc(m)}">${esc(m)}</button>`).join("")}</div>
      </article>`;
    }).join("");
    hydrateImages($("#makes"));
  }

  // ---------- Read/write state <-> URL + form ----------
  function readUrl() {
    const p = new URLSearchParams(location.search);
    state.q = p.get("q") || "";
    state.sort = p.get("sort") || "year-desc";
    FILTER_KEYS.forEach((k) => (state[k] = p.get(k) || ""));
  }
  function writeUrl() {
    const p = new URLSearchParams();
    if (state.q) p.set("q", state.q);
    if (state.sort !== "year-desc") p.set("sort", state.sort);
    FILTER_KEYS.forEach((k) => state[k] && p.set(k, state[k]));
    const s = p.toString();
    // Some browsers block replaceState on file:// pages, so never let that break the search.
    try { history.replaceState(null, "", s ? "?" + s : location.pathname); } catch (err) { /* ignore */ }
  }
  function syncForm() {
    $("#q").value = state.q;
    $("#sort").value = state.sort;
    fill("f-model", modelsFor(state.make), "Any model");
    FILTER_KEYS.forEach((k) => { const el = $("#f-" + k); if (el) el.value = state[k]; });
  }
  const hasFilters = () => FILTER_KEYS.some((k) => state[k]);
  const isActive = () => state.q.trim() || hasFilters();

  // ---------- Render ----------
  // Photo for the generation this model year belongs to (see generations.js).
  function vehiclePhoto(v) {
    const base = `images/vehicles/${slug(v.make)}-${slug(v.model)}`;
    const gens = (typeof GENERATIONS !== "undefined" && GENERATIONS[`${v.make}|${v.model}`]) || [];
    const start = gens.filter((y) => y <= v.year).pop();
    return start ? `${base}-${start}.jpg` : `${base}.jpg`;
  }

  // One card per make + model + year. Each trim (LE, XSE, 330i...) is a button;
  // a trim sold with more than one engine gets a second row of engine buttons.
  let cards = [];
  function groupCards(list) {
    const byKey = new Map();
    list.forEach((v) => {
      const key = `${v.make}|${v.model}|${v.year}`;
      if (!byKey.has(key)) byKey.set(key, { make: v.make, model: v.model, year: v.year, body: v.body, rows: [] });
      byKey.get(key).rows.push(v);
    });
    return [...byKey.values()].map((c) => {
      const trims = new Map();
      [...c.rows].sort((x, y) => x.hp - y.hp).forEach((r) => r.trims.forEach((t) => {
        if (!trims.has(t)) trims.set(t, []);
        trims.get(t).push(r);
      }));
      c.trims = [...trims.entries()].map(([name, rows]) => ({ name, rows }));
      c.t = 0; c.e = 0;
      return c;
    });
  }

  const shortEngine = (r) => r.engine.replace(/ Naturally Aspirated$/, "").replace(" Naturally Aspirated", "");

  function trimDetail(c) {
    const trim = c.trims[c.t], v = trim.rows[c.e];
    const boosted = v.asp !== "Naturally Aspirated" && v.asp !== "N/A";
    return `
      ${trim.rows.length > 1 ? `<div class="engine-chips" role="group" aria-label="Engine">${trim.rows.map((r, i) =>
        `<button type="button" data-e="${i}" aria-pressed="${i === c.e}">${esc(shortEngine(r))}</button>`).join("")}</div>` : ""}
      ${trim.rows.length > 1 ? "" : `<p class="eng">${esc(v.engine)}</p>`}
      <div class="pills">
        <span class="pill hp">${v.hp} hp</span>
        <span class="pill">${esc(c.body)}</span>
        ${v.fuel !== "Gas" ? `<span class="pill fuel">${esc(v.fuel)}</span>` : ""}
        ${boosted ? `<span class="pill turbo">${esc(v.asp)}</span>` : ""}
        ${v.drive.map((d) => `<span class="pill">${esc(d)}</span>`).join("")}
      </div>
      <p class="trans"><b>Transmission:</b> ${v.trans.map(esc).join(", ")}</p>
      ${serviceBlock(c, v)}`;
  }

  // Typical service intervals for the selected trim (see service.js).
  function serviceBlock(c, v) {
    if (!window.SpecService) return "";
    const S = window.SpecService;
    const full = Object.assign({}, v, { make: c.make, model: c.model, year: c.year });
    const rows = S.intervals(full);
    const note = S.reminder(full);
    return `<details class="service"${c.svcOpen ? " open" : ""}><summary>Typical service intervals</summary>
      <table>${rows.map(([k, val, tag]) => `<tr${tag ? ` class="${tag}"` : ""}><th>${esc(k)}</th><td>${esc(val)}</td></tr>`).join("")}</table>
      ${note ? `<p class="svc-note">${esc(note)}</p>` : ""}
      <p class="svc-note">Your tire sizes are on the sticker inside the driver's door jamb. If the front and rear sizes differ, don't rotate front to back.</p>
      <p class="svc-fine">General ranges based on this car's engine and drivetrain, not the factory schedule. Severe use (towing, short trips, heat, dust) means sooner. Your owner's manual has the exact schedule.</p>
    </details>`;
  }

  function vehicleCard(c, i) {
    const site = window.SpecService && window.SpecService.OWNER_SITES[c.make];
    const manual = site ? site.url : `https://www.google.com/search?q=${encodeURIComponent(`${c.year} ${c.make} ${c.model} owner's manual`)}`;
    const manualTip = site ? `Official ${c.make} owner site: ${site.how}` : "";
    const recalls = window.SpecService ? window.SpecService.RECALLS : "https://www.nhtsa.gov/recalls";
    return `<article class="vcard" data-card="${i}">
      ${phBox(vehiclePhoto(c), "thumb", `images/makes/${slug(c.make)}.png`)}
      <div class="vbody">
        <h3>${c.year} ${esc(c.make)} ${esc(c.model)}</h3>
        <div class="trim-chips" role="group" aria-label="Trim">${c.trims.map((t, j) =>
          `<button type="button" data-t="${j}" aria-pressed="${j === c.t}">${esc(t.name)}</button>`).join("")}</div>
        <div class="trim-detail">${trimDetail(c)}</div>
        <div class="vlinks"><a href="${manual}" target="_blank" rel="noopener" title="${esc(manualTip)}">Owner's manual ↗</a><a href="${recalls}" target="_blank" rel="noopener" title="Free U.S. government recall check by VIN">Check recalls ↗</a><a href="guides.html#tasks">How-to guides →</a></div>
        ${site ? `<p class="manual-how">Manual: ${esc(site.how)} on ${esc(c.make)}'s site.</p>` : ""}
      </div>
    </article>`;
  }

  function activeTags() {
    const tags = [];
    FILTER_KEYS.forEach((k) => state[k] && tags.push(`<span class="tag">${FILTER_LABELS[k]}: ${esc(state[k])}<button type="button" data-clear="${k}" aria-label="Remove ${FILTER_LABELS[k]} filter">×</button></span>`));
    return tags.join("");
  }

  function guideHits() {
    const tasks = E.searchGuides(TASKS, state.q, (t) => [t.title, ...t.keywords]);
    const parts = E.searchGuides(PARTS, state.q, (p) => [p.name, ...p.keywords]);
    const hits = [
      ...tasks.slice(0, 3).map((t) => `<li><a href="guides.html#${t.id}">🛠 ${esc(t.title)}</a></li>`),
      ...parts.slice(0, 3).map((p) => `<li><a href="guides.html#${p.id}">⚙ ${esc(p.name)}</a></li>`)
    ];
    return hits.length ? `<div class="guide-hits"><h3>Matching guides &amp; parts</h3><ul>${hits.join("")}</ul></div>` : "";
  }

  function render() {
    const active = isActive();
    $("#browse").hidden = active;
    $("#results").hidden = !active;
    if (!active) return;

    const list = E.search(VEHICLES, state.q, state, state.sort);
    cards = groupCards(list);
    const nTrims = cards.reduce((n, c) => n + c.trims.length, 0);
    $("#count").textContent = `${cards.length} model ${cards.length === 1 ? "year" : "years"} · ${nTrims} ${nTrims === 1 ? "trim" : "trims"}`;
    $("#active").innerHTML = activeTags();
    $("#guide-hits").innerHTML = guideHits();

    if (!list.length) {
      const hasGuides = $("#guide-hits").innerHTML.trim() !== "";
      $("#vgrid").innerHTML = hasGuides
        ? `<div class="empty"><h3>No vehicles matched</h3><p class="muted">That looks like a maintenance topic. Try the matching guides above.</p></div>`
        : `<div class="empty"><h3>No vehicles matched</h3><p class="muted">Try fewer words, remove a filter, or check the syntax tips under “Advanced search”.</p></div>`;
      $("#more").hidden = true;
      return;
    }
    const slice = cards.slice(0, state.shown);
    $("#vgrid").innerHTML = slice.map(vehicleCard).join("");
    hydrateImages($("#vgrid"));
    $("#more").hidden = slice.length >= cards.length;
    $("#more button").textContent = `Show ${Math.min(PAGE, cards.length - slice.length)} more`;
  }

  function update(resetPage = true) {
    if (resetPage) state.shown = PAGE;
    writeUrl();
    render();
  }

  // ---------- Events ----------
  $("#search-form").addEventListener("submit", (e) => { e.preventDefault(); state.q = $("#q").value; update(); $("#results").scrollIntoView({ behavior: "smooth", block: "start" }); });
  $("#q").addEventListener("input", (e) => { state.q = e.target.value; update(); });
  $("#sort").addEventListener("change", (e) => { state.sort = e.target.value; update(); });

  FILTER_KEYS.forEach((k) => {
    $("#f-" + k).addEventListener("input", (e) => {
      state[k] = e.target.value;
      if (k === "make") { state.model = ""; fill("f-model", modelsFor(state.make), "Any model"); }
      update();
    });
  });

  $("#adv-toggle").addEventListener("click", (e) => {
    const panel = $("#adv"), open = panel.hidden;
    panel.hidden = !open;
    e.currentTarget.setAttribute("aria-expanded", open);
  });

  function clearAll() {
    state.q = ""; FILTER_KEYS.forEach((k) => (state[k] = ""));
    syncForm(); update();
  }
  $("#clear-all").addEventListener("click", clearAll);
  $("#clear-all-2").addEventListener("click", clearAll);

  $("#active").addEventListener("click", (e) => {
    const k = e.target.dataset.clear;
    if (!k) return;
    state[k] = "";
    syncForm(); update();
  });

  // Keep the service panel open when switching trims
  $("#vgrid").addEventListener("toggle", (e) => {
    if (!e.target.matches || !e.target.matches("details.service")) return;
    const el = e.target.closest(".vcard");
    if (el) cards[+el.dataset.card].svcOpen = e.target.open;
  }, true);

  // Trim and engine buttons on a card
  $("#vgrid").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-t], button[data-e]");
    if (!b) return;
    const el = b.closest(".vcard"), c = cards[+el.dataset.card];
    if (b.dataset.t !== undefined) {
      c.t = +b.dataset.t; c.e = 0;
      el.querySelectorAll(".trim-chips button").forEach((x) => x.setAttribute("aria-pressed", x === b));
    } else c.e = +b.dataset.e;
    el.querySelector(".trim-detail").innerHTML = trimDetail(c);
  });

  $("#more button").addEventListener("click", () => { state.shown += PAGE; render(); });

  // Example chips + browse chips
  document.querySelectorAll("[data-example]").forEach((b) => b.addEventListener("click", () => {
    state.q = b.dataset.example; syncForm(); update(); $("#results").scrollIntoView({ behavior: "smooth", block: "start" });
  }));
  $("#makes").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-model]");
    if (!b) return;
    state.make = b.dataset.make; state.model = b.dataset.model;
    syncForm(); update(); $("#results").scrollIntoView({ behavior: "smooth", block: "start" });
  });

  // ---------- Init ----------
  renderMakes();
  readUrl();
  syncForm();
  if (hasFilters()) { $("#adv").hidden = false; $("#adv-toggle").setAttribute("aria-expanded", "true"); }
  render();
})();