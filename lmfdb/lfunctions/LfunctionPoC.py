"""
L-functions of the Hilbert modular forms and Hecke characters proof of concept, in the shape of
the LMFDB's own L-function data, so that the generic L-function page (Lfunction.html, through
Lfunction_from_db) renders them.

The data are two tables with the schemas of lfunc_lfunctions and lfunc_instances:

* POC_LFUNC_TABLE: one row per L-function, with the columns of lfunc_lfunctions that the page
  uses.  An L-function the LMFDB already has keeps its Lhash and label there; the others get the
  Lhash "poc-<label of the first object giving it>" and no label.
* POC_INSTANCE_TABLE: one row per object (an embedding of a Hilbert newform, or a Hecke
  character), with its url (as in lfunc_instances, without the leading /), the Lhash, the
  label if any, and the type (HMF or HECKE).

They are built by scripts/hilbert_modular_forms/poc_lfunc_tables.py from the computed rows
(hmf_lfunc_test and char_hecke_lfunc_test), with poc_to_lfunc below.  Until they exist, the
rows are converted on the fly from those tables, one object at a time.
"""
from math import pi, exp

from lmfdb import db
from .Lfunction import Lfunction_from_db, makeLfromdata
from .LfunctionDatabase import get_lfunction_by_Lhash

POC_LFUNC_TABLE = "lfunc_lfunctions_poc_test"
POC_INSTANCE_TABLE = "lfunc_instances_poc_test"
HMF_LFUNC_TABLE = "hmf_lfunc_test"
CHAR_LFUNC_TABLE = "char_hecke_lfunc_test"


def _digamma(x):
    """psi(x) for x > 0, by the recurrence and the asymptotic series."""
    from math import log
    r = 0.0
    while x < 6:
        r -= 1 / x
        x += 1
    f = 1 / (x * x)
    return r + log(x) - 1 / (2 * x) - f * (1 / 12 - f * (1 / 120 - f * (1 / 252 - f * (1 / 240 - f / 132))))


def analytic_conductor(N, mu_analytic, nu_analytic):
    """The analytic conductor of the LMFDB: N times exp(psi((1/2 + mu)/2))/pi for each
    Gamma_R(s + mu) and exp(2 psi(1/2 + nu))/(2 pi)^2 for each Gamma_C(s + nu)."""
    a = float(N)
    for m in mu_analytic:
        a *= exp(_digamma((0.5 + m) / 2)) / pi
    for n in nu_analytic:
        a *= exp(2 * _digamma(0.5 + n)) / (4 * pi * pi)
    return a


def origin_url(kind, label):
    """The object's url as in lfunc_instances (no leading /), from its label."""
    if kind == "HMF":
        flabel, cj = label.rsplit("-", 1)
        field, level, weight, char, orbit = flabel.split("-")
        return "ModularForm/GL2/TotallyReal/%s/%s/%s/%s/%s/%s" % (field, level, weight, char, orbit,
                                                                   "/".join(cj.split(".")))
    orbit_label, index = label.rsplit(".", 1)
    field, modulus, orbit = orbit_label.split("-")
    return "Character/Hecke/%s/%s/%s/%s" % (field, modulus, orbit, index)


def _encode_factors(factors):
    """Euler factors [[re, im], ...] as integers if they all are (coefficient field 1.1.1.1),
    else as pairs of floats (CDF)."""
    def is_int(z):
        return abs(z[1]) < 1e-6 * max(1, abs(z[0])) and abs(z[0] - round(z[0])) < 1e-6 * max(1, abs(z[0]))
    if all(is_int(z) for f in factors for z in f):
        return [[int(round(z[0])) for z in f] for f in factors], "1.1.1.1"
    # a part negligible against its own coefficient (rounding noise) is 0
    def clean(z):
        s = abs(complex(*z))
        return [0.0 if abs(x) < 1e-12 * max(1.0, s) else float(x) for x in z]
    return [[clean(z) for z in f] for f in factors], "CDF"


def _root_number(eps, self_dual):
    re_, im_ = float(eps[0]), float(eps[1])
    if self_dual or abs(im_) < 1e-20:
        return str(int(round(re_)))
    return "%.20g %s %.20g*I" % (re_, "-" if im_ < 0 else "+", abs(im_))


def poc_to_lfunc(kind, R, Lhash, conjugate=None):
    """The lfunc_lfunctions row of the computed row R (of HMF_LFUNC_TABLE if kind is HMF, else
    of CHAR_LFUNC_TABLE), with this Lhash and the Lhash of its dual (None if self-dual)."""
    mw = R["motivic_weight"]
    if kind == "HMF":
        # Gamma_C(s + (k_i - 1)/2) in the analytic normalization; stored arithmetically
        nus = [(n - mw) / 2 for n in R["nu_real_doubled"]]
        mus = []
        cc = R["prelabel"].split("-")[2]
        accuracy = R.get("target_prec") or 100
    else:
        # Gamma_R(s)Gamma_R(s + 1) = Gamma_C(s), as the LMFDB writes it
        mus = sorted(R["mu_real"])
        nus = []
        while 0 in mus and 1 in mus:
            mus.remove(0)
            mus.remove(1)
            nus.append(0)
        cc = R["central_character"]
        accuracy = R.get("target_prec") or 100
    an = mw / 2
    # the Euler factors at the first primes, in order, up to the first one missing
    from sage.all import prime_range
    primes, factors = [], []
    by_p = dict(zip(R["euler_primes"], R["euler_factors"]))
    for p in prime_range(1000):
        if p not in by_p:
            break
        primes.append(int(p))
        factors.append(by_p[p])
    euler, field = _encode_factors(factors)
    bad = [[p, e] for p, e in zip(primes, euler) if p in (R.get("bad_primes") or [])]
    rational = field == "1.1.1.1" and bool(R["self_dual"])
    label = R.get("lmfdb_label")
    pre = R.get("prelabel")
    return {
        "Lhash": Lhash, "label": label, "prelabel": pre,
        "index": int(label.rsplit("-", 1)[1]) if label else None,
        "spectral_label": "-".join(pre.split("-")[3:]) if pre else None,
        "origin": origin_url(kind, R["label"]), "types": [kind],
        "algebraic": True, "degree": R["degree"], "conductor": R["conductor"],
        "analytic_conductor": analytic_conductor(R["conductor"], [an + m for m in mus], [an + n for n in nus]),
        "central_character": cc, "primitive": None, "rational": rational,
        "self_dual": bool(R["self_dual"]), "conjugate": conjugate,
        "root_number": _root_number(R["root_number"], R["self_dual"]),
        "order_of_vanishing": R["rank"], "leading_term": R.get("leading_term"),
        "motivic_weight": mw, "analytic_normalization": float(an),
        "gamma_factors": [mus, nus], "mu_real": mus, "nu_real_doubled": [int(2 * (an + n)) for n in nus],
        "coefficient_field": field, "euler_factors": euler, "bad_lfactors": bad,
        "bad_primes": [int(p) for p in (R.get("bad_primes") or [])],
        "positive_zeros": R["positive_zeros"], "accuracy": accuracy,
        "z1": R["positive_zeros"][0] if R["positive_zeros"] else None,
        "plot_delta": R.get("plot_delta"), "plot_values": R.get("plot_values"),
        "trace_hash": None,
    }


def poc_lhash(kind, R):
    """The Lhash of the L-function of the computed row R: the LMFDB's when it has it."""
    if R.get("lmfdb_label"):
        h = db.lfunc_lfunctions.lucky({"label": R["lmfdb_label"]}, "Lhash")
        if h:
            return h
    return "poc-" + R["label"]


def dual_row(kind, R):
    """The computed row of the dual L-function: the object of the same orbit whose first zero
    is the first zero of R's dual."""
    if R["self_dual"] or not R.get("dual_zeros"):
        return None
    table, col = (HMF_LFUNC_TABLE, "hecke_orbit_label") if kind == "HMF" else (CHAR_LFUNC_TABLE, "orbit_label")
    z = float(R["dual_zeros"][0])
    for S in db[table].search({col: R[col]}):
        if S["positive_zeros"] and abs(float(S["positive_zeros"][0]) - z) < 1e-9:
            return S
    return None


def _source(url):
    """(kind, computed row) of the object with this url, from the computed tables."""
    parts = url.strip("/").split("/")
    if parts[0] == "ModularForm":
        field, level, weight, char, orbit, c, j = parts[3:10]
        label = "%s-%s-%s-%s-%s-%s.%s" % (field, level, weight, char, orbit, c, j)
        return "HMF", (db[HMF_LFUNC_TABLE].lookup(label) if HMF_LFUNC_TABLE in db.tablenames else None)
    field, modulus, orbit, index = parts[2:6]
    label = "%s-%s-%s.%s" % (field, modulus, orbit, index)
    return "HECKE", (db[CHAR_LFUNC_TABLE].lookup(label) if CHAR_LFUNC_TABLE in db.tablenames else None)


def poc_instance(url):
    """The instance row (url, Lhash, label, type) of the object with this url, or None."""
    url = url.strip("/")
    if POC_INSTANCE_TABLE in db.tablenames:
        return db[POC_INSTANCE_TABLE].lucky({"url": url})
    kind, R = _source(url)
    if R is None:
        return None
    return {"url": url, "Lhash": poc_lhash(kind, R), "label": R.get("lmfdb_label"), "type": kind}


def poc_lfunction(Lhash):
    """The lfunc_lfunctions-shaped row with this Lhash: ours, else the LMFDB's."""
    if POC_LFUNC_TABLE in db.tablenames:
        r = db[POC_LFUNC_TABLE].lucky({"Lhash": Lhash})
        if r is not None:
            return r
    elif Lhash.startswith("poc-"):
        label = Lhash[4:]
        kind = "HECKE" if label.count("-") == 2 else "HMF"
        R = db[HMF_LFUNC_TABLE if kind == "HMF" else CHAR_LFUNC_TABLE].lookup(label)
        if R is not None:
            D = dual_row(kind, R)
            return poc_to_lfunc(kind, R, Lhash, poc_lhash(kind, D) if D else None)
    return get_lfunction_by_Lhash(Lhash)


def poc_instances(Lhash):
    """The instance rows of the objects with the L-function of this Lhash."""
    if POC_INSTANCE_TABLE in db.tablenames:
        return list(db[POC_INSTANCE_TABLE].search({"Lhash": Lhash}))
    if Lhash.startswith("poc-"):
        label = Lhash[4:]
        kind = "HECKE" if label.count("-") == 2 else "HMF"
        return [{"url": origin_url(kind, label), "Lhash": Lhash, "label": None, "type": kind}]
    return []


def object_name(inst):
    """The name of the object of an instance row, as on its page."""
    parts = inst["url"].split("/")
    if inst["type"] == "HMF":
        field, level, weight, char, orbit, c, j = parts[3:10]
        return "Hilbert cusp form %s-%s-%s-%s-%s-%s.%s" % (field, level, weight, char, orbit, c, j)
    field, modulus, orbit, index = parts[2:6]
    return "Hecke character %s-%s-%s.%s" % (field, modulus, orbit, index)


class Lfunction_PoC(Lfunction_from_db):
    """An L-function of the proof of concept, by the url of an object giving it (as in
    lfunc_instances), rendered by the generic L-function page.  For one the LMFDB has, the
    route redirects to its page there instead."""
    def __init__(self, url):
        inst = poc_instance(url)
        if inst is None:
            raise KeyError("No L-function of the proof of concept for the object %s" % url)
        self.numcoeff = 30
        self.lfunc_data = poc_lfunction(inst["Lhash"])
        self.poc_instances = poc_instances(inst["Lhash"])
        self.poc_url = url
        makeLfromdata(self, get_by_Lhash=poc_lfunction)
        self._set_knowltype()
        self.credit = ''
        self.label = self.lfunc_data.get("label")
        if not self.label:
            # no label: none in the properties box
            del self.label
        self.info = self.general_webpagedata()
        self.object_label = object_name(inst).split()[-1]
        self.info["title"] = "L-function of the %s" % object_name(inst)
        if self.primitive is None:
            # the generic page reads None as no
            self.info["primitive"] = "not determined"

    @property
    def bread(self):
        from flask import url_for
        return [("L-functions", url_for(".index")),
                (str(self.degree), url_for(".by_url_degree_conductor_character_spectral", degree=self.degree)),
                (self.object_label, " ")]

    @property
    def origins(self):
        return [(object_name(i), "/" + i["url"]) for i in self.poc_instances]

    @property
    def friends(self):
        return [("Dual L-function", self.dual_link)] if not self.selfdual and hasattr(self, "dual_link") else []

    @property
    def factors_origins(self):
        return []

    @property
    def downloads(self):
        return []
