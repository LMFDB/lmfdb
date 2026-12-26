"""
Load the output of twists.py into the table hmf_twists<suffix>.

    sage -python scripts/hilbert_modular_forms/load_twists.py <suffix> <in.jsonl> ... [--dry-run]

Creates the table if it is missing, and for each field of the files replaces its rows: one per
(source, target, primitive orbit of psi) with target = source (x) psi, completed from the
newform and character tables (levels, minimality, the conductor and order of psi).  Every
source and target must be a cusp form of hmf_newforms<suffix>, every character a primitive
orbit of char_hecke_orbits<suffix>, and every twist must appear in both directions.  With
--dry-run it only checks and reports.
"""
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.getcwd())
from lmfdb import db  # noqa: E402

COLS = [
    ("field_label", "text", "label of the base field"),
    ("source", "text", "label of the newform f"),
    ("target", "text", "label of the newform g = f (x) psi, a cusp form of hmf_newforms other than f"),
    ("twist_char", "text", "label of the Galois orbit of the primitive character inducing psi"),
    ("twist_char_conductor", "text", "label of the conductor of psi"),
    ("twist_char_order", "smallint", "order of psi"),
    ("multiplicity", "smallint", "number of characters psi in the orbit with g = f (x) psi, for a fixed embedding of the coefficient field of f"),
    ("source_level_norm", "integer", "norm of the level of f"),
    ("target_level_norm", "integer", "norm of the level of g"),
    ("target_level_label", "text", "label of the level of g"),
    ("target_is_minimal", "boolean", "whether g is twist minimal (null if not determined)"),
    ("twist_class", "text", "label of the smallest newform in the twist class of f and g"),
    ("proved", "boolean", "whether the twist is proven, rather than determined from the stored primes"),
]


def complete(suffix, rows):
    fields = {r["source"].split("-")[0] for r in rows}
    forms = {f["label"]: f for f in db["hmf_newforms" + suffix].search(
        {"field_label": {"$in": sorted(fields)}, "is_cuspidal": True},
        ["label", "field_label", "level_norm", "level_label", "is_twist_minimal"])}
    orbits = {o["label"]: o for o in db["char_hecke_orbits" + suffix].search(
        {"label": {"$in": sorted({r["twist_char"] for r in rows})}}, ["label", "is_primitive", "conductor_label", "order"])}
    pairs = {(r["source"], r["target"], r["twist_char"]) for r in rows}
    out = []
    for r in rows:
        f, g, o = forms.get(r["source"]), forms.get(r["target"]), orbits.get(r["twist_char"])
        if not f or not g or f is g:
            raise ValueError("bad pair %s %s" % (r["source"], r["target"]))
        if not o or not o["is_primitive"]:
            raise ValueError("%s: not a primitive orbit" % r["twist_char"])
        if (r["target"], r["source"], r["twist_char"]) not in pairs:
            raise ValueError("%s -> %s by %s has no inverse" % (r["source"], r["target"], r["twist_char"]))
        out.append({"field_label": f["field_label"], "source": f["label"], "target": g["label"],
                    "twist_char": o["label"], "twist_char_conductor": o["conductor_label"],
                    "twist_char_order": o["order"], "multiplicity": r["multiplicity"],
                    "source_level_norm": f["level_norm"], "target_level_norm": g["level_norm"],
                    "target_level_label": g["level_label"], "target_is_minimal": g.get("is_twist_minimal"),
                    "twist_class": r["class"], "proved": False})
    return out


def load(suffix, rows):
    name = "hmf_twists" + suffix
    if name not in db.tablenames:
        search = {}
        for col, typ, _ in COLS:
            search.setdefault(typ, []).append(col)
        db.create_table(name, search, None,
                        table_description="Twists of Hilbert newforms by Hecke characters, among the newforms of hmf_newforms (proof of concept)",
                        col_description={c: d for c, _, d in COLS},
                        sort=["field_label", "source", "target_level_norm", "target", "twist_char"])
        print("created %s" % name)
    T = db[name]
    for F in sorted({r["field_label"] for r in rows}):
        n = T.count({"field_label": F})
        if n:
            T.delete({"field_label": F})
            print("%s: deleted %d rows" % (F, n))
    T.insert_many(rows)
    print("%s: inserted %d rows" % (name, len(rows)))


if __name__ == "__main__":
    args = sys.argv[1:]
    dry = "--dry-run" in args
    if dry:
        args.remove("--dry-run")
    suffix, paths = args[0], args[1:]
    rows = complete(suffix, [json.loads(line) for p in paths for line in open(p)])
    print(dict(Counter(r["field_label"] for r in rows)), "rows;",
          dict(Counter((r["field_label"], r["twist_char_order"]) for r in rows)))
    if not dry:
        load(suffix, rows)
