"""Features from a 2019 PetFinder.my Adoption Prediction profile (train.csv columns), shared by training,
task valuation and (ported to JS) the web app. Only fields a volunteer could plausibly improve are marked
"editable"; the rest describe the pet and are held fixed when a task's value is estimated.

train.csv columns: Type, Name, Age (months), Breed1, Breed2, Gender, Color1-3, MaturitySize, FurLength,
Vaccinated, Dewormed, Sterilized (1 yes, 2 no, 3 not sure), Health, Quantity, Fee, State, RescuerID, VideoAmt,
Description, PetID, PhotoAmt, AdoptionSpeed (0 same day, 1 1-7 days, 2 8-30, 3 31-90, 4 none after 100 days).
"""
import math
import re

GENERIC_NAMES = {"", "no name", "noname", "unknown", "nameless", "puppy", "puppies", "kitten", "kittens", "kitty",
                 "baby", "cat", "dog", "none", "no name yet", "not named"}


def num(x, default=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def words(text):
    return re.findall(r"[A-Za-z\u00C0-\u024F\u4e00-\u9fff']+", text or "")


def feature_dict(r):
    """r: dict with train.csv fields (strings OK). Returns {name: float}."""
    desc = r.get("Description") or ""
    w = words(desc)
    name = (r.get("Name") or "").strip().lower()
    age = num(r.get("Age"))
    f = {
        "dog": 1.0 if str(r.get("Type")) == "1" else 0.0,
        "log_age": math.log1p(age),
        "young": 1.0 if age <= 3 else 0.0,
        "male": 1.0 if str(r.get("Gender")) == "1" else 0.0,
        "group": 1.0 if str(r.get("Gender")) == "3" or num(r.get("Quantity"), 1) > 1 else 0.0,
        "log_qty": math.log(max(1.0, num(r.get("Quantity"), 1))),
        "mixed_breed": 1.0 if str(r.get("Breed1")) == "307" else 0.0,
        "pure_breed": 1.0 if str(r.get("Breed2")) in ("0", "") and str(r.get("Breed1")) != "307" else 0.0,
        "size": num(r.get("MaturitySize"), 2),
        "fur": num(r.get("FurLength"), 1),
        "injured": 1.0 if num(r.get("Health"), 1) > 1 else 0.0,
        "free": 1.0 if num(r.get("Fee")) == 0 else 0.0,
        "log_fee": math.log1p(num(r.get("Fee"))),
        # editable: what volunteers' tasks change
        "log_photos": math.log1p(num(r.get("PhotoAmt"))),
        "no_photo": 1.0 if num(r.get("PhotoAmt")) == 0 else 0.0,
        "has_video": 1.0 if num(r.get("VideoAmt")) > 0 else 0.0,
        "log_desc_words": math.log1p(len(w)),
        "has_name": 0.0 if name in GENERIC_NAMES or len(name) < 2 else 1.0,
        "vacc_known": 0.0 if str(r.get("Vaccinated")) == "3" else 1.0,
        "deworm_known": 0.0 if str(r.get("Dewormed")) == "3" else 1.0,
        "steril_known": 0.0 if str(r.get("Sterilized")) == "3" else 1.0,
    }
    # Fixed facts about care (yes/no), separate from whether they're stated
    for k, col in (("vaccinated", "Vaccinated"), ("dewormed", "Dewormed"), ("sterilized", "Sterilized")):
        f[k] = 1.0 if str(r.get(col)) == "1" else 0.0
    return f


EDITABLE = ("log_photos", "no_photo", "has_video", "log_desc_words", "has_name", "vacc_known", "deworm_known",
            "steril_known")

# Volunteer tasks: how each one changes the editable features (applied to a copy of the profile).
TASKS = {
    "photos": {"label": "Add 3 more clear photos (via the rescuer)",
               "apply": lambda r: r | {"PhotoAmt": str(int(num(r.get("PhotoAmt"))) + 3)}},
    "description": {"label": "Write a fuller description (80+ words)",
                    "apply": lambda r: r | {"Description": (r.get("Description") or "") + " x" * max(0, 80 - len(words(r.get("Description"))))}},
    "name": {"label": "Suggest a name",
             "apply": lambda r: r | {"Name": "Volunteer-named"}},
    "health": {"label": "Confirm vaccination, deworming and sterilisation status with the rescuer",
               "apply": lambda r: r | {c: ("2" if str(r.get(c)) == "3" else r.get(c)) for c in ("Vaccinated", "Dewormed", "Sterilized")}},
}


def task_applies(task, r):
    if task == "photos":
        return num(r.get("PhotoAmt")) < 4
    if task == "description":
        return len(words(r.get("Description"))) < 80
    if task == "name":
        return feature_dict(r)["has_name"] == 0.0
    if task == "health":
        return any(str(r.get(c)) == "3" for c in ("Vaccinated", "Dewormed", "Sterilized"))
    return False
