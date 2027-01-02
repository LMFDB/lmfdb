"""
L-functions of the primitive nontrivial Hecke characters of a real quadratic field (or any
totally real field), certified with the calculator of Platt and Costa
(github.com/edgarcosta/lfunctions) through scripts/hilbert_modular_forms/hmf_lfunc.cpp,
with zeros isolated to TARGET_PREC = 40 bits.

For a primitive character chi of F of conductor f (finite part) and signature (s_v), L(chi, s)
has degree [F:Q], conductor |d_F| N(f), Gamma factors Gamma_R(s + a_v) with a_v = 0 where
s_v = + and 1 where s_v = -, and motivic weight 0. Its Euler factor at p is
    prod_{P | p, P not dividing f} (1 - chi(P) T^{f(P|p)}).
Its central character is the primitive Dirichlet character psi with psi(p) = chi(p Z_F) eps_F(p),
eps_F the quadratic character of F/Q (the determinant of the induced representation).
An imprimitive character has the L-function of the primitive one inducing it, and the trivial
character gives the Dedekind zeta function, with its pole: neither gets a row.

The characters are recovered as in kernel_fields.py, and indexed as on the character pages
(lmfdb/characters/hecke.py, members): the character with index c of an orbit is the k-th power
of the orbit's representative.

Usage (from the root of an lmfdb checkout):
    sage -python scripts/hecke_characters/hecke_lfunctions.py <field label> <driver> <out.jsonl> [<suffix>] [--resume] [--only=<label>,...] [--max-t=<t>] [--prec=<bits>]
writes one row per character, keyed by the character label; with --resume, keeps the rows
already in <out.jsonl> and appends the others; --only computes just the characters named, and
--max-t sets the height to which zeros are sought (default 40), and --prec the bits to which
they are certified (default TARGET_PREC).
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sage.all import (QQ, ZZ, NumberField, PolynomialRing, ComplexField, pi, exp, prime_range,
                      kronecker_symbol, gcd, ceil, sqrt)
from lmfdb import db
from lmfdb.nfutils.psort import primes_iter, ideal_from_label, ideal_label
from lmfdb.characters.hecke import members
from hecke_chars import RayGroup

TARGET_PREC = 40     # bits to which each zero is certified
EULER_BOUND = 114    # Euler factors stored at p < EULER_BOUND, as in lfunc_lfunctions
NZEROS = 10
MAX_T, NPLOT = 40, 640
CF = ComplexField(300)


def power_label(n):
    """The conductor as in L-function labels: m^e as 'me<e>' for the largest e > 1."""
    n = ZZ(n)
    for e in range(n.nbits(), 1, -1):
        m = n.nth_root(e, truncate_mode=True)[0]
        if m > 1 and m**e == n:
            return "%se%d" % (m, e)
    return str(n)


def spectral_label(mus):
    """Gamma_R(s)Gamma_R(s+1) = Gamma_C(s) is written c0; otherwise r<a> with multiplicities."""
    from collections import Counter
    c = Counter(mus)
    parts = []
    while c[0] and c[1]:
        c[0] -= 1
        c[1] -= 1
        parts.append("c0")
    from collections import Counter as C2
    cc = C2(parts)
    out = ["c0" + ("e%d" % cc["c0"] if cc["c0"] > 1 else "")] if cc else []
    out += ["r%d" % a + ("e%d" % m if m > 1 else "") for a, m in sorted(c.items()) if m]
    return "-".join(out) + "-0"


def dirichlet_label(psi, modulus):
    """The Conrey label q.n of the primitive Dirichlet character with values psi (p -> QQ/ZZ)."""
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
            if c.is_primitive() and all(c.conreyangle(p) - c.conreyangle(p).floor() == v for p, v in psi.items()):
                found.append(n)
        if found:
            assert len(found) == 1, ("central character not determined", q, found)
            return "%d.%d" % (q, found[0])
    raise ValueError("no Dirichlet character of modulus %d with these values" % modulus)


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


def run_driver(driver, header, factors, workdir, max_t=MAX_T, prec=TARGET_PREC):
    lines = [header]
    for p in sorted(factors):
        c = factors[p]
        lines.append("%d %d %s" % (p, len(c) - 1, " ".join("%s %s" % (z.real().str(digits=80), z.imag().str(digits=80))
                                                          for z in c)))
    res = subprocess.run([driver, str(max_t), str(NPLOT), str(prec)], input="\n".join(lines) + "\n",
                         capture_output=True, text=True, cwd=workdir)
    if res.returncode != 0:
        raise RuntimeError("driver failed: %s %s" % (res.stdout[:500], res.stderr[:500]))
    out = json.loads(res.stdout)
    out["warnings"] = res.stderr.strip() or None
    return out


def main(field, driver, outpath, suffix="_test", resume=False, only=None, max_t=MAX_T, prec=TARGET_PREC):
    coeffs = db.nf_fields.lookup(field, projection="coeffs")
    K = NumberField(PolynomialRing(QQ, "x")([ZZ(c) for c in coeffs]), "w")
    n = K.degree()
    dF = ZZ(K.discriminant())
    bnf = K.pari_bnf()
    orbits = list(db["char_hecke_orbits" + suffix].search(
        {"field_label": field, "is_primitive": True, "order": {"$gt": 1}},
        ["label", "group_label", "modulus_label", "conductor_norm", "order", "signature",
         "rep_gen_values", "rep_prime_values"]))
    groups = {g["label"]: g for g in db["char_hecke_groups" + suffix].search({"field_label": field},
                                                                              ["label", "gens", "display_primes"])}
    by_modulus = {}
    for o in orbits:
        by_modulus.setdefault(o["modulus_label"], []).append(o)
    workdir = os.path.dirname(os.path.abspath(outpath))
    # resume: keep the rows already written and compute only the others
    done = set()
    if resume and os.path.exists(outpath):
        done = {json.loads(l)["label"] for l in open(outpath) if l.strip()}
    out = open(outpath, "a" if resume else "w")
    nrows = nexisting = 0
    for mlab, os_ in sorted(by_modulus.items(), key=lambda t: [int(x) for x in t[0].split(".")]):
        N = ideal_from_label(K, mlab)
        cond = abs(dF) * N.norm()
        # every prime above p <= B, generously past the calculator's nmax (checked below);
        # the small primes first, in label order, so that the stored generators are among them
        B = int(ceil(60 * sqrt(cond))) + 200
        small = []
        for P in primes_iter(K):
            if P.norm() > B:
                break
            small.append(P)
        primes = small + [P for p in prime_range(B + 1) for P, _ in K.ideal(p).factor() if P.norm() > B]
        G = RayGroup(K, bnf, field, N, primes)
        by_label = {ideal_label(P): v for P, v in zip(G.primes, G.dlog)}
        dlog = dict(zip(G.primes, G.dlog))
        chars = G.characters()
        for o in os_:
            d = o["order"]
            group = groups[o["group_label"]]
            gen_dlogs = [by_label[g] for g in group["gens"]]
            target = [QQ(e) / d for e in o["rep_gen_values"]]
            cands = [c for c in chars if G.order(c) == d and [G.value(c, v) for v in gen_dlogs] == target]
            assert len(cands) == 1, (o["label"], len(cands))
            rep = cands[0]
            for lab, e in zip(group["display_primes"], o["rep_prime_values"]):
                if e is not None:
                    assert G.value(rep, by_label[lab]) * d == e, (o["label"], lab)
            mus = sorted(0 if s > 0 else 1 for s in o["signature"])
            for c, (k, _, _) in enumerate(members(o), 1):
                label = "%s.%d" % (o["label"], c)
                if label in done or (only and label not in only):
                    continue
                val = {P: (k * G.value(rep, v)) - ((k * G.value(rep, v)).floor()) for P, v in dlog.items()}
                factors = {}
                for p in prime_range(B + 1):
                    poly = [CF(1)]
                    for P, _ in K.ideal(p).factor():
                        if P.divides(N):
                            continue
                        f = P.residue_class_degree()
                        chiP = CF(exp(2 * CF(pi) * CF.gen() * val[P]))
                        new = [CF(0)] * (len(poly) + f)
                        for i, a in enumerate(poly):
                            new[i] += a
                            new[i + f] -= a * chiP
                        poly = new
                    factors[p] = poly
                # central character: chi(p Z_F) eps_F(p) at p not dividing the conductor
                psi = {}
                for p in prime_range(2, 400):
                    if cond % p == 0:
                        continue
                    r = sum(e * val[P] for P, e in K.ideal(p).factor()) + (QQ(1) / 2 if kronecker_symbol(dF, p) == -1 else 0)
                    psi[p] = r - r.floor()
                cc = dirichlet_label(psi, cond)
                # self-dual after induction to Q: L(chi, s) is self-dual exactly when its Dirichlet
                # coefficients are real, i.e. when its Euler factors are.  This is not the same as
                # chi^2 = 1: e.g. the quartic characters of 2.2.5.1-441.1-f, with chi^sigma = chi^-1
                # for the nontrivial automorphism sigma of F, have real Euler factors
                eps = CF(2) ** -200
                selfdual = all(abs(c.imag()) < eps for poly in factors.values() for c in poly)
                assert selfdual or d > 2, label
                prelabel = "%d-%s-%s-%s" % (n, power_label(cond), cc, spectral_label(mus))
                header = "%d %d 0 %d %d %s" % (n, cond, 1 if selfdual else 0, len(mus), " ".join(str(m) for m in mus))
                res = run_driver(driver, header, factors, workdir, max_t, prec)
                if res["nmax"] > B:
                    raise RuntimeError("%s: nmax %d beyond the primes supplied (%d)" % (label, res["nmax"], B))
                stored = sorted((p, [[float(z.real()), float(z.imag())] for z in c]) for p, c in factors.items()
                                if p < EULER_BOUND)
                row = {"label": label, "orbit_label": o["label"], "field_label": field, "prelabel": prelabel,
                       "degree": int(n), "conductor": int(cond), "motivic_weight": 0, "analytic_normalization": 0.0,
                       "self_dual": bool(selfdual), "mu_real": [int(m) for m in mus], "central_character": cc,
                       "euler_factors": [c for _, c in stored], "euler_primes": [int(p) for p, _ in stored],
                       "bad_primes": [int(p) for p in prime_range(EULER_BOUND) if cond % p == 0],
                       "nmax": res["nmax"], "target_prec": res.get("target_prec"), "rank": res.get("rank"),
                       "root_number": res.get("sign"), "leading_term": leading_term_str(res.get("leading_term"), selfdual),
                       "positive_zeros": res.get("zeros", [])[:NZEROS],
                       "dual_zeros": (res.get("dual_zeros") or [])[:NZEROS] or None,
                       "plot_delta": res.get("plot_delta"),
                       "plot_values": [float(v) for v in res["plot_values"]] if res.get("plot_values") else None,
                       "errors": res.get("errors"), "warnings": res.get("warnings")}
                z1 = row["positive_zeros"][0] if row["positive_zeros"] else None
                row["lmfdb_label"] = None
                if z1 is not None:
                    for e in db.lfunc_lfunctions.search({"prelabel": prelabel}, ["label", "z1"]):
                        if abs(float(e["z1"]) - float(z1)) < 1e-9:
                            row["lmfdb_label"] = e["label"]
                            nexisting += 1
                out.write(json.dumps(row) + "\n")
                out.flush()
                nrows += 1
                print("%s: cond %d, rank %s, sign %s, z1 %s, errors %s%s" % (label, cond, row["rank"],
                      (row["root_number"] or [None])[0], z1, row["errors"],
                      ", LMFDB " + row["lmfdb_label"] if row["lmfdb_label"] else ""), flush=True)
    out.close()
    print("%s: %d L-functions, %d already in the LMFDB" % (field, nrows, nexisting))


if __name__ == "__main__":
    args = sys.argv[1:]
    opts = dict(a[2:].split("=", 1) if "=" in a else (a[2:], True) for a in args if a.startswith("--"))
    args = [a for a in args if not a.startswith("--")]
    main(*args, resume=bool(opts.get("resume")),
         only=set(opts["only"].split(",")) if "only" in opts else None,
         max_t=int(opts.get("max-t", MAX_T)), prec=int(opts.get("prec", TARGET_PREC)))
