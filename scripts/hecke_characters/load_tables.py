"""
Create and fill the Hecke character tables from the files written by
hecke_chars.py.  Needs a config.ini with write access.

    sage -python scripts/hecke_characters/load_tables.py _test datadir

The first argument is a suffix for the table names (``_test`` for the proof
of concept).  If a table already exists, its rows for the fields present in
the data files are replaced.
"""

import glob
import json
import os
import sys

sys.path.insert(0, os.getcwd())
from lmfdb import db

GROUP_COLS = [
    ("label", "text", "label of the ray class group: field label - modulus ideal label"),
    ("field_label", "text", "LMFDB label of the number field"),
    ("modulus_label", "text", "LMFDB ideal label of the finite part of the modulus; every real place is included"),
    ("modulus_norm", "integer", "norm of the finite part of the modulus"),
    ("modulus_gens", "jsonb", "generators of the modulus ideal, as strings in the field generator"),
    ("cyc", "integer[]", "invariants of the narrow ray class group Cl(n oo)"),
    ("gens", "text[]", "labels of the canonical generators: primes in label order, kept when not in the span of earlier ones"),
    ("gen_orders", "integer[]", "orders of the canonical generators in the group"),
    ("num_chars", "integer", "number of characters (order of the group)"),
    ("num_orbits", "integer", "number of Galois orbits of characters"),
    ("display_primes", "text[]", "labels of the primes at which orbit representatives' values are stored"),
]

ORBIT_COLS = [
    ("label", "text", "label of the Galois orbit: group label - orbit letters"),
    ("group_label", "text", "label of the ray class group"),
    ("field_label", "text", "LMFDB label of the number field"),
    ("modulus_label", "text", "LMFDB ideal label of the finite part of the modulus"),
    ("modulus_norm", "integer", "norm of the finite part of the modulus"),
    ("orbit_index", "smallint", "position of the orbit: by order, then traces at primes not dividing the modulus"),
    ("order", "integer", "order of the characters in the orbit"),
    ("degree", "integer", "size of the orbit, the degree of the value field Q(zeta_order)"),
    ("conductor_label", "text", "LMFDB ideal label of the finite part of the conductor"),
    ("conductor_norm", "integer", "norm of the finite part of the conductor"),
    ("conductor_real_places", "smallint[]", "1 for each real place in the conductor, in the order of the real embeddings"),
    ("signature", "smallint[]", "sign of the character at each real place"),
    ("is_primitive", "boolean", "whether the finite part of the conductor equals the modulus"),
    ("is_real", "boolean", "whether the characters take only real values"),
    ("is_trivial", "boolean", "whether this is the trivial character"),
    ("primitive_label", "text", "label of the primitive character inducing the first character of the orbit"),
    ("primitive_orbit_label", "text", "label of the orbit of that primitive character"),
    ("rep_gen_values", "integer[]", "the first character of the orbit at the canonical generators: chi(g) = exp(2 pi i a/order)"),
    ("rep_prime_values", "jsonb", "the first character at the group's display primes, as above; null at primes dividing the modulus"),
]


def make_table(name, cols, description, sort):
    if name in db.tablenames:
        return db[name]
    search = {}
    for col, typ, _ in cols:
        search.setdefault(typ, []).append(col)
    db.create_table(name, search, "label",
                    table_description=description,
                    col_description={c: d for c, _, d in cols},
                    sort=sort)
    return db[name]


def load(suffix, datadir):
    groups = make_table("char_hecke_groups" + suffix, GROUP_COLS,
                        "Narrow ray class groups of number fields (proof of concept)",
                        ["field_label", "modulus_norm", "modulus_label"])
    orbits = make_table("char_hecke_orbits" + suffix, ORBIT_COLS,
                        "Galois orbits of finite-order Hecke characters (proof of concept)",
                        ["field_label", "modulus_norm", "modulus_label", "orbit_index"])
    for table, stem in [(groups, "char_hecke_groups"), (orbits, "char_hecke_orbits")]:
        for path in sorted(glob.glob(os.path.join(datadir, stem + "_*.jsonl"))):
            rows = [json.loads(line) for line in open(path)]
            for f in {r["field_label"] for r in rows}:
                table.delete({"field_label": f})
            table.insert_many(rows)
            print("%s: %d rows from %s" % (table.search_table, len(rows), os.path.basename(path)))


if __name__ == "__main__":
    load(sys.argv[1], sys.argv[2])
