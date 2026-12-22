// Numerical check of the constant terms of Hilbert Eisenstein newforms at all cusps
// (Dasgupta-Kakde, On constant terms of Eisenstein series, arXiv:2010.00650, Theorem 4.5),
// as eis_constant_terms.m uses them for the LMFDB.
//
// For each Eisenstein newform E_k(eta, psi) of the given level and weight with character of
// order at most 2 (maxorder:=d for more), and for two cusps alpha/gamma in every stratum gcd(c_A, N) = mm, it
// compares DK's formula with the constant term of F_bb |_k A, A = (alpha, -1/gamma; gamma, 0),
// computed from the q-expansion at infinity by averaging over translations.
//
// Run from the root of a hilbertmodularforms checkout:
//     magma -b fpol:="x^2-x-1" lev:="25.1" k:=2 [comp:=2] [maxorder:=3] <this file>
// comp picks the narrow class component (default 1).  Expected: every "diff" below 1e-16.
// Checked (2026-12-22): Q(sqrt5) 5.1 k=3, 25.1 k=2 (all strata), 45.1 k=2,4 (stratum 1.1);
// Q(sqrt3) 16.1 k=2 on both components; Q(sqrt10) 9.1 k=2 (quartic characters) on both components.

AttachSpec("spec");

// Conventions (those of the hilbertmodularforms package, which match DK with t_lambda = bbp):
//   component bb (a narrow class rep), bbp = bb * Different^-1 = DK's t_lambda, so t_lambda*dd = bb;
//   F_bb(z) = c0[bb] + sum_{nu in bbp, nu >> 0} c(nu bbp^-1) e(Tr(nu z)),
//   c(mm) = sum_{rr | mm} eta(mm/rr) psi(rr) Nm(rr)^(k-1);
//   invariant under Gamma_{1,bb}(N) = {(a b; c d) : a,d in O, b in bb^-1, c in bb N, d = 1 mod N, det 1}.
//   DK normalise f_lambda = Nm(t_lambda)^(k/2) F_bb; their normalised constant term at a cusp
//   (A, lambda) is c_A(0) = lim (F_bb |_k A) * Nm(b_A)^(-k) * Nm(det A)^k, b_A = alpha O + gamma bb^-1.

PREC := 40;
RR := RealField(PREC);
CC<I> := ComplexField(PREC);
PI := Pi(RR);

function Emb(x)
  F := Parent(x);
  return [RR!Real(Evaluate(x, v : Precision := PREC)) : v in InfinitePlaces(F)];
end function;

function SgnQ(x, q)
  e := Emb(x);
  return &*[Integers() | (q[j] eq 1 and e[j] lt 0) select -1 else 1 : j in [1..#q]];
end function;

// complex value of a character whose target ring is CyclotomicField(m), m = CYC
CYC := 1;
function CEmb(v)
  if v eq 0 then return CC!0; end if;
  if Type(v) in {RngIntElt, FldRatElt} or Degree(Parent(v)) eq 1 then return CC!(RR!Rationals()!v); end if;
  s := Eltseq(v);
  z := Exp(2*PI*I/CyclotomicOrder(Parent(v)));
  return &+[CC | (RR!s[i])*z^(i-1) : i in [1..#s]];
end function;

function CVal(chi, J)  // J an integral ideal
  return CEmb(chi(J));
end function;

// sign vector q of chi: chi((x)) = sgn(x)^q for x = 1 mod the finite modulus
function Sig(chi)
  B := Modulus(chi);
  ZF := Order(B); F := NumberField(ZF); n := Degree(F);
  g := Basis(B);
  q := [];
  for v in [1..n] do
    found := false;
    for s in [1..40] do
      for a in [-s..s], b in [-s..s] do
        x := F!(1 + a*g[1] + b*g[2]);
        if x eq 0 then continue; end if;
        e := Emb(x);
        if &and[(j eq v) select e[j] lt 0 else e[j] gt 0 : j in [1..n]] then
          val := chi(ZF!!(x*ZF)); found := true; break;
        end if;
      end for;
      if found then break; end if;
    end for;
    assert found;
    Append(~q, val eq 1 select 0 else 1);
  end for;
  return q;
end function;

// Gauss sum (DK Def 4.1) of a primitive chi of conductor B = Modulus(chi), sign vector q
function Gauss(chi, q)
  B := Modulus(chi);
  ZF := Order(B); F := NumberField(ZF);
  D := Different(ZF);
  J := B^-1 * D^-1;
  gJ := Basis(J);
  t := 0; C := 0;
  for s in [1..40] do
    for a in [-s..s], b in [-s..s] do
      tt := F!(a*gJ[1] + b*gJ[2]);
      if tt eq 0 then continue; end if;
      CC0 := ZF!!(tt*B*D);
      if CC0 + B eq 1*ZF then t := tt; C := CC0; break; end if;
    end for;
    if t ne 0 then break; end if;
  end for;
  assert t ne 0;
  if Norm(B) eq 1 then
    return SgnQ(t, q) * CVal(chi, C);
  end if;
  m := Minimum(B);
  w := Basis(ZF);
  tot := CC!0;
  for a in [0..m-1], b in [0..m-1] do
    r := ZF!(a*w[1] + b*w[2]);
    if r*ZF + B ne 1*ZF then continue; end if;
    x := t*(F!r);
    tot +:= SgnQ(x, q) * CVal(chi, r*C) * Exp(2*PI*I*(RR!Trace(x)));
  end for;
  return tot / (m^2 div Norm(B));
end function;

// q-expansion coefficient, cached by the ideal; a is multiplicative
procedure Coef(~cache, eta, psi, k, mm, ~c)
  if IsDefined(cache, mm) then c := cache[mm]; return; end if;
  c := CC!1;
  for pe in Factorization(mm) do
    P, e := Explode(pe);
    ev := CVal(eta, P); pv := CVal(psi, P) * (RR!Norm(P))^(k-1);
    c *:= &+[CC | (e - i eq 0 select 1 else ev^(e-i)) * (i eq 0 select 1 else pv^i) : i in [0..e]];
  end for;
  cache[mm] := c;
end procedure;

// S_bb(z) = sum_{nu in bbp >> 0} c(nu bbp^-1) e(Tr nu z), truncated at sum_j nu_j Im z_j <= CUT
CUT := 8;
procedure SEval(~cache, eta, psi, k, bbp, z, ~val)
  ZF := Order(bbp); F := NumberField(ZF);
  g := Basis(bbp);
  E := Matrix(RR, [Emb(F!g[1]), Emb(F!g[2])]);  // rows: embeddings of g1, g2
  Ei := E^-1;
  ys := [Im(z[1]), Im(z[2])];
  X := [CUT/ys[1], CUT/ys[2]];
  corners := [[0,0],[X[1],0],[0,X[2]],[X[1],X[2]]];
  // nu = m1 g1 + m2 g2, (nu_1, nu_2) = (m1, m2) E, so (m1, m2) = (nu_1, nu_2) Ei
  ms := [Vector(RR, c)*Ei : c in corners];
  lo1 := Floor(Min([v[1] : v in ms])); hi1 := Ceiling(Max([v[1] : v in ms]));
  lo2 := Floor(Min([v[2] : v in ms])); hi2 := Ceiling(Max([v[2] : v in ms]));
  val := CC!0;
  bbpinv := bbp^-1;
  for m1 in [lo1..hi1] do
    for m2 in [lo2..hi2] do
      e1 := m1*E[1,1] + m2*E[2,1]; e2 := m1*E[1,2] + m2*E[2,2];
      if e1 le 0 or e2 le 0 or e1*ys[1] + e2*ys[2] gt CUT then continue; end if;
      nu := F!(m1*g[1] + m2*g[2]);
      mm := ZF!!(nu*bbpinv);
      Coef(~cache, eta, psi, k, mm, ~c);
      val +:= c * Exp(2*PI*I*(e1*z[1] + e2*z[2]));
    end for;
  end for;
end procedure;

// L(chi, 1-k) for a primitive chi, as a complex number in the standard embedding
function LVal(M, k, chi)
  return CEmb(LValue_Recognized(M, k, chi));
end function;

// primitive character inducing chi, with target CyclotomicField(CYC)
function Prim(chi)
  p := AssociatedPrimitiveCharacter(chi);
  m := LCM(Order(p), 2);
  SetTargetRing(~p, RootOfUnity(m, CyclotomicField(m)));
  return p;
end function;

// DK Theorem 4.5 (k >= 2) for the newform E_k(eta, psi): cond eta * cond psi = N, both primitive.
// Returns the normalised constant term at the cusp (A, lambda), A = (alpha *; gamma *),
// t_lambda dd = bb.
function DKConstant(M, k, eta, psi, N, bb, alpha, gamma)
  ZF := Order(N); F := NumberField(ZF); n := Degree(F);
  aa := Modulus(eta); b := Modulus(psi);
  q1 := Sig(eta); q2 := Sig(psi);
  chi := Prim(eta*psi^-1); f := Modulus(chi);
  bA := alpha*ZF + gamma*bb^-1;
  if gamma eq 0 then
    // cusp infinity: c_A = 0 unless aa = 1; eta^-1(t_lambda dd b_A b) read off the page
    return "gamma=0";
  end if;
  aA := ZF!!(alpha*bA^-1);
  cA := ZF!!(gamma*(bb*bA)^-1);
  if not IsIntegral(cA*b^-1) then return CC!0; end if;   // delta_{infty,A}(b)
  qinv := [x : x in q2];  // sign of psi^-1 equals that of psi
  tau := Gauss(chi, Sig(chi)) / Gauss(Prim(psi^-1), q2);
  P := tau / 2^n * (RR!(Norm(b)/Norm(f)))^k * SgnQ(-gamma, q1) * SgnQ(alpha, q2)
       * CVal(eta, ZF!!(cA*b^-1)) * CVal(psi^-1, aA) * LVal(M, k, Prim(chi^-1));
  for pq in Factorization(N) do
    Q := pq[1];
    if IsIntegral(f*Q^-1) then continue; end if;
    P *:= 1 - CVal(chi, Q) * (RR!Norm(Q))^(-k);
  end for;
  return P;
end function;

R<x> := PolynomialRing(Rationals());
F := NumberField(eval fpol);
ZF := Integers(F);
k := StringToInteger(k);
comp := assigned comp select StringToInteger(comp) else 1;
N := [I : I in IdealsUpTo(StringToInteger(Split(lev, ".")[1]), F) | LMFDBLabel(I) eq lev][1];
M := GradedRingOfHMFs(F, 10);
H := HeckeCharacterGroup(N, [1, 2]);
DD := Different(ZF);
bb := NarrowClassGroupReps(M)[comp];
bbp := bb*DD^-1;
Meet := func<I, J | (I^-1 + J^-1)^-1>;

function Reduce2(l1, l2)   // Gauss reduction of a rank 2 lattice in the embedding norm
  nrm := func<u | &+[t^2 : t in Emb(u)]>;
  while true do
    if nrm(l2) lt nrm(l1) then l1, l2 := Explode([l2, l1]); end if;
    e1 := Emb(l1); e2 := Emb(l2);
    ip := e1[1]*e2[1] + e1[2]*e2[2];
    if 2*Abs(ip) le nrm(l1) then break; end if;
    l2 := l2 - Round(ip / nrm(l1))*l1;
  end while;
  return l1, l2;
end function;

// cusps: for each divisor mm of N, two gammas in bb*mm with (gamma bb^-1, N) = mm, and two alphas
cusps := [];
gb := Basis(bb);
for mm in Divisors(N) do
  g := Basis(bb*mm);
  cands := [F!(a*g[1] + b*g[2]) : a in [-5..5], b in [-5..5] | a ne 0 or b ne 0];
  bal := func<u | Max([Abs(t) : t in Emb(u)])>;
  Sort(~cands, func<u, v | Abs(Norm(u)) ne Abs(Norm(v)) select Sign(Abs(Norm(u)) - Abs(Norm(v))) else Sign(bal(u) - bal(v))>);
  got := 0;
  for gam in cands do
    cA := ZF!!(gam*bb^-1);
    if cA + N ne mm then continue; end if;
    nal := 0;
    for al in [F!(a + b*ZF.2) : a in [-4..4], b in [-2..2] | a ne 0 or b ne 0] do
      if al*ZF + gam*bb^-1 ne 1*ZF then continue; end if;
      Append(~cusps, <mm, al, gam>); nal +:= 1;
      if nal eq 2 then break; end if;
    end for;
    got +:= 1;
    if got eq 2 then break; end if;
  end for;
end for;

maxorder := assigned maxorder select StringToInteger(maxorder) else 2;
for chi0 in Elements(H) do
  if Order(chi0) gt maxorder or not IsCompatibleWeight(chi0, [k, k]) then continue; end if;
  Mk := HMFSpace(M, N, [k, k], chi0);
  for pr in EisensteinAdmissibleCharacterPairs(Mk) do
    eta, psi := Explode(pr);
    CYC := LCM([Order(eta), Order(psi), 2]);
    SetTargetRing(~eta, RootOfUnity(CYC, CyclotomicField(CYC)));
    SetTargetRing(~psi, RootOfUnity(CYC, CyclotomicField(CYC)));
    printf "N=%o k=%o component %o, eta: cond %o sig %o, psi: cond %o sig %o\n", lev, k, LMFDBLabel(bb),
      LMFDBLabel(Modulus(eta)), Sig(eta), LMFDBLabel(Modulus(psi)), Sig(psi);
    c0 := Norm(Modulus(eta)) eq 1 select LVal(M, k, Prim(psi*eta^-1)) / 4 * CVal(eta, DD) / CVal(eta, bb) else CC!0;
    cache := AssociativeArray();
    for cu in cusps do
      mm, al, gam := Explode(cu);
      t0 := Cputime();
      Lam := Meet(Meet((al*gam)^-1*N, al^-2*bb^-1), gam^-2*bb*N);
      l1, l2 := Reduce2(F!Basis(Lam)[1], F!Basis(Lam)[2]);
      Ldual := Lam^-1*DD^-1;
      s := Max(Emb(l1) cat Emb(l2) cat [-t : t in Emb(l1) cat Emb(l2)]);
      Y := s;
      MM := Ceiling(40 / (4*PI*Y*Sqrt(RR!Norm(Ldual))));
      ae := Emb(al); gE := Emb(gam);
      tot := CC!0; npts := 0;
      for i1 in [-(MM div 2)..MM - 1 - (MM div 2)], i2 in [-(MM div 2)..MM - 1 - (MM div 2)] do
        xe := [(i1*Emb(l1)[j] + i2*Emb(l2)[j])/MM : j in [1, 2]];
        z := [xe[j] + I*Y : j in [1, 2]];
        Az := [ae[j]/gE[j] - 1/(gE[j]^2*z[j]) : j in [1, 2]];
        SEval(~cache, eta, psi, k, bbp, Az, ~S);
        tot +:= &*[(gE[j]*z[j])^(-k) : j in [1, 2]] * (c0 + S);
        npts +:= 1;
      end for;
      bA := al*ZF + gam*bb^-1;
      num := tot/npts * (RR!Norm(bA))^(-k);
      dk := DKConstant(M, k, eta, psi, N, bb, al, gam);
      printf "  stratum %-5o DK %-28o numeric %-28o diff %o\n", LMFDBLabel(mm),
        Sprint(ComplexField(8)!dk), Sprint(ComplexField(8)!num), RealField(3)!Abs(dk - num);
    end for;
  end for;
end for;
quit;
