// Export Hilbert cusp form data over Q(sqrt5) for the LMFDB proof of concept.
// Run from the root of a hilbertmodularforms checkout (branch with PR #606):
//   magma -b out:=<file> [minnorm:=<b>] maxnorm:=<B> weights:=<"2,2;3,3"> export.m
_ := eval (Read("config.m") cat "return true;");
P<x> := PolynomialRing(Rationals()); F<w> := NumberField(x^2-x-1); ZF := Integers(F);
PRIMES := [<"4.1", ideal<ZF | 2, 0>>, <"5.1", ideal<ZF | 5, w + 2>>, <"9.1", ideal<ZF | 3, 0>>, <"11.1", ideal<ZF | 11, w + 3>>, <"11.2", ideal<ZF | 11, w + 7>>, <"19.1", ideal<ZF | 19, w + 4>>, <"19.2", ideal<ZF | 19, w + 14>>, <"29.1", ideal<ZF | 29, w + 5>>, <"29.2", ideal<ZF | 29, w + 23>>, <"31.1", ideal<ZF | 31, w + 12>>, <"31.2", ideal<ZF | 31, w + 18>>, <"41.1", ideal<ZF | 41, w + 6>>, <"41.2", ideal<ZF | 41, w + 34>>, <"49.1", ideal<ZF | 7, 0>>, <"59.1", ideal<ZF | 59, w + 25>>, <"59.2", ideal<ZF | 59, w + 33>>, <"61.1", ideal<ZF | 61, w + 17>>, <"61.2", ideal<ZF | 61, w + 43>>, <"71.1", ideal<ZF | 71, w + 8>>, <"71.2", ideal<ZF | 71, w + 62>>, <"79.1", ideal<ZF | 79, w + 29>>, <"79.2", ideal<ZF | 79, w + 49>>, <"89.1", ideal<ZF | 89, w + 9>>, <"89.2", ideal<ZF | 89, w + 79>>, <"101.1", ideal<ZF | 101, w + 22>>, <"101.2", ideal<ZF | 101, w + 78>>, <"109.1", ideal<ZF | 109, w + 10>>, <"109.2", ideal<ZF | 109, w + 98>>, <"131.1", ideal<ZF | 131, w + 11>>, <"131.2", ideal<ZF | 131, w + 119>>, <"139.1", ideal<ZF | 139, w + 63>>, <"139.2", ideal<ZF | 139, w + 75>>, <"149.1", ideal<ZF | 149, w + 40>>, <"149.2", ideal<ZF | 149, w + 108>>, <"151.1", ideal<ZF | 151, w + 27>>, <"151.2", ideal<ZF | 151, w + 123>>, <"169.1", ideal<ZF | 13, 0>>, <"179.1", ideal<ZF | 179, w + 74>>, <"179.2", ideal<ZF | 179, w + 104>>, <"181.1", ideal<ZF | 181, w + 13>>, <"181.2", ideal<ZF | 181, w + 167>>, <"191.1", ideal<ZF | 191, w + 88>>, <"191.2", ideal<ZF | 191, w + 102>>, <"199.1", ideal<ZF | 199, w + 61>>, <"199.2", ideal<ZF | 199, w + 137>>, <"211.1", ideal<ZF | 211, w + 32>>, <"211.2", ideal<ZF | 211, w + 178>>, <"229.1", ideal<ZF | 229, w + 81>>, <"229.2", ideal<ZF | 229, w + 147>>, <"239.1", ideal<ZF | 239, w + 15>>, <"239.2", ideal<ZF | 239, w + 223>>, <"241.1", ideal<ZF | 241, w + 51>>, <"241.2", ideal<ZF | 241, w + 189>>, <"251.1", ideal<ZF | 251, w + 117>>, <"251.2", ideal<ZF | 251, w + 133>>, <"269.1", ideal<ZF | 269, w + 71>>, <"269.2", ideal<ZF | 269, w + 197>>, <"271.1", ideal<ZF | 271, w + 16>>, <"271.2", ideal<ZF | 271, w + 254>>, <"281.1", ideal<ZF | 281, w + 37>>, <"281.2", ideal<ZF | 281, w + 243>>, <"289.1", ideal<ZF | 17, 0>>, <"311.1", ideal<ZF | 311, w + 58>>, <"311.2", ideal<ZF | 311, w + 252>>, <"331.1", ideal<ZF | 331, w + 116>>, <"331.2", ideal<ZF | 331, w + 214>>, <"349.1", ideal<ZF | 349, w + 143>>, <"349.2", ideal<ZF | 349, w + 205>>, <"359.1", ideal<ZF | 359, w + 105>>, <"359.2", ideal<ZF | 359, w + 253>>, <"379.1", ideal<ZF | 379, w + 19>>, <"379.2", ideal<ZF | 379, w + 359>>, <"389.1", ideal<ZF | 389, w + 151>>, <"389.2", ideal<ZF | 389, w + 237>>, <"401.1", ideal<ZF | 401, w + 111>>, <"401.2", ideal<ZF | 401, w + 289>>, <"409.1", ideal<ZF | 409, w + 129>>, <"409.2", ideal<ZF | 409, w + 279>>, <"419.1", ideal<ZF | 419, w + 20>>, <"419.2", ideal<ZF | 419, w + 398>>];
LEVELS := [<"1.1", 1, ideal<ZF | 1>>, <"4.1", 4, ideal<ZF | 2>>, <"5.1", 5, ideal<ZF | -2*w + 1>>, <"9.1", 9, ideal<ZF | 3>>, <"11.1", 11, ideal<ZF | 3*w - 2>>, <"11.2", 11, ideal<ZF | 3*w - 1>>, <"16.1", 16, ideal<ZF | 4>>, <"19.1", 19, ideal<ZF | 4*w - 3>>, <"19.2", 19, ideal<ZF | -4*w + 1>>, <"20.1", 20, ideal<ZF | -4*w + 2>>, <"25.1", 25, ideal<ZF | 5>>, <"29.1", 29, ideal<ZF | w + 5>>, <"29.2", 29, ideal<ZF | w - 6>>, <"31.1", 31, ideal<ZF | -5*w + 2>>, <"31.2", 31, ideal<ZF | -5*w + 3>>, <"36.1", 36, ideal<ZF | 6>>, <"41.1", 41, ideal<ZF | w + 6>>, <"41.2", 41, ideal<ZF | w - 7>>, <"44.1", 44, ideal<ZF | 6*w - 4>>, <"44.2", 44, ideal<ZF | 6*w - 2>>, <"45.1", 45, ideal<ZF | -6*w + 3>>, <"49.1", 49, ideal<ZF | 7>>, <"55.1", 55, ideal<ZF | w - 8>>, <"55.2", 55, ideal<ZF | -w - 7>>, <"59.1", 59, ideal<ZF | -7*w + 2>>, <"59.2", 59, ideal<ZF | -7*w + 5>>, <"61.1", 61, ideal<ZF | -7*w + 3>>, <"61.2", 61, ideal<ZF | -7*w + 4>>, <"64.1", 64, ideal<ZF | 8>>, <"71.1", 71, ideal<ZF | w + 8>>, <"71.2", 71, ideal<ZF | w - 9>>, <"76.1", 76, ideal<ZF | 8*w - 6>>, <"76.2", 76, ideal<ZF | -8*w + 2>>, <"79.1", 79, ideal<ZF | 8*w - 5>>, <"79.2", 79, ideal<ZF | 8*w - 3>>, <"80.1", 80, ideal<ZF | -8*w + 4>>, <"81.1", 81, ideal<ZF | 9>>, <"89.1", 89, ideal<ZF | w + 9>>, <"89.2", 89, ideal<ZF | w - 10>>, <"95.1", 95, ideal<ZF | 2*w - 11>>, <"95.2", 95, ideal<ZF | -2*w - 9>>, <"99.1", 99, ideal<ZF | 9*w - 6>>, <"99.2", 99, ideal<ZF | 9*w - 3>>, <"100.1", 100, ideal<ZF | 10>>, <"101.1", 101, ideal<ZF | -9*w + 4>>, <"101.2", 101, ideal<ZF | -9*w + 5>>, <"109.1", 109, ideal<ZF | w + 10>>, <"109.2", 109, ideal<ZF | w - 11>>, <"116.1", 116, ideal<ZF | 2*w + 10>>, <"116.2", 116, ideal<ZF | 2*w - 12>>, <"121.1", 121, ideal<ZF | 10*w - 3>>, <"121.2", 121, ideal<ZF | 11>>, <"121.3", 121, ideal<ZF | 10*w - 7>>, <"124.1", 124, ideal<ZF | -10*w + 4>>, <"124.2", 124, ideal<ZF | -10*w + 6>>, <"125.1", 125, ideal<ZF | -10*w + 5>>, <"131.1", 131, ideal<ZF | w + 11>>, <"131.2", 131, ideal<ZF | w - 12>>, <"139.1", 139, ideal<ZF | 2*w - 13>>, <"139.2", 139, ideal<ZF | -2*w - 11>>, <"144.1", 144, ideal<ZF | 12>>, <"145.1", 145, ideal<ZF | 11*w - 3>>, <"145.2", 145, ideal<ZF | 11*w - 8>>, <"149.1", 149, ideal<ZF | 11*w - 7>>, <"149.2", 149, ideal<ZF | 11*w - 4>>, <"151.1", 151, ideal<ZF | -11*w + 5>>, <"151.2", 151, ideal<ZF | -11*w + 6>>, <"155.1", 155, ideal<ZF | w + 12>>, <"155.2", 155, ideal<ZF | w - 13>>, <"164.1", 164, ideal<ZF | 2*w + 12>>, <"164.2", 164, ideal<ZF | 2*w - 14>>, <"169.1", 169, ideal<ZF | 13>>, <"171.1", 171, ideal<ZF | 12*w - 9>>, <"171.2", 171, ideal<ZF | -12*w + 3>>, <"176.1", 176, ideal<ZF | 12*w - 8>>, <"176.2", 176, ideal<ZF | 12*w - 4>>, <"179.1", 179, ideal<ZF | -12*w + 7>>, <"179.2", 179, ideal<ZF | 12*w - 5>>, <"180.1", 180, ideal<ZF | -12*w + 6>>, <"181.1", 181, ideal<ZF | w + 13>>, <"181.2", 181, ideal<ZF | w - 14>>, <"191.1", 191, ideal<ZF | 2*w - 15>>, <"191.2", 191, ideal<ZF | -2*w - 13>>, <"196.1", 196, ideal<ZF | 14>>, <"199.1", 199, ideal<ZF | 3*w - 16>>, <"199.2", 199, ideal<ZF | -3*w - 13>>, <"205.1", 205, ideal<ZF | -13*w + 4>>, <"205.2", 205, ideal<ZF | -13*w + 9>>, <"209.1", 209, ideal<ZF | -13*w + 5>>, <"209.2", 209, ideal<ZF | w + 14>>, <"209.3", 209, ideal<ZF | w - 15>>, <"209.4", 209, ideal<ZF | 13*w - 8>>, <"211.1", 211, ideal<ZF | -13*w + 6>>, <"211.2", 211, ideal<ZF | -13*w + 7>>, <"220.1", 220, ideal<ZF | 2*w - 16>>, <"220.2", 220, ideal<ZF | -2*w - 14>>, <"225.1", 225, ideal<ZF | 15>>, <"229.1", 229, ideal<ZF | 3*w + 14>>, <"229.2", 229, ideal<ZF | -3*w + 17>>, <"236.1", 236, ideal<ZF | -14*w + 4>>, <"236.2", 236, ideal<ZF | -14*w + 10>>, <"239.1", 239, ideal<ZF | w + 15>>, <"239.2", 239, ideal<ZF | w - 16>>, <"241.1", 241, ideal<ZF | 14*w - 9>>, <"241.2", 241, ideal<ZF | 14*w - 5>>, <"244.1", 244, ideal<ZF | -14*w + 6>>, <"244.2", 244, ideal<ZF | -14*w + 8>>, <"245.1", 245, ideal<ZF | -14*w + 7>>, <"251.1", 251, ideal<ZF | 2*w - 17>>, <"251.2", 251, ideal<ZF | -2*w - 15>>, <"256.1", 256, ideal<ZF | 16>>, <"261.1", 261, ideal<ZF | 3*w + 15>>, <"261.2", 261, ideal<ZF | 3*w - 18>>, <"269.1", 269, ideal<ZF | 15*w - 11>>, <"269.2", 269, ideal<ZF | 15*w - 4>>, <"271.1", 271, ideal<ZF | w + 16>>, <"271.2", 271, ideal<ZF | w - 17>>, <"275.1", 275, ideal<ZF | 15*w - 10>>, <"275.2", 275, ideal<ZF | 15*w - 5>>, <"279.1", 279, ideal<ZF | -15*w + 6>>, <"279.2", 279, ideal<ZF | -15*w + 9>>, <"281.1", 281, ideal<ZF | -15*w + 7>>, <"281.2", 281, ideal<ZF | -15*w + 8>>, <"284.1", 284, ideal<ZF | 2*w + 16>>, <"284.2", 284, ideal<ZF | 2*w - 18>>, <"289.1", 289, ideal<ZF | 17>>, <"295.1", 295, ideal<ZF | -3*w - 16>>, <"295.2", 295, ideal<ZF | 3*w - 19>>, <"304.1", 304, ideal<ZF | 16*w - 12>>, <"304.2", 304, ideal<ZF | -16*w + 4>>, <"305.1", 305, ideal<ZF | w + 17>>, <"305.2", 305, ideal<ZF | w - 18>>, <"311.1", 311, ideal<ZF | -16*w + 5>>, <"311.2", 311, ideal<ZF | -16*w + 11>>, <"316.1", 316, ideal<ZF | 16*w - 10>>, <"316.2", 316, ideal<ZF | 16*w - 6>>, <"319.1", 319, ideal<ZF | 16*w - 7>>, <"319.2", 319, ideal<ZF | -2*w - 17>>, <"319.3", 319, ideal<ZF | 2*w - 19>>, <"319.4", 319, ideal<ZF | -16*w + 9>>, <"320.1", 320, ideal<ZF | -16*w + 8>>, <"324.1", 324, ideal<ZF | 18>>, <"331.1", 331, ideal<ZF | 3*w + 17>>, <"331.2", 331, ideal<ZF | -3*w + 20>>, <"341.1", 341, ideal<ZF | w - 19>>, <"341.2", 341, ideal<ZF | 4*w - 21>>, <"341.3", 341, ideal<ZF | -4*w - 17>>, <"341.4", 341, ideal<ZF | w + 18>>, <"349.1", 349, ideal<ZF | -17*w + 12>>, <"349.2", 349, ideal<ZF | 17*w - 5>>, <"355.1", 355, ideal<ZF | 17*w - 6>>, <"355.2", 355, ideal<ZF | 17*w - 11>>, <"356.1", 356, ideal<ZF | 2*w + 18>>, <"356.2", 356, ideal<ZF | 2*w - 20>>, <"359.1", 359, ideal<ZF | -17*w + 10>>, <"359.2", 359, ideal<ZF | 17*w - 7>>, <"361.1", 361, ideal<ZF | -17*w + 8>>, <"361.2", 361, ideal<ZF | 19>>, <"361.3", 361, ideal<ZF | -17*w + 9>>, <"369.1", 369, ideal<ZF | 3*w + 18>>, <"369.2", 369, ideal<ZF | 3*w - 21>>, <"379.1", 379, ideal<ZF | w + 19>>, <"379.2", 379, ideal<ZF | w - 20>>, <"380.1", 380, ideal<ZF | 4*w - 22>>, <"380.2", 380, ideal<ZF | -4*w - 18>>, <"389.1", 389, ideal<ZF | -18*w + 5>>, <"389.2", 389, ideal<ZF | 18*w - 13>>, <"395.1", 395, ideal<ZF | 2*w - 21>>, <"395.2", 395, ideal<ZF | -2*w - 19>>, <"396.1", 396, ideal<ZF | 18*w - 12>>, <"396.2", 396, ideal<ZF | 18*w - 6>>, <"400.1", 400, ideal<ZF | 20>>, <"401.1", 401, ideal<ZF | -18*w + 7>>, <"401.2", 401, ideal<ZF | 18*w - 11>>, <"404.1", 404, ideal<ZF | -18*w + 8>>, <"404.2", 404, ideal<ZF | -18*w + 10>>, <"405.1", 405, ideal<ZF | -18*w + 9>>, <"409.1", 409, ideal<ZF | 3*w - 22>>, <"409.2", 409, ideal<ZF | -3*w - 19>>, <"419.1", 419, ideal<ZF | w + 20>>, <"419.2", 419, ideal<ZF | w - 21>>, <"421.1", 421, ideal<ZF | 4*w + 19>>, <"421.2", 421, ideal<ZF | -4*w + 23>>, <"431.1", 431, ideal<ZF | 19*w - 14>>, <"431.2", 431, ideal<ZF | 19*w - 5>>, <"436.1", 436, ideal<ZF | 2*w + 20>>, <"436.2", 436, ideal<ZF | 2*w - 22>>, <"439.1", 439, ideal<ZF | -19*w + 6>>, <"439.2", 439, ideal<ZF | -19*w + 13>>, <"441.1", 441, ideal<ZF | 21>>, <"445.1", 445, ideal<ZF | 19*w - 7>>, <"445.2", 445, ideal<ZF | -19*w + 12>>, <"449.1", 449, ideal<ZF | -19*w + 8>>, <"449.2", 449, ideal<ZF | 19*w - 11>>, <"451.1", 451, ideal<ZF | -19*w + 9>>, <"451.2", 451, ideal<ZF | 3*w + 20>>, <"451.3", 451, ideal<ZF | -3*w + 23>>, <"451.4", 451, ideal<ZF | -19*w + 10>>, <"461.1", 461, ideal<ZF | w + 21>>, <"461.2", 461, ideal<ZF | w - 22>>, <"464.1", 464, ideal<ZF | 4*w + 20>>, <"464.2", 464, ideal<ZF | 4*w - 24>>, <"475.1", 475, ideal<ZF | 20*w - 15>>, <"475.2", 475, ideal<ZF | -20*w + 5>>, <"479.1", 479, ideal<ZF | 2*w - 23>>, <"479.2", 479, ideal<ZF | -2*w - 21>>, <"484.1", 484, ideal<ZF | 20*w - 6>>, <"484.2", 484, ideal<ZF | 22>>, <"484.3", 484, ideal<ZF | 20*w - 14>>, <"491.1", 491, ideal<ZF | 20*w - 13>>, <"491.2", 491, ideal<ZF | 20*w - 7>>, <"495.1", 495, ideal<ZF | 3*w - 24>>, <"495.2", 495, ideal<ZF | -3*w - 21>>, <"496.1", 496, ideal<ZF | -20*w + 8>>, <"496.2", 496, ideal<ZF | -20*w + 12>>, <"499.1", 499, ideal<ZF | -20*w + 11>>, <"499.2", 499, ideal<ZF | 20*w - 9>>, <"500.1", 500, ideal<ZF | -20*w + 10>>];
maxnorm := StringToInteger(maxnorm);
minnorm := assigned minnorm select StringToInteger(minnorm) else 0;
WTS := [[StringToInteger(c) : c in Split(s, ",")] : s in Split(weights, ";")];
NP := 50;    // primes (in label order) at which eigenvalues are stored

function Q2S(q) return Sprintf("\"%o\"", q); end function;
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

fh := Open(out, "w");
for L in LEVELS do
  lab, nrm, N := Explode(L);
  if nrm gt maxnorm or nrm lt minnorm then continue; end if;
  H := HeckeCharacterGroup(N, [1, 2]);
  for k in WTS do
    for chi in Elements(H) do
      if Order(chi) gt 2 or not IsCompatibleWeight(chi, k) then continue; end if;
      t0 := Cputime();
      M := HilbertCuspForms(F, N, chi, k);
      dimS := Dimension(M);
      // NewSubspace does not remove oldforms when chi is nontrivial, so for those
      // spaces decompose only when no proper level carries the character.
      oldfree := true;
      if Order(chi) gt 1 then
        cond := Conductor(chi);
        for D in Divisors(N) do
          if D eq N or not (D subset cond) then continue; end if;
          HD := HeckeCharacterGroup(D, [1, 2]);
          // the character of modulus D inducing the same primitive character as chi
          cD := [c : c in Elements(HD) | forall{p : p in PRIMES[1..60] | N subset p[2] or c(p[2]) eq chi(p[2])}];
          if #cD gt 0 and Dimension(HilbertCuspForms(F, D, cD[1], k)) gt 0 then oldfree := false; break; end if;
        end for;
      end if;
      forms := [];
      if Order(chi) eq 1 or oldfree then
        Mn := NewSubspace(M);
        dimN := Dimension(Mn);
      else
        dimN := -1;   // not computed here: filled in by poc_rows.py
      end if;
      if dimN gt 0 then
        try
          for S in NewformDecomposition(Mn) do
            f := Eigenform(S);
            K := HeckeEigenvalueField(S);
            // For non-parallel weight K is an extension of F; store data in the absolute field.
            // The dimension is the degree over the field of definition of the weight.
            Ka := Type(K) eq FldRat select K else AbsoluteField(K);
            ev := [HeckeEigenvalue(f, p[2]) : p in PRIMES[1..NP]];
            Append(~forms, <Degree(K), Eltseq(DefiningPolynomial(Ka)),
                            [Trace(Ka!a) : a in ev], [Eltseq(Ka!a) : a in ev]>);
          end for;
        catch e
          printf "decomposition failed at %o %o (order %o): %o\n", lab, k, Order(chi), e`Object;
          forms := []; dimN := -1;
        end try;
      end if;
      fprintf fh, "{\"level_label\":\"%o\",\"level_norm\":%o,\"level_gens\":[%o],\"weight\":%o,\"char_order\":%o,\"char_exps\":%o,\"cusp_dim\":%o,\"new_dim\":%o,\"time\":%o,\"forms\":[%o]}\n",
        lab, nrm, Join([Sprintf("\"%o\"", g) : g in Generators(N)], ","), SeqS(k), Order(chi),
        SeqS([chiexp(chi, p, N) : p in PRIMES[1..30]]), dimS, dimN, Cputime(t0),
        Join([Sprintf("{\"dim\":%o,\"poly\":%o,\"traces\":%o,\"ev\":[%o]}", f[1], QSeqS(f[2]), QSeqS(f[3]),
               Join([QSeqS(e) : e in f[4]], ",")) : f in forms], ",");
      Flush(fh);
    end for;
  end for;
end for;
delete fh;
print "done";
quit;
