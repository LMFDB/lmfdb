"""
Turn the output of the hilbertmodularforms export script into rows for the
proof-of-concept HMF tables (hmf_newspaces, hmf_newforms, hmf_hecke_nf, and
hmf_qexp_fields when the export was run with qprec).

    sage -python scripts/hilbert_modular_forms/poc_rows.py \
        <field label> <hecke character orbit rows .jsonl> <outdir> <export .jsonl> ...
        [--al <export .jsonl> ...] [--eis <Eisenstein export .jsonl> ...]

Labels (see the design document):

* space    <field>-<level>-<weight>-<char orbit letters>     2.2.5.1-31.1-2.2-a
* newform  <space label>-<orbit letters>                     2.2.5.1-31.1-2.2-a-a

The level is the LMFDB ideal label, the weight is the full vector joined by
dots, and the character orbit letters are those of the Hecke character of
modulus N (char_hecke_orbits).  Newform orbits are sorted by dimension, then
by the traces of a_p at the primes in label order.

With qprec, each export file has a companion <file>.qexp listing, for every
ideal of norm up to the bound, its narrow class component and the element nu
indexing its coefficient in the q-expansion; the Hecke rows then carry a_n at
those ideals, in label order.  The package's ideal labels are checked against
LMFDB's from the generators.

Files after --al come from the export run with alonly (trivial character only): their
Atkin-Lehner eigenvalues are attached to the newform orbits of the other files with the
same weight, level and traces, after checking that the coefficient field and the
eigenvalues agree.  The eigenvalue is +-1, except at primes that are not principal,
where it can be an element of the Hecke field with square -1.  In parallel weight 2
it is checked against a_p = -w_p at every prime exactly dividing the level.

Files after --eis come from make_export.py --eis.  Their spaces and newforms go into the
same tables with is_cuspidal false, labelled with E before the character orbit:

* Eisenstein space    <field>-<level>-<weight>-E-<char orbit letters>     2.2.5.1-31.1-2.2-E-a
* Eisenstein newform  <space label>-<orbit letters>

The Eisenstein dimension counted from character pairs is checked against the count
from the cusps, and the new dimensions against the newform orbits.
"""

import json
import os
from math import gcd, prod
import sys
from collections import defaultdict

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), "scripts", "hecke_characters"))

from sage.all import QQ, PolynomialRing, pari, sage_eval
from sage.databases.cremona import cremona_letter_code

from hecke_chars import field_from_label, ideal_divisors, NPRIMES
from lmfdb.nfutils.psort import primes_iter, prime_label, ideal_label


POLREDABS_MAX = 16   # polredabs up to this degree, polredbest above it, as in the classical tables



def nk2(level_norm, weight):
    """N(n) prod k_i^2, the analogue of N k^2 for classical forms (see hmf_spaces.nk2)."""
    r = int(level_norm)
    for k in weight:
        r *= int(k) ** 2
    return r

def reduce_poly(pol, dim):
    """A defining polynomial of the coefficient field, and whether it is polredabs-reduced."""
    if dim == 1:
        return pol, True
    if dim <= POLREDABS_MAX:
        return pari(pol).polredabs(), True
    return pari(pol).polredbest(), False


def char_orbit_label(orbits_by_group, field_label, level_label, order, exps):
    """The label of the character orbit with these values at the display primes."""
    for o in orbits_by_group["%s-%s" % (field_label, level_label)]:
        if o["order"] != order:
            continue
        rep = [-1 if v is None else v for v in o["rep_prime_values"]]
        d = order
        # the orbit contains chi iff some unit power of rep gives these exponents
        for k in range(1, d + 1):
            if gcd(k, d) != 1:
                continue
            if [(-1 if v < 0 else (k * v) % d) for v in rep] == exps[:len(rep)]:
                return o
    raise ValueError("no character orbit for %s %s %s" % (level_label, order, exps))


def main(field_label, char_file, outdir, export_files):
    groups = {"": [], "--al": [], "--eis": []}
    cur = ""
    for a in export_files:
        if a in groups:
            cur = a
        else:
            groups[cur].append(a)
    export_files, al_files, eis_files = groups[""], groups["--al"], groups["--eis"]
    K = field_from_label(field_label)
    it = primes_iter(K)
    primes = [next(it) for _ in range(NPRIMES)]
    plabels = [prime_label(P) for P in primes]
    # the Galois conjugate of each prime, by label (None if beyond the list)
    sigma = K.automorphisms()[1]
    conj = {}
    for P in primes:
        Q = K.ideal([sigma(g) for g in P.gens()])
        conj[prime_label(P)] = prime_label(Q)

    orbits_by_group = defaultdict(list)
    for line in open(char_file):
        o = json.loads(line)
        orbits_by_group[o["group_label"]].append(o)

    # levels, as ideals
    w = K.gen()
    ideals = {}
    for line in open(char_file.replace("orbits", "groups")):
        g = json.loads(line)
        ideals[g["modulus_label"]] = K.ideal([sage_eval(s, locals={"w": w}) for s in g["modulus_gens"]])

    records = []
    for path in export_files:
        for line in open(path):
            r = json.loads(line)
            r["co"] = char_orbit_label(orbits_by_group, field_label, r["level_label"], r["char_order"], r["char_exps"])
            records.append(r)

    # The package writes weight vectors in the order of Magma's InfinitePlaces(F); the LMFDB
    # orders the real places as its field pages do (Pari's polroots).  perm[i] is the LMFDB
    # index of Magma's i-th place, from the values of the field generator that the export
    # records at Magma's places.  Weights are put in LMFDB order as they are read.
    lmfdb_roots = [float(x.real()) for x in pari(K.defining_polynomial()).polroots()]
    places = {tuple(r["places"]) for r in records if "places" in r}
    if len(places) > 1:
        raise ValueError("the exports disagree on the order of the real places")
    perm = None
    if places:
        magma_roots = places.pop()
        perm = [min(range(len(lmfdb_roots)), key=lambda j: abs(lmfdb_roots[j] - x)) for x in magma_roots]
        if sorted(perm) != list(range(len(perm))) or max(abs(lmfdb_roots[j] - x) for j, x in zip(perm, magma_roots)) > 1e-8:
            raise ValueError("cannot match Magma's real places %s with %s" % (magma_roots, lmfdb_roots))

    def lmfdb_weight(wt):
        if len(set(wt)) == 1:
            return list(wt)
        if perm is None:
            raise ValueError("non-parallel weight %s, but no export records the order of the real places" % (wt,))
        out = [None] * len(wt)
        for i, k in enumerate(wt):
            out[perm[i]] = k
        return out

    for r in records:
        r["weight"] = lmfdb_weight(r["weight"])
        if len(set(r["weight"])) > 1 and any(f.get("fgen") is None for f in r["forms"]):
            raise ValueError("no base field generator for the forms at %s %s" % (r["level_label"], r["weight"]))

    # Atkin-Lehner signs, by (level, weight) and then by the traces of the orbit
    al = {}
    for path in al_files:
        for line in open(path):
            r = json.loads(line)
            key = (r["level_label"], tuple(lmfdb_weight(r["weight"])))
            if key in al:
                raise ValueError("space %s %s twice in the Atkin-Lehner files" % key)
            al[key] = {tuple(int(QQ(t)) for t in f["traces"]): f for f in r["forms"]}
            if len(al[key]) != len(r["forms"]):
                raise ValueError("two orbits with the same traces at %s %s" % key)
    al_used, al_checked = set(), 0
    prime_of = dict(zip(plabels, primes))

    # q-expansion data: one per field, the same in every export file up to the
    # choice of ideal generators, which Magma may make differently in each run.
    # Every file's generators are checked against its labels.
    qexp = None
    for path in export_files + eis_files:
        if os.path.exists(path + ".qexp"):
            q = json.loads(open(path + ".qexp").read())
            for lab, comp, nu, gens in q["ideals"]:
                I = K.ideal([K([QQ(c) for c in json.loads(g.replace(" ", ""))]) for g in gens])
                if ideal_label(I) != lab:
                    raise ValueError("%s: package label %s, LMFDB label %s" % (path, lab, ideal_label(I)))
            q["ideals"] = [i[:3] for i in q["ideals"]]
            if qexp is None:
                qexp = q
            elif q != qexp:
                raise ValueError("q-expansion data in %s differs from the others" % path)
    qrow, qorder = None, None
    if qexp is not None:
        qideals = qexp["ideals"]
        qorder = sorted(range(len(qideals)), key=lambda i: [int(c) for c in qideals[i][0].split(".")])
        qrow = {
            "label": field_label,
            "field_label": field_label,
            "norm_bound": qexp["qprec"],
            "components": qexp["components"],
            "ideals": [qideals[i][0] for i in qorder],
            "ideal_components": [qideals[i][1] for i in qorder],
            "nus": [qideals[i][2] for i in qorder],
        }

    # New dimensions by inversion of dim S(N, chi) = sum_{cond | D | N} d(N/D) dim S^new(D, chi_D),
    # where chi_D is the character of modulus D inducing the same primitive character.
    # This checks the package's NewSubspace, which kept oldforms when chi is nontrivial
    # before hilbertmodularforms#607 (exports made before it have new_dim -1 there).
    cusp = {(r["level_label"], tuple(r["weight"]), r["co"]["primitive_orbit_label"]): r["cusp_dim"] for r in records}
    newdim = {}

    def new_dim(level, weight, prim):
        key = (level, weight, prim)
        if key not in newdim:
            N = ideals[level]
            old = 0
            for D in ideal_divisors(N):
                if D == N:
                    continue
                k2 = (ideal_label(D), weight, prim)
                cond = ideals[prim.split("-")[1]]
                if not (cond.divides(D)):
                    continue
                if k2 not in cusp:
                    raise ValueError("missing space %s for the old part of %s" % (k2, key))
                old += len(ideal_divisors(N / D)) * new_dim(*k2)
            newdim[key] = cusp[key] - old
        return newdim[key]

    # Dimensions of spaces are over Q, as for classical modular forms: the package gives the
    # dimension of S(N, chi) over Q(chi) for one character chi, and the space of the orbit
    # [chi] is the sum of the S(N, chi') for the deg = [Q(chi):Q] conjugates chi'. A newform
    # orbit's dimension is the degree of its coefficient field, which contains Q(chi), so the
    # newform dimensions add up to deg times the package's new dimension. The inversion above
    # is done per character.
    spaces, forms, hecke = [], [], []
    nchecked = 0
    for r in records:
        co = r["co"]
        deg = co["degree"]
        nd = new_dim(r["level_label"], tuple(r["weight"]), co["primitive_orbit_label"])
        forms_computed = r["new_dim"] >= 0
        if forms_computed:
            if r["new_dim"] != nd:
                raise ValueError("new dimension %s from the package, %s by inversion, at %s" % (r["new_dim"], nd, r["level_label"]))
            nchecked += 1
        r["new_dim"] = nd * deg
        r["cusp_dim"] *= deg
        letters = co["label"].rsplit("-", 1)[1]
        weight = r["weight"]
        slabel = "%s-%s-%s-%s" % (field_label, r["level_label"], ".".join(map(str, weight)), letters)
        nf = r["forms"]
        np_ = len(nf[0]["traces"]) if nf else 0
        hp = plabels[:np_]
        parallel = len(set(weight)) == 1
        for f in nf:
            f["itraces"] = [int(QQ(t)) for t in f["traces"]]
            # For non-parallel weight the coefficient field contains F (the field of
            # definition of the weight), and an orbit of the given weight has
            # [K:F] forms; traces are still taken from K to Q.
            # an orbit above the eigenvalue cap (export_body.m, evcap) has no field polynomial
            # and no eigenvalues; its dimension is exported as such
            if f["poly"] is not None:
                f["dim"] = len(f["poly"]) - 1 if parallel else (len(f["poly"]) - 1) // int(K.degree())
        if forms_computed and sum(f["dim"] for f in nf) != nd * deg:
            raise ValueError("newform dimensions %s do not add up to %s at %s %s"
                             % ([f["dim"] for f in nf], nd * deg, r["level_label"], weight))
        nf.sort(key=lambda f: (f["dim"], f["itraces"]))
        space_traces = [sum(f["itraces"][i] for f in nf) for i in range(np_)]
        spaces.append({
            "label": slabel,
            "field_label": field_label,
            "level_label": r["level_label"],
            "level_norm": r["level_norm"], "nk2": nk2(r["level_norm"], weight),
            "weight": weight,
            "is_parallel": len(set(weight)) == 1,
            "char_orbit_label": co["label"],
            "char_orbit_letters": letters,
            "char_order": co["order"],
            "char_conductor_label": co["conductor_label"],
            "char_is_trivial": co["is_trivial"],
            "is_cuspidal": True,
            "cusp_dim": r["cusp_dim"],
            "eis_dim": None,
            "new_dim": r["new_dim"],
            "old_dim": r["cusp_dim"] - r["new_dim"],
            "forms_computed": forms_computed,
            "num_forms": len(nf) if forms_computed else None,
            "hecke_orbit_dims": [f["dim"] for f in nf] if forms_computed else None,
            "hecke_primes": hp,
            "traces": space_traces,
        })
        for i, f in enumerate(nf):
            flabel = "%s-%s" % (slabel, cremona_letter_code(i))
            tr = dict(zip(hp, f["itraces"]))
            # a necessary condition for base change from Q: equal traces at conjugate primes
            galois_inv = all(tr[p] == tr[conj[p]] for p in hp if conj[p] in tr) if parallel else None
            if f["poly"] is not None:
                poly = [int(QQ(c)) for c in f["poly"]]
                x = PolynomialRing(QQ, "x").gen()
                pol = sum(c * x**j for j, c in enumerate(poly))
                red, reduced = reduce_poly(pol, f["dim"])
            else:
                poly, red, reduced = None, None, None
            signs, aleig = None, None
            akey = (r["level_label"], tuple(weight))
            if co["is_trivial"] and akey in al:
                g = al[akey].get(tuple(f["itraces"]))
                if g is None:
                    raise ValueError("no Atkin-Lehner eigenvalues for %s" % flabel)
                if g["poly"] != f["poly"] or g["ev"] != f["ev"]:
                    raise ValueError("the Atkin-Lehner export has another field or embedding at %s" % flabel)
                al_used.add((akey, tuple(f["itraces"])))
                aleig = g["al"]
            if aleig is not None:   # null when the export could not compute them
                # the sign where the eigenvalue is rational (then +-1), else None
                signs = [[plab, int(QQ(e[0])) if all(QQ(c) == 0 for c in e[1:]) else None] for plab, e in aleig]
                if weight == [2] * len(weight):
                    # a_p = -w_p at p exactly dividing the level
                    N = ideals[r["level_label"]]
                    for plab, e in aleig:
                        P = prime_of.get(plab)
                        if P is not None and N.valuation(P) == 1 and plab in hp and f["ev"] is not None:
                            if [QQ(c) for c in f["ev"][hp.index(plab)]] != [-QQ(c) for c in e]:
                                raise ValueError("a_p is not -w_p at %s %s" % (flabel, plab))
                            al_checked += 1
            forms.append({
                "label": flabel,
                "space_label": slabel,
                "field_label": field_label,
                "level_label": r["level_label"],
                "level_norm": r["level_norm"], "nk2": nk2(r["level_norm"], weight),
                "weight": weight,
                "char_orbit_label": co["label"],
                "char_order": co["order"],
                "is_cuspidal": True,
                "orbit_index": i + 1,
                "dim": f["dim"],
                "field_poly": None if red is None else [int(c) for c in PolynomialRing(QQ, "x")(red).list()],
                "field_poly_is_reduced": reduced,
                "hecke_primes": hp,
                "traces": f["itraces"],
                "is_galois_invariant": galois_inv,
                "atkin_lehner": signs,
                "fricke_sign": None if signs is None or any(sg is None for _, sg in signs) else prod(sg for _, sg in signs),
                "eis_eta_orbit": None,
                "eis_psi_orbit": None,
                "eis_cusp_constant": None,
                "eis_signs": None,
            })
            hrow = {
                "label": flabel,
                "field_poly": poly,
                "hecke_primes": hp,
                "eigenvalues": f["ev"],
                "al_eigenvalues": aleig,
                "eis_constant_terms": None,
                # in non-parallel weight: F inside the coefficient field (the coordinates of the
                # generator of F), and the real place of F (1-based, in LMFDB order) to which the
                # complex embeddings of the newform restrict on F
                "base_field_gen": None if parallel else f["fgen"],
                "base_field_place": None if parallel else perm[0] + 1,
                # a_p at all the primes above the rational primes p < 114, for the Euler factors
                "lfunc_primes": r.get("lprimes") or None,
                "lfunc_eigenvalues": f.get("lev") or None,
            }
            if hrow["lfunc_eigenvalues"]:
                if len(hrow["lfunc_eigenvalues"]) != len(hrow["lfunc_primes"]):
                    raise ValueError("%d L-function eigenvalues for %d primes at %s"
                                     % (len(hrow["lfunc_eigenvalues"]), len(hrow["lfunc_primes"]), flabel))
                for p, e in zip(hrow["lfunc_primes"], hrow["lfunc_eigenvalues"]):
                    if p in hp and f["ev"][hp.index(p)] != e:
                        raise ValueError("L-function eigenvalue differs from a_p at %s %s" % (flabel, p))
            if qorder is not None:
                an = f.get("an") or []
                if an and len(an) != len(qorder):
                    raise ValueError("%d coefficients for %d ideals at %s" % (len(an), len(qorder), flabel))
                if an:
                    an = [an[i] for i in qorder]
                    # a_p must agree with the stored eigenvalues
                    for p, e in zip(hp, f["ev"]):
                        if p in qrow["ideals"] and an[qrow["ideals"].index(p)] != e:
                            raise ValueError("a_p from the q-expansion differs at %s %s" % (flabel, p))
                hrow["an"] = an or None
            hecke.append(hrow)
    # Eisenstein series
    neis_spaces = neis_forms = 0
    for line in (l for path in eis_files for l in open(path)):
        r = json.loads(line)
        co = char_orbit_label(orbits_by_group, field_label, r["level_label"], r["char_order"], r["char_exps"])
        # dimensions over Q, as for cusp forms above (eis_dim_cusps is per character)
        if r["eis_dim_cusps"] >= 0 and r["eis_dim_cusps"] != r["eis_dim"]:
            raise ValueError("Eisenstein dimension %s from characters, %s from cusps, at %s %s"
                             % (r["eis_dim"], r["eis_dim_cusps"], r["level_label"], r["weight"]))
        r["eis_dim"] *= co["degree"]
        r["eis_new_dim"] *= co["degree"]
        nf = r["forms"]
        for f in nf:
            f["itraces"] = [int(QQ(t)) for t in f["traces"]]
        if sum(f["dim"] for f in nf) != r["eis_new_dim"]:
            raise ValueError("Eisenstein newform dimensions %s do not add up to %s at %s %s"
                             % ([f["dim"] for f in nf], r["eis_new_dim"], r["level_label"], r["weight"]))
        nf.sort(key=lambda f: (f["dim"], f["itraces"]))
        weight = r["weight"]
        letters = co["label"].rsplit("-", 1)[1]
        slabel = "%s-%s-%s-E-%s" % (field_label, r["level_label"], ".".join(map(str, weight)), letters)
        np_ = len(nf[0]["traces"]) if nf else 0
        hp = plabels[:np_]
        spaces.append({
            "label": slabel, "field_label": field_label, "level_label": r["level_label"],
            "level_norm": r["level_norm"], "nk2": nk2(r["level_norm"], weight), "weight": weight, "is_parallel": True,
            "char_orbit_label": co["label"], "char_orbit_letters": letters, "char_order": co["order"],
            "char_conductor_label": co["conductor_label"], "char_is_trivial": co["is_trivial"],
            "is_cuspidal": False, "cusp_dim": None, "eis_dim": r["eis_dim"],
            "new_dim": r["eis_new_dim"], "old_dim": r["eis_dim"] - r["eis_new_dim"],
            "forms_computed": True, "num_forms": len(nf), "hecke_orbit_dims": [f["dim"] for f in nf],
            "hecke_primes": hp, "traces": [sum(f["itraces"][i] for f in nf) for i in range(np_)],
        })
        neis_spaces += 1
        for i, f in enumerate(nf):
            flabel = "%s-%s" % (slabel, cremona_letter_code(i))
            tr = dict(zip(hp, f["itraces"]))
            poly = [int(QQ(c)) for c in f["poly"]]
            x = PolynomialRing(QQ, "x").gen()
            pol = sum(c * x**j for j, c in enumerate(poly))
            red, reduced = reduce_poly(pol, f["dim"])
            eta, psi = [char_orbit_label(orbits_by_group, field_label, c["modulus_label"], c["order"], c["exps"])
                        for c in (f["eta"], f["psi"])]
            forms.append({
                "label": flabel, "space_label": slabel, "field_label": field_label,
                "level_label": r["level_label"], "level_norm": r["level_norm"], "nk2": nk2(r["level_norm"], weight), "weight": weight,
                "char_orbit_label": co["label"], "char_order": co["order"], "is_cuspidal": False,
                "orbit_index": i + 1, "dim": f["dim"],
                "field_poly": [int(c) for c in PolynomialRing(QQ, "x")(red).list()],
                "field_poly_is_reduced": reduced,
                "hecke_primes": hp, "traces": f["itraces"],
                "is_galois_invariant": all(tr[p] == tr[conj[p]] for p in hp if conj[p] in tr),
                "atkin_lehner": None, "fricke_sign": None,
                "eis_eta_orbit": eta["label"], "eis_psi_orbit": psi["label"],
                "eis_cusp_constant": f.get("kappa"),
                "eis_signs": [f["q_eta"], f["q_psi"]] if "q_eta" in f else None,
            })
            if "c0" in f and f["c0_err"] > 1e-12:
                raise ValueError("constant term at infinity of %s is off by %s numerically" % (flabel, f["c0_err"]))
            hrow = {"label": flabel, "field_poly": poly, "hecke_primes": hp, "eigenvalues": f["ev"],
                    "al_eigenvalues": None, "eis_constant_terms": f.get("c0"),
                    "base_field_gen": None, "base_field_place": None,
                    "lfunc_primes": None, "lfunc_eigenvalues": None}
            if qorder is not None:
                an = f.get("an") or []
                if an and len(an) != len(qorder):
                    raise ValueError("%d coefficients for %d ideals at %s" % (len(an), len(qorder), flabel))
                if an:
                    an = [an[j] for j in qorder]
                    for p, e in zip(hp, f["ev"]):
                        if p in qrow["ideals"] and an[qrow["ideals"].index(p)] != e:
                            raise ValueError("a_p from the q-expansion differs at %s %s" % (flabel, p))
                hrow["an"] = an or None
            hecke.append(hrow)
            neis_forms += 1

    unused = sum(len(v) for v in al.values()) - len(al_used)
    if al and unused:
        raise ValueError("%d orbits in the Atkin-Lehner files were not matched" % unused)
    os.makedirs(outdir, exist_ok=True)
    tables = [("hmf_newspaces", spaces), ("hmf_newforms", forms), ("hmf_hecke_nf", hecke)]
    if qrow is not None:
        tables.append(("hmf_qexp_fields", [qrow]))
    for name, rows in tables:
        with open(os.path.join(outdir, "%s_%s.jsonl" % (name, field_label)), "w") as fh:
            for row in rows:
                fh.write(json.dumps(row) + "\n")
    print("%s: %d spaces, %d newform orbits; package new dimension agrees with inversion on %d spaces"
          % (field_label, len(spaces), len(forms), nchecked))
    if eis_files:
        print("  Eisenstein: %d spaces, %d newform orbits; dimensions from characters agree with the cusp count"
              % (neis_spaces, neis_forms))
    if al:
        print("  Atkin-Lehner eigenvalues for %d orbits (%d with a non-rational one); a_p = -w_p checked at %d primes exactly dividing the level"
              % (len(al_used), sum(1 for x in forms if x["atkin_lehner"] and any(sg is None for _, sg in x["atkin_lehner"])), al_checked))
    if qrow is not None:
        print("  q-expansions: %d ideals up to norm %d, %d components, package labels match LMFDB; a_n for %d of %d newforms"
              % (len(qrow["ideals"]), qrow["norm_bound"], len(qrow["components"]),
                 sum(1 for h in hecke if h.get("an")), len(hecke)))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:])
