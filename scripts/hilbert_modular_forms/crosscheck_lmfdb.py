"""
Compare the newforms exported by the script from make_export.py with the existing LMFDB
Hilbert modular form data (hmf_forms, hmf_hecke): parallel weight 2, trivial
character.

    sage -python scripts/hilbert_modular_forms/crosscheck_lmfdb.py <field label> <export .jsonl> <max level norm>

Compares, level norm by level norm, the multiset of newform orbit dimensions,
and for rational newforms the eigenvalues at the first primes (an eigenvalue at
a prime whose norm divides the level norm is skipped, since the two data sets
may store U_p and Atkin-Lehner eigenvalues there). Prints the differences; both
should be empty.
"""

import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), "scripts", "hecke_characters"))

from sage.all import QQ, sage_eval

from hecke_chars import NPRIMES, field_from_label
from lmfdb import db
from lmfdb.nfutils.psort import primes_iter, prime_label

NCOMPARE = 12   # eigenvalues compared at the first NCOMPARE primes


def main(FIELD, export_file, maxnorm):
    K = field_from_label(FIELD)
    w = K.gen()
    it = primes_iter(K)
    ours_primes = [prime_label(next(it)) for _ in range(NPRIMES)]
    COMPARE = ours_primes[:NCOMPARE]
    idx = {p: i for i, p in enumerate(ours_primes)}
    # the LMFDB HMF tables list primes as "[norm, a, generator]"
    hprimes = db.hmf_fields.lookup(FIELD)["primes"]
    hlabels = []
    for s in hprimes:
        _, a, g = s.strip("[]").split(", ")
        hlabels.append(prime_label(K.ideal([K(int(a)), sage_eval(g, locals={"w": w})])))

    def mask(N, vec):
        return (N,) + tuple(None if N % int(p.split(".")[0]) == 0 else v for p, v in zip(COMPARE, vec))

    theirs_dims, theirs_ev = Counter(), Counter()
    for f in db.hmf_forms.search({"field_label": FIELD, "level_norm": {"$lte": maxnorm}, "weight": "[2, 2]"},
                                 ["label", "level_norm", "dimension"]):
        theirs_dims[(f["level_norm"], f["dimension"])] += 1
        if f["dimension"] == 1:
            ev = dict(zip(hlabels, db.hmf_hecke.lookup(f["label"])["hecke_eigenvalues"]))
            theirs_ev[mask(f["level_norm"], [int(ev[p]) for p in COMPARE])] += 1

    ours_dims, ours_ev = Counter(), Counter()
    for line in open(export_file):
        r = json.loads(line)
        if r["weight"] != [2, 2] or r["char_order"] != 1 or r["level_norm"] > maxnorm:
            continue
        for f in r["forms"]:
            ours_dims[(r["level_norm"], f["dim"])] += 1
            if f["dim"] == 1:
                ours_ev[mask(r["level_norm"], [int(QQ(f["traces"][idx[p]])) for p in COMPARE])] += 1

    print("newform orbits: ours %d, LMFDB %d" % (sum(ours_dims.values()), sum(theirs_dims.values())))
    print("  only ours: %s  only LMFDB: %s" % (dict(ours_dims - theirs_dims), dict(theirs_dims - ours_dims)))
    print("rational eigenvalue vectors: ours %d, LMFDB %d" % (sum(ours_ev.values()), sum(theirs_ev.values())))
    print("  only ours: %s  only LMFDB: %s" % (dict(ours_ev - theirs_ev), dict(theirs_ev - ours_ev)))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]))
