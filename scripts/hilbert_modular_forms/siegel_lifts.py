"""
Match Hilbert newforms over a real quadratic field with their paramodular lifts in smf_newforms.

    sage -python scripts/hilbert_modular_forms/siegel_lifts.py <field> <out.jsonl> [suffix]

A cusp form f of weight (k1, k2), trivial character and level N over F of discriminant d, not a
base change if its weight is parallel, should lift (Johnson-Leung and Roberts) to a paramodular
form of level K(d^2 N(N)) and weight det^k Sym^j, k = |k1 - k2|/2 + 2, j = min(k1, k2) - 2, with
the same degree 4 L-function; f and its Galois conjugate f^sigma (weights swapped, level N^sigma)
have the same lift.  The spin eigenvalue lambda_p of the lift is a_P + a_P' when p = PP' splits
and 0 when p is inert, so its trace over the coefficient field of the Siegel orbit is
tr a_P + tr a_P' (traces over the coefficient field of f, which for non-parallel weight are
stored in a normalisation that makes them rational).  A form matches a Siegel orbit of that
level and weight (family K) when the traces agree at every prime p < 100 prime to the level at
which both are known, and at least NMIN of them.

Writes one row per candidate form (the cusp forms above whose lift level is at most the largest
paramodular level of smf_newforms in that weight), {"label", "siegel_lift"}, with siegel_lift
null when no orbit matches, which happens in particular at levels absent from smf_newforms.
Stops if a form matches two orbits.
"""

import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.getcwd())

from sage.all import QQ, ZZ, NumberField, PolynomialRing, prime_range, primes_first_n

from lmfdb import db
from lmfdb.nfutils.psort import ideal_label

NMIN = 10


def siegel_weight(w):
    k1, k2 = max(w), min(w)
    return [(k1 - k2) // 2 + 2, k2 - 2]


def main(field, outpath, suffix="_test"):
    coeffs = db.nf_fields.lookup(field, projection="coeffs")
    K = NumberField(PolynomialRing(QQ, "x")([ZZ(c) for c in coeffs]), "w")
    d = abs(K.discriminant())
    maxlevel = {}
    out, stats = [], Counter()
    for f in db["hmf_newforms" + suffix].search({"field_label": field, "is_cuspidal": True, "char_order": 1},
                                                ["label", "weight", "level_norm", "is_base_change"]):
        w = f["weight"]
        if w[0] == w[1] and f.get("is_base_change") is not False:
            continue
        sw = siegel_weight(w)
        if tuple(sw) not in maxlevel:
            # max raises when no form has this weight
            q = {"family": "K", "weight": sw}
            maxlevel[tuple(sw)] = db.smf_newforms.max("level", q) if db.smf_newforms.exists(q) else 0
        N = d**2 * f["level_norm"]
        if N > maxlevel[tuple(sw)]:
            continue
        h = db["hmf_hecke_nf" + suffix].lookup(f["label"], ["field_poly", "hecke_primes", "eigenvalues"])
        if len(h["field_poly"]) == 2:
            tr = lambda e: QQ(e[0])
        else:
            L = NumberField(PolynomialRing(QQ, "y")([QQ(c) for c in h["field_poly"]]), "b")
            tr = lambda e: L([QQ(c) for c in e]).trace()
        ap = {p: tr(e) for p, e in zip(h["hecke_primes"], h["eigenvalues"])}
        lam = {}
        for p in prime_range(100):
            if N % p:
                Ps = K.primes_above(p)
                labs = [ideal_label(P) for P in Ps]
                if len(Ps) == 2 and all(lab in ap for lab in labs):
                    lam[p] = ap[labs[0]] + ap[labs[1]]
                elif len(Ps) == 1 and Ps[0].residue_class_degree() == 2:
                    lam[p] = 0
        matches = []
        for g in db.smf_newforms.search({"family": "K", "level": N, "weight": sw}, ["label", "trace_lambda_p"]):
            tl = dict(zip(primes_first_n(len(g["trace_lambda_p"])), g["trace_lambda_p"]))
            common = [p for p in lam if p in tl]
            if len(common) >= NMIN and all(ZZ(tl[p]) == lam[p] for p in common):
                matches.append(g["label"])
        assert len(matches) <= 1, (f["label"], matches)
        out.append({"label": f["label"], "siegel_lift": matches[0] if matches else None})
        stats["matched" if matches else "unmatched"] += 1
    with open(outpath, "w") as F:
        for r in out:
            F.write(json.dumps(r) + "\n")
    print("%s: %d candidate forms, %s" % (field, len(out), dict(stats)))
    print("unmatched:", [r["label"] for r in out if not r["siegel_lift"]])


if __name__ == "__main__":
    main(*sys.argv[1:])
