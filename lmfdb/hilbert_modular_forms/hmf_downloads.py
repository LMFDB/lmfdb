# Downloads for the Hilbert newform pages (proof of concept): the newform's data as
# Magma or Sage code.  The Magma code follows the downloads of the older Hilbert
# pages (hilbert_modular_form.py): it loads the field, the level, the primes and the
# eigenvalues, and has a function that recomputes the newform.

from lmfdb import db
from lmfdb.nfutils.psort import ideal_from_label, primes_iter
from lmfdb.number_fields.web_number_field import WebNumberField


def _field(field_label):
    F = WebNumberField(field_label)
    return F, F.K()


def _gens(I):
    return "[%s]" % ", ".join(str(list(g)) for g in I.gens_reduced())


def _orbit_values(orbit_label):
    """Order and exponents (chi(p) = exp(2 pi i a/order), None at bad primes) of the
    representative of a Hecke character orbit, at the first primes."""
    o = db.char_hecke_orbits_test.lookup(orbit_label, ["order", "rep_prime_values"])
    return o["order"], o["rep_prime_values"]


def _magma_char(name, orbit_label, modulus_var, n):
    order, vals = _orbit_values(orbit_label)
    if order == 1:
        return "%s := HeckeCharacterGroup(%s, [1..%d])!1;\n" % (name, modulus_var, n)
    exps = "[%s]" % ", ".join("-1" if v is None else str(v) for v in vals)
    return ("// the representative of the character orbit %s, picked out by its values at the first primes\n"
            "%sExps := %s;\n"
            "%s := [c : c in Elements(HeckeCharacterGroup(%s, [1..%d])) | Order(c) eq %d and\n"
            "  forall{i : i in [1..#%sExps] | %sExps[i] lt 0 or CyclotomicField(%d)!c(primes[i]) eq CyclotomicField(%d).1^%sExps[i]}][1];\n"
            % (orbit_label, name, exps, name, modulus_var, n, order, name, name, order, order, name))


def _elt(coeffs, var):
    return "%s![%s]" % (var, ", ".join(str(c) for c in coeffs))


def newform_magma(f, h):
    F, K = _field(f["field_label"])
    n = F.degree()
    it = primes_iter(K)
    nprimes = len(h["hecke_primes"])
    primes = [next(it) for _ in range(nprimes)]
    N = ideal_from_label(K, f["level_label"])
    cusp = f.get("is_cuspidal", True)
    out = ["/*",
           "  This code can be loaded, or copied and pasted, into Magma.",
           "  It defines the field, the level, the character and the Hecke eigenvalues of the",
           "  Hilbert %s %s," % ("newform" if cusp else "Eisenstein newform", f["label"]),
           "  with eigenvalues and Atkin-Lehner eigenvalues indexed by prime ideals.",
           "  The eigenvalues are given for one form in the Galois orbit, in the field K."]
    if cusp:
        out += ["  At the bottom, make_newform() recomputes the newform from the space of cusp forms",
                "  and checks it against these eigenvalues; this can take a while.  It needs the",
                "  hilbertmodularforms package (github.com/edgarcosta/hilbertmodularforms) attached,",
                "  for HilbertCuspForms with a character: AttachSpec(\"spec\") from its folder."]
    out += ["*/", "",
            "P<x> := PolynomialRing(Rationals());",
            "F<w> := NumberField(P!%s);" % F.coeffs(),
            "ZF := Integers(F);",
            "NN := ideal<ZF | %s>;" % ", ".join("F!%s" % list(g) for g in N.gens_reduced()),
            "k := %s;" % f["weight"], "",
            "primesArray := [\n%s];" % ",\n".join(_gens(P) for P in primes),
            "primes := [ideal<ZF | {F!x : x in I}> : I in primesArray];", ""]
    pol = h["field_poly"]
    if len(pol) > 2:
        out += ["K<beta> := NumberField(P!%s);" % pol]
    else:
        out += ["K := Rationals();"]
    out += ["heckeEigenvaluesArray := [%s];" % ", ".join(_elt(e, "K") for e in h["eigenvalues"]),
            "heckeEigenvalues := AssociativeArray();",
            "for i := 1 to #heckeEigenvaluesArray do heckeEigenvalues[primes[i]] := heckeEigenvaluesArray[i]; end for;", ""]
    out += ["ALEigenvalues := AssociativeArray();"]
    for plab, e in h.get("al_eigenvalues") or []:
        out += ["ALEigenvalues[ideal<ZF | %s>] := %s;" % (", ".join("F!%s" % list(g) for g in ideal_from_label(K, plab).gens_reduced()),
                                                          _elt(e, "K"))]
    out += [""]
    out += [_magma_char("chi", f["char_orbit_label"], "NN", n)]
    if not cusp:
        out += ["// E_k(eta, psi), with eta and psi primitive: a_p = eta(p) + psi(p) Nm(p)^(k-1)"]
        for name, lab in [("eta", f["eis_eta_orbit"]), ("psi", f["eis_psi_orbit"])]:
            mod = lab.split("-")[1]
            M = ideal_from_label(K, mod)
            out += ["%sModulus := ideal<ZF | %s>;" % (name, ", ".join("F!%s" % list(g) for g in M.gens_reduced()))]
        # eta is the representative of its orbit; psi is not picked independently, since only
        # some members of its orbit pair with that eta (e.g. for 2.2.40.1-9.1-2.2-E-a-a, eta and
        # psi are inverse quartic characters), but matched with eta against the eigenvalues
        out += [_magma_char("eta", f["eis_eta_orbit"], "etaModulus", n),
                "// psi: the character of modulus psiModulus (its conductor) with eta(p) + psi(p) Nm(p)^(k-1)",
                "// equal to the eigenvalues at the primes not dividing NN, under an embedding of K;",
                "// chi is then eta psi",
                "psiOrder := %d;" % _orbit_values(f["eis_psi_orbit"])[0],
                "L := CyclotomicField(LCM([Order(eta), psiOrder, 2]));",
                "good := [P : P in primes | Valuation(NN, P) eq 0];",
                "embs := Type(K) eq FldRat select [Coercion(K, L)] else [hom<K -> L | r[1]> : r in Roots(DefiningPolynomial(K), L)];",
                "pairs := [<c, e> : c in Elements(HeckeCharacterGroup(psiModulus, [1..%d])), e in embs |" % n,
                "  Order(c) eq psiOrder and",
                "  forall{P : P in good | e(heckeEigenvalues[P]) eq L!eta(P) + L!c(P) * Norm(P)^(k[1] - 1)}];",
                "assert #pairs eq 1;",
                "psi := pairs[1][1];",
                "GN := HeckeCharacterGroup(NN, [1..%d]);" % n,
                "chi := Extend(eta, GN) * Extend(psi, GN);"]
        out += ["// With the hilbertmodularforms package (github.com/edgarcosta/hilbertmodularforms):",
                "// M := GradedRingOfHMFs(F, 100); E := EisensteinSeries(HMFSpace(M, NN, k, chi), eta, psi);"]
        return "\n".join(out) + "\n"
    out += ["function make_newform()",
            "  // the newform with these eigenvalues, up to Galois conjugation, and an embedding of K",
            "  // into the absolute field of its eigenvalues",
            "  S := NewSubspace(HilbertCuspForms(F, NN, chi, k));",
            "  for U in NewformDecomposition(S) do",
            "    f := Eigenform(U);",
            "    L := HeckeEigenvalueField(U);",
            "    La := Type(L) eq FldRat select L else AbsoluteField(L);",
            "    if Degree(La) ne Degree(K) then continue; end if;",
            "    isos := Type(K) eq FldRat select [Coercion(K, La)] else [hom<K -> La | r[1]> : r in Roots(DefiningPolynomial(K), La)];",
            "    for iso in isos do",
            "      if forall{P : P in primes | La!HeckeEigenvalue(f, P) eq iso(heckeEigenvalues[P])} then",
            "        return f, iso;",
            "      end if;",
            "    end for;",
            "  end for;",
            "  error \"no newform with these eigenvalues\";",
            "end function;",
            "// f, iso := make_newform();"]
    return "\n".join(out) + "\n"


def newform_sage(f, h):
    F, K = _field(f["field_label"])
    it = primes_iter(K)
    primes = [next(it) for _ in range(len(h["hecke_primes"]))]
    N = ideal_from_label(K, f["level_label"])
    pol = h["field_poly"]
    out = ["# Hilbert %s %s, for Sage." % ("newform" if f.get("is_cuspidal", True) else "Eisenstein newform", f["label"]),
           "# Hecke eigenvalues and Atkin-Lehner eigenvalues of one form in the Galois orbit, in the field K.",
           "P.<x> = PolynomialRing(QQ)",
           "F.<w> = NumberField(P(%s))" % F.coeffs(),
           "ZF = F.ring_of_integers()",
           "NN = ZF.ideal(%s)" % ", ".join("F(%s)" % list(g) for g in N.gens_reduced()),
           "weight = %s" % f["weight"],
           "primes_array = [\n%s]" % ",\n".join(_gens(P) for P in primes),
           "primes = [ZF.ideal([F(x) for x in I]) for I in primes_array]",
           ("K.<beta> = NumberField(P(%s))" % pol) if len(pol) > 2 else "K = QQ",
           "hecke_eigenvalues_array = [%s]" % ", ".join("K(%s)" % list(e) if len(pol) > 2 else str(e[0]) for e in h["eigenvalues"]),
           "hecke_eigenvalues = dict(zip(primes, hecke_eigenvalues_array))",
           "AL_eigenvalues = {}"]
    for plab, e in h.get("al_eigenvalues") or []:
        out.append("AL_eigenvalues[ZF.ideal(%s)] = %s" % (", ".join("F(%s)" % list(g) for g in ideal_from_label(K, plab).gens_reduced()),
                                                          "K(%s)" % list(e) if len(pol) > 2 else e[0]))
    return "\n".join(out) + "\n"
