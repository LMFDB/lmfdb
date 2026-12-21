// Check that the package's q-expansions in a space with nebentypus chi of order 3
// are modular forms of character chi, by products with Eisenstein series
// (whose coefficients come from an explicit formula):
//   f^3 in M_(6,6)(N) and f * E(chi^-1) in M_(4,4)(N), both of trivial character,
// over Q(sqrt5), level (7), weight (2,2), chi cubic of conductor (7).
// Also extends Magma's eigenvalues for HilbertCuspForms(F, N, chi, k) both as a
// chi-form and as a chi^-1-form, to see which character they belong to.
// Controls: E(chi) * E(chi^-1) and a quadratic character (level 9.1).
//
// Run from the root of a hilbertmodularforms checkout:  magma -b <this file>
// Expected:
//   #606 branch (74036f6): controls true; package f: false; eigenvalues are a chi^-1-form.
//   with the conjugate-convention fix: everything true, and the eigenvalues are a chi-form.
//   master without #606: the chi spaces have dimension 0.

_ := eval (Read("config.m") cat "return true;");
P<x> := PolynomialRing(Rationals()); F<w> := NumberField(x^2-x-1); ZF := Integers(F);
M := GradedRingOfHMFs(F, 60);
bylabel := func<s | [I : I in IdealsUpTo(StringToInteger(Split(s, ".")[1]), F) | LMFDBLabel(I) eq s][1]>;

// is g, whatever space it is filed under, in the span of the basis T of Mk?
function inspan(g, Mk, T)
  K := Parent(Coefficients(g)[1*ZF][IdealToRep(M, 1*ZF)]);
  h := HMF(Mk, Coefficients(g) : coeff_ring := K);
  return #T + 1 - #LinearDependence(T cat [h]) eq #T - #LinearDependence(T);
end function;

// control: quadratic character
N := bylabel("9.1");
chi := [c : c in Elements(HeckeCharacterGroup(N, [1,2])) | Order(c) eq 2 and IsCompatibleWeight(c, [3,3])][1];
M44 := HMFSpace(M, N, [4,4]); T4 := Basis(M44);
printf "control, quadratic chi at 9.1: (3,3) cusp form * (1,1) Eisenstein series modular: %o\n",
  [inspan(f*e, M44, T4) : f in CuspFormBasis(HMFSpace(M, N, [3,3], chi)), e in EisensteinBasis(HMFSpace(M, N, [1,1], chi))];

N := 7*ZF;
M44 := HMFSpace(M, N, [4,4]); T4 := Basis(M44);
M66 := HMFSpace(M, N, [6,6]); T6 := Basis(M66);
for chi in [c : c in Elements(HeckeCharacterGroup(N, [1,2])) | Order(c) eq 3] do
  S := CuspFormBasis(HMFSpace(M, N, [2,2], chi));
  Em := EisensteinBasis(HMFSpace(M, N, [2,2], chi^-1));
  Ep := EisensteinBasis(HMFSpace(M, N, [2,2], chi));
  printf "\ncubic chi at (7), chi(11.1) = %o: dim S_(2,2)(chi) = %o\n", chi(bylabel("11.1")), #S;
  printf "  control E(chi)*E(chi^-1) modular: %o\n", [inspan(e*e2, M44, T4) : e in Ep, e2 in Em];
  printf "  package f: f^3 modular %o, f*E(chi^-1) modular %o\n",
    [inspan(f*f*f, M66, T6) : f in S], [inspan(f*e, M44, T4) : f in S, e in Em];
  if #S eq 0 then continue; end if;
  g := Eigenform(NewformDecomposition(NewSubspace(HilbertCuspForms(F, N, chi, [2,2])))[1]);
  K := Parent(HeckeEigenvalue(g, 2*ZF));
  coeffs := AssociativeArray();
  for p in PrimeIdeals(M) do coeffs[p] := HeckeEigenvalue(g, p); end for;
  for psi in [chi, chi^-1] do
    h := CuspEigenformFromCoeffsAtPrimes(HMFSpace(M, N, [2,2], psi), coeffs : coeff_ring := K);
    printf "  eigenvalues extended as a %o-form: h^3 modular %o, h*E(%o) modular %o\n",
      psi eq chi select "chi" else "chi^-1", inspan(h*h*h, M66, T6), psi eq chi select "chi^-1" else "chi",
      [inspan(h*e, M44, T4) : e in EisensteinBasis(HMFSpace(M, N, [2,2], psi^-1))];
  end for;
end for;
quit;
