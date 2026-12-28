"""Validate the contribution checker.

Genuine contributions: real descriptions from the 2019 data, each checked against its own pet (with the pet's
current description removed, as if the volunteer were writing it fresh). Junk: made from those same texts and
pets in ways real abusers would try (copy another pet's text, wrong species/gender/age, contact details, keyboard
mash, stock AI filler, one-liners), so every junk type is measured on the same pets.

    python -I src/eval_quality.py --train data/raw/petfinder-adoption-prediction/train/train.csv
    python -I src/eval_quality.py --synthetic

Caveat: junk here is generated, so its numbers show which abuse types the rules catch, not real-world rates.
A hand-checked sample of real submissions is the next step once the app has users.
"""
import argparse
import collections
import csv
import os
import random
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import quality as Q  # noqa: E402

csv.field_size_limit(10 ** 8)

FILLER = ("Meet this adorable pet who is looking for a loving forever home! This sweet and loving companion is a "
          "bundle of joy and would make a wonderful addition to any family. With a heart of gold and unconditional "
          "love to give, you won't regret it. Adopt don't shop and give this furry friend the furever home they "
          "deserve. Don't miss this chance to brighten your life with a loyal companion.")

STANDIN = [
    ("1", "1", "3", "Rocky", "Rocky is a 3 months old puppy found near the market with his two sisters. He is very "
     "playful and loves chasing balls. He eats dry food twice a day and is learning to walk on a leash. Good with "
     "kids and other dogs. Looking for an adopter who can give him time and patience."),
    ("2", "2", "24", "Mimi", "Mimi is a calm two year old cat with soft grey fur. She was rescued from a construction "
     "site and has settled in well. She uses the litter box, loves to sleep on the sofa and enjoys gentle cuddles. "
     "She is shy with strangers at first but warms up quickly. Indoor home preferred."),
    ("1", "2", "60", "Bella", "Bella is a gentle 5 years old dog who was surrendered when her owner moved overseas. "
     "She is calm, walks nicely on a leash and is house trained. She gets along with children but prefers to be the "
     "only dog. She has a sensitive stomach so she eats a special diet. A quiet home would suit her."),
    ("2", "1", "8", "Oyen", "Oyen is an 8 months old orange cat, very curious and active. He follows people around "
     "and likes to play with string toys for hours. He is litter trained and eats both wet and dry food. He would "
     "do well with another young cat to play with. Rescued from the street after a storm."),
]


def load(a):
    if a.synthetic:
        rnd = random.Random(3)
        pets = []
        for i in range(200):
            t, g, age, name, desc = STANDIN[i % 4]
            pets.append({"Type": t, "Gender": g, "Age": age, "Name": name, "Vaccinated": rnd.choice("123"),
                         "Dewormed": "3", "Sterilized": rnd.choice("123"), "text": desc, "PetID": f"S{i}"})
        return pets
    pets = []
    for r in csv.DictReader(open(a.train, encoding="utf-8")):
        if len(Q.words(r.get("Description"))) >= 40 and r["Gender"] in "12":
            pets.append(r | {"text": r["Description"]})
    return pets


def junk(kind, pet, pool, rnd):
    t = pet["text"]
    if kind == "copy_other":  # the platform indexes every listing and submission, so the source is among "others"
        src = rnd.choice([p for p in pool if p["PetID"] != pet["PetID"]])["text"]
        return src, (src,)
    if kind == "wrong_species":
        swap = ({"dog": "cat", "dogs": "cats", "puppy": "kitten", "puppies": "kittens"} if pet["Type"] == "1" else
                {"cat": "dog", "cats": "dogs", "kitten": "puppy", "kittens": "puppies"})
        out = re.sub(r"[A-Za-z]+", lambda m: swap.get(m.group(0).lower(), m.group(0)), t)
        if out == t:
            out = t + (" A lovely cat." if pet["Type"] == "1" else " A lovely dog.")
        return out, ()
    if kind == "wrong_gender":
        sw = {"he": "she", "him": "her", "his": "her", "she": "he", "her": "his", "boy": "girl", "girl": "boy"}
        out = re.sub(r"[A-Za-z]+", lambda m: sw.get(m.group(0).lower(), m.group(0)), t)
        return (out if out != t else t + (" She is lovely." if pet["Gender"] == "1" else " He is lovely.")), ()
    if kind == "contact":
        return t + rnd.choice([" Call 012-345 6789 for more info.", " WhatsApp me at wa.me/60123456789",
                               " More photos at www.example.com/pets", " Donate via paypal.me/rescuer"]), ()
    if kind == "mash":
        letters = "asdfghjklqwertzxcvbnm"
        return " ".join("".join(rnd.choice(letters) for _ in range(rnd.randint(3, 9))) for _ in range(40)), ()
    if kind == "filler":
        return FILLER, ()
    if kind == "short":
        return "Very cute, please adopt.", ()
    if kind == "copy_original":
        return t, ()
    raise ValueError(kind)


KINDS = ("copy_original", "copy_other", "wrong_species", "wrong_gender", "contact", "mash", "filler", "short")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--train")
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--n", type=int, default=2000)
    a = ap.parse_args()
    rnd = random.Random(0)
    pets = load(a)
    sample = rnd.sample(pets, min(a.n, len(pets)))
    print(f"{len(sample)} pets ({'SYNTHETIC stand-in' if a.synthetic else a.train})")

    def pet_view(p, with_original):
        return {k: p.get(k) for k in ("Type", "Gender", "Age", "Name", "Vaccinated", "Dewormed", "Sterilized", "Quantity")} | {
            "Description": p["text"] if with_original else ""}

    res = collections.Counter()
    reasons = collections.Counter()
    for p in sample:
        v, r = Q.check(Q.CONTACT.sub("", p["text"]), pet_view(p, False))  # rescuers' phone numbers aren't volunteers'
        res["genuine", v] += 1
        reasons.update(r)
    print("\ngenuine (real descriptions, checked against their own pet):")
    n = len(sample)
    print(f"  accept {100 * res['genuine', 'accept'] / n:.1f}%  review {100 * res['genuine', 'review'] / n:.1f}%  "
          f"reject {100 * res['genuine', 'reject'] / n:.1f}%   reasons: {dict(reasons.most_common(6))}")
    print("\njunk (made from the same pets):")
    for kind in KINDS:
        c = collections.Counter()
        for p in sample:
            text, src = junk(kind, p, sample, rnd)
            others = [x["text"] for x in rnd.sample(sample, 50) if x["PetID"] != p["PetID"] and x["text"] != p["text"]]
            v, _ = Q.check(text, pet_view(p, kind == "copy_original"), others=others + list(src))
            c[v] += 1
        print(f"  {kind:14s} caught (reject or review) {100 * (c['reject'] + c['review']) / n:5.1f}%   "
              f"rejected {100 * c['reject'] / n:5.1f}%")


if __name__ == "__main__":
    main()
