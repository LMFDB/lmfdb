"""
Complex embeddings of Hilbert cusp forms: rows of the table hmf_hecke_cc, as mf_hecke_cc
for classical modular forms.

    sage -python scripts/hilbert_modular_forms/hecke_cc.py <field label> <rows dir> [--table-suffix _test]

Reads the newforms of the field and their exact eigenvalues from the rows written by
poc_rows.py (<rows dir>/hmf_newforms_<field>.jsonl and hmf_hecke_nf_<field>.jsonl), and
their characters from char_hecke_orbits<suffix> and char_hecke_groups<suffix>.  Writes
<rows dir>/hmf_hecke_cc_<field>.jsonl, one row per complex embedding of each cusp form f
of the field, i.e. per embedding iota of its coefficient field in parallel weight.  In
non-parallel weight the coefficient field contains F (hmf_hecke_nf.base_field_gen) and
the embeddings of f are the iota that restrict on F to the real place base_field_place;
the others are embeddings of the Galois conjugate forms, of permuted weight.

* label: <newform label>-<c>.<j>, where c is the index of the character iota(chi) in its
  Galois orbit (the character label is <character orbit label>.<c>), and j = 1, 2, ...
  orders the embeddings with the same character by the vector (iota(a_P)) over the primes
  P in label order, comparing real parts, then imaginary parts (as for classical forms).
* embedding_m: the index of the embedding among all embeddings of f, ordered by (c, j).
* embedding_root_real, embedding_root_imag: iota(beta) for the root beta of field_poly
  that the eigenvalues are written in.
* ap_normalized: [Re, Im] of iota(a_P) / N(P)^((k0-1)/2) at the primes of hecke_primes,
  where k0 is the largest weight.
* angles: at each prime P not dividing the level, the Satake angle theta in (-1/2, 1/2]:
  the Satake parameters are the roots of x^2 - a x + chi(P), a the normalized eigenvalue,
  and theta is the smaller of the two arguments / 2 pi (as mf_hecke_cc); null at P | N.
* dual_embedding_m and dual_label: the embedding with the complex conjugate eigenvalues,
  i.e. of the dual form f-bar (a twist of f by chi^-1).

Checks, for every embedding and every good prime: the Satake parameters have absolute
value 1 (Ramanujan, a theorem for Hilbert cusp forms of weight >= 2 [Blasius]), and their
product is chi(P).  Forms whose character has order > 2 are not handled yet: the
character of each embedding needs the values of chi in the coefficient field.
"""

import json
import os
import sys

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), "scripts", "hecke_characters"))

from sage.all import QQ, ComplexField, NumberField, PolynomialRing, RealField, pi, exp, pari

from lmfdb import db
from lmfdb.nfutils.psort import ideal_from_label

PREC = 200
CF = ComplexField(PREC)
RF = RealField(PREC)
TOL = RF(10)**-30
STRICT = True     # stop at the first failure of the Ramanujan check (else record it in FAILED)
FAILED = set()


def to_double(z):
    return [float(z.real()), float(z.imag())]


def satake_angle(a, chi_val):
    """Smaller Satake angle in (-1/2, 1/2] for x^2 - a x + chi_val, and the max deviation
    of |alpha| from 1 (Ramanujan)."""
    disc = (a * a - 4 * chi_val).sqrt()
    roots = [(a + disc) / 2, (a - disc) / 2]
    dev = max(abs(abs(r) - 1) for r in roots)
    angles = []
    for r in roots:
        t = r.arg() / (2 * RF(pi))
        if t <= -RF(1) / 2:
            t += 1
        angles.append(t)
    return float(min(angles)), dev


def character_values(field, char_orbit_label, primes):
    """chi(P) as an element of QQ/ZZ (chi(P) = exp(2 pi i r)) at the primes P (Sage ideals),
    None at the primes dividing the modulus, for a character orbit of order at most 2."""
    orbit = db["char_hecke_orbits" + SUFFIX].lookup(char_orbit_label)
    d = orbit["order"]
    if d == 1:
        return [QQ(0)] * len(primes), d
    group = db["char_hecke_groups" + SUFFIX].lookup(orbit["group_label"])
    from hecke_chars import RayGroup
    K = primes[0].number_field()
    N = ideal_from_label(K, orbit["modulus_label"])
    G = RayGroup(K, K.pari_bnf(), field, N, primes)
    gen_labels = [g for g in group["gens"]]
    # the generators of the stored group, in Pari's discrete logs
    from lmfdb.nfutils.psort import ideal_label
    by_label = {ideal_label(P): v for P, v in zip(G.primes, G.dlog)}
    gen_dlogs = [by_label[g] for g in gen_labels]
    target = [QQ(e) / d for e in orbit["rep_gen_values"]]
    # the character of the orbit's representative, in Pari's coordinates
    chis = [chi for chi in G.characters() if G.order(chi) == d
            and [G.value(chi, v) for v in gen_dlogs] == target]
    assert len(chis) == 1, (char_orbit_label, len(chis))
    chi = chis[0]
    # check against the values stored at the display primes
    for lab, e in zip(group["display_primes"], orbit["rep_prime_values"]):
        P = ideal_from_label(K, lab)
        if e is not None:
            assert G.value(chi, G.dlog[G.primes.index(P)]) * d == e, (char_orbit_label, lab)
    vals = []
    for P in primes:
        if P.divides(N):
            vals.append(None)
        else:
            vals.append(G.value(chi, G.dlog[G.primes.index(P)]))
    return vals, d


def rows_for_field(field):
    K = NumberField(PolynomialRing(QQ, "w")(db.nf_fields.lookup(field, projection="coeffs")), "w")
    forms = [r for r in map(json.loads, open(os.path.join(ROWS, "hmf_newforms_%s.jsonl" % field)))
             if r["is_cuspidal"]]
    hecke = {r["label"]: r for r in map(json.loads, open(os.path.join(ROWS, "hmf_hecke_nf_%s.jsonl" % field)))}
    # the real places of F in LMFDB order: the roots of its polynomial, as Pari orders them
    places = [RF(x.real()) for x in pari(K.defining_polynomial()).polroots(precision=PREC)]
    prime_cache = {}
    char_cache = {}
    out, skipped, maxdev = [], [], 0
    for f in forms:
        if f["char_order"] > 2:
            skipped.append(f["label"])
            continue
        h = hecke[f["label"]]
        plabels = h["hecke_primes"]
        key = tuple(plabels)
        if key not in prime_cache:
            prime_cache[key] = [ideal_from_label(K, p) for p in plabels]
        primes = prime_cache[key]
        ckey = (f["char_orbit_label"], key)
        if ckey not in char_cache:
            char_cache[ckey] = character_values(field, f["char_orbit_label"], primes)
        chi_vals, d = char_cache[ckey]
        N = ideal_from_label(K, f["level_label"])
        k0 = max(f["weight"])
        norms = [RF(P.norm()) for P in primes]
        poly = PolynomialRing(QQ, "x")([QQ(c) for c in h["field_poly"]])
        L = NumberField(poly, "b") if poly.degree() > 1 else QQ
        evs = [[QQ(c) for c in e] for e in h["eigenvalues"]]
        if poly.degree() > 1:
            embs = [(phi(L.gen()), [phi(L(e)) for e in evs]) for phi in L.complex_embeddings(PREC)]
        else:
            embs = [(CF(-QQ(h["field_poly"][0]) / QQ(h["field_poly"][1])), [CF(e[0]) for e in evs])]
        if h.get("base_field_gen") is not None:
            # non-parallel weight: keep the embeddings restricting to the given place of F
            wv = places[h["base_field_place"] - 1]
            g = L([QQ(c) for c in h["base_field_gen"]]) if poly.degree() > 1 else QQ(h["base_field_gen"][0])
            assert g.minpoly().list() == K.defining_polynomial().change_ring(QQ).monic().list(), f["label"]
            if poly.degree() > 1:
                phis = [phi for phi in L.complex_embeddings(PREC) if abs(phi(g) - wv) < TOL]
                embs = [(phi(L.gen()), [phi(L(e)) for e in evs]) for phi in phis]
            else:
                embs = []
        assert len(embs) == f["dim"], (f["label"], len(embs), f["dim"])

        embs.sort(key=lambda e: [round(float(x), 10) for z in e[1] for x in (z.real(), z.imag())])
        rows = []
        for j, (root, aps) in enumerate(embs, 1):
            apn = [a / n.sqrt()**(k0 - 1) for a, n in zip(aps, norms)]
            angles = []
            for a, P, r in zip(apn, primes, chi_vals):
                if P.divides(N) or r is None:
                    angles.append(None)
                    continue
                t, dev = satake_angle(a, CF(exp(2 * CF(pi) * CF.gen() * r)))
                if dev >= 1e-20:
                    if STRICT:
                        raise AssertionError((f["label"], j, P, dev))
                    FAILED.add(f["label"])
                maxdev = max(maxdev, dev)
                angles.append(t)
            rows.append({"label": "%s-%d.%d" % (f["label"], 1, j), "hecke_orbit_label": f["label"],
                         "field_label": field, "char_label": f["char_orbit_label"] + ".1",
                         "char_index": 1, "embedding_index": j, "embedding_m": j,
                         "embedding_root_real": float(root.real()), "embedding_root_imag": float(root.imag()),
                         "ap_normalized": [to_double(a) for a in apn], "angles": angles,
                         "_aps": aps})
        # dual embeddings: complex conjugate eigenvalues
        for r in rows:
            conj = [z.conjugate() for z in r["_aps"]]
            duals = [s for s in rows if all(abs(x - y) < 1e-25 for x, y in zip(conj, s["_aps"]))]
            assert len(duals) == 1, (r["label"], len(duals))
            r["dual_embedding_m"], r["dual_label"] = duals[0]["embedding_m"], duals[0]["label"]
        for r in rows:
            del r["_aps"]
        out.extend(rows)
    return out, skipped, float(maxdev)


if __name__ == "__main__":
    field, ROWS = sys.argv[1], sys.argv[2]
    outdir = ROWS
    SUFFIX = sys.argv[sys.argv.index("--table-suffix") + 1] if "--table-suffix" in sys.argv else "_test"
    rows, skipped, maxdev = rows_for_field(field)
    with open(os.path.join(outdir, "hmf_hecke_cc_%s.jsonl" % field), "w") as F:
        for r in rows:
            F.write(json.dumps(r) + "\n")
    forms = len({r["hecke_orbit_label"] for r in rows})
    print("%s: %d embeddings of %d cusp forms; max | |alpha_P| - 1 | = %.2e; %d forms with character "
          "of order > 2 skipped" % (field, len(rows), forms, maxdev, len(skipped)))
