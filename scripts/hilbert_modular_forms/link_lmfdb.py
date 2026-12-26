"""
Match the newform orbits written by poc_rows.py with the existing LMFDB Hilbert
newforms (hmf_forms, hmf_hecke: parallel weight 2, trivial character), and record
the LMFDB label in the newform rows.

    sage -python scripts/hilbert_modular_forms/link_lmfdb.py <field label> <rows dir>

Rewrites <rows dir>/hmf_newforms_<field>.jsonl, setting lmfdb_label on every row
(null when there is no match).  Two orbits match when they have the same level
ideal, the same dimension, and the same traces of a_p, over the Hecke field, at
every prime not dividing the level among the first NCOMPARE primes.  A match must
be unique in both directions; otherwise the script stops.  Prints how many orbits
matched, and the LMFDB orbits in the level range that matched nothing.
"""

import json
import os
import sys

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), "scripts", "hecke_characters"))

from sage.all import QQ, ZZ, NumberField, PolynomialRing, sage_eval

from hecke_chars import field_from_label
from lmfdb import db
from lmfdb.nfutils.psort import ideal_label, ideals_iterator, prime_label, primes_iter

NCOMPARE = 25


def lmfdb_orbits(FIELD, maxnorm):
    """{LMFDB label: (level label, dimension, {prime label: trace of a_p})}"""
    K = field_from_label(FIELD)
    w = K.gen()
    def ideal(s):
        _, a, g = [t.strip() for t in s.strip("[]").split(",")]
        return K.ideal([K(int(a)), sage_eval(g, locals={"w": w})])
    hlabels = [prime_label(ideal(s)) for s in db.hmf_fields.lookup(FIELD)["primes"]]
    forms = {f["label"]: f for f in db.hmf_forms.search(
        {"field_label": FIELD, "level_norm": {"$lte": maxnorm}, "weight": "[2, 2]"},
        ["label", "level_ideal", "dimension"])}
    R = PolynomialRing(QQ, "x")
    out = {}
    for h in db.hmf_hecke.search({"label": {"$in": list(forms)}}, ["label", "hecke_polynomial", "hecke_eigenvalues"]):
        f = forms[h["label"]]
        N = ideal(f["level_ideal"])
        pol = R(h["hecke_polynomial"])
        if pol.degree() == 1:
            tr = lambda s: QQ(sage_eval(str(s)))
        else:
            E = NumberField(pol, "e")
            tr = lambda s, E=E: E(sage_eval(str(s), locals={"e": E.gen()})).trace()
        traces = {p: tr(s) for p, s in zip(hlabels, h["hecke_eigenvalues"])}
        out[h["label"]] = (ideal_label(N), f["dimension"], traces)
    return out


def main(FIELD, rowsdir):
    path = os.path.join(rowsdir, "hmf_newforms_%s.jsonl" % FIELD)
    rows = [json.loads(l) for l in open(path)]
    cand = [r for r in rows if r["weight"] == [2, 2] and r["char_order"] == 1 and r.get("is_cuspidal", True)]
    if not cand:
        # e.g. rows of nontrivial character only: nothing the LMFDB data can match
        with open(path, "w") as fh:
            for r in rows:
                r["lmfdb_label"] = None
                fh.write(json.dumps(r) + "\n")
        print("%s: no weight (2, 2) cusp form orbits of trivial character to match" % FIELD)
        return
    maxnorm = max(r["level_norm"] for r in cand)
    theirs = lmfdb_orbits(FIELD, maxnorm)

    K = field_from_label(FIELD)
    it = primes_iter(K)
    P = {}
    for _ in range(NCOMPARE + 5):
        Q = next(it)
        P[prime_label(Q)] = Q
    levels = {ideal_label(N): N for N in ideals_iterator(K, minnorm=ZZ(1), maxnorm=ZZ(maxnorm))}
    bad = {(l, p) for l, N in levels.items() for p, Q in P.items() if N.valuation(Q) > 0}

    first = sorted(P, key=lambda p: [int(c) for c in p.split(".")])[:NCOMPARE]
    def key(level, dim, traces):
        return (level, dim, tuple((p, QQ(traces[p])) for p in first if (level, p) not in bad))

    tkeys = {}
    for lab, (level, dim, traces) in theirs.items():
        tkeys.setdefault(key(level, dim, traces), []).append(lab)
    matched, used = 0, set()
    for r in rows:
        r["lmfdb_label"] = None
        if r not in cand:
            continue
        k = key(r["level_label"], r["dim"], dict(zip(r["hecke_primes"], r["traces"])))
        labs = tkeys.get(k, [])
        if len(labs) > 1:
            raise ValueError("%s matches several LMFDB orbits: %s" % (r["label"], labs))
        if labs:
            if labs[0] in used:
                raise ValueError("%s is matched twice" % labs[0])
            used.add(labs[0])
            r["lmfdb_label"] = labs[0]
            matched += 1
    with open(path, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    print("%s: %d of %d weight (2, 2) orbits matched; %d LMFDB orbits up to norm %d unmatched: %s"
          % (FIELD, matched, len(cand), len(theirs) - len(used), maxnorm, sorted(set(theirs) - used)[:10]))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
