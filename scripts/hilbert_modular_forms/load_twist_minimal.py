"""
Load the output of twist_minimal.py into the newform table.

    sage -python scripts/hilbert_modular_forms/load_twist_minimal.py <suffix> <in.jsonl> ... [--dry-run]

Adds the columns is_twist_minimal, minimal_twist, minimal_twist_char and twist_minimal_proved
to hmf_newforms<suffix> if they are missing, and sets them on every form in the files, with
one update_from_file.  Every label must be a cusp form of the table, every minimal twist a
twist-minimal cusp form of the same field and weight and of level norm at most that of the
form, and every character an orbit of char_hecke_orbits<suffix>.  With --dry-run it only
checks and reports.
"""
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lmfdb import db  # noqa: E402
from load_inner_twists import load  # noqa: E402

COLS = [
    ("is_twist_minimal", "boolean", "whether no twist of the form by a finite order Hecke character has a level of smaller norm (null: not determined, as a space that could hold such a twist is not in the database)"),
    ("minimal_twist", "text", "label of the twist-minimal newform of which this form is a twist (itself if it is twist minimal; null if not determined)"),
    ("minimal_twist_char", "text", "label of the primitive orbit of the character psi with this form = minimal_twist (x) psi (null for a twist-minimal form or when not determined)"),
    ("twist_minimal_proved", "boolean", "whether twist minimality is proven, rather than determined from the stored primes"),
]


def check(suffix, rows):
    forms = db["hmf_newforms" + suffix]
    labels = [r["label"] for r in rows]
    if len(set(labels)) != len(labels):
        raise ValueError("duplicate labels")
    fields = {lab.split("-")[0] for lab in labels}
    info = {f["label"]: f for f in forms.search({"field_label": {"$in": list(fields)}, "is_cuspidal": True},
                                                ["label", "level_norm", "weight"])}
    missing = set(labels) - set(info)
    if missing:
        raise ValueError("%d labels not cusp forms of the table, e.g. %s" % (len(missing), sorted(missing)[:3]))
    uncovered = set(info) - set(labels)
    orbits = set(db["char_hecke_orbits" + suffix].search({"field_label": {"$in": list(fields)}}, "label"))
    by_label = {r["label"]: r for r in rows}
    for r in rows:
        lab, m, psi = r["label"], r["minimal_twist"], r["minimal_twist_char"]
        if r["is_twist_minimal"] is True and (m != lab or psi is not None):
            raise ValueError("%s: minimal, but minimal twist %s by %s" % (lab, m, psi))
        if r["is_twist_minimal"] is False and m == lab:
            raise ValueError("%s: not minimal, but its own minimal twist" % lab)
        if m is not None:
            if m not in by_label or by_label[m]["is_twist_minimal"] is not True:
                raise ValueError("%s: minimal twist %s is not twist minimal" % (lab, m))
            if info[m]["weight"] != info[lab]["weight"] or info[m]["level_norm"] > info[lab]["level_norm"]:
                raise ValueError("%s: minimal twist %s of another weight or larger level" % (lab, m))
        if psi is not None and psi not in orbits:
            raise ValueError("%s: unknown character %s" % (lab, psi))
        if r["twist_minimal_proved"] is not False:
            raise ValueError("%s: twist_minimal_proved" % lab)
    for f in sorted(fields):
        rs = [r for r in rows if r["label"].startswith(f + "-")]
        print("%s: %d forms; twist minimal %s; minimal twist known for %d" % (
            f, len(rs), dict(Counter(str(r["is_twist_minimal"]) for r in rs)),
            sum(1 for r in rs if r["minimal_twist"] is not None)))
    if uncovered:
        print("note: %d cusp forms of these fields have no row, e.g. %s" % (len(uncovered), sorted(uncovered)[:3]))


if __name__ == "__main__":
    args = sys.argv[1:]
    dry = "--dry-run" in args
    if dry:
        args.remove("--dry-run")
    suffix, paths = args[0], args[1:]
    rows = [json.loads(line) for p in paths for line in open(p)]
    check(suffix, rows)
    if not dry:
        load(suffix, rows, COLS)
