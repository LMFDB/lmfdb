"""
L-functions of Hilbert newforms, computed with the certified L-function calculator of
Platt and Costa (github.com/edgarcosta/lfunctions), through the driver hmf_lfunc.cpp.

    sage -python scripts/hilbert_modular_forms/lfunctions.py <field> <rows dir> <driver> \
        <export .jsonl> ... [--out file.jsonl] [--euler-only]

With --euler-only (on exports made with euleronly:=1) the calculator is not run: each output
row has only the label, prelabel and stored Euler factors, for merge_euler_factors.py.

The export files come from make_export.py --lfunc (export_lfunc_body.m): for each newform
orbit, a_P at every prime P of norm <= M, M the number of Euler factors the calculator asks
for. The rows dir holds hmf_newforms_<field>.jsonl and hmf_hecke_nf_<field>.jsonl from
poc_rows.py, which give the labels.

For each complex embedding iota of the orbit (labelled as in hmf_hecke_cc: <newform label>
-<c>.<j>), L(f, s) is the L-function of degree 2[F:Q] over Q with

    L(f, s) = prod_P (1 - iota(a_P) N(P)^-s + chi(P) N(P)^(k0-1-2s))^-1      (P not | N)
              prod_P (1 - iota(a_P) N(P)^-s)^-1                            (P | N)

in the arithmetic normalisation (weight k0 - 1, k0 the largest weight), conductor
d_F^2 N(N), and gamma factor prod_i Gamma_C(s + (k_i - 1)/2) in the analytic one. The Euler
factor at a rational prime p is the product of those at the primes above p.

Each output row has the fields of lfunc_lfunctions that the calculator determines (rank,
root number, leading Taylor coefficient, zeros, plot) and those fixed by f (degree,
conductor, gamma factors, Euler factors at p < 114 as far as the eigenvalues go), with the
LMFDB label prefix (prelabel), whose central character is the primitive Dirichlet character
psi with psi(p) = iota(chi)(p Z_F): the determinant of the representation induced from F to Q
is iota(chi) composed with the transfer, as the sign character of F appears to an even power.
If the LMFDB already has an L-function with this prelabel
and the same first zero (for example the L-function of an elliptic curve over F, or of the
classical forms a base change comes from), its label is recorded in "lmfdb_label".
"""

import json
from math import gcd
import os
import subprocess
import sys
from collections import defaultdict

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), "scripts", "hecke_characters"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sage.all import QQ, ZZ, ComplexField, NumberField, PolynomialRing, RealField, exp, pi, prime_range

from lmfdb import db
from lmfdb.nfutils.psort import ideal_from_label

import hecke_cc

PREC = 300
CF = ComplexField(PREC)
RF = RealField(PREC)
TOL = RF(10)**-40
EULER_BOUND = 114          # lfunc_lfunctions stores the Euler factors at the first 30 primes
NZEROS = 10


def power_label(n):
    """The conductor as the LMFDB writes it in L-function labels: m^e as 'me<e>' for the
    largest e > 1, else n (2500 -> 50e2, 64 -> 2e6, 775 -> 775)."""
    n = ZZ(n)
    for e in range(n.nbits(), 1, -1):
        m = n.nth_root(e, truncate_mode=True)[0]
        if m > 1 and m**e == n:
            return "%se%d" % (m, e)
    return str(n)


def spectral_label(weight):
    """'c1e2-0' for weight (2,2): the nu's 2 nu = k_i - 1 of the Gamma_C factors."""
    from collections import Counter
    c = Counter(k - 1 for k in weight)
    return "-".join("c%d" % nu + ("e%d" % m if m > 1 else "") for nu, m in sorted(c.items())) + "-0"


def match_forms(K, field, rows_dir):
    """The newform orbits and their Hecke rows, by (level, LMFDB weight, dim) and traces."""
    forms = [r for r in map(json.loads, open(os.path.join(rows_dir, "hmf_newforms_%s.jsonl" % field)))
             if r["is_cuspidal"]]
    by_key = defaultdict(list)
    for f in forms:
        by_key[(f["level_label"], tuple(f["weight"]), f["dim"])].append(f)
    return by_key


def lmfdb_weight(rec, K):
    """The weight of an export record in the order of the LMFDB field page (Pari's order of
    the roots of the field polynomial), from the values of F.1 at Magma's real places."""
    from sage.all import pari
    roots = [float(x.real()) for x in pari(K.defining_polynomial()).polroots()]
    perm = [min(range(len(roots)), key=lambda j: abs(roots[j] - v)) for v in rec["places"]]
    w = [0] * len(perm)
    for i, j in enumerate(perm):
        w[j] = rec["weight"][i]
    return tuple(w)


def euler_factors(K, primes_by_p, chi, aP, level, k0, bound):
    """Euler polynomials (lists of CF coefficients, arithmetic normalisation) at the rational
    primes p < bound, from the primes P above p that are in aP (a dict P -> iota(a_P))."""
    R = PolynomialRing(CF, "T")
    T = R.gen()
    out = {}
    for p in prime_range(bound):
        poly = R(1)
        for P in primes_by_p.get(p, []):
            if P not in aP:
                continue
            f = ZZ(P.norm()).valuation(p)
            if P.divides(level):
                poly *= 1 - aP[P] * T**f
            else:
                poly *= 1 - aP[P] * T**f + chi[P] * CF(P.norm())**(k0 - 1) * T**(2 * f)
        out[p] = poly.list()
    return out


def central_character(K, primes_by_p, chi_exps, u, modulus):
    """The Conrey label q.n of the primitive Dirichlet character psi with
    psi(p) = chi^u(p Z_F) = prod_{P | p} chi^u(P)^e(P), from the values chi_exps (in QQ/ZZ,
    None at the primes dividing the level) of chi at the primes of primes_by_p, using the
    rational primes p not dividing modulus (a multiple of the conductor of psi) all of whose
    primes are there."""
    psi = {}
    for p, Ps in primes_by_p.items():
        if modulus % p == 0 or any(chi_exps.get(P) is None for P in Ps):
            continue
        fac = K.ideal(p).factor()
        if len(fac) != len(Ps) or any(P not in chi_exps for P, _ in fac):
            continue
        r = sum(u * e * chi_exps[P] for P, e in fac)
        psi[p] = r - r.floor()
    if all(v == 0 for v in psi.values()):
        return "1.1"
    from lmfdb.characters.TinyConrey import ConreyCharacter
    for q in sorted(ZZ(modulus).divisors()):
        if q == 1:
            continue
        found = []
        for n in range(1, q):
            if gcd(n, q) != 1:
                continue
            c = ConreyCharacter(q, n)
            # (x - floor(x): in Sage, x % 1 for a rational x is not the fractional part)
            if c.is_primitive() and all(c.conreyangle(p) - c.conreyangle(p).floor() == v for p, v in psi.items()):
                found.append(n)
        if found:
            assert len(found) == 1, ("central character not determined", q, found)
            return "%d.%d" % (q, found[0])
    raise ValueError("no Dirichlet character of modulus %d with these values" % modulus)


def complete_primes(K, aP, p):
    """Whether a_P is known at every prime of K above p.  (primes_by_p only lists the
    primes the export has, so it cannot tell: an inert p whose norm p^2 is beyond the
    calculator's bound has no prime there, and its factor would read as 1.)"""
    return all(P in aP for P, _ in K.ideal(p).factor())


def leading_term_str(lt, self_dual):
    """The leading term [re, im] from the driver as stored: a real decimal string when the
    L-function is self-dual (it is then real), else "re + im*I" (as makeLfromdata reads it)."""
    if lt is None:
        return None
    if isinstance(lt, str):
        return lt
    re_, im_ = lt
    if self_dual:
        return re_
    return "%s %s %s*I" % (re_, "-" if im_.startswith("-") else "+", im_.lstrip("-"))


def run_driver(driver, header, factors, workdir):
    lines = [header]
    for p in sorted(factors):
        c = factors[p]
        lines.append("%d %d %s" % (p, len(c) - 1, " ".join("%s %s" % (z.real().str(digits=80), z.imag().str(digits=80))
                                                          for z in c)))
    res = subprocess.run([driver, "40", "640"], input="\n".join(lines) + "\n", capture_output=True, text=True,
                         cwd=workdir)
    if res.returncode != 0:
        raise RuntimeError("driver failed: %s %s" % (res.stdout[:500], res.stderr[:500]))
    out = json.loads(res.stdout)
    out["warnings"] = res.stderr.strip() or None
    return out


def main(field, rows_dir, driver, export_files, outpath, euler_only=False):
    K = NumberField(PolynomialRing(QQ, "w")(db.nf_fields.lookup(field, projection="coeffs")), "w")
    dF = abs(K.discriminant())
    by_key = match_forms(K, field, rows_dir)
    hecke = {r["label"]: r for r in map(json.loads, open(os.path.join(rows_dir, "hmf_hecke_nf_%s.jsonl" % field)))}
    workdir = os.path.dirname(os.path.abspath(outpath))
    prime_cache = {}
    cc_cache = {}
    out = open(outpath, "w")
    nrows = nexisting = 0
    for rec in (json.loads(l) for path in export_files for l in open(path)):
        weight = lmfdb_weight(rec, K)
        k0 = max(weight)
        level = ideal_from_label(K, rec["level_label"])
        cond = dF**2 * rec["level_norm"]
        for P in rec["lprimes"]:
            if P not in prime_cache:
                prime_cache[P] = ideal_from_label(K, P)
        primes = [prime_cache[P] for P in rec["lprimes"]]
        primes_by_p = defaultdict(list)
        for P in primes:
            primes_by_p[P.smallest_integer()].append(P)
        for f in rec["forms"]:
            if f["poly"] is None:
                continue   # above the eigenvalue cap: no L-function data
            # the dimension as in poc_rows.py: the degree of the coefficient field, over F in
            # non-parallel weight (the export's dim is Magma's relative degree)
            fdim = (len(f["poly"]) - 1) // (1 if len(set(weight)) == 1 else int(K.degree()))
            cands = [g for g in by_key[(rec["level_label"], weight, fdim)]
                     if [int(t) for t in g["traces"][:50]] == [int(QQ(t)) for t in f["traces"][:50]]]
            if len(cands) != 1:
                raise ValueError("%d matches for a form at %s %s" % (len(cands), rec["level_label"], weight))
            g = cands[0]
            h = hecke[g["label"]]
            chi_exps, d, _ = hecke_cc.character_values(field, g["char_orbit_label"], primes)
            # the order of the characters in the orbit is that of their values at the Hecke primes
            hkey = tuple(h["hecke_primes"])
            if hkey not in prime_cache:
                prime_cache[hkey] = [ideal_from_label(K, P) for P in h["hecke_primes"]]
            units = hecke_cc.character_values(field, g["char_orbit_label"], prime_cache[hkey])[2]
            poly = PolynomialRing(QQ, "x")([QQ(c) for c in f["poly"]])
            evs = [[QQ(c) for c in e] for e in f["lev"]]
            if poly.degree() > 1:
                L = NumberField(poly, "b")
                phis = L.complex_embeddings(PREC)
                if f["fgen"] is not None:
                    # non-parallel weight: the embeddings restricting to Magma's first real place
                    gF = L([QQ(c) for c in f["fgen"]])
                    # (the places are stored to double precision)
                    phis = [phi for phi in phis if abs(phi(gF) - RF(rec["places"][0])) < 1e-10]
                embs = [[phi(L(e)) for e in evs] for phi in phis]
            else:
                embs = [[CF(e[0]) for e in evs]]
            if len(embs) != g["dim"]:
                raise ValueError("%d embeddings for %s of dimension %d" % (len(embs), g["label"], g["dim"]))
            hp = h["hecke_primes"]
            idx = [rec["lprimes"].index(p) for p in hp]
            # the character iota(chi) = chi^u of each embedding, as its index c in the orbit of chi
            norms = [RF(P.norm()) for P in primes]
            tagged = [(hecke_cc.embedding_character([a / n.sqrt()**(k0 - 1) for a, n in zip(e, norms)],
                                                    primes, chi_exps, units, level), e) for e in embs]
            # the order of hmf_hecke_cc: by c, then iota(a_P) at the Hecke primes, real then imaginary parts
            tagged.sort(key=lambda t: [t[0]] + [round(float(x), 10) for i in idx for x in (t[1][i].real(), t[1][i].imag())])
            jcount = {}
            for c, aps in tagged:
                j = jcount[c] = jcount.get(c, 0) + 1
                u = units[c - 1]
                chi = {P: (CF(exp(2 * CF(pi) * CF.gen() * u * r)) if r is not None else None)
                       for P, r in zip(primes, chi_exps)}
                aP = dict(zip(primes, aps))
                selfdual = all(abs(a.imag()) < TOL for a in aps) and d <= 2
                factors = euler_factors(K, primes_by_p, chi, aP, level, k0, max(rec["nmax"] + 1, EULER_BOUND))
                mus = []
                for k in sorted(weight):
                    mus += [(k - k0) / 2, (k - k0) / 2 + 1]
                header = "%d %d %s %d %d %s" % (2 * K.degree(), cond, (k0 - 1) / 2, 1 if selfdual else 0, len(mus),
                                               " ".join(str(m) for m in mus))
                stored = [(p, [[float(z.real()), float(z.imag())] for z in c]) for p, c in factors.items()
                          if p < EULER_BOUND and complete_primes(K, aP, p)]
                bad = [p for p in prime_range(EULER_BOUND) if (dF * rec["level_norm"]) % p == 0]
                elabel = "%s-%d.%d" % (g["label"], c, j)
                ckey = (g["char_orbit_label"], rec["level_label"], u)
                if ckey not in cc_cache:
                    cc_cache[ckey] = central_character(K, primes_by_p, dict(zip(primes, chi_exps)), u,
                                                       dF * rec["level_norm"])
                prelabel = "%d-%s-%s-%s" % (2 * K.degree(), power_label(cond), cc_cache[ckey], spectral_label(weight))
                if euler_only:
                    # only the stored Euler factors, for merge_euler_factors (no calculator run)
                    out.write(json.dumps({"label": elabel, "prelabel": prelabel,
                                          "euler_factors": [c for _, c in sorted(stored)],
                                          "euler_primes": [int(p) for p, _ in sorted(stored)]}) + "\n")
                    nrows += 1
                    continue
                res = run_driver(driver, header, {p: c for p, c in factors.items() if p <= rec["nmax"]}, workdir)
                row = {"label": elabel, "hecke_orbit_label": g["label"], "field_label": field, "prelabel": prelabel,
                       "degree": int(2 * K.degree()), "conductor": int(cond), "motivic_weight": int(k0 - 1),
                       "analytic_normalization": float(k0 - 1) / 2, "self_dual": bool(selfdual),
                       "nu_real_doubled": sorted(int(k - 1) for k in weight),
                       "euler_factors": [c for _, c in sorted(stored)],
                       "euler_primes": [int(p) for p, _ in sorted(stored)],
                       "bad_primes": [int(p) for p in bad], "nmax": res["nmax"], "rank": res.get("rank"),
                       "root_number": res.get("sign"), "leading_term": leading_term_str(res.get("leading_term"), selfdual),
                       "positive_zeros": res.get("zeros", [])[:NZEROS],
                       "dual_zeros": (res.get("dual_zeros") or [])[:NZEROS] or None,
                       "plot_delta": res.get("plot_delta"), "plot_values": [float(v) for v in res["plot_values"]] if res.get("plot_values") else None,
                       "errors": res.get("errors"), "warnings": res.get("warnings")}
                z1 = row["positive_zeros"][0] if row["positive_zeros"] else None
                row["lmfdb_label"] = None
                if z1 is not None:
                    for e in db.lfunc_lfunctions.search({"prelabel": prelabel}, ["label", "z1"]):
                        if abs(float(e["z1"]) - float(z1)) < 1e-12:
                            row["lmfdb_label"] = e["label"]
                            nexisting += 1
                out.write(json.dumps(row) + "\n")
                out.flush()
                nrows += 1
                print("%s: rank %s, sign %s, z1 %s, nmax %s%s" % (elabel, row["rank"], (row["root_number"] or [None])[0],
                      z1, row["nmax"], ", LMFDB " + row["lmfdb_label"] if row["lmfdb_label"] else ""))
    out.close()
    print("%s: %d L-functions, %d already in the LMFDB" % (field, nrows, nexisting))


if __name__ == "__main__":
    args = sys.argv[1:]
    outpath = "hmf_lfunctions.jsonl"
    if "--out" in args:
        i = args.index("--out")
        outpath = args[i + 1]
        del args[i:i + 2]
    euler_only = "--euler-only" in args
    if euler_only:
        args.remove("--euler-only")
    hecke_cc.SUFFIX = "_test"
    main(args[0], args[1], args[2], args[3:], outpath, euler_only)
