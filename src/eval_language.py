"""How the checker treats genuine descriptions written mostly in Malay vs English (real 2019 data).
Also: Malay junk (copied text, contact details) to see whether the language-free checks still catch it."""
import argparse, collections, csv, random, re, sys
sys.path.insert(0, __file__.rsplit("src", 1)[0] + "src")
import quality as Q

MALAY = re.compile(r"\b(dan|yang|untuk|saya|ini|itu|dengan|sudah|tidak|boleh|kucing|anjing|sangat|comel|anak|"
                   r"umur|bulan|nak|dia|ada|sihat|jantan|betina|mahu|cari|tuan|baru)\b", re.I)


def lang(t):
    w = Q.words(t)
    return "malay" if w and len(MALAY.findall(t)) / len(w) > 0.15 else "english" if w else None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--train", required=True); a = ap.parse_args()
    csv.field_size_limit(10 ** 8)
    rows = [r for r in csv.DictReader(open(a.train, encoding="utf-8")) if len(Q.words(r["Description"])) >= 25]
    by = collections.defaultdict(list)
    for r in rows:
        by[lang(r["Description"])].append(r)
    rnd = random.Random(0)
    view = lambda r: {k: r[k] for k in ("Type", "Gender", "Age", "Name", "Vaccinated", "Dewormed", "Sterilized", "Quantity")} | {"Description": ""}
    for L in ("english", "malay"):
        s = rnd.sample(by[L], min(1000, len(by[L])))
        g, why = collections.Counter(), collections.Counter()
        for r in s:
            v, rs = Q.check(Q.CONTACT.sub("", r["Description"]), view(r)); g[v] += 1; why.update(rs)
        print(f"{L:8s} n={len(s):4d} (of {len(by[L])})", {k: f"{100*v/len(s):.1f}%" for k, v in sorted(g.items())}, dict(why.most_common(5)))
        if L == "malay":
            cp = sum(Q.check(r["Description"], view(r) | {"Description": r["Description"]})[0] == "reject" for r in s)
            ct = sum(Q.check(Q.CONTACT.sub("", r["Description"]) + " whatsapp 012-345 6789", view(r))[0] != "accept" for r in s)
            print(f"malay junk: copy of listing rejected {100*cp/len(s):.1f}%, added phone number caught {100*ct/len(s):.1f}%")


if __name__ == "__main__":
    main()
