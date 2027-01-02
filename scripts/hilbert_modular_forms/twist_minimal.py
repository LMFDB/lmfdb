"""
Twist minimality of the Hilbert cusp forms of a field.

A newform f of level N is a twist of a newform g if f = g (x) psi for a finite order Hecke
character psi: a_P(f) = psi(P) a_P(g) at the primes P dividing neither level nor cond(psi).
The character of g is then chi_f psi^-2.  f is twist minimal if no twist of f has a level of
smaller norm.  If g is twist minimal and f = g (x) psi, then cond(psi) divides N, and the
level of g divides lcm(N, cond(psi) cond(chi_f), cond(psi)^2), hence N^2.

So for each cusp form f this looks for g among the cusp forms of the table of the same
weight whose level M divides N^2 with N(M) < N(N), and whose character is induced from the
primitive character of chi psi^-2 for some chi in the orbit of chi_f and some character psi
of modulus N (with all real places): with iota_0 an embedding of K_f, it asks for an
embedding iota of K_g and a character psi with iota(a_P(g)) = psi(P)^-1 iota_0(a_P(f)) at
every stored prime P dividing neither level (|a_P| is twist invariant, which rules out most
pairs at once).  This is determined from the 50 stored primes, not proven.

f is twist minimal (True) if no such g exists and every space that could hold one is in the
table (and neither f nor a candidate g is a capped orbit, with no exact eigenvalues); not (False) if one exists; and undetermined (None) otherwise.  The minimal twist is
followed through the found twists of smallest level: it is set when the chain ends at a
form that is twist minimal.

    sage -python scripts/hilbert_modular_forms/twist_minimal.py <field label> <out.jsonl> [<suffix>]

writes for each cusp form: label, is_twist_minimal, minimal_twist (label or null),
minimal_twist_char (the primitive orbit of psi with f = minimal twist (x) psi, null for f
itself), twists (the twists of smaller level found: [[label, primitive orbit of psi], ...]),
twist_minimal_proved: false, and nprimes.
"""
import json
import os
import sys
from collections import Counter
from sage.all import QQ, ZZ, NumberField, PolynomialRing, ComplexField

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), "scripts", "hecke_characters"))
from lmfdb import db  # noqa: E402
from lmfdb.nfutils.psort import primes_iter, ideal_from_label, ideal_label  # noqa: E402
from lmfdb.characters.hecke import members  # noqa: E402
from hecke_chars import RayGroup, ideal_divisors  # noqa: E402

NPRIMES_GROUP = 120
PREC = 300
TOL = 2.0 ** -150
NFILTER = 6     # good primes for the |a_P| filter


class Embeddings:
    """The a_P of a form under every complex embedding of its coefficient field."""

    def __init__(self, h):
        poly = PolynomialRing(QQ, "x")([QQ(c) for c in h["field_poly"]])
        eig = [[QQ(c) for c in e] for e in h["eigenvalues"]]
        height = max([c.numerator().nbits() + c.denominator().nbits() for e in eig for c in e]
                     + [c.numerator().nbits() + c.denominator().nbits() for c in poly.list()])
        self.CC = CC = ComplexField(PREC + 2 * height)
        roots = [r for r, _ in poly.roots(CC)] if poly.degree() > 1 else [CC(0)]
        assert len(roots) == max(1, poly.degree())
        self.primes = h["hecke_primes"]
        self.emb = [{lab: sum(c * r ** i for i, c in enumerate(e)) for lab, e in zip(self.primes, eig)}
                    for r in roots]


def main(field, outpath, suffix="_test", only=None):
    coeffs = db.nf_fields.lookup(field, projection="coeffs")
    K = NumberField(PolynomialRing(QQ, "x")([ZZ(c) for c in coeffs]), "w")
    bnf = K.pari_bnf()
    it = primes_iter(K)
    plist = [next(it) for _ in range(NPRIMES_GROUP)]
    by_lab = {ideal_label(P): P for P in plist}
    forms = list(db["hmf_newforms" + suffix].search(
        {"field_label": field, "is_cuspidal": True},
        ["label", "level_label", "level_norm", "weight", "char_orbit_label", "space_label"]))
    form_by_label = {f["label"]: f for f in forms}
    spaces = {(s["level_label"], tuple(s["weight"]), s["char_orbit_label"])
              for s in db["hmf_newspaces" + suffix].search({"field_label": field, "is_cuspidal": True},
                                                          ["level_label", "weight", "char_orbit_label"])}
    orbits = list(db["char_hecke_orbits" + suffix].search(
        {"field_label": field}, ["label", "modulus_label", "order", "rep_gen_values", "rep_prime_values",
                                 "is_primitive", "primitive_orbit_label", "conductor_label"]))
    prim_of = {o["label"]: (o["label"] if o["is_primitive"] else o["primitive_orbit_label"]) for o in orbits}
    cond_of = {o["label"]: o["conductor_label"] for o in orbits}
    # orbits of modulus D by primitive orbit
    orbit_at = {}
    for o in orbits:
        orbit_at.setdefault((o["modulus_label"], prim_of[o["label"]]), []).append(o["label"])
    groups = {g["modulus_label"]: g["gens"] for g in db["char_hecke_groups" + suffix].search(
        {"field_label": field}, ["modulus_label", "gens"])}
    forms_in = {}
    for f in forms:
        forms_in.setdefault((f["level_label"], tuple(f["weight"]), prim_of[f["char_orbit_label"]]), []).append(f["label"])
    level_ideal = {}

    def ideal(lab):
        if lab not in level_ideal:
            level_ideal[lab] = ideal_from_label(K, lab)
        return level_ideal[lab]

    bad_cache = {}

    def bad(lab):
        """Labels of the stored primes dividing the level with this label."""
        if lab not in bad_cache:
            N_ = ideal(lab)
            bad_cache[lab] = {p for p, P in by_lab.items() if P.divides(N_)}
        return bad_cache[lab]

    levels = sorted({f["level_label"] for f in forms}, key=lambda x: [int(a) for a in x.split(".")])
    if only:
        levels = [l for l in levels if l in only]
    all_levels = sorted({s[0] for s in spaces} | set(levels), key=lambda x: [int(a) for a in x.split(".")])
    embs = {}

    def embeddings(label):
        """The embeddings of a form, or None for a capped orbit (no exact eigenvalues)."""
        if label not in embs:
            h = db["hmf_hecke_nf" + suffix].lookup(label, ["field_poly", "hecke_primes", "eigenvalues"])
            embs[label] = None if h["eigenvalues"] is None else Embeddings(h)
        return embs[label]

    rows = {}
    stats = Counter()
    for level in levels:
        N = ideal(level)
        G = RayGroup(K, bnf, field, N, plist)
        dlog = {ideal_label(P): v for P, v in zip(G.primes, G.dlog)}
        gen_dlogs = [dlog[g] for g in groups[level]]
        # characters of modulus N by orbit, and the orbit of each character
        orbit_by_key = {}
        for o in orbits:
            if o["modulus_label"] == level:
                d = o["order"]
                for _, _, gvals in members(o):
                    orbit_by_key[tuple(QQ(v) / d for v in gvals)] = o["label"]
        chars = G.characters()
        orbit_of = {chi: orbit_by_key[tuple(G.value(chi, w) for w in gen_dlogs)] for chi in chars}
        # candidate levels: M | N^2, N(M) < N(N), with a space in the table or not
        Nn = N.absolute_norm()
        cand_levels = [D for D in ideal_divisors(N ** 2) if D.absolute_norm() < Nn]
        for f in [f for f in forms if f["level_label"] == level]:
            w = tuple(f["weight"])
            chi_orbit = [chi for chi in chars if orbit_of[chi] == f["char_orbit_label"]]
            # the primitive orbits of chi psi^-2
            prims = set()
            for chi in chi_orbit:
                for psi in chars:
                    c = tuple((a - 2 * b) % m for a, b, m in zip(chi, psi, G.cyc))
                    prims.add(prim_of[orbit_of[c]])
            complete = True
            cands = []
            for D in cand_levels:
                Dl = ideal_label(D)
                for p in prims:
                    if not ideal(cond_of[p]).divides(D):
                        continue
                    labs = orbit_at.get((Dl, p))
                    if not labs or not any((Dl, w, lab) in spaces for lab in labs):
                        complete = False
                        continue
                    cands += forms_in.get((Dl, w, p), [])
            ef = embeddings(f["label"])
            if ef is None:
                # a capped orbit: its twists cannot be tested, so its minimality stays unknown
                rows[f["label"]] = {"label": f["label"], "complete": False, "twists": [],
                                    "level_norm": f["level_norm"], "nprimes": 0}
                stats["capped, unknown"] += 1
                continue
            good_f = [lab for lab in ef.primes if lab not in bad(level)]
            v0 = ef.emb[0]
            found = []
            for g in cands:
                eg = embeddings(g)
                if eg is None:
                    complete = False   # a capped candidate cannot be ruled out
                    continue
                bad_g = bad(form_by_label[g]["level_label"])
                common = [lab for lab in good_f if lab in eg.emb[0] and lab not in bad_g]
                scale = {lab: max(1, abs(v0[lab])) for lab in common}
                hit = None
                for ei, vg in enumerate(eg.emb):
                    if any(abs(abs(v0[lab]) - abs(vg[lab])) > 2 ** -100 * scale[lab] for lab in common[:NFILTER]):
                        continue
                    CC = ef.CC
                    for psi in chars:
                        d = G.order(psi)
                        zeta = (2 * CC.pi() * CC.gen() / d).exp()
                        if all(abs(vg[lab] * zeta ** int(G.value(psi, dlog[lab]) * d) - v0[lab]) < TOL * scale[lab]
                               for lab in common):
                            hit = prim_of[orbit_of[psi]]
                            break
                    if hit:
                        break
                if hit:
                    found.append([g, hit])
            rows[f["label"]] = {"label": f["label"], "complete": complete, "twists": found,
                                "level_norm": f["level_norm"], "nprimes": len(good_f)}
            stats["forms"] += 1
        print(level, sum(1 for f in forms if f["level_label"] == level), "forms", flush=True)
    # minimality and the minimal twist
    for r in rows.values():
        r["is_twist_minimal"] = False if r["twists"] else (True if r["complete"] else None)

    def minimal(label):
        """(minimal twist, primitive orbit of psi with f = minimal (x) psi): the minimal twist
        is among the found twists, as its psi has conductor dividing the level; failing that,
        follow the found twist of smallest level (psi then unknown)."""
        r = rows[label]
        if r["is_twist_minimal"]:
            return label, None
        mins = [t for t in r["twists"] if rows[t[0]]["is_twist_minimal"]]
        if mins:
            return min(mins, key=lambda t: (rows[t[0]]["level_norm"], t[0]))
        if not r["twists"]:
            return None, None
        g = min(r["twists"], key=lambda t: (rows[t[0]]["level_norm"], t[0]))[0]
        return minimal(g)[0], None

    out = open(outpath, "w")
    for lab, r in sorted(rows.items()):
        m, psi = minimal(lab)
        row = {"label": lab, "is_twist_minimal": r["is_twist_minimal"], "minimal_twist": m,
               "minimal_twist_char": psi if m and m != lab else None, "twists": r["twists"],
               "twist_minimal_proved": False, "nprimes": r["nprimes"]}
        out.write(json.dumps(row) + "\n")
        stats["minimal %s" % r["is_twist_minimal"]] += 1
        stats["minimal twist known"] += m is not None
    out.close()
    print(field, dict(stats))


if __name__ == "__main__":
    args = sys.argv[1:]
    only = None
    for a in list(args):
        if a.startswith("--levels="):
            only = a.split("=", 1)[1].split(",")
            args.remove(a)
    main(*args, only=only)
