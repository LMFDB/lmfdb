"""
Replace the stored Euler factors of L-function rows by those of an lfunctions.py
--euler-only run, which has a_P at every prime above p < 114.

    python3 scripts/hilbert_modular_forms/merge_euler_factors.py <rows .jsonl> <euler-only .jsonl> <out .jsonl>

Every row must have a counterpart with the same label and prelabel, and at every p where
both have a factor the two must agree to 1e-10 (relative to p^(degree * weight / 2)); the new
factors must include all the old primes.  Rows are otherwise unchanged.
"""
import json
import sys


def main(rows_path, euler_path, out_path):
    new = {r["label"]: r for r in map(json.loads, open(euler_path))}
    rows = [json.loads(l) for l in open(rows_path)]
    added = compared = 0
    for r in rows:
        n = new.pop(r["label"], None)
        if n is None:
            raise ValueError("no Euler factors for %s" % r["label"])
        if n["prelabel"] != r["prelabel"]:
            raise ValueError("%s: prelabel %s, now %s" % (r["label"], r["prelabel"], n["prelabel"]))
        old = dict(zip(r["euler_primes"], r["euler_factors"]))
        fresh = dict(zip(n["euler_primes"], n["euler_factors"]))
        if not set(old) <= set(fresh):
            raise ValueError("%s: primes %s lost" % (r["label"], sorted(set(old) - set(fresh))))
        scale = lambda p: float(p) ** (r["degree"] * r["motivic_weight"] / 2.0)
        for p, c in old.items():
            d = fresh[p]
            if len(c) != len(d) or any(abs(complex(*a) - complex(*b)) > 1e-10 * scale(p) for a, b in zip(c, d)):
                raise ValueError("%s: the factors at %d differ: %s, %s" % (r["label"], p, c, d))
            compared += 1
        added += len(fresh) - len(old)
        r["euler_primes"], r["euler_factors"] = n["euler_primes"], n["euler_factors"]
    if new:
        raise ValueError("%d Euler factor rows with no L-function row, e.g. %s" % (len(new), sorted(new)[:3]))
    with open(out_path, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    print("%d rows: %d factors agree, %d added" % (len(rows), compared, added))


if __name__ == "__main__":
    main(*sys.argv[1:4])
