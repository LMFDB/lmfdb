"""
The kernel fields of the Hecke character orbits: for the orbit of chi, of order d, the
cyclic extension of F of degree d cut out by chi (every character of an orbit has the same
kernel), as the polredabs polynomial of the absolute field, and its LMFDB label when
nf_fields has it.

The characters are recovered from the stored orbits exactly as in
scripts/hilbert_modular_forms/hecke_cc.py: the narrow ray class group of the modulus,
the character of Pari's coordinates whose values on the stored generators are
rep_gen_values, checked against rep_prime_values. Its kernel is charker, and the field is
bnrclassfield of that subgroup. Above degree POLREDABS_MAX_DEGREE the polynomial is
polredbest's, not polredabs's.

Usage (from the root of an lmfdb checkout):
    sage -python scripts/hecke_characters/kernel_fields.py <field label> <out.jsonl> [<suffix>]
writes one line {label, kernel_field_coeffs, kernel_field_polredabs, kernel_field_label} per orbit of the field, from
char_hecke_orbits<suffix> (default _test).
"""
import json
import os
import sys

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sage.all import QQ, ZZ, NumberField, PolynomialRing, pari
from lmfdb import db
from lmfdb.nfutils.psort import primes_iter, ideal_from_label
from hecke_chars import RayGroup, NPRIMES


# polredabs is impractical above this absolute degree (over Q(sqrt5) there are characters
# of order up to 24, so fields of degree up to 48); larger fields get polredbest, a valid but
# not canonical polynomial, and no LMFDB label (nf_fields is keyed by polredabs polynomials)
POLREDABS_MAX_DEGREE = 24


def kernel_field(G, chi):
    """The field cut out by chi, a nontrivial character in Pari's coordinates on G.bnr: its
    reduced polynomial (coefficients, constant term first) and whether it is the polredabs one."""
    H = pari.charker(G.cyc, list(chi))
    pol = pari.bnrclassfield(G.bnr, H, 2)
    canonical = int(pari.poldegree(pol)) <= POLREDABS_MAX_DEGREE
    pol = pari.polredabs(pol) if canonical else pari.polredbest(pol)
    return [ZZ(c) for c in pari.Vecrev(pol)], canonical


def nf_label(c):
    """The LMFDB label of the field with this polredabs polynomial, or None. The search is by
    degree and discriminant, which are indexed (a search by coeffs alone scans the table when
    the field is absent)."""
    pol = pari(PolynomialRing(ZZ, "x")([int(x) for x in c]))
    D = ZZ(pari.nfdisc(pol))
    for r in db.nf_fields.search({"degree": len(c) - 1, "disc_abs": abs(D), "disc_sign": 1 if D > 0 else -1},
                                 ["label", "coeffs"]):
        if [int(x) for x in r["coeffs"]] == [int(x) for x in c]:
            return r["label"]
    return None


def main(field, out, suffix="_test"):
    coeffs = db.nf_fields.lookup(field, projection="coeffs")
    K = NumberField(PolynomialRing(QQ, "x")([ZZ(c) for c in coeffs]), "w")
    bnf = K.pari_bnf()
    primes = []
    for P in primes_iter(K):
        primes.append(P)
        if len(primes) >= NPRIMES:
            break
    orbits = list(db["char_hecke_orbits" + suffix].search({"field_label": field},
                  ["label", "group_label", "modulus_label", "order", "rep_gen_values", "rep_prime_values"]))
    groups = {g["label"]: g for g in db["char_hecke_groups" + suffix].search({"field_label": field},
                                                                              ["label", "gens", "display_primes"])}
    by_modulus = {}
    for o in orbits:
        by_modulus.setdefault(o["modulus_label"], []).append(o)
    nlab = nnone = 0
    with open(out, "w") as fh:
        for mlab, os_ in sorted(by_modulus.items(), key=lambda t: [int(x) for x in t[0].split(".")]):
            N = ideal_from_label(K, mlab)
            G = RayGroup(K, bnf, field, N, primes)
            from lmfdb.nfutils.psort import ideal_label
            by_label = {ideal_label(P): v for P, v in zip(G.primes, G.dlog)}
            chars = G.characters()
            for o in os_:
                d = o["order"]
                if d == 1:
                    c, canonical = [ZZ(x) for x in coeffs], True     # F itself
                else:
                    group = groups[o["group_label"]]
                    gen_dlogs = [by_label[g] for g in group["gens"]]
                    target = [QQ(e) / d for e in o["rep_gen_values"]]
                    cands = [c for c in chars if G.order(c) == d and [G.value(c, v) for v in gen_dlogs] == target]
                    assert len(cands) == 1, (o["label"], len(cands))
                    chi = cands[0]
                    for lab, e in zip(group["display_primes"], o["rep_prime_values"]):
                        if e is not None:
                            assert G.value(chi, by_label[lab]) * d == e, (o["label"], lab)
                    c, canonical = kernel_field(G, chi)
                assert len(c) - 1 == d * K.degree(), (o["label"], len(c) - 1, d)
                lab = nf_label(c) if canonical else None
                nlab += lab is not None
                nnone += lab is None
                fh.write(json.dumps({"label": o["label"], "kernel_field_coeffs": [int(x) for x in c],
                                     "kernel_field_polredabs": canonical, "kernel_field_label": lab}) + "\n")
    print("%s: %d orbits, %d kernel fields in the LMFDB, %d not" % (field, len(orbits), nlab, nnone))


if __name__ == "__main__":
    main(*sys.argv[1:])
