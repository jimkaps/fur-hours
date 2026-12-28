"""Does what a description says add predictive power beyond the pet's fixed traits? (exploratory, 2026-12-28)
Compares held-out AUC, folds grouped by rescuer: fixed traits only / + photo count / + description features."""
import csv, hashlib, math, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import features as F
from logreg import LogReg, auc, log_loss
csv.field_size_limit(10 ** 8)

TOPICS = {
    "t_personality": r"\b(friendly|playful|active|calm|gentle|shy|manja|loving|affectionate|curious|cheeky|naughty|quiet)\b",
    "t_trained": r"\b(toilet|potty|litter|trained|leash|command|sit)\b",
    "t_health": r"\b(vaccin\w*|de-?worm\w*|spay\w*|neuter\w*|steril\w*|vet|healthy|check-?up)\b",
    "t_kids": r"\b(kids?|children|family|other (dogs|cats))\b",
    "t_story": r"\b(found|rescued|abandoned|dumped|stray|street|drain|road|accident)\b",
    "t_rules": r"\b(must|serious|only|no cage|not for|strictly|interview|home visit)\b",
    "t_contact": r"(\b\d{3}[- ]?\d{3,4}[- ]?\d{3,4}\b|whats ?app|call|sms|pm me|contact)",
    "t_urgent": r"\b(urgent\w*|asap|desperate|please help|kesian|need home)\b",
}
MALAY = r"\b(dan|untuk|yang|ini|sangat|dengan|boleh|kucing|anjing|comel|sihat|sudah)\b"


def text_feats(desc):
    d = desc or ""
    w = len(F.words(d)) or 1
    f = {k: 1.0 if re.search(v, d, re.I) else 0.0 for k, v in TOPICS.items()}
    f["malay_share"] = len(re.findall(MALAY, d, re.I)) / w
    f["chinese"] = 1.0 if re.search(r"[\u4e00-\u9fff]", d) else 0.0
    f["exclaim"] = math.log1p(d.count("!"))
    f["caps_share"] = sum(c.isupper() for c in d) / max(1, len(d))
    return f


def run(rows, cols_fn, label):
    names = sorted(cols_fn(rows[0]))
    X = [[cols_fn(r)[k] for k in names] for r in rows]
    y = [1 if int(r["AdoptionSpeed"]) <= 2 else 0 for r in rows]
    fold = [int(hashlib.md5(r["RescuerID"].encode()).hexdigest(), 16) % 5 for r in rows]
    oof = [0.0] * len(rows)
    for k in range(5):
        tr = [i for i in range(len(rows)) if fold[i] != k]
        m = LogReg(epochs=200).fit([X[i] for i in tr], [y[i] for i in tr], names)
        for i in range(len(rows)):
            if fold[i] == k:
                oof[i] = m.predict(X[i])
    print(f"{label:40s} AUC {auc(oof, y):.3f}  log loss {log_loss(oof, y):.4f}")
    return LogReg(epochs=200).fit(X, y, names)


rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8")))
FIXED = [k for k in F.feature_dict(rows[0]) if k not in F.EDITABLE]
fixed = lambda r: {k: v for k, v in F.feature_dict(r).items() if k in FIXED}
run(rows, fixed, "fixed traits")
run(rows, lambda r: fixed(r) | {k: F.feature_dict(r)[k] for k in ("log_photos", "no_photo")}, "+ photo count")
run(rows, lambda r: fixed(r) | {k: F.feature_dict(r)[k] for k in ("log_desc_words",)}, "+ description length")
m = run(rows, lambda r: fixed(r) | text_feats(r["Description"]), "+ description content")
run(rows, lambda r: F.feature_dict(r) | text_feats(r["Description"]), "everything")
print("content coefficients:", ", ".join(f"{n} {w:+.2f}" for n, w in zip(m.names, m.w) if n in TOPICS or n in ("malay_share", "chinese", "exclaim", "caps_share")))
