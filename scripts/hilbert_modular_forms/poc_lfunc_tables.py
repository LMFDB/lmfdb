"""
Build (and optionally load) the proof of concept's L-function tables in the schemas of
lfunc_lfunctions and lfunc_instances (see lmfdb/lfunctions/LfunctionPoC.py), from the computed
L-functions of embeddings of Hilbert newforms (hmf_lfunc_test) and of primitive Hecke characters
(char_hecke_lfunc_test).

* Objects with the same L-function (same prelabel and the same first zeros, e.g. a Hecke
  character and its conjugate under the automorphism of the field) get one L-function row and
  one instance row each.
* An L-function the LMFDB has keeps its Lhash and label; the others get the Lhash
  "poc-<label of the first object giving it>".
* conjugate is the Lhash of the dual L-function: that of the object of the same orbit whose
  first zero is the first zero of the dual.

    sage -python scripts/hilbert_modular_forms/poc_lfunc_tables.py <outdir> [--load <suffix>]

writes <outdir>/lfunc_lfunctions_poc.jsonl and <outdir>/lfunc_instances_poc.jsonl, and with
--load replaces the contents of lfunc_lfunctions_poc<suffix> and lfunc_instances_poc<suffix>,
creating them with the column types of lfunc_lfunctions and lfunc_instances.
"""
import json
import os
import sys

sys.path.insert(0, os.getcwd())

from lmfdb import db
from lmfdb.lfunctions.LfunctionPoC import poc_to_lfunc, origin_url, HMF_LFUNC_TABLE, CHAR_LFUNC_TABLE

SOURCES = [("HMF", HMF_LFUNC_TABLE, "hecke_orbit_label"), ("HECKE", CHAR_LFUNC_TABLE, "orbit_label")]


def zkey(zeros, n=3):
    return tuple(round(float(z), 9) for z in zeros[:n])


def build():
    rows = []   # (kind, orbit column, computed row)
    for kind, table, col in SOURCES:
        rows += [(kind, col, R) for R in db[table].search({})]
    # group the objects by L-function
    groups = {}
    for kind, col, R in rows:
        key = (R["prelabel"], R["conductor"], zkey(R["positive_zeros"]))
        groups.setdefault(key, []).append((kind, col, R))
    lmfdb_hash = {}
    labels = sorted({R["lmfdb_label"] for _, _, R in rows if R.get("lmfdb_label")})
    for i in range(0, len(labels), 500):
        for r in db.lfunc_lfunctions.search({"label": {"$in": labels[i:i + 500]}}, ["label", "Lhash"]):
            lmfdb_hash[r["label"]] = r["Lhash"]
    hash_of = {}   # object label -> Lhash
    for key, objs in groups.items():
        objs.sort(key=lambda t: t[2]["label"])
        labs = {R.get("lmfdb_label") for _, _, R in objs}
        assert len(labs) == 1, ("objects with one L-function but different LMFDB labels", key, labs)
        lab = labs.pop()
        h = lmfdb_hash[lab] if lab else "poc-" + objs[0][2]["label"]
        for _, _, R in objs:
            hash_of[R["label"]] = h
    # duals: by orbit and first zero
    by_orbit = {}
    for kind, col, R in rows:
        if R["positive_zeros"]:
            by_orbit.setdefault((kind, R[col]), []).append(R)
    lrows, irows = [], []
    for key, objs in groups.items():
        kind, col, R = objs[0]
        h = hash_of[R["label"]]
        conj = None
        if not R["self_dual"]:
            z = float(R["dual_zeros"][0])
            mates = [S for S in by_orbit[(kind, R[col])] if abs(float(S["positive_zeros"][0]) - z) < 1e-9]
            assert mates, ("no dual", R["label"])
            conj = hash_of[mates[0]["label"]]
        L = poc_to_lfunc(kind, R, h, conj)
        lrows.append(L)
        for k, _, S in objs:
            irows.append({"url": origin_url(k, S["label"]), "Lhash": h, "label": S.get("lmfdb_label"),
                          "type": k, "Lhash_array": [h], "factors": None})
    # every conjugate is a row here or in lfunc_lfunctions
    ours = {L["Lhash"] for L in lrows}
    assert all(L["conjugate"] is None or L["conjugate"] in ours or L["label"] for L in lrows)
    return lrows, irows


def make_table(name, like, cols, description):
    if name in db.tablenames:
        return db[name]
    types = db[like].col_type
    search = {}
    for c in cols:
        search.setdefault(types[c], []).append(c)
    db.create_table(name, search, "Lhash" if "conjugate" in cols else "url", table_description=description,
                    col_description={c: "as in %s" % like for c in cols})
    return db[name]


def main(outdir, *args):
    lrows, irows = build()
    os.makedirs(outdir, exist_ok=True)
    for name, rs in [("lfunc_lfunctions_poc", lrows), ("lfunc_instances_poc", irows)]:
        with open(os.path.join(outdir, name + ".jsonl"), "w") as f:
            for r in rs:
                f.write(json.dumps(r) + "\n")
    print(len(lrows), "L-functions,", len(irows), "objects,", sum(1 for L in lrows if L["label"]), "in lfunc_lfunctions")
    if "--load" in args:
        suffix = args[args.index("--load") + 1]
        for name, like, rs, desc in [
                ("lfunc_lfunctions_poc" + suffix, "lfunc_lfunctions", lrows,
                 "L-functions of the Hilbert modular forms and Hecke characters proof of concept, as lfunc_lfunctions"),
                ("lfunc_instances_poc" + suffix, "lfunc_instances", irows,
                 "Objects of the Hilbert modular forms and Hecke characters proof of concept and their L-functions, as lfunc_instances")]:
            T = make_table(name, like, list(rs[0]), desc)
            T.delete({})
            T.insert_many(rs)
            print(name, T.count())


if __name__ == "__main__":
    main(*sys.argv[1:])
