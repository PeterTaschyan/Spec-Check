// share.js: "Share a tip" form. Fills the dropdowns from database.js and
// guidedata.js, then shows a preview. Nothing is sent or saved anywhere.
(function () {
  const $ = (s) => document.querySelector(s);
  const form = $("#tip-form");
  if (!form) return;

  const tasks = typeof TASKS !== "undefined" ? TASKS : [];
  const vehicles = typeof VEHICLES !== "undefined" ? VEHICLES : [];

  // Vehicle suggestions: one entry per make + model.
  const models = [...new Set(vehicles.map((v) => `${v.make} ${v.model}`))].sort();
  $("#vehicle-options").innerHTML = models.map((m) => `<option value="${esc(m)}"></option>`).join("");

  // Jobs come from the maintenance guides.
  $("#task").innerHTML = `<option value="">Choose a guide</option>` +
    tasks.map((t) => `<option value="${esc(t.id)}">${esc(t.title)}</option>`).join("");

  // Tools: every tool from every guide, or only the chosen guide's tools.
  const allTools = [...new Set(tasks.flatMap((t) => t.tools))].sort();
  function fillTools(list) {
    $("#tools").innerHTML = list.map((x) => `<option>${esc(x)}</option>`).join("");
  }
  fillTools(allTools);

  // Pre-select a guide from the URL, e.g. share.html?task=check-oil
  const fromUrl = new URLSearchParams(location.search).get("task");
  if (fromUrl && tasks.some((t) => t.id === fromUrl)) $("#task").value = fromUrl;

  function syncTools() {
    const t = tasks.find((x) => x.id === $("#task").value);
    fillTools(t ? t.tools : allTools);
  }
  $("#task").addEventListener("change", syncTools);
  syncTools();

  // Rating 1 to 10 with a short label.
  const rating = $("#rating");
  const feedback = document.querySelector(".rating-feedback");
  rating.innerHTML = `<option value="">Pick a score</option>` +
    Array.from({ length: 10 }, (_, i) => `<option value="${i + 1}">${i + 1}</option>`).join("");
  rating.required = true;
  const label = (n) => n >= 9 ? "Smooth job" : n >= 7 ? "Went well" : n >= 5 ? "A few surprises" : n >= 3 ? "Tougher than expected" : "Rough one";
  rating.addEventListener("change", () => {
    const n = +rating.value;
    feedback.textContent = n ? `${n}/10: ${label(n)}` : "Choose a score from 1 to 10.";
  });

  // Preview
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    if (!form.checkValidity()) { form.reportValidity(); return; }

    const first = $("#first-name").value.trim();
    const initial = $("#last-initial").value.trim().toUpperCase();
    const task = tasks.find((t) => t.id === $("#task").value);
    const tools = [...$("#tools").selectedOptions].map((o) => o.value);
    const n = +rating.value;

    $("#pv-byline").textContent = `By ${first} ${initial}.`;
    $("#pv-vehicle").textContent = `Vehicle: ${$("#vehicle").value.trim()}`;
    $("#pv-task").textContent = `Job: ${task ? task.title : ""}`;
    $("#pv-tools").textContent = `Tools: ${tools.length ? tools.join(", ") : "None listed"}`;
    $("#pv-rating").textContent = `How it went: ${n}/10 (${label(n)})`;
    $("#pv-notes").textContent = $("#notes").value.trim();

    const preview = $("#tip-preview");
    preview.hidden = false;
    preview.scrollIntoView({ behavior: "smooth", block: "start" });
  });
})();
