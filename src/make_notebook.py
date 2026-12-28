"""Build notebook/fur-hours-analysis.ipynb from the project's own source files, and (--run) execute every code cell
in order in one process, the way Kaggle would, to prove it runs end to end. Standard library only."""
import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")


def strip_imports(code, local=("features", "logreg", "quality", "eval_quality")):
    out = []
    for line in code.splitlines():
        if re.match(r"\s*(import|from)\s+(%s)\b" % "|".join(local), line) or "sys.path.insert" in line:
            continue
        out.append(line)
    return "\n".join(out).replace("F.", "").replace("Q.", "")


def module(name):
    code = open(os.path.join(SRC, name + ".py"), encoding="utf-8").read()
    return strip_imports(code)


def cells():
    md = lambda s: {"cell_type": "markdown", "metadata": {}, "source": s}
    code = lambda s: {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s}
    eval_q = open(os.path.join(SRC, "eval_quality.py"), encoding="utf-8").read()
    eval_q = eval_q[eval_q.index("FILLER = ("):eval_q.index("def main():")]
    return [
        md("# Fur Hours: the models behind the app\n\nTwo jobs, both validated here on PetFinder.my's 2019 Adoption "
           "Prediction data (credit: PetFinder.my):\n\n1. **Who waits longest?** A model of the chance a pet is "
           "*not* adopted within 30 days, used to send volunteers and sponsor money to those pets first.\n"
           "2. **Is a contribution real?** The checker that decides whether a volunteer's story or post earns the "
           "sponsor's money.\n\nPlain Python (standard library only), so PetFinder.my can run and retrain it "
           "anywhere; the same weights and rules run in the browser app."),
        code("import csv, glob, math, os, re, random, hashlib, collections, json\ncsv.field_size_limit(10 ** 8)\n"
             "cands = glob.glob('/kaggle/input/**/petfinder-adoption-prediction/train/train.csv', recursive=True) + "
             "glob.glob('data/raw/petfinder-adoption-prediction/train/train.csv')\nTRAIN = cands[0]\n"
             "rows = list(csv.DictReader(open(TRAIN, encoding='utf-8')))\nprint(TRAIN, len(rows), 'profiles,', "
             "len({r['RescuerID'] for r in rows}), 'rescuers')"),
        md("## Features and model code\n`features.py` and `logreg.py` from the repository, unchanged."),
        code(module("features")),
        code(module("logreg")),
        md("## 1. Who waits longest?\nTarget: adopted within 30 days (AdoptionSpeed 0–2; 50.3% of profiles). "
           "Five folds **grouped by rescuer**: one rescuer's pets are never split across train and test, which "
           "would flatter the score. Baselines: the base rate, and the same model with only the fields a volunteer "
           "could change."),
        code("y = [1 if int(r['AdoptionSpeed']) <= 2 else 0 for r in rows]\n"
             "fold = [int(hashlib.md5(r['RescuerID'].encode()).hexdigest(), 16) % 5 for r in rows]\n"
             "ALL = sorted(feature_dict(rows[0]))\nFIXED = [k for k in ALL if k not in EDITABLE]\n\n"
             "def cv(cols):\n    X = [[feature_dict(r)[k] for k in cols] for r in rows]\n    oof = [0.0] * len(rows)\n"
             "    for k in range(5):\n        tr = [i for i in range(len(rows)) if fold[i] != k]\n"
             "        m = LogReg().fit([X[i] for i in tr], [y[i] for i in tr], cols)\n"
             "        for i in range(len(rows)):\n            if fold[i] == k:\n                oof[i] = m.predict(X[i])\n"
             "    return oof\n\n"
             "rates = {k: sum(y[i] for i in range(len(rows)) if fold[i] != k) / sum(1 for i in range(len(rows)) if fold[i] != k) for k in range(5)}\n"
             "base = [rates[fold[i]] for i in range(len(rows))]\nres = {}\n"
             "for label, cols in [('editable fields only', list(EDITABLE)), ('fixed traits only', FIXED), ('all fields', ALL)]:\n"
             "    res[label] = cv(cols)\n"
             "print(f\"{'base rate':22s} AUC {auc(base, y):.3f}  log loss {log_loss(base, y):.4f}\")\n"
             "for label, p in res.items():\n    print(f'{label:22s} AUC {auc(p, y):.3f}  log loss {log_loss(p, y):.4f}')"),
        md("**Reading it:** the model ranks pets by their chance of waiting (AUC about 0.67). Almost all of that "
           "comes from who the pet is: age, breed, species, fur. The fields a volunteer could change (photo count, "
           "description length, a name, stating health details) are close to chance on their own. So the app "
           "uses the model only to decide *which pets get attention first*, and makes **no claim** that a "
           "volunteer's write-up gets a pet adopted faster. That would need a live A/B test."),
        code("oof = res['all fields']\nbins = collections.defaultdict(list)\nfor p, t in zip(oof, y):\n"
             "    bins[min(9, int(p * 10))].append(t)\nprint('calibration: predicted band -> share adopted within 30 days (n)')\n"
             "for b in sorted(bins):\n    v = bins[b]\n    print(f'  {b/10:.1f}-{(b+1)/10:.1f}: {sum(v)/len(v):.2f} ({len(v)})')\n"
             "order = sorted(range(len(rows)), key=lambda i: oof[i])\nq = len(order) // 5\n"
             "print('pets in the riskiest fifth that waited over a month:', round(1 - sum(y[i] for i in order[:q]) / q, 3),\n"
             "      'vs all pets:', round(1 - sum(y) / len(y), 3))"),
        md("### Does what a listing says matter? (tested and dropped)\nDescription content features (personality, "
           "training, health, children, rescue story, adopter rules, contact, urgency, Malay/Chinese text, "
           "exclamation marks) added to the fixed traits:"),
        code(strip_imports(open(os.path.join(SRC, "text_experiment.py"), encoding="utf-8").read().split("rows = list(")[0]
             .split("csv.field_size_limit(10 ** 8)")[1]) +
             "\nFIXEDF = lambda r: {k: v for k, v in feature_dict(r).items() if k in FIXED}\n"
             "def cvf(fn):\n    names = sorted(fn(rows[0]))\n    X = [[fn(r)[k] for k in names] for r in rows]\n"
             "    oof = [0.0] * len(rows)\n    for k in range(5):\n        tr = [i for i in range(len(rows)) if fold[i] != k]\n"
             "        m = LogReg(epochs=200).fit([X[i] for i in tr], [y[i] for i in tr], names)\n"
             "        for i in range(len(rows)):\n            if fold[i] == k:\n                oof[i] = m.predict(X[i])\n"
             "    return auc(oof, y)\n"
             "for label, fn in [('fixed traits', FIXEDF), ('+ photo count', lambda r: FIXEDF(r) | {k: feature_dict(r)[k] for k in ('log_photos', 'no_photo')}),\n"
             "                  ('+ description length', lambda r: FIXEDF(r) | {'log_desc_words': feature_dict(r)['log_desc_words']}),\n"
             "                  ('+ description content', lambda r: FIXEDF(r) | text_feats(r['Description']))]:\n"
             "    print(f'{label:24s} AUC {cvf(fn):.3f}')"),
        md("## 2. Is a contribution real?\nThe checker (`quality.py`, ported line for line to the browser). "
           "Genuine: 2,000 real descriptions, each checked against its own pet. Junk: generated from the same "
           "pets the ways an abuser would try. Generated junk shows *which* abuse is caught, not real-world rates; "
           "a hand-checked sample of real submissions comes once there are users."),
        code(module("quality")),
        code(strip_imports(eval_q)),
        code("rnd = random.Random(0)\npets = [r | {'text': r['Description']} for r in rows if len(words(r['Description'])) >= 40 and r['Gender'] in '12']\n"
             "sample = rnd.sample(pets, 2000)\n"
             "view = lambda p, orig: {k: p.get(k) for k in ('Type','Gender','Age','Name','Vaccinated','Dewormed','Sterilized','Quantity')} | {'Description': p['text'] if orig else ''}\n"
             "g = collections.Counter(); why = collections.Counter()\nfor p in sample:\n"
             "    v, r = check(CONTACT.sub('', p['text']), view(p, False)); g[v] += 1; why.update(r)\n"
             "print('genuine:', {k: f'{100*v/len(sample):.1f}%' for k, v in g.items()}, dict(why.most_common(6)))\n"
             "for kind in KINDS:\n    c = collections.Counter()\n    for p in sample:\n"
             "        text, src = junk(kind, p, sample, rnd)\n"
             "        others = [x['text'] for x in rnd.sample(sample, 50) if x['PetID'] != p['PetID'] and x['text'] != p['text']]\n"
             "        v, _ = check(text, view(p, kind == 'copy_original'), others=others + list(src)); c[v] += 1\n"
             "    print(f\"{kind:14s} caught {100*(c['reject']+c['review'])/len(sample):5.1f}%  rejected {100*c['reject']/len(sample):5.1f}%\")"),
        md("**Error analysis.** The 2.5% of real descriptions it rejects are mostly health claims the record "
           "contradicts (e.g. the text says vaccinated, the record says no) and age words that don't fit the "
           "record. Some are errors in the records themselves. Weak evidence (one stray he/she, a family member "
           "mentioned) goes to human review instead of rejection: that costs reviewers about 5% of submissions "
           "and lifts the catch rate for wrong-species and wrong-gender text from about 45% to 83–84%."),
        md("### Malay\nThe same checks on descriptions written mostly in Malay, and on Malay wrong-species fakes "
           "(kucing and anjing swapped)."),
        code(strip_imports(open(os.path.join(SRC, "eval_language.py"), encoding="utf-8").read().split("def main():")[0]
             .split("import quality as Q")[1]) +
             "\nby = collections.defaultdict(list)\nfor r in rows:\n    if len(words(r['Description'])) >= 25:\n        by[lang(r['Description'])].append(r)\n"
             "v2 = lambda r: {k: r[k] for k in ('Type','Gender','Age','Name','Vaccinated','Dewormed','Sterilized','Quantity')} | {'Description': ''}\n"
             "ms = by['malay']\nc = collections.Counter(check(CONTACT.sub('', r['Description']), v2(r))[0] for r in ms)\n"
             "print('malay genuine', len(ms), {k: f'{100*v/len(ms):.1f}%' for k, v in sorted(c.items())})\n"
             "sw = {'kucing': 'anjing', 'anjing': 'kucing', 'kitten': 'puppy', 'puppy': 'kitten', 'cat': 'dog', 'dog': 'cat'}\n"
             "n = k = 0\nfor r in ms:\n    t = r['Description']\n"
             "    new = re.sub(r'\\b(kucing|anjing|kitten|puppy|cat|dog)\\b', lambda m: sw[m.group(1).lower()], t, flags=re.I)\n"
             "    if new != t:\n        n += 1; k += check(CONTACT.sub('', new), v2(r))[0] != 'accept'\n"
             "print('malay wrong-species fakes', n, 'caught', f'{100*k/n:.1f}%')"),
        md("## Export for the app\nThe browser app loads these weights (`app/model/value_model.json`)."),
        code("m = LogReg().fit([[feature_dict(r)[k] for k in ALL] for r in rows], y, ALL)\n"
             "print(json.dumps(m.to_json())[:300], '...')"),
    ]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true")
    a = ap.parse_args()
    nb = {"cells": cells(), "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
                                         "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
    out = os.path.join(ROOT, "notebook", "fur-hours-analysis.ipynb")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(nb, open(out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("wrote", out)
    if a.run:
        os.chdir(ROOT)
        g = {"__name__": "__notebook__"}
        for i, c in enumerate(nb["cells"]):
            if c["cell_type"] == "code":
                print(f"--- cell {i}")
                exec(compile(c["source"], f"cell{i}", "exec"), g)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
