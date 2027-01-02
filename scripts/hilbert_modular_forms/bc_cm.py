"""
Self-twists, CM and base change from Q for the cusp form rows written by poc_rows.py.

    sage -python scripts/hilbert_modular_forms/bc_cm.py <field label> <hecke character orbit rows .jsonl> <rows dir>

Rewrites <rows dir>/hmf_newforms_<field>.jsonl, setting on every row:

* self_twists: orbit labels of the primitive quadratic characters chi, of conductor
  dividing the level, with f (x) chi = f, i.e. a_p = 0 at every good prime p among the
  first primes with chi(p) = -1 (tested on the exact eigenvalues; at least MINZERO
  such primes are required).  For a capped orbit (no exact eigenvalues) a nonzero trace
  rules chi out, but zero traces prove nothing: if some chi is not ruled out, self_twists
  and is_cm stay null.
* is_cm: whether one of them is odd at every real place (it then cuts out a CM
  extension of F).
* base_change: [[classical newform label, twist]] for the classical newforms g with
  f (x) chi = BC(g), where twist is null (chi trivial) or the orbit label of a
  primitive quadratic character chi of conductor dividing the level.  With r =
  dim g / dim f, in {1, 2}, and psi the character of g (of order at most 2), the
  test is on traces:
      r Tr a_P(f chi) = Tr a_p(g)                              P of degree 1 over p,
      r Tr a_P(f chi) = Tr a_{p^2}(g) - dim(g) psi(p) p^(k-1)    P = pO_F inert,
  at every prime P among the first ones, not dividing the level, the conductor of chi
  or the discriminant, with p^deg(P) <= 1000 (the traces stored for g).  The
  classical candidates have weight k, level dividing D^2 Nm(N)^2 with the same
  prime divisors as D Nm(N), character of order at most 2 and dimension dim f or 2 dim f.
  Each g is listed once, without a twist if it has none, else with the first twist
  found (twists differing by a character trivial on the norms give the same g).
* is_base_change: true if some base change has no twist; false if the weight is not
  parallel or the traces at conjugate primes differ; null otherwise (the classical
  newform may lie outside the classical tables, or the character has order > 2).

Forms with character of order > 2 get null for is_base_change and base_change.
"""

import json
import os
import sys

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), "scripts", "hecke_characters"))

from psycopg2.sql import SQL
from sage.all import QQ, ZZ, divisors, kronecker_symbol

from hecke_chars import field_from_label
from lmfdb import db
from lmfdb.nfutils.psort import ideal_label, ideals_iterator, prime_label, primes_iter

NCHI = 30       # primes at which the character tables give values
MINZERO = 3
MAXN = 1000     # traces stored in mf_newforms


def psi_value(cond, parity, p):
    if cond == 1:
        return 1
    return kronecker_symbol(cond if parity == 1 else -cond, p)


def main(FIELD, orbit_file, rowsdir):
    K = field_from_label(FIELD)
    D = abs(K.discriminant())
    sigma = [s for s in K.automorphisms() if not s.is_identity()][0]
    forms_path = os.path.join(rowsdir, "hmf_newforms_%s.jsonl" % FIELD)
    rows = [json.loads(l) for l in open(forms_path)]
    hecke = {json.loads(l)["label"]: json.loads(l) for l in open(os.path.join(rowsdir, "hmf_hecke_nf_%s.jsonl" % FIELD))}
    maxnorm = max(r["level_norm"] for r in rows)
    ideals = {ideal_label(N): N for N in ideals_iterator(K, minnorm=ZZ(1), maxnorm=ZZ(maxnorm))}
    it = primes_iter(K)
    np_ = max(len(r["hecke_primes"]) for r in rows)
    primes = [next(it) for _ in range(np_)]
    plab = [prime_label(P) for P in primes]
    pinfo = {}
    for lab, P in zip(plab, primes):
        p = P.smallest_integer()
        Q = K.ideal([sigma(g) for g in P.gens()])
        pinfo[lab] = {"P": P, "p": int(p), "deg": P.residue_class_degree(), "ram": P.ramification_index() > 1,
                      "conj": prime_label(Q)}

    # primitive quadratic characters, with their values at the first NCHI primes
    chis = []
    for l in open(orbit_file):
        o = json.loads(l)
        if o["order"] == 2 and o["is_primitive"]:
            chis.append({"label": o["label"], "cond": o["conductor_label"],
                         "odd": all(o["conductor_real_places"]),
                         "val": [None if v is None or v < 0 else (-1) ** v for v in o["rep_prime_values"][:NCHI]]})
    def cond_divides(c, level):
        # the conductor divides the level; conductors of norm above the largest level cannot
        return c in ideals and (ideals[level] / ideals[c]).is_integral()

    cache = {}
    def candidates(k, levels, dims, p0, t0):
        key = (k, tuple(levels), tuple(dims), p0, t0)
        if key not in cache:
            cur = db._execute(SQL("SELECT label, dim, char_conductor, char_parity, traces FROM mf_newforms "
                                  "WHERE weight = %s AND level = ANY(%s) AND char_order <= 2 AND dim = ANY(%s) "
                                  "AND (traces[%s] = %s OR traces[%s] = %s)"),
                              [k, levels, dims, p0, t0, p0, 2 * t0])
            cache[key] = [dict(zip(["label", "dim", "cond", "parity", "traces"], r)) for r in cur]
        return cache[key]

    n_st = n_cm = n_bc = n_tw = n_unknown = 0
    for r in rows:
        r["self_twists"], r["is_cm"], r["base_change"], r["is_base_change"] = None, None, None, None
        if not r.get("is_cuspidal", True):
            continue
        hp = r["hecke_primes"]
        # capped orbits (dimension above the cap) store no exact eigenvalues, only traces
        ev = hecke[r["label"]]["eigenvalues"]
        N = ideals[r["level_label"]]
        good = [i for i, p in enumerate(hp) if N.valuation(pinfo[p]["P"]) == 0]
        # self-twists: a_p = 0 at the good primes with chi(p) = -1.  Without exact eigenvalues a
        # nonzero trace still rules chi out, but zero traces do not prove a_p = 0, and then the
        # self-twists (and CM) stay unknown
        st, unknown = [], False
        for chi in chis:
            if not cond_divides(chi["cond"], r["level_label"]):
                continue
            minus = [i for i in good if i < NCHI and chi["val"][i] == -1]
            if len(minus) < MINZERO:
                continue
            if ev is None:
                if all(r["traces"][i] == 0 for i in minus):
                    unknown = True
            elif all(all(QQ(c) == 0 for c in ev[i]) for i in minus):
                st.append(chi)
        if not unknown:
            r["self_twists"] = [c["label"] for c in st]
            r["is_cm"] = any(c["odd"] for c in st)
            n_st += bool(st)
            n_cm += r["is_cm"]
        else:
            n_unknown += 1

        k = r["weight"][0]
        if r["weight"] != [k] * len(r["weight"]):
            r["is_base_change"] = False
            continue
        if r["char_order"] > 2:
            continue
        tr = dict(zip(hp, r["traces"]))
        invariant = all(tr[p] == tr[pinfo[p]["conj"]] for p in hp if pinfo[p]["conj"] in tr)
        abs_inv = all(abs(tr[p]) == abs(tr[pinfo[p]["conj"]]) for p in hp if pinfo[p]["conj"] in tr)
        bad_rat = set(ZZ(D * r["level_norm"]).prime_divisors())
        found = []
        twists = [None] + ([c for c in chis if cond_divides(c["cond"], r["level_label"])] if abs_inv else [])
        for chi in twists:
            if chi is None and not invariant:
                continue
            # the traces of f (x) chi at the primes used
            use = {}
            for i in good:
                p = hp[i]
                pi = pinfo[p]
                if pi["ram"] or pi["p"] in bad_rat or pi["p"] ** pi["deg"] > MAXN:
                    continue
                if chi is not None:
                    if i >= NCHI or chi["val"][i] is None:
                        continue
                    use[p] = chi["val"][i] * tr[p]
                else:
                    use[p] = tr[p]
            split = [p for p in use if pinfo[p]["deg"] == 1]
            if len(use) < 8 or not split:
                continue
            # f (x) chi must have Galois-invariant traces
            if chi is not None and any(use[p] != use[pinfo[p]["conj"]] for p in use if pinfo[p]["conj"] in use):
                continue
            cond_norm = 1 if chi is None else int(chi["cond"].split(".")[0])
            supp = set(ZZ(D * r["level_norm"]).prime_divisors())
            bound = D ** 2 * (r["level_norm"] * cond_norm) ** 2
            levels = [int(M) for M in divisors(bound) if set(ZZ(M).prime_divisors()) <= supp]
            p0 = min(split, key=lambda p: pinfo[p]["p"])
            for g in candidates(k, levels, [r["dim"], 2 * r["dim"]], pinfo[p0]["p"], use[p0]):
                rr = g["dim"] // r["dim"]
                ok = True
                if len(g["traces"]) < MAXN:
                    continue
                for p, t in use.items():
                    q = pinfo[p]["p"]
                    if pinfo[p]["deg"] == 1:
                        ok = rr * t == g["traces"][q - 1]
                    else:
                        ok = rr * t == g["traces"][q * q - 1] - g["dim"] * psi_value(g["cond"], g["parity"], q) * q ** (k - 1)
                    if not ok:
                        break
                # one entry per classical newform: the untwisted one, else the first twist found
                if ok and g["label"] not in [x for x, _ in found]:
                    found.append([g["label"], None if chi is None else chi["label"]])
        r["base_change"] = found
        if any(t is None for _, t in found):
            r["is_base_change"] = True
            n_bc += 1
        elif not invariant:
            r["is_base_change"] = False
        n_tw += bool(found) and not any(t is None for _, t in found)

    with open(forms_path, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    print("%s: %d orbits with a self-twist, %d CM, %d capped orbits with self-twists unknown; "
          "%d base changes from Q, %d more twists of one; %d classical queries"
          % (FIELD, n_st, n_cm, n_unknown, n_bc, n_tw, len(cache)))


if __name__ == "__main__":
    main(*sys.argv[1:4])
