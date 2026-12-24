"""
Match the rational newforms of parallel weight 2 and trivial character in hmf_newforms<suffix>
with the isogeny classes of elliptic curves over the same field in ec_nfcurves.

    sage -python scripts/hilbert_modular_forms/ec_links.py <field> <out.jsonl> [suffix]

A form and an isogeny class match when the level of the form is the conductor of the curves and
a_p(f) = N(p) + 1 - #E(F_p) at every stored prime p not dividing it (the first 50 primes).  The
class is represented by its curve number 1.  Writes one row per form, {"label", "ec_class"}, with
ec_class null when no class matches, and stops if a form matches more than one class or a class
more than one form.  Prints the forms and the classes, at levels up to the largest level of the
tables, that matched nothing.
"""

import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.getcwd())

from sage.all import QQ, ZZ, NumberField, PolynomialRing, EllipticCurve

from lmfdb import db
from lmfdb.nfutils.psort import ideal_from_label, ideal_label


def main(field, outpath, suffix="_test"):
    coeffs = db.nf_fields.lookup(field, projection="coeffs")
    K = NumberField(PolynomialRing(QQ, "x")([ZZ(c) for c in coeffs]), "w")
    forms = list(db["hmf_newforms" + suffix].search(
        {"field_label": field, "is_cuspidal": True, "dim": 1, "char_order": 1, "weight": [2, 2]},
        ["label", "level_label", "level_norm"]))
    maxnorm = db["hmf_newspaces" + suffix].max(
        "level_norm", {"field_label": field, "weight": [2, 2], "char_order": 1})
    levels = {s["level_label"] for s in db["hmf_newspaces" + suffix].search(
        {"field_label": field, "weight": [2, 2], "char_order": 1, "is_cuspidal": True}, ["level_label"])}
    primes, ideals = None, {}

    def ideal(lab):
        if lab not in ideals:
            ideals[lab] = ideal_from_label(K, lab)
        return ideals[lab]

    fkeys = {}
    for f in forms:
        h = db["hmf_hecke_nf" + suffix].lookup(f["label"], ["hecke_primes", "eigenvalues", "field_poly"])
        assert len(h["field_poly"]) == 2, f["label"]
        primes = primes or h["hecke_primes"]
        assert h["hecke_primes"] == primes
        N = ideal(f["level_label"])
        ap = tuple(ZZ(QQ(e[0])) if not ideal(p).divides(N) else None
                   for p, e in zip(primes, h["eigenvalues"]))
        fkeys[f["label"]] = (f["level_label"], ap)
    by_key = Counter(fkeys.values())
    assert max(by_key.values(), default=1) == 1, "two forms with the same traces"
    form_of = {k: lab for lab, k in fkeys.items()}

    curves = list(db.ec_nfcurves.search({"field_label": field, "number": 1,
                                         "conductor_norm": {"$lte": maxnorm}},
                                        ["class_label", "conductor_label", "ainvs"]))
    # ec_nfcurves labels its conductors in the older convention of hmf_forms, which can differ
    # from the labels of lmfdb.nfutils.psort used by our tables (2.2.5.1: (w+7) is 55.1 there and
    # 55.2 here), so the level of a curve is the psort label of its conductor
    matched, unmatched_classes, nclasses = {}, [], 0
    for c in curves:
        E = EllipticCurve(K, [K([QQ(x) for x in a.split(",")]) for a in c["ainvs"].split(";")])
        N = E.conductor()
        level = ideal_label(N)
        if level not in levels:
            continue
        nclasses += 1
        ap = tuple(None if ideal(p).divides(N) else
                   ZZ(ideal(p).norm() + 1 - E.reduction(ideal(p)).cardinality()) for p in primes)
        lab = form_of.get((level, ap))
        if lab is None:
            unmatched_classes.append(c["class_label"])
        else:
            assert lab not in matched, (lab, matched.get(lab), c["class_label"])
            matched[lab] = c["class_label"]
    with open(outpath, "w") as out:
        for f in forms:
            out.write(json.dumps({"label": f["label"], "ec_class": matched.get(f["label"])}) + "\n")
    print("%s: %d rational forms, %d matched; classes at the stored levels: %d" %
          (field, len(forms), len(matched), nclasses))
    print("forms without a class:", [f["label"] for f in forms if f["label"] not in matched])
    print("classes without a form:", unmatched_classes)


if __name__ == "__main__":
    main(*sys.argv[1:])
