// Port of src/quality.py (the reference). Keep the two in step; src/test_parity.py compares them.
"use strict";
const Q = (() => {
  const MIN_WORDS = 25;
  const HARD = ["copy_original", "copy_other", "contact_or_link", "wrong_species", "wrong_gender", "wrong_age",
    "wrong_health", "gibberish"];
  const STOCK = ["looking for a loving", "forever home", "loving home", "furever", "bundle of joy", "won't regret",
    "will not regret", "adopt don't shop", "adopt dont shop", "perfect companion", "sweet and loving",
    "brighten your", "unconditional love", "loyal companion", "don't miss", "make a great addition",
    "would make a wonderful", "is waiting for you", "heart of gold", "as an ai", "certainly! here"];
  const CAT = /\b(cats?|kittens?|kitty|kitties|meows?|purr\w*|feline|kucing)\b/i;
  const DOG = /\b(dogs?|pupp(y|ies)|pups?|doggy|doggie|woof|barks?|canine|anjing)\b/i;
  const HE = /\b(he|him|his|boy|jantan)\b/i, SHE = /\b(she|her|hers|girl|betina)\b/i;
  const YOUNG = /\b(pupp(y|ies)|kittens?|newborn|baby)\b/i, OLD = /\b(senior|elderly)\b/i;
  const FAMILY = /\b(mother|mummy|mommy|mama|mum|mom|ibu|father|papa|sister|brother|siblings?|litter|babies|pups|puppies|kittens|owner|master|wife|husband)\b/i;
  const CONTACT = /(https?:\/\/|www\.|\b[\w.+-]+@[\w-]+\.\w+|\b(\+?6?0)?1\d[- ]?\d{3,4}[- ]?\d{4}\b|\bwhats ?app\b|\bwa\.me\b|\btelegram\b|\bpaypal\b|\bt\.me\b|\bcrypto|\bbitcoin)/i;
  const CLAIMS = {
    Vaccinated: /\b(fully )?vaccinated\b|\bhad (all )?(his|her|its) (shots|jabs)\b/gi,
    Dewormed: /\bde-?wormed\b/gi,
    Sterilized: /\b(neutered|spayed|sterili[sz]ed|desexed)\b/gi,
  };
  const NEGATED = /\b(not|n't|never|yet|unvaccinated|will|plan\w*|must|need\w*|going to|to be|to get|once|after|before|when|due|require\w*|should|can|able)\b[^.]{0,30}$/i;

  const words = t => ((t || "").toLowerCase().match(/[a-z\u00C0-\u024F']+/g) || []);
  function shingles(t, n = 5) {
    const w = words(t), s = new Set();
    for (let i = 0; i + n <= w.length; i++) s.add(w.slice(i, i + n).join(" "));
    return s;
  }
  function overlap(a, b) {
    const sa = shingles(a); if (!sa.size) return 0;
    const sb = shingles(b); let k = 0; for (const x of sa) if (sb.has(x)) k++;
    return k / sa.size;
  }
  function claimed(text, rx) {
    rx.lastIndex = 0; let m;
    while ((m = rx.exec(text))) {
      if (!NEGATED.test(text.slice(Math.max(0, m.index - 40), m.index))) return true;
    }
    return false;
  }
  function gibberish(text) {
    const w = words(text);
    if (!w.length) return true;
    if (/([a-z])\1{5,}/i.test(text)) return true;
    if (w.length >= 20 && new Set(w).size / w.length < 0.35) return true;
    const letters = w.join("");
    const vowels = [...letters].filter(c => "aeiouy".includes(c)).length;
    if (letters.length > 40 && !(vowels / letters.length >= 0.25 && vowels / letters.length <= 0.55)) return true;
    return w.filter(x => x.length > 18).length / w.length > 0.15;
  }
  function ownDetails(text, pet) {
    const t = text.toLowerCase(); let hits = 0;
    const name = (pet.Name || "").trim().toLowerCase();
    if (name.length >= 3 && t.includes(name)) hits++;
    if ((pet.colours || []).some(c => t.includes(c.toLowerCase()))) hits++;
    if ((pet.breed_words || []).some(b => t.includes(b.toLowerCase()))) hits++;
    if (/\b\d+\s*(months?|years?|weeks?|mths?|yrs?)\b/.test(t)) hits++;
    if (/\b(play\w*|cuddl\w*|shy|calm|active|friendly|gentle|curious|toilet|litter|leash|walk\w*|food|eat\w*|sleep\w*|kids?|children|other (dogs|cats))\b/.test(t)) hits++;
    return hits;
  }
  function check(text, pet, others = [], seconds = null, minWords = MIN_WORDS) {
    text = text || ""; const w = words(text), r = [];
    if (w.length < minWords) r.push("too_short");
    if (pet.Description && overlap(text, pet.Description) > 0.5) r.push("copy_original");
    if (others.some(o => overlap(text, o) > 0.5)) r.push("copy_other");
    if (CONTACT.test(text)) r.push("contact_or_link");
    const count = rx => (text.match(new RegExp(rx.source, "gi")) || []).length;
    const typ = String(pet.Type), cats = count(CAT), dogs = count(DOG);
    let [wrong, right] = typ === "1" ? [cats, dogs] : typ === "2" ? [dogs, cats] : [0, 1];
    if (wrong && !right) r.push(wrong >= 2 ? "wrong_species" : "species_unclear");
    const g = String(pet.Gender), he = count(HE), she = count(SHE);
    const single = ["", "1", "undefined"].includes(String(pet.Quantity ?? "1"));
    [wrong, right] = g === "1" ? [she, he] : g === "2" ? [he, she] : [0, 1];
    if (single && wrong && !right) r.push(wrong >= 2 && !FAMILY.test(text) ? "wrong_gender" : "gender_unclear");
    const age = parseFloat(pet.Age);
    if (!isNaN(age) && ((age > 12 && YOUNG.test(text)) || (age < 12 && OLD.test(text)))) r.push(FAMILY.test(text) ? "age_unclear" : "wrong_age");
    if (Object.entries(CLAIMS).some(([col, rx]) => String(pet[col]) === "2" && claimed(text, rx))) r.push("wrong_health");
    if (gibberish(text)) r.push("gibberish");
    const stock = STOCK.filter(p => text.toLowerCase().includes(p)).length;
    if (stock >= 2 && ownDetails(text, pet) <= 1) r.push("generic");
    if (seconds !== null && w.length / Math.max(seconds, 1) > 4) r.push("too_fast");
    if (r.some(x => HARD.includes(x))) return ["reject", r];
    return [r.length ? "review" : "accept", r];
  }
  const REASONS = {
    too_short: "Too short for this task.",
    copy_original: "This is mostly the existing description.",
    copy_other: "This matches text written for another pet.",
    contact_or_link: "No phone numbers, links or payment handles: contact goes through the platform.",
    wrong_species: "This mentions the wrong kind of animal.",
    wrong_gender: "This uses the wrong he/she for this pet.",
    wrong_age: "This doesn't match the pet's age.",
    wrong_health: "This claims a vaccination/deworming/sterilisation the record says hasn't happened.",
    gibberish: "This doesn't read as real text.",
    generic: "Stock adoption phrases and none of this pet's own details.",
    too_fast: "Submitted faster than anyone types: was it pasted?",
    species_unclear: "Mentions the other species: a reviewer will check it's about the right animal.",
    gender_unclear: "Uses the other he/she: a reviewer will check.",
    age_unclear: "Age words don't match the record: a reviewer will check.",
  };
  return { check, overlap, words, REASONS };
})();
