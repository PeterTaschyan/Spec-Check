// service.js: owner-manual links and typical service intervals for Spec Check.
// Intervals are general ranges worked out from each vehicle's specs (year, engine,
// fuel, transmission, drive). They are NOT factory schedules; every card says so
// and links to the brand's official owner site for the exact schedule.
(function () {
  // Official U.S. owner-manual pages (checked Dec 2026).
  const OWNER_SITES = {
    "BMW": { url: "https://www.bmwusa.com/owners-manuals.html", how: "enter your 17-digit VIN" },
    "Chevrolet": { url: "https://www.chevrolet.com/support/vehicle/manuals-guides", how: "pick your year and model" },
    "Dodge": { url: "https://www.mopar.com/dodge/en-us/my-vehicle/explore-the-manual.html", how: "pick your vehicle on Mopar's site" },
    "Ford": { url: "https://www.ford.com/support/owner-manuals/", how: "pick your year and model, or enter your VIN" },
    "Honda": { url: "https://mygarage.honda.com/s/find-honda", how: "pick your year, model and trim" },
    "Hyundai": { url: "https://owners.hyundaiusa.com/us/en/resources/manuals-warranties", how: "pick your year, model and trim" },
    "Mercedes-Benz": { url: "https://www.mbusa.com/mercedes/owner_support/manuals", how: "pick your model year and model" },
    "Nissan": { url: "https://www.nissanusa.com/owners/manuals-guides.html", how: "pick your model and year" },
    "Subaru": { url: "https://www.subaru.com/owners/vehicle-resources.html", how: "pick your year, model and trim, or enter your VIN" },
    "Toyota": { url: "https://www.toyota.com/owners/warranty-owners-manuals/", how: "pick your year and model" },
    "Volkswagen": { url: "https://www.vw.com/en/owners-and-services/about-my-vehicle/owners-manual.html", how: "enter your VIN (2012 and newer)" }
  };
  const RECALLS = "https://www.nhtsa.gov/recalls";

  // How each brand tells the driver when service is due, on recent models.
  const REMINDERS = {
    "BMW": [2004, "BMW uses Condition Based Service: the car tracks oil and other items and shows when each is due."],
    "Mercedes-Benz": [2005, "Mercedes uses Service A and Service B visits, about a year apart; the dashboard shows which is due."],
    "Honda": [2008, "Honda uses the Maintenance Minder: the dash shows an oil-life % and codes (A, B, 1–7) for what to do."],
    "Ford": [2011, "Ford uses an oil-life monitor; change oil when it asks, at least once a year."],
    "Chevrolet": [2005, "Chevrolet uses the Oil Life System; change oil when it asks, at least once a year."],
    "Dodge": [2011, "Dodge uses an oil-change indicator; change oil when it asks, at least once a year."]
  };

  // Models usually sold with wider rear tires than front ("staggered").
  const STAGGERED = ["M3", "M5", "X5 M", "C63 AMG", "E63 AMG"];
  const PERFORMANCE = STAGGERED.concat(["F-150 Raptor", "Civic Type R", "Elantra N"]);

  const has = (list, re) => list.some((x) => re.test(x));

  function intervals(v) {
    const ev = v.fuel === "Electric";
    const diesel = v.fuel === "Diesel";
    const hybrid = v.fuel === "Hybrid" || v.fuel === "Plug-in Hybrid";
    const boosted = /Turbo|Supercharged/.test(v.asp);
    const perf = PERFORMANCE.includes(v.model) || /Hellcat|Redeye|Demon|SRT|AMG|\bM\d|Scat Pack|Type R|Raptor/.test(v.trims.join(" "));
    const rows = [];

    // Oil + tire rotation
    if (!ev) {
      let oil;
      if (v.year < 2008) oil = "3,000–5,000 mi";
      else if (perf || boosted) oil = "5,000–7,500 mi";
      else if (v.year < 2015) oil = "5,000–7,500 mi";
      else oil = "7,500–10,000 mi";
      const oilType = v.year >= 2015 || boosted || perf ? " (synthetic)" : "";
      rows.push(["Oil & filter", `Every ${oil}${oilType}, or at least once a year`, "oil"]);
    }
    rows.push(["Tire rotation", STAGGERED.includes(v.model)
      ? "Usually skipped: this model normally has wider rear tires than front. Rotate only if all four sizes match."
      : ev ? "Every 6,000–8,000 mi, if all four tires are the same size"
      : "With every oil change (5,000–7,500 mi), if all four tires are the same size", "tire"]);

    // Engine items
    if (!ev && !diesel) {
      let plugs;
      if (v.year < 2005) plugs = "30,000–100,000 mi (depends on plug type)";
      else if (boosted || perf) plugs = "40,000–60,000 mi (boosted engines wear plugs faster)";
      else plugs = "60,000–100,000 mi";
      rows.push(["Spark plugs", plugs]);
    }
    if (!ev) rows.push(["Engine air filter", "15,000–30,000 mi (sooner in dusty areas)"]);
    rows.push(["Cabin air filter", "15,000–25,000 mi or once a year (if equipped)"]);
    rows.push(["Brake fluid", "Every 2–3 years"]);
    if (ev) rows.push(["Battery coolant", "Per your manual — EV coolant intervals vary a lot"]);
    else rows.push(["Engine coolant", v.year < 2005 ? "30,000–60,000 mi or about every 3–5 years" : "First change around 100,000 mi / 10 years, then about every 50,000 mi"]);

    // Drivetrain
    const t = v.trans;
    if (has(t, /single-speed/i)) rows.push(["Reduction gear oil", "Per your manual (many EVs never need it)"]);
    if (has(t, /eCVT/i)) rows.push(["Hybrid transaxle fluid", "Inspect around 60,000 mi; replace per manual"]);
    if (has(t, /(^|[^e])CVT/)) rows.push(["CVT fluid", "Every 25,000–60,000 mi (CVTs are sensitive to old fluid)"]);
    if (has(t, /dual-clutch/i)) rows.push(["Dual-clutch fluid", "About every 40,000 mi"]);
    if (has(t, /SMG/i)) rows.push(["SMG hydraulic fluid", "Per your manual (specialist service)"]);
    const manualBox = has(t, /manual$/i) && !has(t, /SMG/i);
    const auto = has(t, /\d+-speed (hybrid )?automatic$/i);
    const both = manualBox && (auto || has(t, /CVT|dual-clutch/i));
    if (manualBox) rows.push(["Manual gearbox oil", "30,000–60,000 mi" + (both ? " (manual cars)" : "")]);
    if (auto) rows.push(["Automatic transmission fluid", "60,000–100,000 mi (even if called “lifetime”)" + (both ? " — automatics" : "")]);
    if (!ev && (v.drive.includes("AWD") || v.drive.includes("4WD"))) rows.push(["Differential & transfer case", "30,000–60,000 mi" + (v.drive.length > 1 ? " (AWD / 4WD versions)" : "")]);

    // Powertrain extras
    if (hybrid) rows.push(["Hybrid system", "Inverter coolant around 100,000 mi or more; check the 12-volt battery yearly"]);
    if (diesel) rows.push(["Diesel extras", "Refill DEF fluid as the car asks (2010+); fuel filter about every 20,000–30,000 mi"]);
    if (v.asp === "Supercharged") rows.push(["Supercharger", "Some superchargers have their own oil — check the manual"]);
    return rows;
  }

  function reminder(v) {
    if (v.fuel === "Electric") return "";
    const r = REMINDERS[v.make];
    return r && v.year >= r[0] ? r[1] : "";
  }

  window.SpecService = { OWNER_SITES, RECALLS, intervals, reminder, STAGGERED };
})();
