// Body of the Hilbert modular form export: make_export.py puts the field, its
// primes and its levels in front of this.
maxnorm := StringToInteger(maxnorm);
minnorm := assigned minnorm select StringToInteger(minnorm) else 0;
WTS := [[StringToInteger(c) : c in Split(s, ",")] : s in Split(weights, ";")];
// noguard:=1 decomposes character spaces with oldforms too; needs hilbertmodularforms#607
// (before it, NewSubspace kept those oldforms and the decomposition could hang).
oldguard := not assigned noguard;
NP := 50;    // primes (in label order) at which eigenvalues are stored
// evcap:=D (default 20): as for classical modular forms, a newform orbit of parallel weight and trivial character
// whose coefficient field has degree > D gets no exact eigenvalues, field polynomial,
// q-expansion or L-function data, only the traces of a_p (from the Hecke matrices on the
// orbit, without computing its eigenform) and the Atkin-Lehner signs where W_q is scalar.
// Exact arithmetic in fields of degree ~200 took hours per level.
EVCAP := assigned evcap select StringToInteger(evcap) else 20;
// alonly:=1 exports only the spaces of trivial character, without q-expansions, for
// merging their Atkin-Lehner eigenvalues into an earlier export.
alonly := assigned alonly;
// eigenvalues at LPRIMES (the primes above the first 30 rational primes, p < 114), for the Euler factors of L-functions
LP := (assigned nolfunc or alonly) select [] else LPRIMES;
// One quaternion order for all spaces of the definite method: the package caches the
// precomputation for each prime on the order, and at a prime of large norm it is most of
// the work (about 1 min at norm 97^2, then 0.05 s for each later space).
QO := IsEven(Degree(F)) select MaximalOrder(QuaternionAlgebra(1*ZF, InfinitePlaces(F))) else 0;
// minorder:=a maxorder:=b export the characters of order a to b (default 1 to 2), one per
// Galois orbit; order 3 or more needs hilbertmodularforms#609 (the definite method used the
// conjugate character before it).
minorder := assigned minorder select StringToInteger(minorder) else 1;
maxorder := assigned maxorder select StringToInteger(maxorder) else 2;

function Q2S(q) return Sprintf("\"%o\"", q); end function;
// the values of F.1 at InfinitePlaces(F), in Magma's order: the weight vectors are in this
// order, and poc_rows.py puts them in the order of the LMFDB field page
PLACES := "[" cat Join([Sprintf("%.15o", Real(Evaluate(F.1, v))) : v in InfinitePlaces(F)], ",") cat "]";
function SeqS(s) return "[" cat Join([Sprint(x) : x in s], ",") cat "]"; end function;
function QSeqS(s) return "[" cat Join([Q2S(x) : x in s], ",") cat "]"; end function;

// exponent a with chi(p) = exp(2 pi i a/d), or -1 at primes dividing N
function chiexp(chi, p, N)
  if N subset p[2] then return -1; end if;
  d := Order(chi);
  if d eq 1 then return 0; end if;
  K := CyclotomicField(d); v := K!chi(p[2]);
  return [a : a in [0..d-1] | K.1^a eq v][1];
end function;

// qprec:=B also exports a_nn at every ideal of norm <= B, computed by the package
// (CuspEigenformFromCoeffsAtPrimes), and writes <out>.qexp with, for each such ideal,
// its narrow class component bb, the element nu indexing a_nn in the q-expansion
// and generators as power-basis coordinates (to check the package's labels against LMFDB's).
qprec := assigned qprec and not alonly select StringToInteger(qprec) else 0;
MQ := 0; QIDEALS := [];
if qprec gt 0 then
  MQ := GradedRingOfHMFs(F, qprec);
  QIDEALS := [nn : nn in Ideals(MQ) | not IsZero(nn)];
  fq := Open(out cat ".qexp", "w");
  fprintf fq, "{\"qprec\":%o,\"components\":%o,\"ideals\":[%o]}\n", qprec,
    QSeqS([LMFDBLabel(bb) : bb in NarrowClassGroupReps(MQ)]),
    Join([Sprintf("[%o,%o,%o,%o]", Q2S(LMFDBLabel(nn)), Q2S(LMFDBLabel(IdealToNarrowClassRep(MQ, nn))),
                  QSeqS(Eltseq(F!IdealToRep(MQ, nn))), QSeqS([Sprint(Eltseq(F!g)) : g in Generators(nn)])) : nn in QIDEALS], ",");
  delete fq;
end if;

// Atkin-Lehner eigenvalues of the eigenform f (Hecke field K, absolute field Ka) of the
// newform orbit S of trivial character: for each q = p^e exactly dividing N, the
// eigenvalue of W_q on f, divided by Nm(q)^((k0-2)/2) with k0 = max k_i.  It is +-1
// when W_q is scalar on S (always when q is principal); otherwise (q not principal,
// so that W_q^2 can be -1) it is an element of K, computed on the eigenvector of f.
function al_eigenvalues(S, f, K, Ka, N, k)
  k0 := Max(k);
  v := 0;
  res := [];
  for fa in Factorization(N) do
    q := fa[1]^fa[2];
    W := AtkinLehnerOperator(S, q);
    if IsScalar(W) then
      lam := K!W[1,1];
    else
      if v cmpeq 0 then
        E := VectorSpace(K, Dimension(S));
        for p in PRIMES do
          if N subset p[2] then continue; end if;
          T := ChangeRing(HeckeOperator(S, p[2]), K);
          E meet:= Kernel(T - HeckeEigenvalue(f, p[2]) * IdentityMatrix(K, Dimension(S)));
          if Dimension(E) le 1 then break; end if;
        end for;
        assert Dimension(E) eq 1;
        v := Basis(E)[1];
      end if;
      Wv := v * ChangeRing(W, K);
      i := [j : j in [1..Degree(v)] | v[j] ne 0][1];
      lam := Wv[i] / v[i];
      assert Wv eq lam * v;
    end if;
    lam := lam / Norm(q)^((k0 - 2) div 2);
    assert lam^2 in {K!1, K!-1};
    plab := [p[1] : p in PRIMES | p[2] eq fa[1]];
    plab := #plab gt 0 select plab[1] else LMFDBLabel(fa[1]);
    Append(~res, Sprintf("[\"%o\",%o]", plab, QSeqS(Eltseq(Ka!lam))));
  end for;
  return "[" cat Join(res, ",") cat "]";
end function;

// Atkin-Lehner signs of an orbit S without its eigenform: [] entries as in al_eigenvalues
// (with the sign as a one-term coefficient list), or "null" if some W_q is not scalar on S.
function al_signs_scalar(S, N, k)
  k0 := Max(k);
  res := [];
  for fa in Factorization(N) do
    q := fa[1]^fa[2];
    W := AtkinLehnerOperator(S, q);
    if not IsScalar(W) then return "null"; end if;
    lam := Rationals()!W[1,1] / Norm(q)^((k0 - 2) div 2);
    assert lam in {1, -1};
    plab := [p[1] : p in PRIMES | p[2] eq fa[1]];
    plab := #plab gt 0 select plab[1] else LMFDBLabel(fa[1]);
    Append(~res, Sprintf("[\"%o\",[\"%o\"]]", plab, lam));
  end for;
  return "[" cat Join(res, ",") cat "]";
end function;

fh := Open(out, "w");
for L in LEVELS do
  lab, nrm, N := Explode(L);
  if nrm gt maxnorm or nrm lt minnorm then continue; end if;
  H := HeckeCharacterGroup(N, [1..Degree(F)]);
  for k in WTS do
    seen := [];
    for chi in Elements(H) do
      if Order(chi) lt minorder or Order(chi) gt maxorder or not IsCompatibleWeight(chi, k) then continue; end if;
      if chi in seen then continue; end if;   // one character per Galois orbit
      seen cat:= [chi^a : a in [1..Order(chi)] | Gcd(a, Order(chi)) eq 1];
      if alonly and Order(chi) gt 1 then continue; end if;
      t0 := Cputime();
      // HilbertCuspForms only sees the restriction of chi to (Z_F/N)^*: over a field of
      // narrow class number > 1 it also holds the forms of chi * eta for the characters
      // eta of the narrow class group. HeckeCharacterSubspace (hilbertmodularforms
      // fix/narrow-class-character-subspace) cuts out the chi part.
      M := HilbertCuspForms(F, N, chi, k : QuaternionOrder := QO);
      // (a character of the wrong signature at some real place gives the zero space)
      dimS := Dimension(M) eq 0 select 0 else Dimension(HeckeCharacterSubspace(M, chi));
      // NewSubspace does not remove oldforms when chi is nontrivial, so for those
      // spaces decompose only when no proper level carries the character.
      oldfree := true;
      if Order(chi) gt 1 and oldguard then
        cond := Conductor(chi);
        for D in Divisors(N) do
          if D eq N or not (D subset cond) then continue; end if;
          HD := HeckeCharacterGroup(D, [1..Degree(F)]);
          // the character of modulus D inducing the same primitive character as chi
          cD := [c : c in Elements(HD) | forall{p : p in PRIMES[1..60] | N subset p[2] or c(p[2]) eq chi(p[2])}];
          if #cD gt 0 and Dimension(HeckeCharacterSubspace(HilbertCuspForms(F, D, cD[1], k : QuaternionOrder := QO), cD[1])) gt 0 then oldfree := false; break; end if;
        end for;
      end if;
      forms := [];
      if dimS eq 0 then
        // the new space lies in the cusp space; M itself can be nonzero here, holding
        // only the forms of chi * eta, so it must not be decomposed
        dimN := 0;
      elif Order(chi) eq 1 or oldfree then
        Mn := HeckeCharacterSubspace(NewSubspace(M), chi);
        dimN := Dimension(Mn);
      else
        dimN := -1;   // not computed here: filled in by poc_rows.py
      end if;
      if dimN gt 0 then
        try
          for S in NewformDecomposition(Mn) do
            // (only for trivial character: the space is then defined over F but its Hecke
            // matrices are rational, and the orbit's dimension is Dimension(S))
            if Order(chi) eq 1 and #Set(k) eq 1 and Dimension(S) gt EVCAP then
              absdim := Dimension(S);
              tr := [Rationals()!Trace(HeckeOperator(S, p[2])) : p in PRIMES[1..NP]];
              al := "null";
              if Order(chi) eq 1 then
                try
                  al := al_signs_scalar(S, N, k);
                catch e
                  printf "Atkin-Lehner failed at %o %o: %o\n", lab, k, e`Object;
                end try;
              end if;
              Append(~forms, <absdim, "null", tr, "null", [], al, "null", "null">);
              continue;
            end if;
            f := Eigenform(S);
            K := HeckeEigenvalueField(S);
            // For non-parallel weight K is an extension of F; store data in the absolute field.
            // The dimension is the degree over the field of definition of the weight.
            Ka := Type(K) eq FldRat select K else AbsoluteField(K);
            ev := [HeckeEigenvalue(f, p[2]) : p in PRIMES[1..NP]];
            lev := [HeckeEigenvalue(f, p[2]) : p in LP];
            al := "null";
            if Order(chi) eq 1 then
              // a failure here (e.g. AtkinLehnerDefiniteBig at a prime of the quaternion
              // discriminant) loses only the Atkin-Lehner eigenvalues, not the form
              try
                al := al_eigenvalues(S, f, K, Ka, N, k);
              catch e
                printf "Atkin-Lehner failed at %o %o: %o\n", lab, k, e`Object;
              end try;
            end if;
            an := [];
            if qprec gt 0 then
              try
                cf := AssociativeArray();
                for p in PrimeIdeals(MQ) do cf[p] := HeckeEigenvalue(f, p); end for;
                g := CuspEigenformFromCoeffsAtPrimes(HMFSpace(MQ, N, k, chi), cf : coeff_ring := K);
                an := [Eltseq(Ka!(K!Coefficient(g, nn))) : nn in QIDEALS];
              catch e
                printf "q-expansion failed at %o %o (order %o): %o\n", lab, k, Order(chi), e`Object;
                an := [];
              end try;
            end if;
            // in non-parallel weight K contains F: the coordinates of F.1 in Ka (the complex
            // embeddings of the eigenform restrict on F to the first of InfinitePlaces(F))
            fgen := #Set(k) gt 1 select QSeqS(Eltseq(Ka!(K!F.1))) else "null";
            Append(~forms, <Degree(K), QSeqS(Eltseq(DefiningPolynomial(Ka))),
                            [Trace(Ka!a) : a in ev], "[" cat Join([QSeqS(Eltseq(Ka!a)) : a in ev], ",") cat "]", an, al, fgen,
                            "[" cat Join([QSeqS(Eltseq(Ka!a)) : a in lev], ",") cat "]">);
          end for;
        catch e
          printf "decomposition failed at %o %o (order %o): %o\n", lab, k, Order(chi), e`Object;
          forms := []; dimN := -1;
        end try;
      end if;
      fprintf fh, "{\"places\":%o,\"level_label\":\"%o\",\"level_norm\":%o,\"level_gens\":[%o],\"weight\":%o,\"char_order\":%o,\"char_exps\":%o,\"lprimes\":%o,\"lchi_exps\":%o,\"cusp_dim\":%o,\"new_dim\":%o,\"time\":%o,\"forms\":[%o]}\n",
        PLACES, lab, nrm, Join([Sprintf("\"%o\"", g) : g in Generators(N)], ","), SeqS(k), Order(chi),
        SeqS([chiexp(chi, p, N) : p in PRIMES[1..30]]),
        QSeqS([p[1] : p in LP]), SeqS([chiexp(chi, p, N) : p in LP]), dimS, dimN, Cputime(t0),
        Join([Sprintf("{\"dim\":%o,\"poly\":%o,\"traces\":%o,\"ev\":%o,\"an\":[%o],\"al\":%o,\"fgen\":%o,\"lev\":%o}", f[1], f[2], QSeqS(f[3]),
               f[4], Join([QSeqS(e) : e in f[5]], ","), f[6], f[7], f[8]) : f in forms], ",");
      Flush(fh);
    end for;
  end for;
end for;
delete fh;
print "done";
quit;
