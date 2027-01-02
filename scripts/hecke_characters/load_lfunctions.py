"""
Load the L-functions of the primitive Hecke characters written by hecke_lfunctions.py into
char_hecke_lfunc<suffix>, creating the table if needed and replacing the rows of each field
loaded.

    sage -python scripts/hecke_characters/load_lfunctions.py <suffix> <rows.jsonl> ...
"""
import json
import os
import sys

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), "scripts", "hilbert_modular_forms"))

from lmfdb import db
from load_tables import make_table

COLS = [
    ("label", "text", "label of the primitive Hecke character whose L-function this is (as on its page: orbit label.index)"),
    ("orbit_label", "text", "label of its Galois orbit, in char_hecke_orbits"),
    ("field_label", "text", "LMFDB label of the number field"),
    ("prelabel", "text", "the LMFDB L-function label without its index: degree-conductor-central character-spectral label"),
    ("degree", "smallint", "degree of the L-function, the degree of the field"),
    ("conductor", "bigint", "conductor of the L-function, |d_F| N(conductor of the character)"),
    ("motivic_weight", "smallint", "motivic weight, 0"),
    ("analytic_normalization", "double precision", "0: the arithmetic and analytic normalizations agree"),
    ("self_dual", "boolean", "whether the character has order at most 2"),
    ("mu_real", "smallint[]", "sorted: Gamma factors Gamma_R(s + mu), mu = 0 at the real places where the character is trivial and 1 where it is the sign"),
    ("central_character", "text", "Conrey label of the central character, the restriction of the character to Q times the quadratic character of F"),
    ("euler_factors", "jsonb", "for each prime p in euler_primes, the coefficients [re, im] of the Euler factor at p"),
    ("euler_primes", "integer[]", "the primes p < 114"),
    ("bad_primes", "integer[]", "the primes below 114 dividing the conductor"),
    ("nmax", "integer", "the number of Dirichlet coefficients the calculator used"),
    ("target_prec", "smallint", "the bits to which the calculator certified each zero (40, or 60 where 40 left the zero count unconfirmed)"),
    ("rank", "smallint", "analytic rank: order of vanishing at the centre"),
    ("root_number", "text[]", "real and imaginary parts of the root number, as decimal strings"),
    ("leading_term", "text", "leading Taylor coefficient at the centre, as a decimal string"),
    ("positive_zeros", "text[]", "the first zeros on the critical line with positive imaginary part, as decimal strings"),
    ("dual_zeros", "text[]", "the first zeros of the dual L-function, when not self-dual"),
    ("plot_delta", "double precision", "step in t of plot_values"),
    ("plot_values", "double precision[]", "Z(t) at t = 0, plot_delta, 2 plot_delta, ..."),
    ("errors", "bigint", "error flags of the calculator"),
    ("warnings", "text", "warnings printed by the calculator"),
    ("lmfdb_label", "text", "label of the L-function in lfunc_lfunctions with the same prelabel and first zero, if any"),
]


def clean(r):
    """Drop the columns not in COLS and round away the noise in the Euler factors."""
    r = {c: r.get(c) for c, _, _ in COLS}
    r["euler_factors"] = [[[0.0 if abs(x) < 1e-30 else x for x in z] for z in f] for f in r["euler_factors"]]
    return r


def main(suffix, *paths):
    table = make_table("char_hecke_lfunc" + suffix, COLS,
                       "L-functions of primitive Hecke characters of number fields (proof of concept)",
                       ["field_label", "conductor", "label"])
    for path in paths:
        rows = [clean(json.loads(l)) for l in open(path)]
        for f in {r["field_label"] for r in rows}:
            table.delete({"field_label": f})
        table.insert_many(rows)
        print("%s: %d rows from %s" % (table.search_table, len(rows), os.path.basename(path)))
    print(table.search_table, table.count())


if __name__ == "__main__":
    main(*sys.argv[1:])
