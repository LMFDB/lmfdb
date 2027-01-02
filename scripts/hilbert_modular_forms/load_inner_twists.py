"""
Load the output of inner_twists.py into the newform table.

    sage -python scripts/hilbert_modular_forms/load_inner_twists.py <suffix> <in.jsonl> ... [--dry-run]

Adds the columns inner_twists, inner_twist_count and inner_twist_proved to hmf_newforms<suffix>
if they are missing, and sets them on every form in the files. Each label must be a cusp form
of the table, every orbit an orbit of char_hecke_orbits<suffix> of the same field, and every
form must have the trivial pair. With --dry-run it only checks and reports.
"""
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.getcwd())
from lmfdb import db  # noqa: E402

COLS = [
    ("inner_twists", "jsonb", "inner twists (sigma, chi) up to Galois conjugacy of chi: [[primitive character orbit label, number of pairs with chi in the orbit], ...]"),
    ("inner_twist_count", "integer", "number of inner twists (sigma, chi), the trivial pair included"),
    ("inner_twist_proved", "boolean", "whether the inner twists are proven, rather than determined from the stored primes"),
]


def check(suffix, rows):
    forms = db["hmf_newforms" + suffix]
    labels = [r["label"] for r in rows]
    if len(set(labels)) != len(labels):
        raise ValueError("duplicate labels")
    fields = {lab.split("-")[0] for lab in labels}
    cusp = set(forms.search({"field_label": {"$in": list(fields)}, "is_cuspidal": True}, "label"))
    missing = set(labels) - cusp
    if missing:
        raise ValueError("%d labels not cusp forms of the table, e.g. %s" % (len(missing), sorted(missing)[:3]))
    uncovered = cusp - set(labels)
    orbits = set(db["char_hecke_orbits" + suffix].search({"field_label": {"$in": list(fields)}}, "label"))
    for r in rows:
        f = r["label"].split("-")[0]
        tw = r["inner_twists"]
        if tw is None:
            # a capped orbit: unknown
            if r["inner_twist_count"] is not None or r["inner_twist_proved"] is not False:
                raise ValueError("%s: null inner twists with a count" % r["label"])
            continue
        if sum(m for _, m in tw) != r["inner_twist_count"]:
            raise ValueError("%s: multiplicities do not add up to the count" % r["label"])
        for o, m in tw:
            if o not in orbits or not o.startswith(f + "-"):
                raise ValueError("%s: unknown orbit %s" % (r["label"], o))
            if m < 1:
                raise ValueError("%s: multiplicity %s" % (r["label"], m))
        if not any(o == f + "-1.1-a" for o, _ in tw):
            raise ValueError("%s: no trivial pair" % r["label"])
        if r["inner_twist_proved"] is not False:
            raise ValueError("%s: inner_twist_proved" % r["label"])
    for f in sorted(fields):
        rs = [r for r in rows if r["label"].startswith(f + "-")]
        print("%s: %d forms, %d with a nontrivial inner twist; counts %s" % (
            f, len(rs), sum(1 for r in rs if (r["inner_twist_count"] or 0) > 1),
            dict(sorted(Counter(r["inner_twist_count"] for r in rs).items(), key=lambda t: (t[0] is None, t[0] or 0)))))
    if uncovered:
        print("note: %d cusp forms of these fields have no row, e.g. %s" % (len(uncovered), sorted(uncovered)[:3]))


def load(suffix, rows, cols=COLS):
    """Adds the columns if missing, then sets them on every form at once with
    update_from_file (a single swap of the table, which reload_revert can undo)."""
    import tempfile
    from psycodict.encoding import copy_dumps
    forms = db["hmf_newforms" + suffix]
    for col, typ, desc in cols:
        if col not in forms.search_cols:
            forms.add_column(col, typ, description=desc)
            print("added column %s" % col)
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as F:
        F.write("|".join(["label"] + [c for c, _, _ in cols]) + "\n")
        F.write("|".join(["text"] + [t for _, t, _ in cols]) + "\n\n")
        for r in rows:
            F.write("|".join([copy_dumps(r["label"], "text")] + [copy_dumps(r[c], t) for c, t, _ in cols]) + "\n")
    forms.update_from_file(F.name, "label")
    os.remove(F.name)
    print("%s: set %s on %d forms" % (forms.search_table, ", ".join(c for c, _, _ in cols), len(rows)))


if __name__ == "__main__":
    args = sys.argv[1:]
    dry = "--dry-run" in args
    if dry:
        args.remove("--dry-run")
    suffix, paths = args[0], args[1:]
    rows = [json.loads(line) for p in paths for line in open(p)]
    check(suffix, rows)
    if not dry:
        load(suffix, rows)
