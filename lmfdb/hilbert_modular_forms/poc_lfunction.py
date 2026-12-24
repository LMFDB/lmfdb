"""
Pages for the L-functions computed for the proof of concept: those of the embeddings of
Hilbert newforms (hmf_lfunc_test) and of the primitive Hecke characters
(char_hecke_lfunc_test). The LMFDB's own L-function pages only cover what lfunc_lfunctions
has; these pages show every L-function we computed, and link to the LMFDB's page when it has
the same L-function.
"""
from flask import render_template, url_for

ERR_RH = 1 << 34


def _num(x, size, digits=10):
    """TeX of x, a part of a coefficient of absolute value size: None when negligible against it,
    exact when it is an integer to working precision, otherwise to the given significant digits."""
    if abs(x) <= 1e-9 * max(1.0, size):
        return None
    r = round(x)
    if abs(x - r) <= 1e-9 * max(1.0, size):
        return str(r)
    m, e = ("%%.%de" % (digits - 1) % x).split("e")
    e = int(e)
    if -3 <= e < digits:
        return ("%%.%df" % max(0, digits - 1 - e) % x).rstrip("0").rstrip(".")
    return r"%s \cdot 10^{%d}" % (m.rstrip("0").rstrip("."), e)


def coeff_tex(c):
    size = abs(complex(*c))
    re_, im_ = _num(c[0], size), _num(c[1], size)
    if im_ is None:
        return re_
    if re_ is None:
        return "%si" % im_
    return "(%s %s %si)" % (re_, "-" if c[1] < 0 else "+", im_.lstrip("-"))


def poly_T_tex(coeffs):
    """TeX for the Euler polynomial with coefficients [re, im] (constant term first) in T."""
    terms = []
    for i, c in enumerate(coeffs):
        t = coeff_tex(c)
        if t is None:
            continue
        mono = "" if i == 0 else ("T" if i == 1 else "T^{%d}" % i)
        if mono and t in ("1", "-1"):
            t = t[:-1]
        elif mono and "cdot" in t and not t.startswith("("):
            t = t + r"\,"
        if terms and not t.startswith("-"):
            t = "+ " + t
        elif terms:
            t = "- " + t[1:]
        terms.append(t + mono)
    return " ".join(terms) if terms else "1"


def sign_tex(eps):
    if eps is None:
        return None
    eps = [float(x) for x in eps]
    if abs(eps[1]) < 1e-20 and abs(abs(eps[0]) - 1) < 1e-20:
        return "%+d" % round(eps[0])
    return "%.10f %s %.10fi" % (eps[0], "-" if eps[1] < 0 else "+", abs(eps[1]))


def render_lfunction(L, title, gamma, origin, bread, extra_friends=(), normalization=None, zero_digits=15):
    """The page of the L-function in the row L (of hmf_lfunc_test or char_hecke_lfunc_test).

    gamma: TeX of the product of Gamma factors; origin: (kind, label, url) of the object it comes
    from; normalization: TeX of the Dirichlet series, if not the default."""
    from lmfdb.hilbert_modular_forms.hmf_spaces import zplot_svg
    pre = L.get("prelabel")
    cc = L.get("central_character") or (pre.split("-")[2] if pre else None)
    q, n = map(int, cc.split(".")) if cc else (None, None)
    bad = set(L.get("bad_primes") or [])
    euler = [{"p": p, "bad": p in bad, "tex": poly_T_tex(c)}
             for p, c in zip(L.get("euler_primes") or [], L.get("euler_factors") or [])]
    lmfdb_url = url_for("l_functions.by_full_label", label=L["lmfdb_label"]) if L.get("lmfdb_label") else None
    info = {"L": L, "origin": origin, "gamma": gamma, "prelabel": pre, "normalization": normalization,
            "central_character": cc,
            "central_character_url": url_for("characters.render_Dirichletwebpage", modulus=q, number=n) if cc else None,
            "sign": sign_tex(L.get("root_number")),
            "leading": ("%.16s" % L["leading_term"]) if L.get("leading_term") else None,
            "zeros": [("%%.%ds" % (zero_digits + 1)) % z for z in (L.get("positive_zeros") or [])],
            "dual_zeros": [("%%.%ds" % (zero_digits + 1)) % z for z in (L.get("dual_zeros") or [])],
            "euler": euler, "lmfdb_url": lmfdb_url,
            "rh_unconfirmed": bool((L.get("errors") or 0) & ERR_RH),
            "other_errors": (L.get("errors") or 0) & ~ERR_RH,
            "plot": zplot_svg(L.get("plot_delta"), L.get("plot_values"))}
    kind, olabel, ourl = origin
    properties = [("Degree", str(L["degree"])), ("Conductor", str(L["conductor"])),
                  ("Sign", "$%s$" % info["sign"] if info["sign"] else "not determined"),
                  ("Analytic rank", str(L["rank"]) if L.get("rank") is not None else "not determined"),
                  ("Self-dual", "yes" if L.get("self_dual") else "no")]
    if cc:
        properties.insert(2, ("Central character", cc))
    friends = [("%s %s" % (kind, olabel), ourl)] + list(extra_friends)
    if lmfdb_url:
        friends.append(("L-function %s" % L["lmfdb_label"], lmfdb_url))
    return render_template("poc_lfunction.html", info=info, title=title, properties=properties,
                           friends=friends, bread=bread, learnmore=[])
