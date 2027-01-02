"""
The twists of each Hilbert cusp form among the cusp forms of the tables.

    sage -python scripts/hilbert_modular_forms/twists.py <field> <twist_minimal.jsonl> <out.jsonl> [suffix]

g is a twist of f if g = f (x) psi for a finite order Hecke character psi: with iota_0 an
embedding of K_f, iota(a_P(g)) = psi(P) iota_0(a_P(f)) for an embedding iota of K_g at the
primes P dividing neither level.  Being twists is an equivalence relation, and every form is a
twist of its minimal twist, so the twist classes are the connected components of the graph whose
edges are the twists of smaller level found by twist_minimal.py (its "twists"), together with
the twists between forms of the same level norm, which this script finds: g of level M with
N(M) = N(N_f) and M | N_f^2 (the bound of twist_minimal.py), tested directly.

Within each class it then finds, for every ordered pair (f, g) with g != f, the characters psi
with g = f (x) psi: if f and g are twists of a twist-minimal h by psi_f and psi_g, then
psi = psi_g / psi_f has conductor dividing lcm(N_f, N_g), so psi runs through the characters of
that modulus.  Each psi is labelled by its primitive orbit in char_hecke_orbits<suffix>
(matched by its values at the primes not dividing the modulus).  The twists of f by its inner
twists (g = f) are in the inner twist columns, not here.  As for twist minimality, this is
determined from the 50 stored primes, not proven, and covers only twists whose classes the
search links up (a twist of a form whose minimal twist is in a space missing from the tables
can be missed).

Writes one row per (f, g, primitive orbit of psi): source, target, twist_char (orbit label),
multiplicity (the number of characters psi of that orbit with g = f (x) psi, for the fixed
iota_0), and the class (the smallest label in it).
"""
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.getcwd(), "scripts", "hecke_characters"))
from sage.all import QQ, ZZ, NumberField, PolynomialRing  # noqa: E402
from lmfdb import db  # noqa: E402
from lmfdb.nfutils.psort import primes_iter, ideal_from_label, ideal_label  # noqa: E402
from lmfdb.characters.hecke import members  # noqa: E402
from hecke_chars import RayGroup, ideal_divisors  # noqa: E402
from twist_minimal import Embeddings, NPRIMES_GROUP, TOL, NFILTER  # noqa: E402


def main(field, tmpath, outpath, suffix="_test"):
    coeffs = db.nf_fields.lookup(field, projection="coeffs")
    K = NumberField(PolynomialRing(QQ, "x")([ZZ(c) for c in coeffs]), "w")
    bnf = K.pari_bnf()
    it = primes_iter(K)
    plist = [next(it) for _ in range(NPRIMES_GROUP)]
    forms = {f["label"]: f for f in db["hmf_newforms" + suffix].search(
        {"field_label": field, "is_cuspidal": True}, ["label", "level_label", "level_norm", "weight"])}
    tm = {r["label"]: r for r in map(json.loads, open(tmpath))}
    assert set(tm) == set(forms), "the twist minimality file is not for these forms"
    orbits = list(db["char_hecke_orbits" + suffix].search(
        {"field_label": field}, ["label", "modulus_label", "order", "rep_prime_values", "rep_gen_values",
                                 "is_primitive"]))
    gens_at = {g["modulus_label"]: g["gens"] for g in db["char_hecke_groups" + suffix].search(
        {"field_label": field}, ["modulus_label", "gens"])}
    ideals, groups, embs, prim_chars = {}, {}, {}, {}

    def ideal(lab):
        if lab not in ideals:
            ideals[lab] = ideal_from_label(K, lab)
        return ideals[lab]

    def group(N):
        lab = ideal_label(N)
        if lab not in groups:
            G = RayGroup(K, bnf, field, N, plist)
            G.dl = {ideal_label(P): v for P, v in zip(G.primes, G.dlog)}
            groups[lab] = G
        return groups[lab]

    def embeddings(label):
        if label not in embs:
            embs[label] = Embeddings(db["hmf_hecke_nf" + suffix].lookup(
                label, ["field_poly", "hecke_primes", "eigenvalues"]))
        return embs[label]

    def primitive_chars(c):
        """[(orbit label, {prime label: value in QQ/ZZ})] for the characters of the primitive
        orbits of modulus c, at the stored primes not dividing c."""
        lab = ideal_label(c)
        if lab not in prim_chars:
            prim_chars[lab] = []
            os_ = [o for o in orbits if o["modulus_label"] == lab and o["is_primitive"]]
            if os_:
                G = group(c)
                gd = [G.dl[g] for g in gens_at[lab]]
                key = {}
                for o in os_:
                    for _, _, gvals in members(o):
                        key[tuple(QQ(v) / o["order"] for v in gvals)] = o["label"]
                for chi in G.characters():
                    o = key.get(tuple(G.value(chi, v) for v in gd))
                    if o:
                        prim_chars[lab].append((o, {p: G.value(chi, v) for p, v in G.dl.items()}))
        return prim_chars[lab]

    def label_char(G, psi):
        """The primitive orbit inducing the character psi of G."""
        vals = {p: G.value(psi, v) for p, v in G.dl.items()}
        for c in ideal_divisors(G.n):
            for o, pv in primitive_chars(c):
                if all(pv[p] == x for p, x in vals.items()):
                    return o
        raise ValueError("no primitive orbit for a character of modulus %s" % ideal_label(G.n))

    def twist_chars(f, g, quick=False):
        """{primitive orbit: number of psi} with g = f (x) psi."""
        Nf, Ng = ideal(forms[f]["level_label"]), ideal(forms[g]["level_label"])
        G = group(Nf.intersection(Ng))
        ef, eg = embeddings(f), embeddings(g)
        v0 = ef.emb[0]
        common = [p for p in ef.primes if p in G.dl and p in eg.emb[0]]
        scale = {p: max(1, abs(v0[p])) for p in common}
        embs_g = [vg for vg in eg.emb
                  if all(abs(abs(v0[p]) - abs(vg[p])) <= 2 ** -100 * scale[p] for p in common[:NFILTER])]
        if not embs_g:
            return {}
        CC = ef.CC
        found = Counter()
        for psi in G.characters():
            d = G.order(psi)
            zeta = (2 * CC.pi() * CC.gen() / d).exp()
            z = {p: zeta ** int(G.value(psi, G.dl[p]) * d) for p in common}
            if any(all(abs(vg[p] - z[p] * v0[p]) < TOL * scale[p] for p in common) for vg in embs_g):
                found[label_char(G, psi)] += 1
                if quick:
                    break
        return dict(found)

    # the graph: twists of smaller level, and twists of the same level norm
    edges = {lab: {t[0] for t in r["twists"]} for lab, r in tm.items()}
    by_key = {}
    for lab, f in forms.items():
        by_key.setdefault((f["level_norm"], tuple(f["weight"])), []).append(lab)
    nsame = 0
    for (n, w), labs in by_key.items():
        for i, f in enumerate(labs):
            Nf2 = ideal(forms[f]["level_label"]) ** 2
            for g in labs[i + 1:]:
                if ideal(forms[g]["level_label"]).divides(Nf2) and twist_chars(f, g, quick=True):
                    edges[f].add(g)
                    nsame += 1
    adj = {lab: set() for lab in forms}
    for f, gs in edges.items():
        for g in gs:
            adj[f].add(g)
            adj[g].add(f)
    seen, classes = set(), []
    for lab in sorted(forms):
        if lab in seen:
            continue
        comp, todo = set(), [lab]
        while todo:
            x = todo.pop()
            if x not in comp:
                comp.add(x)
                todo += adj[x] - comp
        seen |= comp
        if len(comp) > 1:
            classes.append(sorted(comp))
    rows = []
    for comp in classes:
        for f in comp:
            for g in comp:
                if g == f:
                    continue
                tc = twist_chars(f, g)
                assert tc, "%s and %s are in one class but no twist was found" % (f, g)
                for o, m in sorted(tc.items()):
                    rows.append({"source": f, "target": g, "twist_char": o, "multiplicity": m, "class": comp[0]})
    with open(outpath, "w") as out:
        for r in rows:
            out.write(json.dumps(r) + "\n")
    sizes = Counter(len(c) for c in classes)
    print("%s: %d forms, %d same-norm twist pairs, %d classes of size > 1 %s, %d rows" %
          (field, len(forms), nsame, len(classes), dict(sorted(sizes.items())), len(rows)))


if __name__ == "__main__":
    main(*sys.argv[1:])
