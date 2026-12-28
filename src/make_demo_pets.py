"""Demo pets for the app (app/data/pets.json).
--synthetic: invented pets (no PetFinder data). --train: a small credited subset of the 2019 starter data,
with photos left out of the public build (FAQ: no raw-dataset downloads in the public demo)."""
import argparse
import csv
import json
import os
import random
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHELTERS = ["Demo Shelter Petaling Jaya", "Demo Rescue Ipoh", "Demo Paws Penang", "Demo Animal Haven KL"]
COLOURS = {"1": "black", "2": "brown", "3": "golden", "4": "yellow", "5": "cream", "6": "gray", "7": "white"}


def synthetic():
    rnd = random.Random(5)
    names = ["Milo", "", "Puppy", "Luna", "Oyen", "Comot", "", "Kitten", "Bobby", "Tompok", "Snowy", "Lucky"]
    notes = {"1": ["found near a wet market, shy at first, loves chicken", "very playful, chews shoes, good with kids",
                   "rescued after a car accident, walks with a slight limp", "friendly with other dogs, scared of thunder"],
             "2": ["calm, sleeps a lot, uses the litter box", "follows people around, very vocal at feeding time",
                   "found in a drain as a kitten, now very curious", "shy with strangers, loves sunny windows"]}
    pets = []
    for i in range(40):
        typ = rnd.choice("12")
        pets.append({"PetID": f"demo{i:02d}", "Type": typ, "Name": rnd.choice(names), "Age": str(rnd.choice([2, 3, 6, 12, 24, 48])),
                     "Gender": rnd.choice("12"), "Breed1": "307", "Breed2": "0", "Quantity": "1", "MaturitySize": "2",
                     "FurLength": "1", "Vaccinated": rnd.choice("123"), "Dewormed": rnd.choice("123"),
                     "Sterilized": rnd.choice("123"), "Health": "1", "Fee": rnd.choice(["0", "0", "50"]),
                     "VideoAmt": "0", "PhotoAmt": str(rnd.choice([0, 1, 2, 5])),
                     "Description": rnd.choice(["", "Please adopt.", "Cute and healthy, call for details.", ""]),
                     "colours": [rnd.choice(list(COLOURS.values()))], "notes": rnd.choice(notes[typ]),
                     "shelter": rnd.choice(SHELTERS), "source": "synthetic"})
    return pets


CONTACT_SENT = re.compile(r"contact|\bcall|\bsms\b|whats?\s?app|e-?mail|\btel\b|hubungi|wechat|\bline\b|\bpm\b|"
                          r"text me|reach me|\b(mdm|ms|mr|mrs|kak|puan|encik)\b|location\s*:|@|\d{3,}", re.I)


def scrub(text):
    """Public demo: drop every sentence that carries contact details or names a person to contact."""
    parts = re.split(r"(?<=[.!?])\s+|\s+-\s+|\n+", text)
    return " ".join(x for x in parts if x.strip() and not CONTACT_SENT.search(x)).strip()


def from_train(path, n=60):
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    rnd = random.Random(5)
    out = []
    for r in rnd.sample(rows, n):
        out.append({k: r[k] for k in ("PetID", "Type", "Name", "Age", "Gender", "Breed1", "Breed2", "Quantity",
                                      "MaturitySize", "FurLength", "Vaccinated", "Dewormed", "Sterilized", "Health",
                                      "Fee", "VideoAmt", "PhotoAmt")} | {"Description": scrub(r["Description"])} |
                   {"colours": [COLOURS.get(r[c]) for c in ("Color1", "Color2", "Color3") if COLOURS.get(r[c])],
                    "notes": "", "shelter": rnd.choice(SHELTERS), "source": "PetFinder.my (Kaggle 2019 dataset)"})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train")
    a = ap.parse_args()
    pets = from_train(a.train) if a.train else synthetic()
    out = os.path.join(ROOT, "app", "data", "pets.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(pets, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"wrote {len(pets)} pets to {out}")


if __name__ == "__main__":
    main()
