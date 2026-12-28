"""Listing-value model: P(adopted within 30 days) from a profile, validated with folds grouped by rescuer (the
same rescuer's pets in train and test would flatter the score), against simple baselines; then the estimated
gain of each volunteer task per pet, and an export for the web app.

    python -I src/train_value_model.py --train data/raw/petfinder-adoption-prediction/train/train.csv
    python -I src/train_value_model.py --synthetic        (stand-in data with the same columns, to test the code)

Honesty: the task gains are what the model associates with those fields, not measured causal effects. Rescuers
who take more photos may also differ in other ways. The Writeup says so; a live A/B test is the proper check.
"""
import argparse
import csv
import hashlib
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import features as F  # noqa: E402
from logreg import LogReg, auc, log_loss  # noqa: E402

csv.field_size_limit(10 ** 8)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def target(r):
    return 1 if int(r["AdoptionSpeed"]) <= 2 else 0


def synthetic(n=3000, seed=1):
    """Columns as train.csv; adoption depends on age, photos, description length, fee, health facts + noise."""
    rnd = random.Random(seed)
    rows = []
    for i in range(n):
        age = rnd.choice([1, 2, 2, 3, 4, 6, 12, 24, 36, 60])
        photos = rnd.choice([0, 1, 1, 2, 3, 5, 8])
        words_n = rnd.choice([0, 5, 20, 40, 80, 150])
        fee = rnd.choice([0, 0, 0, 50, 100, 300])
        vac = rnd.choice(["1", "2", "3"])
        z = 0.8 - 0.5 * (age > 6) + 0.35 * (photos > 2) + 0.2 * (words_n > 30) - 0.2 * (fee > 0) - 0.15 * (vac == "3")
        z += rnd.gauss(0, 1)
        speed = 1 if z > 1.0 else 2 if z > 0.4 else 3 if z > -0.2 else 4
        rows.append({"Type": rnd.choice("12"), "Name": rnd.choice(["Milo", "", "Puppy", "Luna"]), "Age": str(age),
                     "Breed1": rnd.choice(["307", "265", "266"]), "Breed2": "0", "Gender": rnd.choice("123"),
                     "MaturitySize": "2", "FurLength": "1", "Vaccinated": vac, "Dewormed": rnd.choice("123"),
                     "Sterilized": rnd.choice("123"), "Health": "1", "Quantity": "1", "Fee": str(fee),
                     "State": "41326", "RescuerID": f"R{rnd.randint(0, 400)}", "VideoAmt": "0",
                     "Description": " ".join(["word"] * words_n), "PetID": f"P{i}", "PhotoAmt": str(photos),
                     "AdoptionSpeed": str(speed)})
    return rows


def folds_by_rescuer(rows, k=5):
    return [int(hashlib.md5(r["RescuerID"].encode()).hexdigest(), 16) % k for r in rows]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--train")
    ap.add_argument("--synthetic", action="store_true")
    a = ap.parse_args()
    rows = synthetic() if a.synthetic else list(csv.DictReader(open(a.train, encoding="utf-8")))
    names = sorted(F.feature_dict(rows[0]))
    X = [[F.feature_dict(r)[k] for k in names] for r in rows]
    y = [target(r) for r in rows]
    fold = folds_by_rescuer(rows)
    print(f"{len(rows)} profiles, {len({r['RescuerID'] for r in rows})} rescuers, adopted within 30 days: "
          f"{100 * sum(y) / len(y):.1f}%  ({'SYNTHETIC stand-in' if a.synthetic else a.train})")

    oof, base = [0.0] * len(rows), [0.0] * len(rows)
    editable_only = [names.index(k) for k in F.EDITABLE]
    oof_edit = [0.0] * len(rows)
    for k in range(5):
        tr = [i for i in range(len(rows)) if fold[i] != k]
        te = [i for i in range(len(rows)) if fold[i] == k]
        m = LogReg().fit([X[i] for i in tr], [y[i] for i in tr], names)
        me = LogReg().fit([[X[i][j] for j in editable_only] for i in tr], [y[i] for i in tr],
                          [names[j] for j in editable_only])
        rate = sum(y[i] for i in tr) / len(tr)
        for i in te:
            oof[i], base[i] = m.predict(X[i]), rate
            oof_edit[i] = me.predict([X[i][j] for j in editable_only])
    print("held-out (5 folds grouped by rescuer):")
    for label, p in (("base rate", base), ("editable fields only", oof_edit), ("all fields", oof)):
        print(f"  {label:22s} AUC {auc(p, y):.3f}   log loss {log_loss(p, y):.4f}")

    model = LogReg().fit(X, y, names)
    coefs = sorted(zip(names, model.w), key=lambda t: -abs(t[1]))
    print("coefficients (per SD):", ", ".join(f"{n} {w:+.2f}" for n, w in coefs[:10]))

    # task values: average change in predicted P(adopted within 30 days) where the task applies
    tasks = {}
    for t, spec in F.TASKS.items():
        gains = []
        for r in rows:
            if F.task_applies(t, r):
                before = model.predict([F.feature_dict(r)[k] for k in names])
                after = model.predict([F.feature_dict(spec["apply"](r))[k] for k in names])
                gains.append(after - before)
        tasks[t] = {"label": spec["label"], "applies_to": len(gains) / len(rows),
                    "mean_gain_pp": 100 * sum(gains) / max(1, len(gains))}
        print(f"  task {t:12s} applies to {100 * tasks[t]['applies_to']:4.0f}% of profiles, "
              f"mean gain {tasks[t]['mean_gain_pp']:+.1f} points")
    out = os.path.join(ROOT, "app", "model", "value_model.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump({"target": "adopted within 30 days", "synthetic": bool(a.synthetic), "model": model.to_json(),
               "tasks": tasks, "validation": {"auc": auc(oof, y), "log_loss": log_loss(oof, y),
                                              "auc_base": 0.5, "log_loss_base": log_loss(base, y)}},
              open(out, "w"), indent=1)
    print("saved", out)


if __name__ == "__main__":
    main()
