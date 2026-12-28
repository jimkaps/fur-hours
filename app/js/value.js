// Listing-value model in the browser: port of src/features.py + logistic regression weights from
// model/value_model.json (trained by src/train_value_model.py). No server, no inference cost.
"use strict";
const V = (() => {
  const GENERIC = new Set(["", "no name", "noname", "unknown", "nameless", "puppy", "puppies", "kitten", "kittens",
    "kitty", "baby", "cat", "dog", "none", "no name yet", "not named"]);
  const num = (x, d = 0) => { const v = parseFloat(x); return isNaN(v) ? d : v; };
  const words = t => ((t || "").match(/[A-Za-z\u00C0-\u024F\u4e00-\u9fff']+/g) || []);
  function features(r) {
    const desc = r.Description || "", name = (r.Name || "").trim().toLowerCase(), age = num(r.Age);
    const f = {
      dog: String(r.Type) === "1" ? 1 : 0, log_age: Math.log1p(age), young: age <= 3 ? 1 : 0,
      male: String(r.Gender) === "1" ? 1 : 0,
      group: String(r.Gender) === "3" || num(r.Quantity, 1) > 1 ? 1 : 0,
      log_qty: Math.log(Math.max(1, num(r.Quantity, 1))),
      mixed_breed: String(r.Breed1) === "307" ? 1 : 0,
      pure_breed: ["0", ""].includes(String(r.Breed2 ?? "")) && String(r.Breed1) !== "307" ? 1 : 0,
      size: num(r.MaturitySize, 2), fur: num(r.FurLength, 1), injured: num(r.Health, 1) > 1 ? 1 : 0,
      free: num(r.Fee) === 0 ? 1 : 0, log_fee: Math.log1p(num(r.Fee)),
      log_photos: Math.log1p(num(r.PhotoAmt)), no_photo: num(r.PhotoAmt) === 0 ? 1 : 0,
      has_video: num(r.VideoAmt) > 0 ? 1 : 0, log_desc_words: Math.log1p(words(desc).length),
      has_name: GENERIC.has(name) || name.length < 2 ? 0 : 1,
      vacc_known: String(r.Vaccinated) === "3" ? 0 : 1, deworm_known: String(r.Dewormed) === "3" ? 0 : 1,
      steril_known: String(r.Sterilized) === "3" ? 0 : 1,
    };
    f.vaccinated = String(r.Vaccinated) === "1" ? 1 : 0;
    f.dewormed = String(r.Dewormed) === "1" ? 1 : 0;
    f.sterilized = String(r.Sterilized) === "1" ? 1 : 0;
    return f;
  }
  const TASKS = {
    photos: { applies: r => num(r.PhotoAmt) < 4, apply: r => ({ ...r, PhotoAmt: String(num(r.PhotoAmt) + 3) }) },
    description: { applies: r => words(r.Description).length < 80,
      apply: r => ({ ...r, Description: (r.Description || "") + " x".repeat(Math.max(0, 80 - words(r.Description).length)) }) },
    name: { applies: r => features(r).has_name === 0, apply: r => ({ ...r, Name: "Volunteer-named" }) },
    health: { applies: r => ["Vaccinated", "Dewormed", "Sterilized"].some(c => String(r[c]) === "3"),
      apply: r => { const o = { ...r }; for (const c of ["Vaccinated", "Dewormed", "Sterilized"]) if (String(o[c]) === "3") o[c] = "2"; return o; } },
  };
  let M = null;
  async function load(url = "model/value_model.json") { M = await (await fetch(url)).json(); return M; }
  function predict(r) {
    const m = M.model, f = features(r);
    let z = m.b;
    m.names.forEach((n, j) => { z += m.w[j] * ((f[n] ?? 0) - m.mean[j]) / m.sd[j]; });
    return 1 / (1 + Math.exp(-z));
  }
  // Tasks worth doing for this pet, best first: [{task, label, gain}] with gain in percentage points.
  function tasksFor(r) {
    const p0 = predict(r);
    return Object.entries(TASKS).filter(([, t]) => t.applies(r))
      .map(([k, t]) => ({ task: k, label: M.tasks[k]?.label || k, gain: 100 * (predict(t.apply(r)) - p0) }))
      .filter(t => t.gain > 0).sort((a, b) => b.gain - a.gain);
  }
  return { load, predict, tasksFor, features, info: () => M };
})();
