"""Contribution checker: is a volunteer's description for a pet real, useful work a sponsor should pay for?
Reference implementation; app/js/quality.js is a port and test_parity checks they agree.

Verdict: "accept" (counts for the sponsor), "review" (a shelter volunteer looks), "reject".
Checks, each returning a reason code:
  too_short        fewer than MIN_WORDS words
  copy_original    mostly the listing's existing description
  copy_other       mostly another submission or listing (shared 5-word shingles)
  contact_or_link  URL, e-mail, phone number or payment handle (contact goes through the platform)
  wrong_species    mentions cats for a dog or dogs for a cat (twice or more), and never the right one;
                   species_unclear (review) when it's once
  wrong_gender     he/his for a female or she/her for a male (twice or more), never the right one, no family
                   words; gender_unclear (review) otherwise
  wrong_age        puppy/kitten for a pet over 12 months, or senior/elderly for one under 12 months
  wrong_health     claims vaccinated/dewormed/neutered when the record says no
  gibberish        repeated characters, few distinct words, or letter patterns unlike real text
  generic          stock adoption phrases and none of this pet's own details
  too_fast         submitted faster than a person types (more than 4 words per second since the task opened)
Hard faults (copy, contact, wrong facts, gibberish) reject; soft ones (short, generic, fast) send to review.
"""
import re

MIN_WORDS = 25
HARD = ("copy_original", "copy_other", "contact_or_link", "wrong_species", "wrong_gender", "wrong_age",
        "wrong_health", "gibberish")
STOCK = ("looking for a loving", "forever home", "loving home", "furever", "bundle of joy", "won't regret",
         "will not regret", "adopt don't shop", "adopt dont shop", "perfect companion", "sweet and loving",
         "brighten your", "unconditional love", "loyal companion", "don't miss", "make a great addition",
         "would make a wonderful", "is waiting for you", "heart of gold", "as an ai", "certainly! here")
CAT = re.compile(r"\b(cats?|kittens?|kitty|kitties|meows?|purr\w*|feline|kucing)\b", re.I)
DOG = re.compile(r"\b(dogs?|pupp(y|ies)|pups?|doggy|doggie|woof|barks?|canine|anjing)\b", re.I)
HE = re.compile(r"\b(he|him|his|boy|jantan)\b", re.I)
SHE = re.compile(r"\b(she|her|hers|girl|betina)\b", re.I)
YOUNG = re.compile(r"\b(pupp(y|ies)|kittens?|newborn|baby)\b", re.I)
OLD = re.compile(r"\b(senior|elderly)\b", re.I)
FAMILY = re.compile(r"\b(mother|mummy|mommy|mama|mum|mom|ibu|father|papa|sister|brother|siblings?|litter|"
                    r"babies|pups|puppies|kittens|owner|master|wife|husband)\b", re.I)
CONTACT = re.compile(r"(https?://|www\.|\b[\w.+-]+@[\w-]+\.\w+|\b(\+?6?0)?1\d[- ]?\d{3,4}[- ]?\d{4}\b|"
                     r"\bwhats ?app\b|\bwa\.me\b|\btelegram\b|\bpaypal\b|\bt\.me\b|\bcrypto|\bbitcoin)", re.I)
CLAIMS = {"Vaccinated": re.compile(r"\b(fully )?vaccinated\b|\bhad (all )?(his|her|its) (shots|jabs)\b", re.I),
          "Dewormed": re.compile(r"\bde-?wormed\b", re.I),
          "Sterilized": re.compile(r"\b(neutered|spayed|sterili[sz]ed|desexed)\b", re.I)}
NEGATED = re.compile(r"\b(not|n't|never|yet|unvaccinated|will|plan\w*|must|need\w*|going to|to be|to get|"
                     r"once|after|before|when|due|require\w*|should|can|able)\b[^.]{0,30}$", re.I)


def words(t):
    return re.findall(r"[a-z\u00C0-\u024F']+", (t or "").lower())


def shingles(t, n=5):
    w = words(t)
    return {" ".join(w[i:i + n]) for i in range(max(0, len(w) - n + 1))}


def overlap(a, b):
    """Share of a's shingles found in b (0-1)."""
    sa = shingles(a)
    return len(sa & shingles(b)) / len(sa) if sa else 0.0


def _claimed(text, rx):
    for m in rx.finditer(text):
        if not NEGATED.search(text[max(0, m.start() - 40):m.start()]):
            return True
    return False


def gibberish(text):
    w = words(text)
    if not w:
        return True
    if re.search(r"([a-z])\1{5,}", text, re.I):
        return True
    if len(w) >= 20 and len(set(w)) / len(w) < 0.35:
        return True
    letters = "".join(w)
    vowels = sum(ch in "aeiouy" for ch in letters)
    if len(letters) > 40 and not 0.25 <= vowels / len(letters) <= 0.55:  # keyboard mash, non-text
        return True
    long_words = sum(len(x) > 18 for x in w)
    return long_words / len(w) > 0.15


def own_details(text, pet):
    """How many of this pet's own facts the text mentions (name, colour, breed word, age number, a behaviour)."""
    t = text.lower()
    hits = 0
    name = (pet.get("Name") or "").strip().lower()
    if len(name) >= 3 and name in t:
        hits += 1
    for c in pet.get("colours", []):
        if c.lower() in t:
            hits += 1
            break
    for b in pet.get("breed_words", []):
        if b.lower() in t:
            hits += 1
            break
    if re.search(r"\b\d+\s*(months?|years?|weeks?|mths?|yrs?)\b", t):
        hits += 1
    if re.search(r"\b(play\w*|cuddl\w*|shy|calm|active|friendly|gentle|curious|toilet|litter|leash|walk\w*|"
                 r"food|eat\w*|sleep\w*|kids?|children|other (dogs|cats))\b", t):
        hits += 1
    return hits


def check(text, pet, others=(), seconds=None, min_words=MIN_WORDS):
    """pet: dict with Type (1 dog, 2 cat), Gender (1 m, 2 f, 3 group), Age (months), Name, Vaccinated/Dewormed/
    Sterilized (1 yes, 2 no, 3 not sure), Description (current), optional colours / breed_words lists.
    others: texts of other submissions/listings. seconds: time from opening the task to submitting.
    Returns (verdict, [reasons])."""
    text = text or ""
    w = words(text)
    r = []
    if len(w) < min_words:
        r.append("too_short")
    if pet.get("Description") and overlap(text, pet["Description"]) > 0.5:
        r.append("copy_original")
    if any(overlap(text, o) > 0.5 for o in others):
        r.append("copy_other")
    if CONTACT.search(text):
        r.append("contact_or_link")
    typ = str(pet.get("Type"))
    cats, dogs = len(CAT.findall(text)), len(DOG.findall(text))
    wrong, right = (cats, dogs) if typ == "1" else (dogs, cats) if typ == "2" else (0, 1)
    if wrong and not right:
        r.append("wrong_species" if wrong >= 2 else "species_unclear")
    g = str(pet.get("Gender"))
    single = str(pet.get("Quantity", "1")) in ("", "1")
    he, she = len(HE.findall(text)), len(SHE.findall(text))
    wrong, right = (she, he) if g == "1" else (he, she) if g == "2" else (0, 1)
    if single and wrong and not right:
        r.append("wrong_gender" if wrong >= 2 and not FAMILY.search(text) else "gender_unclear")
    try:
        age = float(pet.get("Age"))
    except (TypeError, ValueError):
        age = None
    if age is not None and ((age > 12 and YOUNG.search(text)) or (age < 12 and OLD.search(text))):
        r.append("age_unclear" if FAMILY.search(text) else "wrong_age")
    if any(str(pet.get(col)) == "2" and _claimed(text, rx) for col, rx in CLAIMS.items()):
        r.append("wrong_health")
    if gibberish(text):
        r.append("gibberish")
    stock = sum(p in text.lower() for p in STOCK)
    if stock >= 2 and own_details(text, pet) <= 1:
        r.append("generic")
    if seconds is not None and len(w) / max(seconds, 1) > 4:
        r.append("too_fast")
    if any(x in HARD for x in r):
        return "reject", r
    return ("review" if r else "accept"), r
