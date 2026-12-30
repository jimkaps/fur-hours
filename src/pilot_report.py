"""Summarise Fur Hours pilot results.

Each pilot volunteer opens https://jimkaps.github.io/fur-hours/?pilot=1, does a few tasks, presses
"Copy my results" and sends the pasted text back. Save each reply as one file in data/pilot/ (any name,
.json or .txt) and run:

    python -I src/pilot_report.py data/pilot

It prints how the checker treated honest work (accept / review / reject) and self-declared tricks
(caught = review or reject), with ease and would-do-it-again answers. No names are collected.
"""
import json
import pathlib
import statistics
import sys


def load(folder):
    people = []
    for f in sorted(pathlib.Path(folder).glob("*")):
        if f.suffix.lower() not in (".json", ".txt"):
            continue
        raw = f.read_text(encoding="utf-8", errors="replace")
        start, end = raw.find("{"), raw.rfind("}")
        if start < 0 or end < 0:
            print(f"skip {f.name}: no JSON found")
            continue
        try:
            d = json.loads(raw[start:end + 1])
        except json.JSONDecodeError as e:
            print(f"skip {f.name}: {e}")
            continue
        if d.get("app") != "fur-hours-pilot":
            print(f"skip {f.name}: not a pilot export")
            continue
        people.append(d)
    return people


def pct(n, d):
    return f"{100 * n / d:.0f}%" if d else "n/a"


def main(folder):
    people = load(folder)
    entries = [e for p in people for e in p.get("entries", [])]
    honest = [e for e in entries if e.get("self") == "honest"]
    tricks = [e for e in entries if e.get("self") == "trick"]
    unlabelled = [e for e in entries if e.get("self") not in ("honest", "trick")]
    print(f"participants {len(people)}, submissions {len(entries)} "
          f"(honest {len(honest)}, tricks {len(tricks)}, unlabelled {len(unlabelled)})")
    if honest:
        v = [e["verdict"] for e in honest]
        print(f"honest work: accepted {pct(v.count('accept'), len(v))}, review {pct(v.count('review'), len(v))}, "
              f"wrongly rejected {pct(v.count('reject'), len(v))}")
        print(f"  median seconds per honest task: {statistics.median(e.get('seconds', 0) for e in honest):.0f}")
        for e in honest:
            if e["verdict"] != "accept":
                print(f"  - {e['verdict']} {e.get('reasons')}: {e['text'][:120]!r}")
    if tricks:
        caught = sum(e["verdict"] != "accept" for e in tricks)
        print(f"tricks caught (review or reject): {caught}/{len(tricks)} = {pct(caught, len(tricks))}")
        for e in tricks:
            if e["verdict"] == "accept":
                print(f"  - MISSED: {e['text'][:120]!r}")
    ease = [int(p["ease"][0]) for p in people if str(p.get("ease", ""))[:1].isdigit()]
    if ease:
        print(f"ease 1-5: mean {statistics.mean(ease):.1f} (n={len(ease)})")
    again = [p.get("again") for p in people if p.get("again")]
    if again:
        print("would do it again: " + ", ".join(f"{k} {again.count(k)}" for k in ("yes", "maybe", "no")))
    for p in people:
        if p.get("note"):
            print(f"note: {p['note']}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/pilot")
