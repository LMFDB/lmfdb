// Body of the export of Hecke eigenvalues for L-functions: make_export.py --lfunc puts
// the field, its primes, the primes for L-functions (LFPRIMES) and the levels in front.
//
// For each newform orbit of each space, writes the eigenvalues a_P at every prime P of
// norm <= M, where M = ceil(LFC sqrt(conductor)) is the number of Euler factors that the
// L-function calculator of Platt and Costa (github.com/edgarcosta/lfunctions) asks for at
// its default 100 bits of target precision: for degree 4 it is 138.84 sqrt(conductor),
// whatever the gamma shifts. The conductor of L(f, s) is d_F^2 N(level). It only uses the
// coefficients a_n with n <= M, so a_P is not needed at primes of norm > M.
//
// The orbits are matched to the LMFDB labels afterwards by level, weight, character and
// the traces at the first NP primes (in Magma's order of the real places, see places).
//
// It also writes a_P at the primes above every rational p < 114 (LPRIMES), which the
// stored Euler factors need: an inert p has norm p^2, which can be beyond M.
//
//   magma -b out:=<file.jsonl> maxnorm:=<B> [minnorm:=<b>] weights:="2,2;4,4" [euleronly:=1] <out.m>
//
// euleronly writes a_P only at the primes the stored Euler factors and the labels need: those
// of LPRIMES and every prime of norm <= 250 (the Hecke primes that order the embeddings).
// lfunctions.py --euler-only then rebuilds the Euler factors of existing rows without the
// calculator.
maxnorm := StringToInteger(maxnorm);
minnorm := assigned minnorm select StringToInteger(minnorm) else 0;
WTS := [[StringToInteger(c) : c in Split(s, ",")] : s in Split(weights, ";")];
minorder := assigned minorder select StringToInteger(minorder) else 1;
maxorder := assigned maxorder select StringToInteger(maxorder) else 2;
euleronly := assigned euleronly and euleronly ne "0";
NP := 50;
LFC := 138.84;
DF := Abs(Discriminant(ZF));

function Q2S(q) return Sprintf("\"%o\"", q); end function;
function SeqS(s) return "[" cat Join([Sprint(x) : x in s], ",") cat "]"; end function;
function QSeqS(s) return "[" cat Join([Q2S(x) : x in s], ",") cat "]"; end function;
PLACES := "[" cat Join([Sprintf("%.15o", Real(Evaluate(F.1, v))) : v in InfinitePlaces(F)], ",") cat "]";

function chiexp(chi, p, N)
  if N subset p[2] then return -1; end if;
  d := Order(chi);
  if d eq 1 then return 0; end if;
  K := CyclotomicField(d); v := K!chi(p[2]);
  return [a : a in [0..d-1] | K.1^a eq v][1];
end function;

// one quaternion order for all spaces, so that the precomputation at each prime is done once
QO := IsEven(Degree(F)) select MaximalOrder(QuaternionAlgebra(1*ZF, InfinitePlaces(F))) else 0;

fh := Open(out, "w");
for L in LEVELS do
  lab, nrm, N := Explode(L);
  if nrm gt maxnorm or nrm lt minnorm then continue; end if;
  M := Ceiling(LFC * Sqrt(DF^2 * nrm));
  LP := [p : p in LFPRIMES | Norm(p[2]) le (euleronly select 250 else M)];
  error if not euleronly and #LP eq #LFPRIMES and Norm(LFPRIMES[#LFPRIMES][2]) lt M, "LFPRIMES does not reach norm", M;
  LP cat:= [p : p in LPRIMES | p[1] notin [q[1] : q in LP]];
  H := HeckeCharacterGroup(N, [1..Degree(F)]);
  for k in WTS do
    seen := [];
    for chi in Elements(H) do
      if Order(chi) lt minorder or Order(chi) gt maxorder or not IsCompatibleWeight(chi, k) then continue; end if;
      if chi in seen then continue; end if;
      seen cat:= [chi^a : a in [1..Order(chi)] | Gcd(a, Order(chi)) eq 1];
      t0 := Cputime();
      M0 := HilbertCuspForms(F, N, chi, k : QuaternionOrder := QO);
      if Dimension(M0) eq 0 then continue; end if;
      Mn := HeckeCharacterSubspace(NewSubspace(M0), chi);
      if Dimension(Mn) eq 0 then continue; end if;
      forms := [];
      for S in NewformDecomposition(Mn) do
        f := Eigenform(S);
        K := HeckeEigenvalueField(S);
        Ka := Type(K) eq FldRat select K else AbsoluteField(K);
        ev := [Ka!HeckeEigenvalue(f, p[2]) : p in PRIMES[1..NP]];
        lev := [Ka!HeckeEigenvalue(f, p[2]) : p in LP];
        fgen := #Set(k) gt 1 select QSeqS(Eltseq(Ka!(K!F.1))) else "null";
        Append(~forms, Sprintf("{\"dim\":%o,\"poly\":%o,\"traces\":%o,\"fgen\":%o,\"lev\":[%o]}",
          Degree(K), QSeqS(Eltseq(DefiningPolynomial(Ka))), QSeqS([Trace(a) : a in ev]), fgen,
          Join([QSeqS(Eltseq(a)) : a in lev], ",")));
      end for;
      fprintf fh, "{\"places\":%o,\"level_label\":\"%o\",\"level_norm\":%o,\"weight\":%o,\"char_order\":%o,\"char_exps\":%o,\"nmax\":%o,\"lprimes\":%o,\"time\":%o,\"forms\":[%o]}\n",
        PLACES, lab, nrm, SeqS(k), Order(chi), SeqS([chiexp(chi, p, N) : p in PRIMES[1..30]]),
        M, QSeqS([p[1] : p in LP]), Cputime(t0), Join(forms, ",");
      Flush(fh);
      printf "%o %o order %o: dim %o, %o primes, %o s, %o MB\n", lab, k, Order(chi), Dimension(Mn), #LP,
        Cputime(t0), GetMemoryUsage() div 2^20;
    end for;
  end for;
end for;
delete fh;
print "done";
