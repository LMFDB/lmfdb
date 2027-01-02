"""
Add the column nk2 = N(n) prod_i k_i^2 to the space and newform tables and fill it in.

    sage -python scripts/hilbert_modular_forms/add_nk2.py <suffix> [--dry-run]

poc_rows.py now writes nk2 itself; this sets it on rows loaded before that, with one
update_from_file per table (which reload_revert can undo).
"""
import os
import sys
import tempfile

sys.path.insert(0, os.getcwd())
from lmfdb import db  # noqa: E402
from psycodict.encoding import copy_dumps  # noqa: E402

DESC = "N(n) prod_i k_i^2: the level norm times the squares of the weights, the analogue of N k^2 for classical forms"


def nk2(level_norm, weight):
    r = int(level_norm)
    for k in weight:
        r *= int(k) ** 2
    return r


def main(suffix, dry=False):
    for stem in ["hmf_newspaces", "hmf_newforms"]:
        T = db[stem + suffix]
        rows = [(r["label"], nk2(r["level_norm"], r["weight"])) for r in T.search({}, ["label", "level_norm", "weight"])]
        print("%s: %d rows, nk2 from %d to %d" % (T.search_table, len(rows), min(v for _, v in rows), max(v for _, v in rows)))
        if dry:
            continue
        if "nk2" not in T.search_cols:
            T.add_column("nk2", "bigint", description=DESC)
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as F:
            F.write("label|nk2\ntext|bigint\n\n")
            for lab, v in rows:
                F.write("%s|%s\n" % (copy_dumps(lab, "text"), v))
        T.update_from_file(F.name, "label")
        os.remove(F.name)


if __name__ == "__main__":
    main(sys.argv[1], "--dry-run" in sys.argv)
