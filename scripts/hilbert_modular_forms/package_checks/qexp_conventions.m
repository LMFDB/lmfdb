// Check that the hilbertmodularforms package's q-expansions over Q(sqrt5)
// follow the conventions in the LMFDB design document (section q-expansions):
//
//  (A) the coefficient at an ideal nn is stored at nu, the generator of
//      nn * diff^-1 with eps^-1 < nu_1/nu_2 <= eps, where eps > 1 is the
//      totally positive fundamental unit at the first real place;
//  (B) a(nu) / a(nu_(1)) = a_nn * nu^((k-k0)/2) / nu_(1)^((k-k0)/2), k0 = max k_i,
//      against Magma's Hecke eigenvalues at primes not dividing the level
//      (the opposite exponent is also tried, and must fail in non-parallel weight).
//
// Run from the root of a hilbertmodularforms checkout:  magma -b <this file>
// Expected (package master 6ced7b2): (A) 0 failures; (B) all primes match.

_ := eval (Read("config.m") cat "return true;");
P<x> := PolynomialRing(Rationals()); F<w> := NumberField(x^2-x-1); ZF := Integers(F);
PREC := 80;
M := GradedRingOfHMFs(F, PREC);
pl := RealPlaces(F);
eps := F!(w^2);
if Evaluate(eps, pl[1]) lt 1 then eps := 1/eps; end if;
dinv := Different(ZF)^-1;
lam := func<nu | Log(Evaluate(nu, pl[1]) / Evaluate(nu, pl[2])) / (2 * Log(Evaluate(eps, pl[1])))>;
bylabel := func<s | [I : I in IdealsUpTo(StringToInteger(Split(s, ".")[1]), F) | LMFDBLabel(I) eq s][1]>;

// (A), over all ideals up to PREC
badA := [LMFDBLabel(I) : I in IdealsUpTo(PREC, F) |
         not (nu*ZF eq I*dinv and IsTotallyPositive(nu) and lam(nu) gt -1/2 + 10^-8 and lam(nu) le 1/2 + 10^-8)
         where nu := IdealToRep(M, I)];
printf "(A) fundamental-domain rule fails at %o of %o ideals %o\n", #badA, #IdealsUpTo(PREC, F), badA;

procedure check(N, k)
  f := NewCuspForms(HMFSpace(M, N, k) : GaloisDescent := false)[1];
  g := Eigenform(NewformDecomposition(NewSubspace(HilbertCuspForms(F, N, k)))[1]);
  k0 := Max(k);
  one := IdealToRep(M, 1*ZF); a1 := Coefficient(f, 1*ZF, one);
  ps := [p : p in PrimesUpTo(PREC, F) | Norm(p + N) eq 1];
  ok := [0, 0];
  for p in ps do
    nu := IdealToRep(M, p);
    a := Coefficient(f, 1*ZF, nu) / a1;
    for i->e in [[(ki - k0) div 2 : ki in k], [(k0 - ki) div 2 : ki in k]] do
      fac := &*[Evaluate(nu, pl[j])^e[j] / Evaluate(one, pl[j])^e[j] : j in [1..2]];
      if exists{<s, t> : s in Conjugates(a), t in Conjugates(HeckeEigenvalue(g, p)) | Abs(s - t*fac) lt 10^-6 * (1 + Abs(t*fac))} then
        ok[i] +:= 1;
      end if;
    end for;
  end for;
  printf "(B) level %o, weight %o: nu^((k-k0)/2) matches at %o of %o primes; nu^((k0-k)/2) at %o\n",
    LMFDBLabel(N), k, ok[1], #ps, ok[2];
end procedure;

check(bylabel("31.1"), [2,2]);
check(bylabel("11.1"), [2,4]);
check(bylabel("11.1"), [4,2]);
quit;
