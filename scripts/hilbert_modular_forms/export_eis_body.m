// Body of the Hilbert Eisenstein series export: make_export.py --eis puts the field,
// its primes and its levels in front of this.
//
//   magma -b out:=<file.jsonl> maxnorm:=<B> [minnorm:=<b>] weights:="2;3;4" [qprec:=<B'>] <out.m>
//
// For each level, parallel weight k and character chi of order <= 2 compatible with k
// (the spaces of the cusp form export), writes the dimension of E_k(N, chi) and of its
// new part, and one record per Galois orbit of Eisenstein newforms E_k(eta, psi)
// (eta, psi primitive, eta psi = chi, cond(eta) cond(psi) = N), with
//   a_p = eta(p) + psi(p) Nm(p)^(k-1)
// at the first primes, in the field these values generate, and with qprec the
// coefficients a_nn = sum_{rr | nn} eta(nn/rr) psi(rr) Nm(rr)^(k-1) at the ideals of
// norm <= qprec, in the order of the cusp form export's .qexp file.
// The Eisenstein dimension is also counted from the cusps (CuspGetEisensteinDimension),
// as an independent check.
// Constant terms (eis_constant_terms.m, which make_export.py puts in front of this file):
//   c0     the constant term at infinity on each component, in the coefficient field; its L-value is
//          checked against a direct evaluation, and c0 numerically against the q-expansion when that
//          takes at most CT_MAXTERMS terms (c0_err is the largest discrepancy, -1 when not checked);
//   kappa  the constant of Dasgupta-Kakde Theorem 4.5 at the other cusps, in Q(zeta_M), with the
//          sign vectors q_eta, q_psi that enter the cusp-dependent factor.
maxnorm := StringToInteger(maxnorm);
minnorm := assigned minnorm select StringToInteger(minnorm) else 0;
WTS := [StringToInteger(s) : s in Split(weights, ";")];
qprec := assigned qprec select StringToInteger(qprec) else 0;
NP := 50;
// minorder:=a maxorder:=b export the characters of order a to b (default 1 to 2), one per
// Galois orbit; order 3 or more needs hilbertmodularforms#609 (the definite method used the
// conjugate character before it).
minorder := assigned minorder select StringToInteger(minorder) else 1;
maxorder := assigned maxorder select StringToInteger(maxorder) else 2;

function Q2S(q) return Sprintf("\"%o\"", q); end function;
function SeqS(s) return "[" cat Join([Sprint(x) : x in s], ",") cat "]"; end function;
function QSeqS(s) return "[" cat Join([Q2S(x) : x in s], ",") cat "]"; end function;

// exponent a with chi(p) = exp(2 pi i a/d), or -1 at primes dividing the modulus M
function chiexp(chi, p, M)
  if M subset p[2] then return -1; end if;
  d := Order(chi);
  if d eq 1 then return 0; end if;
  K := CyclotomicField(d); v := K!chi(p[2]);
  return [a : a in [0..d-1] | K.1^a eq v][1];
end function;

function ideal_label(I)
  l := [L[1] : L in LEVELS | L[3] eq I];
  return #l gt 0 select l[1] else LMFDBLabel(I);
end function;

function char_json(c)
  M := Modulus(c);
  return Sprintf("{\"modulus_label\":\"%o\",\"order\":%o,\"exps\":%o}", ideal_label(M), Order(c),
                 SeqS([chiexp(c, p, M) : p in PRIMES[1..30]]));
end function;

MQ := GradedRingOfHMFs(F, Max(qprec, 10));
QIDEALS := qprec gt 0 select [nn : nn in Ideals(MQ) | not IsZero(nn)] else [];
if qprec gt 0 then
  fq := Open(out cat ".qexp", "w");
  fprintf fq, "{\"qprec\":%o,\"components\":%o,\"ideals\":[%o]}\n", qprec,
    QSeqS([LMFDBLabel(bb) : bb in NarrowClassGroupReps(MQ)]),
    Join([Sprintf("[%o,%o,%o,%o]", Q2S(LMFDBLabel(nn)), Q2S(LMFDBLabel(IdealToNarrowClassRep(MQ, nn))),
                  QSeqS(Eltseq(F!IdealToRep(MQ, nn))), QSeqS([Sprint(Eltseq(F!g)) : g in Generators(nn)])) : nn in QIDEALS], ",");
  delete fq;
end if;

fh := Open(out, "w");
for L in LEVELS do
  lab, nrm, N := Explode(L);
  if nrm gt maxnorm or nrm lt minnorm then continue; end if;
  H := HeckeCharacterGroup(N, [1..Degree(F)]);
  for k in WTS do
    kk := [k : i in [1..Degree(F)]];
    seen := [];
    for chi in Elements(H) do
      if Order(chi) lt minorder or Order(chi) gt maxorder or not IsCompatibleWeight(chi, kk) then continue; end if;
      if chi in seen then continue; end if;   // one character per Galois orbit
      seen cat:= [chi^a : a in [1..Order(chi)] | Gcd(a, Order(chi)) eq 1];
      t0 := Cputime();
      Mk := HMFSpace(MQ, N, kk, chi);
      edim := EisensteinDimension(Mk);
      ndim := NewEisensteinDimension(Mk);
      try
        cdim := CuspGetEisensteinDimension(Mk);
      catch e
        cdim := -1;
      end try;
      forms := [];
      for pr in EisensteinAdmissibleCharacterPairs(Mk) do
        eta, psi := Explode(pr);
        Kc := CyclotomicField(LCM(Order(eta), Order(psi)));
        ap := func<P | Kc!eta(P) + Kc!psi(P) * Norm(P)^(k - 1)>;
        ev := [ap(p[2]) : p in PRIMES[1..NP]];
        K := sub<Kc | ev>;
        Ka := Degree(K) eq 1 select Rationals() else K;
        an := [];
        for nn in QIDEALS do
          a := &+[Kc!eta(nn / rr) * Kc!psi(rr) * Norm(rr)^(k - 1) : rr in Divisors(nn)];
          Append(~an, Eltseq(Ka!a));
        end for;
        c0 := ct_infinity(MQ, k, eta, psi, Kc);
        c0err := 0.0;
        if Norm(Modulus(eta)) eq 1 then
          for i->bb in NarrowClassGroupReps(MQ) do
            v := ct_c(c0[i]);
            num := ct_infinity_numeric(MQ, k, eta, psi, N, bb);
            if num cmpeq -1 then c0err := -1.0; break; end if;
            c0err := Max(c0err, Abs(num - v) / Max(1, Abs(v)));
          end for;
          assert c0err lt 10^-12;
        end if;
        kappa, qe, qp := ct_kappa(MQ, k, eta, psi, N);
        sf := ct_sqrt_form(kappa);
        ka := ct_c(kappa);
        kjson := Sprintf("{\"M\":%o,\"coords\":%o,\"sqrt\":%o,\"approx\":[\"%o\",\"%o\"]}",
          CyclotomicOrder(Parent(kappa)), QSeqS(Eltseq(kappa)), sf cmpeq false select "null" else QSeqS(sf),
          RealField(20)!Real(ka), RealField(20)!Imaginary(ka));
        Append(~forms, Sprintf("{\"dim\":%o,\"poly\":%o,\"traces\":%o,\"ev\":[%o],\"an\":[%o],\"eta\":%o,\"psi\":%o,\"c0\":[%o],\"c0_err\":%o,\"kappa\":%o,\"q_eta\":%o,\"q_psi\":%o}",
          Degree(K), QSeqS(Eltseq(DefiningPolynomial(Ka))), QSeqS([Trace(Ka!a) : a in ev]),
          Join([QSeqS(Eltseq(Ka!a)) : a in ev], ","), Join([QSeqS(a) : a in an], ","),
          char_json(eta), char_json(psi),
          Join([Sprintf("[%o,%o]", Q2S(LMFDBLabel(bb)), QSeqS(Eltseq(Ka!c0[i]))) : i->bb in NarrowClassGroupReps(MQ)], ","),
          RealField(5)!c0err, kjson, SeqS(qe), SeqS(qp)));
      end for;
      fprintf fh, "{\"level_label\":\"%o\",\"level_norm\":%o,\"level_gens\":[%o],\"weight\":%o,\"char_order\":%o,\"char_exps\":%o,\"eis_dim\":%o,\"eis_new_dim\":%o,\"eis_dim_cusps\":%o,\"time\":%o,\"forms\":[%o]}\n",
        lab, nrm, Join([Sprintf("\"%o\"", g) : g in Generators(N)], ","), SeqS(kk), Order(chi),
        SeqS([chiexp(chi, p, N) : p in PRIMES[1..30]]), edim, ndim, cdim, Cputime(t0), Join(forms, ",");
      Flush(fh);
    end for;
  end for;
end for;
delete fh;
print "done";
quit;
