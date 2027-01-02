"""
Inner twists of the Hilbert cusp forms of a field.

An inner twist of a newform f with coefficient field K_f is a pair (sigma, chi), sigma an
automorphism of K_f and chi a finite order Hecke character of F, with
    sigma(a_P(f)) = chi(P) a_P(f)    for every prime P not dividing the level,
i.e. f (x) chi is the Galois conjugate sigma(f).  The values of chi then lie in K_f, and its
conductor divides the level N, so chi is a character of the ray class group of modulus N
times all the real places.  The pairs form a group; (identity, trivial) is always one, and
the pairs (identity, chi) are the self-twists (chi quadratic, a_P = 0 where chi(P) = -1).

For each cusp form, this tests every character of modulus N at the stored primes
(HECKE_TABLE, 50 of them), through the complex embeddings of K_f, computed to 300 bits (plus twice the
largest coefficient height) from the exact eigenvalues: fixing one embedding iota_0, the pairs (sigma, chi) correspond to the pairs
(iota, chi_C), iota = iota_0 sigma an embedding and chi_C = iota_0 chi a complex character,
with iota(a_P) = chi_C(P) iota_0(a_P) for every good P; sigma is the identity when iota = iota_0.
This avoids the automorphisms of K_f, which are slow to find in degree 66.  The result is
determined from those primes, not proven.

    sage -python scripts/hilbert_modular_forms/inner_twists.py <field label> <out.jsonl> [<suffix>]

writes for each cusp form:
    label, inner_twists: [[primitive character orbit label, multiplicity], ...] (the characters
    chi up to Galois conjugacy, by their primitive orbit, with the number of pairs (sigma, chi)
    for chi in the orbit), inner_twist_count (the number of pairs, the trivial one included),
    inner_twist_proved: false, and nprimes (the good primes the test used).  Capped orbits
    (no exact eigenvalues) get null inner_twists and inner_twist_count.
"""
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), "scripts", "hecke_characters"))

from sage.all import QQ, ZZ, NumberField, PolynomialRing, ComplexField
from lmfdb import db
from lmfdb.nfutils.psort import primes_iter, ideal_from_label, ideal_label
from lmfdb.characters.hecke import members
from hecke_chars import RayGroup

NPRIMES_GROUP = 120   # primes given to RayGroup, enough to contain the stored generators
PREC = 300            # bits, plus twice the largest coefficient height of the form
TOL = 2.0 ** -150     # relative: the eigenvalues are exact, so a match is to working precision


def main(field, outpath, suffix="_test"):
    coeffs = db.nf_fields.lookup(field, projection="coeffs")
    K = NumberField(PolynomialRing(QQ, "x")([ZZ(c) for c in coeffs]), "w")
    bnf = K.pari_bnf()
    it = primes_iter(K)
    plist = [next(it) for _ in range(NPRIMES_GROUP)]
    by_lab = {ideal_label(P): P for P in plist}
    forms = list(db["hmf_newforms" + suffix].search({"field_label": field, "is_cuspidal": True},
                                                     ["label", "level_label", "dim", "self_twists"]))
    orbits = list(db["char_hecke_orbits" + suffix].search(
        {"field_label": field}, ["label", "modulus_label", "group_label", "order", "rep_gen_values",
                                 "rep_prime_values", "is_primitive", "primitive_orbit_label"]))
    groups = {g["label"]: g for g in db["char_hecke_groups" + suffix].search({"field_label": field},
                                                                              ["label", "modulus_label", "gens"])}
    by_level = {}
    for f in forms:
        by_level.setdefault(f["level_label"], []).append(f)
    out = open(outpath, "w")
    stats = Counter()
    for level, fs in sorted(by_level.items(), key=lambda t: [int(x) for x in t[0].split(".")]):
        N = ideal_from_label(K, level)
        G = RayGroup(K, bnf, field, N, plist)
        dlog = {ideal_label(P): v for P, v in zip(G.primes, G.dlog)}
        group = [g for g in groups.values() if g["modulus_label"] == level]
        assert len(group) == 1, (level, len(group))
        gens = group[0]["gens"]
        # characters of modulus N, by their values at the stored generators -> primitive orbit
        orbit_of = {}
        for o in orbits:
            if o["modulus_label"] != level:
                continue
            d = o["order"]
            prim = o["label"] if o["is_primitive"] else o["primitive_orbit_label"]
            for k, _, gvals in members(o):
                orbit_of[tuple(QQ(v) / d for v in gvals)] = prim
        chars = G.characters()
        assert len(orbit_of) == len(chars), (level, len(orbit_of), len(chars))
        gen_dlogs = [dlog[g] for g in gens]
        trivial = orbit_of[tuple(QQ(0) for _ in gens)]
        for f in fs:
            h = db["hmf_hecke_nf" + suffix].lookup(f["label"], ["field_poly", "hecke_primes", "eigenvalues"])
            if h["eigenvalues"] is None:
                # a capped orbit stores no exact eigenvalues: its inner twists stay unknown
                out.write(json.dumps({"label": f["label"], "inner_twists": None, "inner_twist_count": None,
                                      "inner_twist_proved": False, "nprimes": 0}) + "\n")
                stats["capped, unknown"] += 1
                continue
            poly = PolynomialRing(QQ, "x")([QQ(c) for c in h["field_poly"]])
            good = [(lab, [QQ(c) for c in e]) for lab, e in zip(h["hecke_primes"], h["eigenvalues"])
                    if not by_lab[lab].divides(N)]
            # the a_P under every complex embedding of K_f; iota_0 is the first
            height = max([c.numerator().nbits() + c.denominator().nbits() for _, e in good for c in e]
                         + [c.numerator().nbits() + c.denominator().nbits() for c in poly.list()])
            CC = ComplexField(PREC + 2 * height)
            roots = [r for r, _ in poly.roots(CC)] if poly.degree() > 1 else [CC(0)]
            assert len(roots) == poly.degree() or poly.degree() == 1, f["label"]
            emb = [[sum(c * r ** i for i, c in enumerate(e)) for _, e in good] for r in roots]
            v0 = emb[0]
            scale = [max(CC(1).abs(), abs(a)) for a in v0]
            found = []
            for chi in chars:
                d = G.order(chi)
                zeta = (2 * CC.pi() * CC.gen() / d).exp()
                twisted = [zeta ** int(G.value(chi, dlog[lab]) * d) * a for (lab, _), a in zip(good, v0)]
                for ei, v in enumerate(emb):
                    if all(abs(x - y) < TOL * s_ for x, y, s_ in zip(twisted, v, scale)):
                        key = tuple(G.value(chi, w) for w in gen_dlogs)
                        found.append((orbit_of[key], ei))
                        break
            # (identity, trivial) is always found
            assert (trivial, 0) in found, f["label"]
            mult = Counter(o for o, _ in found)
            self_tw = sorted(o for o, si in found if si == 0 and o != trivial)
            if sorted(f["self_twists"] or []) != self_tw:
                stats["self-twist mismatch"] += 1
                print("self-twists differ:", f["label"], f["self_twists"], self_tw, flush=True)
            row = {"label": f["label"], "inner_twists": sorted([o, m] for o, m in mult.items()),
                   "inner_twist_count": len(found), "inner_twist_proved": False, "nprimes": len(good)}
            out.write(json.dumps(row) + "\n")
            stats["forms"] += 1
            stats["with nontrivial inner twists"] += len(found) > 1
        out.flush()
        print(level, len(fs), "forms", flush=True)
    out.close()
    print(field, dict(stats))


if __name__ == "__main__":
    main(*sys.argv[1:])
