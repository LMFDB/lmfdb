// Constant terms of the Eisenstein newforms E_k(eta, psi), k >= 2, over a real quadratic field.
// make_export.py --eis puts this in front of export_eis_body.m.
//
// Conventions, those of the hilbertmodularforms package (Dasgupta-Darmon-Pollack section 2.2):
// the component bb (a narrow class representative) carries the expansion
//     F_bb(z) = c_bb(0) + sum_{nu in bbp, nu >> 0} a(nu bbp^-1) e(Tr nu z),   bbp = bb Different^-1,
// with a(mm) = sum_{rr | mm} eta(mm/rr) psi(rr) Nm(rr)^(k-1), and F_bb is invariant under
// Gamma_{1,bb}(N) = {(a b; c d) : a, d in O, b in bb^-1, c in bb N, d = 1 mod N, ad - bc = 1}.
// In the notation of Dasgupta-Kakde ("On constant terms of Eisenstein series") t_lambda = bbp,
// so t_lambda dd = bb, and their f_lambda is Nm(t_lambda)^(k/2) F_bb.
//
// At infinity (DK section 4): c_bb(0) = 2^-n eta^-1(bbp) L(psi eta^-1, 1-k) if cond eta = 1, else 0.
// At a cusp (A, lambda), A = (alpha *; gamma *) (DK Theorem 4.5, psi primitive of conductor bf):
//     c_A(0) = kappa * sgn(-gamma)^q_eta sgn(alpha)^q_psi eta(c_A / bf) psi^-1(a_A)  if bf | c_A, else 0,
//     kappa  = 2^-n tau(chi)/tau(psi^-1) (Nm bf / Nm ff)^k L(chi^-1, 1-k) prod_{q | N, q not | ff} (1 - chi(q) Nm q^-k),
// where chi is the primitive character of eta psi^-1, ff its conductor, tau the Gauss sum of DK Def. 4.1,
// b_A = alpha O + gamma bb^-1, a_A = alpha b_A^-1, c_A = gamma (bb b_A)^-1, and DK's normalisation
// c_A(0) = a_A(0) Nm(t_lambda)^(-k/2) Nm(b_A)^(-k) (det A)^(k/2).
// For a newform (cond eta cond psi = N) the condition bf | c_A with eta(c_A/bf) nonzero means
// gcd(c_A, N) = bf: the constant term vanishes off the stratum of cusps indexed by cond psi.

CT_PREC := 40;
CT_RR := RealField(CT_PREC);
CT_CC := ComplexField(CT_PREC);
CT_PI := Pi(CT_RR);
CT_MAXTERMS := 30000;

function ct_emb(x)
  return [CT_RR!Real(Evaluate(x, v : Precision := CT_PREC)) : v in InfinitePlaces(Parent(x))];
end function;

function ct_sgn(x, q)
  e := ct_emb(x);
  return &*[Integers() | (q[j] eq 1 and e[j] lt 0) select -1 else 1 : j in [1..#q]];
end function;

// the complex value of a rational or cyclotomic number, zeta_m -> exp(2 pi i/m)
function ct_c(v)
  if Type(v) in {RngIntElt, FldRatElt} then return CT_CC!v; end if;
  if Degree(Parent(v)) eq 1 then return CT_CC!(Rationals()!v); end if;
  M := LCM(4, CyclotomicOrder(Parent(v)));
  w := CyclotomicField(M)!v;
  z := Exp(2*CT_PI*CT_CC.1/M);
  s := Eltseq(w);
  return &+[CT_CC | s[i]*z^(i-1) : i in [1..#s]];
end function;

// sign vector q of chi: chi((x)) = sgn(x)^q for x = 1 mod the finite modulus
function ct_sig(chi)
  B := Modulus(chi);
  ZF := Order(B); F := NumberField(ZF); n := Degree(F);
  g := Basis(B);
  q := [];
  for v in [1..n] do
    found := false;
    for s in [1..60] do
      for a in [-s..s], b in [-s..s] do
        x := F!(1 + a*g[1] + b*g[2]);
        if x eq 0 then continue; end if;
        e := ct_emb(x);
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

// primitive character inducing chi, with a cyclotomic target (as LValue_Recognized needs)
function ct_prim(chi)
  p := AssociatedPrimitiveCharacter(chi);
  m := LCM(Order(p), 2);
  SetTargetRing(~p, RootOfUnity(m, CyclotomicField(m)));
  return p;
end function;

// representatives of ZF/B
function ct_residues(B)
  ZF := Order(B);
  H := HermiteForm(Matrix(Integers(), [Eltseq(ZF!b) : b in Basis(B)]));
  w := Basis(ZF);
  return [ZF!(i*w[1] + j*w[2]) : i in [0..H[1,1]-1], j in [0..H[2,2]-1]];
end function;

// Gauss sum of DK Def. 4.1 for a primitive chi of conductor Modulus(chi), exactly in Kbig = Q(zeta_M)
function ct_gauss(chi, q, Kbig)
  B := Modulus(chi);
  ZF := Order(B); F := NumberField(ZF);
  D := Different(ZF);
  gJ := Basis(B^-1 * D^-1);
  t := F!0; C := 0;
  for s in [1..60] do
    for a in [-s..s], b in [-s..s] do
      tt := F!(a*gJ[1] + b*gJ[2]);
      if tt eq 0 then continue; end if;
      C0 := ZF!!(tt*B*D);
      if C0 + B eq 1*ZF then t := tt; C := C0; break; end if;
    end for;
    if t ne 0 then break; end if;
  end for;
  assert t ne 0;
  if Norm(B) eq 1 then
    return ct_sgn(t, q) * (Kbig!chi(C));
  end if;
  M := CyclotomicOrder(Kbig);
  z := RootOfUnity(M, Kbig);
  tot := Kbig!0;
  for r in ct_residues(B) do
    if r*ZF + B ne 1*ZF then continue; end if;
    x := t*(F!r);
    e := M*Trace(x);
    assert IsIntegral(e);
    tot +:= ct_sgn(x, q) * (Kbig!chi(r*C)) * z^(Integers()!e mod M);
  end for;
  return tot;
end function;

// c_bb(0) for every narrow class representative bb of MQ, in Kc (a cyclotomic field holding eta, psi)
function ct_infinity(MQ, k, eta, psi, Kc)
  ZF := Integers(MQ); n := Degree(NumberField(ZF));
  DD := Different(ZF);
  res := [];
  for bb in NarrowClassGroupReps(MQ) do
    if Norm(Modulus(eta)) eq 1 then
      p := ct_prim(psi*eta^-1);
      L := LValue_Recognized(MQ, k, p);
      // the recognized value against a direct evaluation (in either complex embedding Magma uses)
      Lnum := CT_CC!Evaluate(LSeries(p : Precision := 30), 1 - k);
      assert Min(Abs(Lnum - ct_c(L)), Abs(Lnum - ComplexConjugate(ct_c(L)))) lt 10^-20 * Max(1, Abs(Lnum));
      Append(~res, (Kc!eta(DD)) / (Kc!eta(bb)) * (Kc!L) / 2^n);
    else
      Append(~res, Kc!0);
    end if;
  end for;
  return res;
end function;

// kappa of DK Theorem 4.5, exactly, in Q(zeta_M); also returns the sign vectors of eta and psi
function ct_kappa(MQ, k, eta, psi, N)
  ZF := Integers(MQ); n := Degree(NumberField(ZF));
  chi := AssociatedPrimitiveCharacter(eta*psi^-1);
  ff := Modulus(chi); bf := Modulus(psi);
  M := LCM([4, Order(eta), Order(psi), Order(chi), Minimum(bf), Minimum(ff)]);
  Kbig := CyclotomicField(M);
  qe := ct_sig(eta); qp := ct_sig(psi);
  tau := ct_gauss(chi, ct_sig(chi), Kbig) / ct_gauss(psi^-1, qp, Kbig);
  kappa := tau / 2^n * (Norm(bf)/Norm(ff))^k * (Kbig!LValue_Recognized(MQ, k, ct_prim(chi^-1)));
  for pq in Factorization(N) do
    Q := pq[1];
    if IsIntegral(ff*Q^-1) then continue; end if;
    kappa *:= 1 - (Kbig!chi(Q)) / Norm(Q)^k;
  end for;
  return kappa, qe, qp;
end function;

// a(mm), numerically, cached by the ideal: a is multiplicative, with
// a(P^e) = sum_{i=0}^e eta(P)^(e-i) psi(P)^i Nm(P)^(i(k-1))
procedure ct_coef(~cache, eta, psi, k, mm, ~c)
  if IsDefined(cache, mm) then c := cache[mm]; return; end if;
  c := CT_CC!1;
  for pe in Factorization(mm) do
    P, e := Explode(pe);
    ev := ct_c(eta(P)); pv := ct_c(psi(P)) * (CT_RR!Norm(P))^(k-1);
    c *:= &+[CT_CC | (e - i eq 0 select 1 else ev^(e-i)) * (i eq 0 select 1 else pv^i) : i in [0..e]];
  end for;
  cache[mm] := c;
end procedure;

// sum_{nu in bbp >> 0} a(nu bbp^-1) e(Tr nu z), truncated where Tr(nu Im z) > 8
procedure ct_sum(~cache, eta, psi, k, bbp, z, ~val)
  ZF := Order(bbp); F := NumberField(ZF);
  g := Basis(bbp);
  E := Matrix(CT_RR, [ct_emb(F!g[1]), ct_emb(F!g[2])]);
  Ei := E^-1;
  ys := [Im(z[1]), Im(z[2])];
  X := [8/ys[1], 8/ys[2]];
  ms := [Vector(CT_RR, c)*Ei : c in [[0,0],[X[1],0],[0,X[2]],[X[1],X[2]]]];
  lo1 := Floor(Min([v[1] : v in ms])); hi1 := Ceiling(Max([v[1] : v in ms]));
  lo2 := Floor(Min([v[2] : v in ms])); hi2 := Ceiling(Max([v[2] : v in ms]));
  val := CT_CC!0;
  for m1 in [lo1..hi1], m2 in [lo2..hi2] do
    e1 := m1*E[1,1] + m2*E[2,1]; e2 := m1*E[1,2] + m2*E[2,2];
    if e1 le 0 or e2 le 0 or e1*ys[1] + e2*ys[2] gt 8 then continue; end if;
    ct_coef(~cache, eta, psi, k, ZF!!(F!(m1*g[1] + m2*g[2])*bbp^-1), ~c);
    val +:= c * Exp(2*CT_PI*CT_CC.1*(e1*z[1] + e2*z[2]));
  end for;
end procedure;

// c_bb(0) recovered numerically from the q-expansion (or -1 when that takes too many terms):
// with gamma = (1 0; c 1), c in bb N,
// F(gamma z) = J F(z), J = prod_j (c_j z_j + 1)^k, so c(0) (1 - J) = J S(z) - S(gamma z).
function ct_infinity_numeric(MQ, k, eta, psi, N, bb)
  ZF := Integers(MQ); F := NumberField(ZF);
  bbp := bb*Different(ZF)^-1;
  g := Basis(bb*N);
  cands := [F!(a*g[1] + b*g[2]) : a in [-6..6], b in [-6..6] | a ne 0 or b ne 0];
  // the number of terms needed grows with |Nm(c)|; among those of least norm, take the most balanced
  bal := func<u | Max([Abs(t) : t in ct_emb(u)])>;
  Sort(~cands, func<u, v | Abs(Norm(u)) ne Abs(Norm(v)) select Sign(Abs(Norm(u)) - Abs(Norm(v)))
                           else Sign(bal(u) - bal(v))>);
  ce := ct_emb(cands[1]);
  // about 160 |Nm c| / (sqrt(disc) Nm(bbp)) terms; skip (return -1) beyond CT_MAXTERMS
  if 160 * Abs(Norm(cands[1])) / (Sqrt(CT_RR!Abs(Discriminant(ZF))) * Norm(bbp)) gt CT_MAXTERMS then
    return -1;
  end if;
  z := [-1/ce[j] + 2*CT_CC.1/Abs(ce[j]) : j in [1, 2]];
  w := [z[j]/(ce[j]*z[j] + 1) : j in [1, 2]];
  J := &*[(ce[j]*z[j] + 1)^k : j in [1, 2]];
  cache := AssociativeArray();
  ct_sum(~cache, eta, psi, k, bbp, z, ~Sz);
  ct_sum(~cache, eta, psi, k, bbp, w, ~Sw);
  return (J*Sz - Sw)/(1 - J);
end function;

// kappa for display: [a, b, d] with kappa = a + b sqrt(d), d squarefree (d = 1 when rational),
// or false when kappa has degree > 2
function ct_sqrt_form(kappa)
  f := MinimalPolynomial(kappa);
  if Degree(f) eq 1 then return [Rationals()!(-Coefficient(f, 0)), 0, 1]; end if;
  if Degree(f) gt 2 then return false; end if;
  p := Coefficient(f, 1); q := Coefficient(f, 0);
  a := -p/2; disc := p^2/4 - q;              // kappa = a +- sqrt(disc)
  num := Numerator(disc)*Denominator(disc);   // disc = num / den^2
  d, r := SquareFreeFactorization(num);       // num = d r^2
  b := r / Denominator(disc);                 // sqrt(disc) = b sqrt(d)
  approx := ct_c(kappa);
  s := d gt 0 select Sqrt(CT_CC!d) else CT_CC.1*Sqrt(CT_CC!(-d));
  if Abs(approx - (a + b*s)) gt Abs(approx - (a - b*s)) then b := -b; end if;
  assert Abs(approx - (a + b*s)) lt 10^-20;
  return [a, b, d];
end function;
