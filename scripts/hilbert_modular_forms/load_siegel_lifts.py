"""
Load the output of siegel_lifts.py into the newform table.

    sage -python scripts/hilbert_modular_forms/load_siegel_lifts.py <suffix> <in.jsonl> ... [--dry-run]

Adds the column siegel_lift to hmf_newforms<suffix> if it is missing and sets it on every form in
the files, with one update_from_file.  Every label must be a cusp form of trivial character of
the table, and every lift a newform of smf_newforms of family K.  With --dry-run it only checks
and reports.
"""
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lmfdb import db  # noqa: E402
from load_inner_twists import load  # noqa: E402

COLS = [("siegel_lift", "text", "label of the Galois orbit of paramodular newforms in smf_newforms containing the Johnson-Leung-Roberts lift of the form, matched by Hecke eigenvalues at the primes p < 100 (null for a candidate form with no match, in particular when the paramodular level is not in smf_newforms; absent for other forms)")]


def check(suffix, rows):
    labels = [r["label"] for r in rows]
    if len(set(labels)) != len(labels):
        raise ValueError("duplicate labels")
    ok = set(db["hmf_newforms" + suffix].search({"label": {"$in": labels}, "is_cuspidal": True, "char_order": 1}, "label"))
    if set(labels) != ok:
        raise ValueError("not trivial-character cusp forms: %s" % sorted(set(labels) - ok)[:5])
    lifts = {r["siegel_lift"] for r in rows if r["siegel_lift"]}
    known = set(db.smf_newforms.search({"label": {"$in": sorted(lifts)}, "family": "K"}, "label"))
    if lifts - known:
        raise ValueError("unknown Siegel orbits: %s" % sorted(lifts - known))
    print("%d forms, %d with a lift, orbits %s" % (len(rows), sum(1 for r in rows if r["siegel_lift"]),
                                                    dict(Counter(r["siegel_lift"] for r in rows if r["siegel_lift"]))))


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
