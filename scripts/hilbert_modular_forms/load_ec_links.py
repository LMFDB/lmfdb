"""
Load the output of ec_links.py into the newform table.

    sage -python scripts/hilbert_modular_forms/load_ec_links.py <suffix> <in.jsonl> ... [--dry-run]

Adds the column ec_class to hmf_newforms<suffix> if it is missing and sets it on every form in
the files, with one update_from_file.  Every label must be a rational cusp form of parallel
weight 2 and trivial character of the table, every class an isogeny class of ec_nfcurves over
the same field, and no class may occur twice.  With --dry-run it only checks and reports.
"""
import json
import os
import sys

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lmfdb import db  # noqa: E402
from load_inner_twists import load  # noqa: E402

COLS = [("ec_class", "text", "label of the isogeny class of elliptic curves over the field, in ec_nfcurves, with the same L-function: the same conductor and the same a_p at the stored primes (rational forms of parallel weight 2 and trivial character; null if there is none in ec_nfcurves)")]


def check(suffix, rows):
    labels = [r["label"] for r in rows]
    classes = [r["ec_class"] for r in rows if r["ec_class"]]
    if len(set(labels)) != len(labels) or len(set(classes)) != len(classes):
        raise ValueError("duplicate labels or classes")
    fields = {lab.split("-")[0] for lab in labels}
    ok = set(db["hmf_newforms" + suffix].search(
        {"field_label": {"$in": list(fields)}, "is_cuspidal": True, "dim": 1, "char_order": 1, "weight": [2, 2]}, "label"))
    if set(labels) != ok:
        raise ValueError("labels differ from the rational forms: %s" % sorted(set(labels) ^ ok)[:5])
    known = set(db.ec_nfcurves.search({"class_label": {"$in": classes}, "number": 1}, "class_label"))
    for r in rows:
        c = r["ec_class"]
        if c and (c not in known or c.split("-")[0] != r["label"].split("-")[0]):
            raise ValueError("%s: bad class %s" % (r["label"], c))
    print("%d forms, %d with a class" % (len(rows), len(classes)))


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
