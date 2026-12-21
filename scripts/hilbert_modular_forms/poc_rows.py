"""
Turn the output of the hilbertmodularforms export script into rows for the
proof-of-concept HMF tables (hmf_newspaces, hmf_newforms, hmf_hecke_nf, and
hmf_qexp_fields when the export was run with qprec).

    sage -python scripts/hilbert_modular_forms/poc_rows.py \
        <field label> <hecke character orbit rows .jsonl> <outdir> <export .jsonl> ...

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
"""

import json
import os
from math import gcd
import sys
from collections import defaultdict

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), "scripts", "hecke_characters"))

from sage.all import QQ, PolynomialRing, pari, sage_eval
from sage.databases.cremona import cremona_letter_code

from hecke_chars import field_from_label, ideal_divisors, NPRIMES
from lmfdb.nfutils.psort import primes_iter, prime_label, ideal_label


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

    # q-expansion data: one per field, the same in every export file up to the
    # choice of ideal generators, which Magma may make differently in each run.
    # Every file's generators are checked against its labels.
    qexp = None
    for path in export_files:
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

    spaces, forms, hecke = [], [], []
    nchecked = 0
    for r in records:
        co = r["co"]
        nd = new_dim(r["level_label"], tuple(r["weight"]), co["primitive_orbit_label"])
        forms_computed = r["new_dim"] >= 0
        if forms_computed:
            if r["new_dim"] != nd:
                raise ValueError("new dimension %s from the package, %s by inversion, at %s" % (r["new_dim"], nd, r["level_label"]))
            nchecked += 1
        r["new_dim"] = nd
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
            f["dim"] = len(f["poly"]) - 1 if parallel else (len(f["poly"]) - 1) // int(K.degree())
        if forms_computed and sum(f["dim"] for f in nf) != nd:
            raise ValueError("newform dimensions %s do not add up to %s at %s %s"
                             % ([f["dim"] for f in nf], nd, r["level_label"], weight))
        nf.sort(key=lambda f: (f["dim"], f["itraces"]))
        space_traces = [sum(f["itraces"][i] for f in nf) for i in range(np_)]
        spaces.append({
            "label": slabel,
            "field_label": field_label,
            "level_label": r["level_label"],
            "level_norm": r["level_norm"],
            "weight": weight,
            "is_parallel": len(set(weight)) == 1,
            "char_orbit_label": co["label"],
            "char_orbit_letters": letters,
            "char_order": co["order"],
            "char_conductor_label": co["conductor_label"],
            "char_is_trivial": co["is_trivial"],
            "cusp_dim": r["cusp_dim"],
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
            poly = [int(QQ(c)) for c in f["poly"]]
            x = PolynomialRing(QQ, "x").gen()
            pol = sum(c * x**j for j, c in enumerate(poly))
            red = pari(pol).polredabs() if f["dim"] > 1 else pol
            forms.append({
                "label": flabel,
                "space_label": slabel,
                "field_label": field_label,
                "level_label": r["level_label"],
                "level_norm": r["level_norm"],
                "weight": weight,
                "char_orbit_label": co["label"],
                "char_order": co["order"],
                "orbit_index": i + 1,
                "dim": f["dim"],
                "field_poly": [int(c) for c in PolynomialRing(QQ, "x")(red).list()],
                "hecke_primes": hp,
                "traces": f["itraces"],
                "is_galois_invariant": galois_inv,
            })
            hrow = {
                "label": flabel,
                "field_poly": poly,
                "hecke_primes": hp,
                "eigenvalues": f["ev"],
            }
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
    if qrow is not None:
        print("  q-expansions: %d ideals up to norm %d, %d components, package labels match LMFDB; a_n for %d of %d newforms"
              % (len(qrow["ideals"]), qrow["norm_bound"], len(qrow["components"]),
                 sum(1 for h in hecke if h.get("an")), len(hecke)))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:])
