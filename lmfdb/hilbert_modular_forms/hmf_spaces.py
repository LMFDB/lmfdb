"""
Pages for spaces of Hilbert cusp forms and their newforms, organised like the
classical modular form pages (proof of concept).

Labels:
    space    <field>-<level>-<weight>-<char orbit letters>     2.2.5.1-31.1-2.2-a
    newform  <space label>-<orbit letters>                     2.2.5.1-31.1-2.2-a-a

URLs, under /ModularForm/GL2/TotallyReal:
    /spaces/                                  space search
    /newforms/                                newform search
    /<field>/<level>/                         every space of that level
    /<field>/<level>/<weight>/<char>/         a space
    /<field>/<level>/<weight>/<char>/<orbit>/ a newform orbit
"""

import re

from flask import render_template, url_for, request, redirect, abort, make_response

from lmfdb import db
from lmfdb.utils import (
    to_dict, flash_error, SearchArray, TextBox, CountBox, YesNoBox, SelectBox, parse_ints, parse_bool, search_wrap)
from lmfdb.utils.search_parsing import SearchParsingError
from lmfdb.utils.search_columns import SearchColumns, MultiProcessedCol, MathCol, LinkCol, ProcessedCol
from lmfdb.number_fields.web_number_field import field_pretty, nf_display_knowl
from lmfdb.hilbert_modular_forms import hmf_page
from lmfdb.hilbert_modular_forms.hmf_downloads import newform_magma, newform_sage
from lmfdb.api import datapage
from lmfdb.lfunctions.LfunctionDatabase import get_lfunction_by_url, get_instances_by_Lhash_and_trace_hash
from lmfdb.utils import names_and_urls, comma, display_knowl
from lmfdb.utils.display_stats import StatsDisplay, proportioners, totaler
from sage.misc.lazy_attribute import lazy_attribute
from sage.all import NumberField, PolynomialRing, QQ, cached_function
from lmfdb.nfutils.psort import ideal_from_label, ideal_label

SPACE_TABLE = "hmf_newspaces_test"
FORM_TABLE = "hmf_newforms_test"
HECKE_TABLE = "hmf_hecke_nf_test"
CHAR_GROUP_TABLE = "char_hecke_groups_test"
QEXP_TABLE = "hmf_qexp_fields_test"
ORBIT_TABLE = "char_hecke_orbits_test"
CC_TABLE = "hmf_hecke_cc_test"
LFUNC_TABLE = "hmf_lfunc_test"
TWISTS_TABLE = "hmf_twists_test"
ERR_RH = 1 << 34   # lfunctions flag: Turing's method did not confirm that no zero is missing
NEMB = 20    # embeddings listed on a newform page

NSHOW = 12   # number of a_p shown in tables
NSHOW_EMB = 8   # number of primes in the embedding tables of a newform page
NQEXP = 20   # number of terms of each component of the q-expansion shown
NQLINE = 6   # number of terms written out in the q-expansion formula

SPACE_RE = re.compile(r"^(\d+\.\d+\.\d+\.\d+)-(\d+\.\d+)-(\d+(?:\.\d+)*)-((?:E-)?[a-z]+)(?:-([a-z]+))?$")


def url_space(label):
    field, level, weight, char, orbit = SPACE_RE.match(label).groups()
    if orbit is None:
        return url_for("hmf.hmf_space", field=field, level=level, weight=weight, char=char)
    return url_for("hmf.hmf_newform", field=field, level=level, weight=weight, char=char, orbit=orbit)


def url_cmf(label):
    level, weight, char, orbit = label.split(".")
    return url_for("cmf.by_url_newform_label", level=level, weight=weight, char_orbit_label=char, hecke_orbit=orbit)


def url_old_hmf(label, legacy=False):
    """The page of a form of the previous data. It redirects to the newform page when the new
    section has the form, unless legacy is set."""
    if legacy:
        return url_for("hmf.render_hmf_webpage", field_label=label.split("-")[0], label=label, legacy=1)
    return url_for("hmf.render_hmf_webpage", field_label=label.split("-")[0], label=label)


def new_label_of_old(label):
    """The newform with this label of the previous data (its lmfdb_label), or None."""
    if FORM_TABLE not in db.tablenames:
        return None
    return db[FORM_TABLE].lucky({"lmfdb_label": label}, "label")


def url_char_orbit(label):
    field, modulus, orbit = label.split("-")
    return url_for("characters.hecke_orbit", field=field, modulus=modulus, orbit=orbit)


def sato_tate_label(weight, char_order, is_cm):
    """The Sato-Tate group of a cusp form, labelled as for classical newforms: w.2.3.cn, or
    w.2.1.dn with CM, w = k0 - 1 the motivic weight and n the order of the character (the
    determinant of the Galois representation over F is chi times the cyclotomic character to
    the power w).  None when CM is not determined."""
    if is_cm is None:
        return None
    return "%d.2.%s%d" % (max(weight) - 1, "1.d" if is_cm else "3.c", char_order)


def sato_tate_display(label):
    from lmfdb.sato_tate_groups.main import st_display_knowl
    return st_display_knowl(label) if label else "not determined"


def eisenstein_lfunctions(f, field):
    """The L-function of an Eisenstein newform with characters (eta, psi) in parallel weight k
    is L(eta, s) L(psi, s - k + 1): the characters of the two orbits with links to their
    L-functions (the Dedekind zeta function for the trivial character), and the pairs when one
    of the orbits is a single character (otherwise they pair up by Galois conjugation)."""
    from lmfdb.characters.hecke import members, url_hecke_lfunction
    orbs = {o["label"]: o for o in db[ORBIT_TABLE].search(
        {"label": {"$in": [f["eis_eta_orbit"], f["eis_psi_orbit"]]}},
        ["label", "order", "rep_prime_values", "rep_gen_values"])}

    def chars(lab):
        o = orbs[lab]
        out = []
        for i in range(1, len(members(o)) + 1):
            c = "%s.%d" % (lab, i)
            url = (url_for("l_functions.l_function_nf_page", label=field) if o["order"] == 1
                   else url_hecke_lfunction(c))
            out.append((c, url_for("characters.hecke_character", field=field, modulus=lab.split("-")[1],
                                   orbit=lab.split("-")[2], index=i), url))
        return out
    eta, psi = chars(f["eis_eta_orbit"]), chars(f["eis_psi_orbit"])
    pairs = ([(eta[0], p) for p in psi] if len(eta) == 1 else
             [(e, psi[0]) for e in eta] if len(psi) == 1 else None)
    return {"k": f["weight"][0], "eta": eta, "psi": psi, "pairs": pairs}


def bread_base(tail=[]):
    return [("Modular forms", url_for("modular_forms")),
            ("Hilbert", url_for("hmf.hilbert_modular_form_render_webpage"))] + tail


def bread(tail=[]):
    return bread_base([("Spaces", url_for("hmf.hmf_spaces_index"))] + tail)


def bread_field(field, tail=[]):
    return bread_base([(field_pretty(field), url_for("hmf.hmf_field", field=field))] + tail)


def weight_tex(w):
    return r"\((%s)\)" % ", ".join(map(str, w))


def level_tex(field, level):
    g = db[CHAR_GROUP_TABLE].lookup("%s-%s" % (field, level), projection="modulus_gens")
    if not g:
        return level
    return r"\((%s)\)" % ", ".join(x.replace("*", "") for x in g)


def field_knowl(field):
    return nf_display_knowl(field, field_pretty(field))


def w_poly(field):
    """TeX of the defining polynomial of the generator w of the field, or None."""
    coeffs = db.nf_fields.lookup(field, projection="coeffs")
    return poly_tex(coeffs, var="w") if coeffs else None


def field_with_gen(field):
    """The field, with the generator w in which the ideals of the page are written."""
    p = w_poly(field)
    return field_knowl(field) + (r", where \(w\) is a root of \(%s\)" % p if p else "")


def poly_tex(coeffs, var="x"):
    """TeX of a polynomial from its coefficients, constant term first."""
    terms = []
    for i in range(len(coeffs) - 1, -1, -1):
        c = int(coeffs[i])
        if c == 0:
            continue
        mon = "" if i == 0 else (var if i == 1 else "%s^{%d}" % (var, i))
        if mon and abs(c) == 1:
            s = mon
        else:
            s = str(abs(c)) + mon
        terms.append(("-" if c < 0 else "+", s))
    if not terms:
        return "0"
    out = ("-" if terms[0][0] == "-" else "") + terms[0][1]
    for sign, s in terms[1:]:
        out += " %s %s" % (sign, s)
    return out


def elt_tex(coeffs, var=r"\beta"):
    """TeX of a number field element from rational coefficients (strings) on 1, beta, beta^2, ..."""
    from fractions import Fraction
    terms = []
    for i, c in enumerate(coeffs):
        q = Fraction(c)
        if q == 0:
            continue
        mon = "" if i == 0 else (var if i == 1 else "%s^{%d}" % (var, i))
        a = abs(q)
        if a == 1 and mon:
            s = mon
        elif a.denominator == 1:
            s = str(a.numerator) + mon
        else:
            s = r"\frac{%d}{%d}%s" % (a.numerator, a.denominator, mon)
        terms.append(("-" if q < 0 else "+", s))
    if not terms:
        return "0"
    out = ("-" if terms[0][0] == "-" else "") + terms[0][1]
    for sign, s in terms[1:]:
        out += " %s %s" % (sign, s)
    return out


def sqrt_form_tex(a, b, d):
    """TeX of a + b sqrt(d), from strings a, b and a squarefree integer d."""
    from fractions import Fraction
    a, b, d = Fraction(a), Fraction(b), int(d)
    if d == 1:
        a, b = a + b, Fraction(0)
    root = "i" if d == -1 else (r"\sqrt{%d}" % d if d > 0 else r"\sqrt{%d}\,i" % -d)
    parts = []
    if a != 0:
        parts.append(elt_tex([str(a)]))
    if b != 0:
        c = abs(b)
        if c == 1:
            t = root
        elif c.denominator == 1:
            t = "%d%s" % (c.numerator, root)
        else:
            t = r"\frac{%s}{%d}" % (root if c.numerator == 1 else "%d%s" % (c.numerator, root), c.denominator)
        parts.append(("-" if b < 0 else "+") + " " + t if parts else ("-" if b < 0 else "") + t)
    return " ".join(parts) if parts else "0"


def kappa_tex(kappa):
    """TeX of the Dasgupta-Kakde constant kappa: exact when it has degree at most 2, else a decimal."""
    if kappa.get("sqrt"):
        return sqrt_form_tex(*kappa["sqrt"])
    re, im = [float(x) for x in kappa["approx"]]
    return r"\approx %.10g %s %.10g\,i" % (re, "-" if im < 0 else "+", abs(im))


def sign_tex(var, q):
    """TeX of sgn(var)^q for a sign vector q at the real places."""
    places = [i + 1 for i, e in enumerate(q) if e]
    if not places:
        return ""
    if len(places) == len(q):
        return r"\operatorname{sgn} \mathrm{N}(%s)" % var
    return " ".join(r"\operatorname{sgn}(%s_{%d})" % (var, i) for i in places)


def qexpansion(field, h, weight):
    """The q-expansion of the newform with Hecke row h, by narrow class component.

    Returns a list of (component label, formula, rows), where rows are
    (ideal label, TeX of nu, TeX of a_n) for the first NQEXP ideals of the component,
    or None when a_n is not stored."""
    if not h.get("an"):
        return None
    q = db[QEXP_TABLE].lookup(field)
    if q is None:
        return None
    big = len(h["field_poly"]) > 2
    parallel = len(set(weight)) == 1
    consts = dict(h.get("eis_constant_terms") or [])
    comps = []
    for bb in q["components"]:
        rows = []
        for lab, c, nu, a in zip(q["ideals"], q["ideal_components"], q["nus"], h["an"]):
            if c != bb:
                continue
            rows.append((lab, elt_tex(nu, var="w"), elt_tex(a) if big else elt_tex(a[:1]), all(x == "0" for x in a)))
        terms = []
        for lab, nu, a, zero in rows:
            if zero:
                continue
            if len(terms) == NQLINE:
                terms.append(r"\cdots")
                break
            coeff = a
            if a == "1":
                coeff = ""
            elif a == "-1":
                coeff = "-"
            elif "+" in a[1:] or "-" in a[1:]:
                coeff = "(%s)" % a
            terms.append(("%s q^{%s}" % (coeff, nu)).strip())
        c0 = consts.get(bb)
        if c0 is not None and any(x != "0" for x in c0):
            c0tex = elt_tex(c0) if big else elt_tex(c0[:1])
            terms.insert(0, "(%s)" % c0tex if ("+" in c0tex[1:] or "-" in c0tex[1:]) else c0tex)
        formula = " + ".join(terms).replace("+ -", "- ") if terms else "0"
        if not parallel:
            # the coefficient of q^nu also carries nu^((k-k0)/2), which is
            # irrational in general: give the sum, and a_n in the table
            formula = r"\sum_{\mathfrak{n}} a_\mathfrak{n}\,\nu^{(k-k_0)/2}\, q^{\nu}"
        comps.append((bb, formula, rows[:NQEXP]))
    return {"components": comps, "bound": q["norm_bound"], "parallel": parallel}


def coefficient_field(poly):
    if poly is None:   # dimension above the eigenvalue cap
        return "not computed"
    if len(poly) == 2:
        return r"\(\Q\)"
    nf = db.nf_fields.lucky({"coeffs": poly}, projection=["label"])
    if nf:
        return nf_display_knowl(nf["label"], field_pretty(nf["label"]))
    return r"\(\Q[x]/(%s)\)" % poly_tex(poly)


###############################################################################
# Search
###############################################################################

def field_disc(field_label):
    """|d_F| from a field label n.r.D.i."""
    return int(field_label.split(".")[2])


def nk2(level_norm, weight):
    """N(n) prod k_i^2: the analogue of N k^2 for classical forms, proportional to the
    analytic conductor (see analytic_conductor) up to a factor bounded in terms of the degree."""
    r = int(level_norm)
    for k in weight:
        r *= int(k) ** 2
    return r


def lfunction_analytic_conductor(N, mu, nu):
    from lmfdb.lfunctions.LfunctionPoC import analytic_conductor as ac
    return ac(N, mu, nu)


def analytic_conductor(field_label, level_norm, weight):
    """The analytic conductor of the L-function of a cusp form: conductor d_F^2 N(n) and
    Gamma-factors Gamma_C(s + (k_i - 1)/2) in the analytic normalisation, so
    d_F^2 N(n) prod_i exp(2 psi(k_i/2)) / (2 pi)^2, about d_F^2 N(n) prod_i k_i^2 / (16 pi^2)."""
    from lmfdb.lfunctions.LfunctionPoC import analytic_conductor as ac
    return ac(field_disc(field_label) ** 2 * int(level_norm), [], [(int(k) - 1) / 2 for k in weight])


def add_conductors(info, field, S, eis):
    """N(n) prod k_i^2 for a space or newform S, and the analytic conductor of the
    L-functions of its cusp forms."""
    info["nk2"] = nk2(S["level_norm"], S["weight"])
    if not eis:
        info["analytic_conductor"] = conductor_str(analytic_conductor(field, S["level_norm"], S["weight"]))
    elif S.get("eis_eta_orbit"):
        # L(E, s) = L(eta, s) L(psi, s - k + 1) has a non-tempered factor, so it has no analytic
        # conductor; give those of the Hecke L-functions L(eta, s) and L(psi, s): conductor
        # d_F N(f), and Gamma_R(s + a_v) with a_v = 1 at the real places where the sign is -1
        orbs = {o["label"]: o for o in db[ORBIT_TABLE].search(
            {"label": {"$in": [S["eis_eta_orbit"], S["eis_psi_orbit"]]}}, ["label", "conductor_norm", "signature"])}
        info["eis_conductors"] = [
            conductor_str(lfunction_analytic_conductor(field_disc(field) * orbs[lab]["conductor_norm"], [
                1 if a < 0 else 0 for a in orbs[lab]["signature"]], []))
            for lab in (S["eis_eta_orbit"], S["eis_psi_orbit"]) if lab in orbs]


def conductor_props(info):
    return [("Analytic cond.", info["analytic_conductor"])] if info.get("analytic_conductor") else []


def conductor_str(a):
    """TeX of an analytic conductor: three decimals, or four significant digits times a power
    of 10 below 1/100 and from 10^6 on (the Dedekind zeta function of Q(sqrt5) has about 10^-4)."""
    if 0.01 <= a < 10**6:
        return r"\(%.3f\)" % a
    m, e = ("%.3e" % a).split("e")
    return r"\(%s \cdot 10^{%d}\)" % (m, int(e))


space_columns = SearchColumns([
    LinkCol("label", "mf.hilbert.newspace", "Label", url_space, align="left"),
    ProcessedCol("field_label", "nf", "Field", field_knowl, align="center"),
    ProcessedCol("level_label", "mf.hilbert.level_norm", "Level", lambda x: x, align="center"),
    ProcessedCol("weight", "mf.hilbert.weight_vector", "Weight", weight_tex, align="center"),
    MultiProcessedCol("nk2", "mf.hilbert.analytic_conductor", r"\(\mathrm{N}(\mathfrak{n}) \prod k_i^2\)",
                      ["level_norm", "weight"], lambda n, w: r"\(%s\)" % nk2(n, w), align="right", default=False),
    MultiProcessedCol("analytic_conductor", "mf.hilbert.analytic_conductor", "Analytic conductor",
                      ["field_label", "level_norm", "weight"],
                      lambda f, n, w: conductor_str(analytic_conductor(f, n, w)), align="right", default=False),
    ProcessedCol("char_orbit_label", "character.hecke", "Character",
                 lambda c: '<a href="%s">%s</a>' % (url_char_orbit(c), c), align="center"),
    MathCol("char_order", "character.hecke", "Char. order"),
    MathCol("new_dim", "mf.hilbert.dimension", "New dim"),
    MathCol("old_dim", "mf.hilbert.dimension", "Old dim"),
    ProcessedCol("num_forms", "mf.hilbert", "Newforms",
                 lambda n: "" if n is None else r"\(%s\)" % n, align="center"),
    ProcessedCol("hecke_orbit_dims", "mf.hilbert.dimension", "Newform dims",
                 lambda d: r"\(%s\)" % ", ".join(map(str, d)) if d else "", align="center"),
])


def has_nk2(table):
    """Whether the table has the stored nk2 column (N(n) prod k_i^2)."""
    return table in db.tablenames and "nk2" in db[table].search_cols


def nk2_box():
    return TextBox(name="nk2", label=r"\(\mathrm{N}(\mathfrak{n}) \prod k_i^2\)", knowl="mf.hilbert.analytic_conductor",
                   example="100", example_span="100 or 1-500: the level norm times the squares of the weights")


class SpaceSearchArray(SearchArray):
    has_diagram = False
    noun = "space"
    plural_noun = "spaces"
    sorts = [("", "level", ["field_label", "level_norm", "level_label", "weight", "char_orbit_letters"]),
             ("dim", "new dimension", ["new_dim", "field_label", "level_norm", "level_label", "weight", "char_orbit_letters"])]
    if has_nk2(SPACE_TABLE):
        sorts = sorts + [("nk2", "N(𝔫) ∏ kᵢ²", ["nk2", "field_label", "level_norm", "level_label", "weight", "char_orbit_letters"])]
    jump_example = "2.2.5.1-31.1-2.2-a-a"
    jump_knowl = "mf.hilbert.labels"
    jump_egspan = "e.g. 2.2.5.1-31.1-2.2-a or 2.2.5.1-31.1-2.2-a-a"

    def __init__(self):
        field = TextBox(name="field_label", label="Field", knowl="nf", example="2.2.5.1")
        level = TextBox(name="level_norm", label="Level norm", knowl="mf.hilbert.level_norm",
                        example="31", example_span="31 or 1-100")
        weight = TextBox(name="weight", label="Weight", knowl="mf.hilbert.weight_vector",
                         example="2,2", example_span="2,2 or 2,4")
        order = TextBox(name="char_order", label="Character order", knowl="character.hecke",
                        example="2", example_span="1 or 1-2")
        dim = TextBox(name="new_dim", label="New dimension", knowl="mf.hilbert.dimension",
                      example="1", example_span="1 or 1-4")
        char = TextBox(name="char_orbit_label", label="Character", knowl="character.hecke",
                       example="2.2.5.1-20.1-b", example_span="a Hecke character orbit label, e.g. 2.2.5.1-20.1-b")
        nforms = TextBox(name="num_forms", label="Newforms", knowl="mf.hilbert.newform",
                         example="2", example_span="2 or 5-8: the number of newform orbits, in spaces where they are computed")
        computed = YesNoBox(name="forms_computed", label="Newforms computed", knowl="rcs.cande.hmf", example_col=True)
        cusp = cuspidal_box()
        count = CountBox()
        self.browse_array = [[field, level], [weight, order], [dim, cusp], [char, nforms], [computed]]
        self.refine_array = [[field, level, weight], [order, dim, cusp], [char, nforms, computed]]
        if has_nk2(SPACE_TABLE):
            self.browse_array[-1].append(nk2_box())
            self.refine_array[-1].append(nk2_box())
        self.browse_array.append([count])


FIELD_RE = re.compile(r"^\d+\.\d+\.\d+\.\d+$")
LEVEL_RE = re.compile(r"^(\d+\.\d+\.\d+\.\d+)-(\d+\.\d+)$")
OLD_LABEL_RE = re.compile(r"^\d+\.\d+\.\d+\.\d+-\d+\.\d+-[a-z]+$")
WEIGHT_RE = re.compile(r"^(\d+\.\d+\.\d+\.\d+)-(\d+\.\d+)-(\d+(?:\.\d+)*)$")


def space_jump(info):
    """Jump to a field, a level, a space, a newform, or a form of the previous data, by its label."""
    label = info.get("jump", "").strip()
    if SPACE_RE.match(label):
        return redirect(url_space(label))
    if FIELD_RE.match(label):
        return redirect(url_for("hmf.hmf_field", field=label))
    m = LEVEL_RE.match(label)
    if m:
        return redirect(url_for("hmf.hmf_level", field=m.group(1), level=m.group(2)))
    m = WEIGHT_RE.match(label)
    if m:
        return redirect(url_for("hmf.hmf_weight", field=m.group(1), level=m.group(2), weight=m.group(3)))
    if OLD_LABEL_RE.match(label):
        return redirect(url_old_hmf(label))
    flash_error("%s is not a valid field, level, space or newform label", label)
    return redirect(url_for("hmf.hilbert_modular_form_render_webpage"))


@search_wrap(
    table=db[SPACE_TABLE] if SPACE_TABLE in db.tablenames else None,
    title="Hilbert cusp form space search results",
    err_title="Hilbert cusp form space search input error",
    columns=space_columns,
    shortcuts={"jump": space_jump},
    bread=lambda: bread([("Search results", " ")]),
    url_for_label=url_space,
)
def space_search(info, query):
    parse_common(info, query)
    parse_ints(info, query, "new_dim")
    # as linked from the statistics page, e.g. forms_computed=True&num_forms=5-8
    parse_bool(info, query, "forms_computed")
    if info.get("num_forms"):
        parse_ints(info, query, "num_forms")
        query["forms_computed"] = True


def parse_common(info, query):
    """Field, level norm, weight and character order: shared by both searches."""
    if info.get("field_label"):
        query["field_label"] = info["field_label"].strip()
    if info.get("weight"):
        try:
            query["weight"] = [int(x) for x in re.split(r"[,.\s]+", info["weight"].strip("[]() "))]
        except ValueError:
            flash_error("%s is not a valid weight; use e.g. 2,2", info["weight"])
            raise SearchParsingError("%s is not a valid weight; use e.g. 2,2" % info["weight"])
    parse_ints(info, query, "level_norm")
    parse_ints(info, query, "char_order")
    if info.get("nk2"):
        parse_ints(info, query, "nk2")
    # exact character orbit, as linked from the Hecke character pages
    if info.get("char_orbit_label"):
        lab = info["char_orbit_label"].strip()
        if not re.match(r"^\d+\.\d+\.\d+\.\d+-\d+\.\d+-[a-z]+$", lab):
            flash_error("%s is not a Hecke character orbit label; use e.g. 2.2.5.1-20.1-b", lab)
            raise SearchParsingError("%s is not a Hecke character orbit label" % lab)
        query["char_orbit_label"] = lab
    # cusp forms unless Eisenstein series are asked for, as in the classical searches
    cusp = info.get("is_cuspidal", "yes")
    if cusp in ("yes", "no"):
        query["is_cuspidal"] = (cusp == "yes")


def cuspidal_box():
    return SelectBox(example_col=True, name="is_cuspidal", label="Type", knowl="mf.hilbert.eisenstein",
                     options=[("yes", "cusp forms"), ("no", "Eisenstein series"), ("any", "both")])


@hmf_page.route("/spaces/")
def hmf_spaces_index():
    info = to_dict(request.args, search_array=SpaceSearchArray())
    if request.args:
        return space_search(info)
    spaces = db[SPACE_TABLE]
    info["fields"] = sorted(spaces.distinct("field_label"))
    info["weights"] = sorted(spaces.distinct("weight"))
    info["norm_list"] = ["1-50", "51-100", "101-200", "201-300"]
    return render_template("hmf_spaces_index.html", info=info, title="Spaces of Hilbert cusp forms",
                           bread=bread(), learnmore=learnmore_list())


def coefficient_field_poly(s):
    """Defining polynomial (as stored in field_poly) of a field given as Q or an LMFDB label."""
    s = s.strip()
    if s in ["Q", "1.1.1.1"]:
        return [-1, 1]
    if not re.match(r"^\d+\.\d+\.\d+\.\d+$", s):
        flash_error("%s is not a field label; use e.g. Q or 2.0.40.1", s)
        raise SearchParsingError("%s is not a field label; use e.g. Q or 2.0.40.1" % s)
    nf = db.nf_fields.lookup(s, projection="coeffs")
    if nf is None:
        flash_error("There is no number field with label %s in the database", s)
        raise SearchParsingError("There is no number field with label %s in the database" % s)
    return [int(c) for c in nf]


def traces_tex(traces, n=6):
    shown = [str(t) for t in traces[:n]] + ([r"\dots"] if len(traces) > n else [])
    return r"\(%s\)" % r",\ ".join(shown)


newform_columns = SearchColumns([
    LinkCol("label", "mf.hilbert.newform", "Label", url_space, align="left"),
    ProcessedCol("field_label", "nf", "Field", field_knowl, align="center"),
    ProcessedCol("level_label", "mf.hilbert.level_norm", "Level", lambda x: x, align="center"),
    ProcessedCol("weight", "mf.hilbert.weight_vector", "Weight", weight_tex, align="center"),
    MultiProcessedCol("nk2", "mf.hilbert.analytic_conductor", r"\(\mathrm{N}(\mathfrak{n}) \prod k_i^2\)",
                      ["level_norm", "weight"], lambda n, w: r"\(%s\)" % nk2(n, w), align="right", default=False),
    MultiProcessedCol("analytic_conductor", "mf.hilbert.analytic_conductor", "Analytic conductor",
                      ["field_label", "level_norm", "weight"],
                      lambda f, n, w: conductor_str(analytic_conductor(f, n, w)), align="right", default=False),
    ProcessedCol("char_orbit_label", "character.hecke", "Character",
                 lambda c: '<a href="%s">%s</a>' % (url_char_orbit(c), c), align="center"),
    MathCol("dim", "mf.hilbert.dimension", "Dim"),
    ProcessedCol("field_poly", "mf.hilbert.coefficient_field", "Coefficient field", coefficient_field, align="center"),
    ProcessedCol("is_galois_invariant", "mf.hilbert.galois_invariant", "Galois-invariant traces",
                 lambda b: {True: "&#x2713;", False: ""}.get(b, "n/a"), align="center"),
    ProcessedCol("fricke_sign", "mf.hilbert.fricke", "Fricke sign",
                 lambda s: r"\(%s\)" % ("+" if s > 0 else "-") if isinstance(s, int) else "n/a", align="center"),
    ProcessedCol("atkin_lehner", "mf.hilbert.atkin_lehner", "Atkin-Lehner signs", lambda s: al_signs_tex(s), align="center", default=False),  # pylint: disable=unnecessary-lambda  (defined below)
    ProcessedCol("is_cm", "mf.cm", "CM", lambda b: "&#x2713;" if b is True else "", align="center", default=False),
    MultiProcessedCol("sato_tate", "mf.hilbert.sato_tate", "Sato-Tate group", ["weight", "char_order", "is_cm", "is_cuspidal"],
                      lambda w, n, cm, cusp: sato_tate_display(sato_tate_label(w, n, cm)) if cusp else "",
                      align="center", default=False),
    ProcessedCol("is_base_change", "mf.hilbert.base_change_test", "Base change",
                 lambda b: {True: "&#x2713;", False: ""}.get(b, "?"), align="center", default=False),
    ProcessedCol("traces", "mf.hilbert.trace", "Traces of \\(a_\\mathfrak{p}\\) at the first primes", traces_tex, align="left"),
] + ([MathCol("inner_twist_count", "mf.hilbert.inner_twist", "Inner twists", default=False)]
     if FORM_TABLE in db.tablenames and "inner_twist_count" in db[FORM_TABLE].search_cols else [])
  + ([ProcessedCol("is_twist_minimal", "mf.hilbert.twist_minimal", "Twist minimal",
                   lambda b: {True: "&#x2713;", False: ""}.get(b, "?"), align="center", default=False)]
     if FORM_TABLE in db.tablenames and "is_twist_minimal" in db[FORM_TABLE].search_cols else []))


def has_twist_minimal():
    """Whether the newform table has the twist minimality columns."""
    return FORM_TABLE in db.tablenames and "is_twist_minimal" in db[FORM_TABLE].search_cols


def has_inner_twists():
    """Whether the newform table has the inner twist columns."""
    return FORM_TABLE in db.tablenames and "inner_twist_count" in db[FORM_TABLE].search_cols


class NewformSearchArray(SearchArray):
    has_diagram = False
    noun = "newform"
    plural_noun = "newforms"
    sorts = [("", "level", ["field_label", "level_norm", "level_label", "weight", "char_orbit_label", "orbit_index"]),
             ("dim", "dimension", ["dim", "field_label", "level_norm", "level_label", "weight", "char_orbit_label", "orbit_index"])]
    if has_nk2(FORM_TABLE):
        sorts = sorts + [("nk2", "N(𝔫) ∏ kᵢ²", ["nk2", "field_label", "level_norm", "level_label", "weight", "char_orbit_label", "orbit_index"])]
    jump_example = "2.2.5.1-31.1-2.2-a-a"
    jump_knowl = "mf.hilbert.labels"
    # stored for every cusp form: the nulls are the Eisenstein series, which have none
    null_column_explanations = {"inner_twist_count": False,
                                "is_twist_minimal": "twist minimality, not determined for some forms"}
    jump_egspan = "e.g. 2.2.5.1-31.1-2.2-a-a or 2.2.5.1-31.1-2.2-a"

    def __init__(self):
        field = TextBox(name="field_label", label="Field", knowl="nf", example="2.2.5.1")
        level = TextBox(name="level_norm", label="Level norm", knowl="mf.hilbert.level_norm",
                        example="31", example_span="31 or 1-100")
        weight = TextBox(name="weight", label="Weight", knowl="mf.hilbert.weight_vector",
                         example="2,2", example_span="2,2 or 2,4")
        order = TextBox(name="char_order", label="Character order", knowl="character.hecke",
                        example="2", example_span="1 or 1-2")
        dim = TextBox(name="dim", label="Dimension", knowl="mf.hilbert.dimension",
                      example="1", example_span="1 or 1-4")
        cfield = TextBox(name="coefficient_field", label="Coefficient field", knowl="mf.hilbert.coefficient_field",
                         example="Q", example_span="Q or 2.0.40.1")
        galinv = YesNoBox(example_col=True, name="is_galois_invariant", label="Galois-invariant traces", knowl="mf.hilbert.galois_invariant")
        fricke = SelectBox(example_col=True, name="fricke_sign", label="Fricke sign", knowl="mf.hilbert.fricke",
                           options=[("", ""), ("1", "+1"), ("-1", "-1")])
        cm = YesNoBox(example_col=True, name="is_cm", label="CM", knowl="mf.cm")
        bc = YesNoBox(example_col=True, name="is_base_change", label="Base change", knowl="mf.hilbert.base_change_test")
        char = TextBox(name="char_orbit_label", label="Character", knowl="character.hecke",
                       example="2.2.5.1-20.1-b", example_span="a Hecke character orbit label, e.g. 2.2.5.1-20.1-b")
        al = TextBox(name="atkin_lehner", label="Atkin-Lehner signs", knowl="mf.hilbert.atkin_lehner",
                     example="4.1-,31.1+", example_span="4.1-,31.1+: prime labels followed by signs")
        haslf = YesNoBox(example_col=True, name="has_lfunc", label="L-function", knowl="lfunction")
        rank = TextBox(name="analytic_rank", label="Analytic rank", knowl="lfunction.analytic_rank",
                       example="1", example_span="0 or 1-2")
        count = CountBox()
        cusp = cuspidal_box()
        self.browse_array = [[field, level], [weight, order], [dim, cfield], [galinv, fricke], [al, char], [cm, bc],
                             [cusp], [haslf, rank]]
        self.refine_array = [[field, level, weight, order, cusp], [dim, cfield, galinv, fricke], [cm, bc, char, al],
                             [haslf, rank]]
        if has_nk2(FORM_TABLE):
            self.browse_array[6].append(nk2_box())
            self.refine_array[0].append(nk2_box())
        if has_inner_twists():
            inner = YesNoBox(example_col=True, name="has_inner_twist", label="Inner twists", knowl="mf.hilbert.inner_twist")
            ntw = TextBox(name="inner_twist_count", label="Inner twist count", knowl="mf.hilbert.inner_twist",
                          example="2", example_span="2 or 2-4; the trivial pair counts")
            self.browse_array.append([inner, ntw])
            self.refine_array[-1] += [inner, ntw]
        if has_twist_minimal():
            tmin = YesNoBox(example_col=True, name="is_twist_minimal", label="Twist minimal", knowl="mf.hilbert.twist_minimal")
            self.browse_array.append([tmin])
            self.refine_array[-1].append(tmin)
        self.browse_array.append([count])


@search_wrap(
    table=db[FORM_TABLE] if FORM_TABLE in db.tablenames else None,
    title="Hilbert newform search results",
    err_title="Hilbert newform search input error",
    columns=newform_columns,
    shortcuts={"jump": space_jump},
    bread=lambda: bread_newforms([("Search results", " ")]),
    url_for_label=url_space,
)
def newform_search(info, query):
    parse_common(info, query)
    parse_ints(info, query, "dim")
    parse_bool(info, query, "is_galois_invariant")
    parse_bool(info, query, "is_cm")
    parse_bool(info, query, "is_base_change")
    if info.get("fricke_sign") in ("1", "-1"):
        query["fricke_sign"] = int(info["fricke_sign"])
    if info.get("coefficient_field"):
        query["field_poly"] = coefficient_field_poly(info["coefficient_field"])
    parse_atkin_lehner(info, query)
    parse_lfunc(info, query)
    parse_inner_twists(info, query)
    if info.get("is_twist_minimal") and not has_twist_minimal():
        flash_error("Twist minimality is not available in this database.")
        raise SearchParsingError("no twist minimality")
    parse_bool(info, query, "is_twist_minimal")


def parse_inner_twists(info, query):
    """has_inner_twist: whether there is an inner twist besides the trivial pair (the count, which
    includes it, is above 1); inner_twist_count: the number of pairs."""
    if not info.get("has_inner_twist") and not info.get("inner_twist_count"):
        return
    if not has_inner_twists():
        flash_error("Inner twists are not available in this database.")
        raise SearchParsingError("no inner twists")
    parse_ints(info, query, "inner_twist_count")
    if info.get("has_inner_twist") in ("yes", "no"):
        cond = {"$gt": 1} if info["has_inner_twist"] == "yes" else 1
        if "inner_twist_count" in query:
            query["$and"] = query.get("$and", []) + [{"inner_twist_count": cond}]
        else:
            query["inner_twist_count"] = cond


AL_RE = re.compile(r"^(\d+\.\d+)\s*([+-])$")


def parse_atkin_lehner(info, query):
    """Atkin-Lehner signs, as prime labels followed by + or -, e.g. 4.1-,31.1+: the forms whose
    sign at each of those primes is the one given (stored for the trivial character only)."""
    if not info.get("atkin_lehner"):
        return
    pairs = []
    for tok in info["atkin_lehner"].replace(" ", "").split(","):
        m = AL_RE.match(tok)
        if not m:
            flash_error("%s is not a list of Atkin-Lehner signs; use e.g. 4.1-,31.1+", info["atkin_lehner"])
            raise SearchParsingError("%s is not a list of Atkin-Lehner signs" % info["atkin_lehner"])
        pairs.append([m.group(1), 1 if m.group(2) == "+" else -1])
    query["atkin_lehner"] = {"$contains": pairs}


def al_signs_tex(signs):
    if not signs:
        return ""
    return ", ".join("%s: %s" % (p, "?" if e is None else ("+" if e > 0 else "&minus;")) for p, e in signs)


def parse_lfunc(info, query):
    """The L-function filters. The L-functions are in their own table, one row per embedding, so
    these restrict the newform labels to the Hecke orbits that have (or lack) rows there. The rank
    is the same for every embedding of an orbit."""
    if not info.get("has_lfunc") and not info.get("analytic_rank"):
        return
    lquery = {}
    parse_ints(info, lquery, "analytic_rank", qfield="rank")
    if "label" in query:
        flash_error("the L-function filters cannot be combined with a label")
        raise SearchParsingError("the L-function filters cannot be combined with a label")
    if LFUNC_TABLE not in db.tablenames:
        labels = []
    else:
        labels = sorted(set(db[LFUNC_TABLE].search(lquery, "hecke_orbit_label")))
    if info.get("has_lfunc") == "no":
        if lquery:
            flash_error("an analytic rank needs an L-function")
            raise SearchParsingError("an analytic rank needs an L-function")
        query["label"] = {"$nin": labels}
    else:
        query["label"] = {"$in": labels}


def bread_newforms(tail=[]):
    return bread()[:-1] + [("Newforms", url_for("hmf.hmf_newforms_index"))] + tail


@hmf_page.route("/newforms/")
def hmf_newforms_index():
    info = to_dict(request.args, search_array=NewformSearchArray())
    if request.args:
        return newform_search(info)
    forms = db[FORM_TABLE]
    info["fields"] = sorted(forms.distinct("field_label"))
    info["weights"] = sorted(forms.distinct("weight"))
    info["norm_list"] = ["1-50", "51-100", "101-200", "201-300"]
    info["dim_list"] = ["1", "2", "3-4", "5-8", "9-"]
    return render_template("hmf_newforms_index.html", info=info, title="Hilbert newforms",
                           bread=bread_newforms(), learnmore=learnmore_list())


###############################################################################
# Landing page and browse grid
###############################################################################

def field_sort_key(label):
    d, r, D, i = label.split(".")
    return (int(d), int(D), int(i))


def norm_ranges(maxnorm):
    """Level norm ranges for the browse links, up to maxnorm."""
    out, lo = [], 1
    for hi in [50, 100, 200, 300, 500, 1000, 2000, 5000]:
        if lo > maxnorm:
            break
        out.append("%d-%d" % (lo, hi))
        lo = hi + 1
    return out


def landing_page():
    """The landing page of the Hilbert modular form section, on the pattern of cmf_browse.html."""
    spaces, forms = db[SPACE_TABLE], db[FORM_TABLE]
    fields = sorted(spaces.distinct("field_label"), key=field_sort_key)
    weights = sorted(spaces.distinct("weight"), key=lambda w: (sum(w), w))
    maxnorm = spaces.max("level_norm")
    ncusp, neis = forms.count({"is_cuspidal": True}), forms.count({"is_cuspidal": False})
    info = to_dict(request.args, search_array=NewformSearchArray())
    info["fields"] = [(f, field_pretty(f), url_for("hmf.hmf_field", field=f)) for f in fields]
    info["weights"] = weights
    info["norm_list"] = norm_ranges(maxnorm)
    info["dim_list"] = ["1", "2", "3-4", "5-8", "9-"]
    info["max_order"] = spaces.max("char_order")
    info["summary"] = (
        "The database currently contains %s Galois orbits of Hilbert newforms (%s of cusp forms and %s of "
        "Eisenstein series) in %s newspaces over %s totally real fields, with levels of norm up to %s and "
        "characters of order up to %s." % tuple(
            "{:,}".format(n) for n in (ncusp + neis, ncusp, neis, spaces.count({"is_cuspidal": True}),
                                       len(fields), maxnorm, info["max_order"])))
    info["summary"] += ' You can <a href="%s">browse further statistics</a>.' % url_for("hmf.hmf_statistics")
    info["old_count"] = "{:,}".format(db.hmf_forms.count())
    info["old_fields"] = "{:,}".format(db.hmf_fields.count())
    return render_template("hmf_index.html", info=info, title="Hilbert modular forms",
                           bread=bread_base(), learnmore=learnmore_list())


def learnmore_list(remove=None):
    """The Learn more box of the section, without the entry whose title contains remove."""
    lst = [("Source and acknowledgments", url_for("hmf.hmf_source")),
           ("Completeness of the data", url_for("hmf.hmf_completeness")),
           ("Reliability of the data", url_for("hmf.hmf_reliability")),
           ("Hilbert modular form labels", url_for("hmf.hmf_labels"))]
    return [t for t in lst if remove is None or remove not in t[0]]


def weight_query(w):
    return "weight=%s" % ",".join(map(str, w))


class HMFSpaceStats(StatsDisplay):
    """Statistics of the newform and newspace tables, as for classical modular forms."""
    table = db[FORM_TABLE]
    baseurl_func = ".hmf_newforms_index"
    extent_knowl = None
    buckets = {"level_norm": ["1-50", "51-100", "101-200", "201-300", "301-500", "501-1000"],
               "dim": ["1", "2", "3", "4", "5-8", "9-16", "17-32", "33-64", "65-128"],
               "num_forms": ["0", "1", "2", "3", "4", "5-8", "9-16", "17-32", "33-64"]}
    knowls = {"field_label": "nf", "weight": "mf.hilbert.weight_vector", "level_norm": "mf.hilbert.level_norm",
              "dim": "mf.hilbert.dimension", "char_order": "character.hecke", "is_cuspidal": "mf.hilbert.eisenstein",
              "is_cm": "mf.cm", "is_base_change": "mf.hilbert.base_change_test", "fricke_sign": "mf.hilbert.fricke",
              "num_forms": "mf.hilbert.newform"}
    top_titles = {"field_label": "base fields", "level_norm": "level norms", "dim": "dimensions",
                  "char_order": "character orders", "is_cuspidal": "cusp forms and Eisenstein series",
                  "is_cm": "complex multiplication", "is_base_change": "base change",
                  "fricke_sign": "Fricke signs", "num_forms": "numbers of newforms in a space"}
    short_display = {"field_label": "field", "level_norm": "level norm", "char_order": "character order",
                     "is_cuspidal": "type", "is_cm": "CM", "is_base_change": "base change",
                     "fricke_sign": "Fricke sign", "num_forms": "newforms"}
    yesno = {True: "yes", False: "no"}
    formatters = {"field_label": field_pretty,
                  "weight": lambda w: r"\((%s)\)" % ", ".join(map(str, w)),
                  "is_cuspidal": lambda b: "cusp forms" if b else "Eisenstein series",
                  "is_cm": lambda b: {True: "yes", False: "no"}.get(b, "unknown"),
                  "is_base_change": lambda b: {True: "yes", False: "no"}.get(b, "unknown"),
                  "fricke_sign": lambda x: "%+d" % x if x is not None else "not computed"}
    sort_keys = {"field_label": field_sort_key}
    query_formatters = {"field_label": lambda f: "field_label=%s" % f,
                        "weight": weight_query,
                        "is_cuspidal": lambda b: "is_cuspidal=%s" % ("yes" if b else "no"),
                        "is_cm": lambda b: "is_cm=%s" % ("yes" if b else "no"),
                        "is_base_change": lambda b: "is_base_change=%s" % ("yes" if b else "no"),
                        "fricke_sign": lambda x: "fricke_sign=%s" % x}
    stat_list = [
        {"cols": ["field_label", "weight"], "constraint": {"is_cuspidal": True},
         "top_title": [("newforms", "mf.hilbert.newform"), ("by base field and weight", None)],
         "proportioner": proportioners.per_col_total, "totaler": totaler()},
        {"cols": ["level_norm", "field_label"], "constraint": {"is_cuspidal": True},
         "top_title": [("newforms", "mf.hilbert.newform"), ("by level norm and base field", None)],
         "proportioner": proportioners.per_col_total, "totaler": totaler()},
        {"cols": ["dim", "weight"], "constraint": {"is_cuspidal": True},
         "top_title": [("dimensions", "mf.hilbert.dimension"), ("of newforms by weight", None)],
         "proportioner": proportioners.per_col_total, "totaler": totaler()},
        {"cols": ["char_order", "field_label"], "constraint": {"is_cuspidal": True},
         "top_title": [("character orders", "character.hecke"), ("of newforms by base field", None)],
         "proportioner": proportioners.per_col_total, "totaler": totaler()},
        {"cols": ["is_cuspidal", "field_label"], "url_extras": "",
         "top_title": [("cusp forms", "mf.hilbert.newform"), ("and", None), ("Eisenstein series", "mf.hilbert.eisenstein"),
                       ("by base field", None)],
         "proportioner": proportioners.per_col_total, "totaler": totaler()},
        {"cols": ["is_base_change", "field_label"], "constraint": {"is_cuspidal": True, "weight": [2, 2]},
         "top_title": [("base change", "mf.hilbert.base_change_test"), ("in weight \\((2, 2)\\)", None)],
         "url_extras": "weight=2,2&",
         "proportioner": proportioners.per_col_total, "totaler": totaler()},
        {"cols": "is_cm", "constraint": {"is_cuspidal": True},
         "top_title": [("complex multiplication", "mf.cm"), ("among cusp forms", None)], "totaler": {}},
        {"cols": "fricke_sign", "constraint": {"is_cuspidal": True, "char_order": 1},
         "top_title": [("Fricke signs", "mf.hilbert.fricke"), ("of cusp forms with trivial character", None)],
         "url_extras": "char_order=1&", "totaler": {}},
        {"cols": "num_forms", "table": db[SPACE_TABLE], "constraint": {"is_cuspidal": True, "forms_computed": True},
         "top_title": [("numbers of newforms", "mf.hilbert.newform"), (r"in \(S_k(\mathfrak{N}, \chi)\)", None)],
         "baseurl_func": ".hmf_spaces_index", "totaler": {}},
    ]

    @lazy_attribute
    def nforms(self):
        return comma(db[FORM_TABLE].count({"is_cuspidal": True}))

    @lazy_attribute
    def neis(self):
        return comma(db[FORM_TABLE].count({"is_cuspidal": False}))

    @lazy_attribute
    def nspaces(self):
        return comma(db[SPACE_TABLE].count({"is_cuspidal": True}))

    @lazy_attribute
    def nfields(self):
        return comma(len(db[SPACE_TABLE].distinct("field_label")))

    @lazy_attribute
    def summary(self):
        return ("The database currently contains %s (%s of) %s of cusp forms in %s %s, and %s orbits of %s, "
                "over %s totally real fields." % (
                    self.nforms, "Galois orbits",
                    display_knowl("mf.hilbert.newform", "newforms"), self.nspaces,
                    display_knowl("mf.hilbert.newspace", "newspaces"), self.neis,
                    display_knowl("mf.hilbert.eisenstein", "Eisenstein series"), self.nfields))


@hmf_page.route("/stats")
def hmf_statistics():
    return render_template("display_stats.html", info=HMFSpaceStats(), title="Hilbert modular forms: statistics",
                           bread=bread_base([("Statistics", " ")]), learnmore=learnmore_list())


@hmf_page.route("/Source")
def hmf_source():
    return render_template("multi.html", kids=["rcs.source.hmf", "rcs.ack.hmf", "rcs.cite.hmf"],
                           title="Source and acknowledgments for Hilbert modular form data",
                           bread=bread_base([("Source", " ")]), learnmore=learnmore_list("Source"))


@hmf_page.route("/Completeness")
def hmf_completeness():
    return render_template("single.html", kid="rcs.cande.hmf", title="Completeness of Hilbert modular form data",
                           bread=bread_base([("Completeness", " ")]), learnmore=learnmore_list("Completeness"))


@hmf_page.route("/Reliability")
def hmf_reliability():
    return render_template("single.html", kid="rcs.rigor.hmf", title="Reliability of Hilbert modular form data",
                           bread=bread_base([("Reliability", " ")]), learnmore=learnmore_list("Reliability"))


@hmf_page.route("/Labels")
def hmf_labels():
    return render_template("single.html", kid="mf.hilbert.labels", title="Labels for Hilbert modular forms",
                           bread=bread_base([("Labels", " ")]), learnmore=learnmore_list("labels"))


@hmf_page.route("/random_newform/")
def random_newform():
    return redirect(url_space(db[FORM_TABLE].random()), 307)


@hmf_page.route("/random_space/")
def random_space():
    return redirect(url_space(db[SPACE_TABLE].random({"is_cuspidal": True})), 307)


GRID_TYPES = [("new", "new cusp forms"), ("cusp", "all cusp forms"), ("eis", "new Eisenstein series")]


@hmf_page.route("/<field>/")
def hmf_field(field):
    """A field: its levels against its weights, with dimensions, like the CMF dimension tables."""
    if not re.match(r"^\d+\.\d+\.\d+\.\d+$", field):
        # a label in place of the field, as in /ModularForm/GL2/Q/holomorphic/11.2.a.a
        if SPACE_RE.match(field) or LEVEL_RE.match(field) or WEIGHT_RE.match(field) or OLD_LABEL_RE.match(field):
            return space_jump({"jump": field})
        abort(404)
    typ = request.args.get("type", "new")
    if typ not in dict(GRID_TYPES):
        typ = "new"
    trivial = request.args.get("char") == "trivial"
    query = {"field_label": field, "is_cuspidal": typ != "eis"}
    if trivial:
        query["char_is_trivial"] = True
    rows = list(db[SPACE_TABLE].search(query, ["level_label", "level_norm", "weight", "new_dim", "cusp_dim",
                                                "char_order", "forms_computed"]))
    if not rows and not db[SPACE_TABLE].exists({"field_label": field}):
        abort(404, "No Hilbert modular forms over %s in the database" % field)
    key = {"new": "new_dim", "cusp": "cusp_dim", "eis": "new_dim"}[typ]
    cells, levels, weights = {}, {}, set()
    for r in rows:
        w = tuple(r["weight"])
        weights.add(w)
        levels[r["level_label"]] = r["level_norm"]
        c = cells.setdefault((r["level_label"], w), [0, 0])
        c[0] += r[key] or 0
        c[1] += 1
    levels = sorted(levels, key=lambda l: [int(x) for x in l.split(".")])
    weights = sorted(weights, key=lambda w: (sum(w), w))
    gens = {g["modulus_label"]: g["modulus_gens"] for g in db[CHAR_GROUP_TABLE].search(
        {"field_label": field, "modulus_label": {"$in": levels}}, ["modulus_label", "modulus_gens"])}
    nf = db.nf_fields.lookup(field, ["degree", "disc_abs", "disc_sign", "class_number", "narrow_class_number"])
    info = {
        "field": field, "field_knowl": field_knowl(field), "type": typ, "trivial": trivial,
        "w_poly": w_poly(field),
        "types": GRID_TYPES, "type_name": dict(GRID_TYPES)[typ],
        "weights": weights,
        "levels": [(l, r"\((%s)\)" % ", ".join(x.replace("*", "") for x in gens[l]) if l in gens else "",
                    url_for("hmf.hmf_level", field=field, level=l)) for l in levels],
        "norms": {l: n for l, n in ((r["level_label"], r["level_norm"]) for r in rows)},
        "cells": {k: v[0] for k, v in cells.items()},
        "nf": nf,
    }
    properties = [("Field", field_pretty(field))]
    if nf:
        properties += [("Degree", str(nf["degree"])), ("Discriminant", str(nf["disc_abs"] * nf["disc_sign"])),
                       ("Class number", str(nf["class_number"])),
                       ("Narrow class number", str(nf["narrow_class_number"]))]
    properties += [("Levels", str(len(levels))),
                   ("Weights", ", ".join("(%s)" % ", ".join(map(str, w)) for w in weights))]
    friends = [("Number field %s" % field, url_for("number_fields.by_label", label=field)),
               ("Hecke characters of %s" % field, url_for("characters.hecke_index", field_label=field))]
    if db.hmf_fields.exists({"label": field}):
        friends.append(("Previous Hilbert modular form data", url_for("hmf.hilbert_modular_form_render_webpage",
                                                                       field_label=field)))
    return render_template("hmf_field_page.html", info=info,
                           title="Hilbert modular forms over %s" % field_pretty(field),
                           properties=properties, friends=friends, bread=bread_field(field), learnmore=learnmore_list())


###############################################################################
# Object pages
###############################################################################

@hmf_page.route("/<field>/<level>/")
def hmf_level(field, level):
    if not re.match(r"^\d+\.\d+\.\d+\.\d+$", field) or not re.match(r"^\d+\.\d+$", level):
        abort(404)
    spaces = list(db[SPACE_TABLE].search({"field_label": field, "level_label": level},
                                         sort=["weight", "char_orbit_letters"]))
    if not spaces:
        abort(404, "No spaces of level %s over %s in the database" % (level, field))
    for s in spaces:
        s["url"] = url_space(s["label"])
        s["char_url"] = url_char_orbit(s["char_orbit_label"])
        s["weight_url"] = url_weight(field, level, s["weight"])
    info = {"spaces": [s for s in spaces if s.get("is_cuspidal", True)],
            "eis_spaces": [s for s in spaces if not s.get("is_cuspidal", True)], "field": field_with_gen(field), "level": level_tex(field, level),
            "level_label": level}
    return render_template("hmf_level_page.html", info=info,
                           title="Hilbert modular forms of level %s over %s" % (level, field),
                           properties=[("Field", field_pretty(field)), ("Level", level),
                                       ("Level norm", str(spaces[0]["level_norm"]))],
                           bread=bread_field(field, [
                                        (level, " ")]),
                           learnmore=learnmore_list())


def url_weight(field, level, weight):
    """The page of all the spaces of a level and weight, as for M_k(Gamma1(N)) in the classical case."""
    return url_for("hmf.hmf_weight", field=field, level=level, weight=".".join(map(str, weight)))


def old_gamma1_decomposition(field, level, weight):
    """The old subspace of the cusp forms of level N and weight k, summed over the characters, as the sum
    over the proper divisors M of N of the new subspaces at M, each with multiplicity the number of divisors
    of N/M: a list of (M label, new dim at M, multiplicity), sorted by norm, for the M with new dim > 0."""
    K = nf_from_label(field)
    N = ideal_from_label(K, level)
    divs = {ideal_label(M): M for M in ideal_divisors(N) if M != N}
    dims = {}
    for r in db[SPACE_TABLE].search({"field_label": field, "level_label": {"$in": list(divs)}, "weight": list(weight),
                                     "is_cuspidal": True, "new_dim": {"$gt": 0}}, ["level_label", "new_dim"]):
        dims[r["level_label"]] = dims.get(r["level_label"], 0) + r["new_dim"]
    out = [(lab, d, len(ideal_divisors(N / divs[lab])), divs[lab].norm()) for lab, d in dims.items()]
    out.sort(key=lambda t: (t[3], [int(x) for x in t[0].split(".")]))
    return [t[:3] for t in out]


def trace_bound(forms):
    """The trace bound, as for classical newspaces: the least j such that the traces of a_p at
    the first j primes (in the order of their labels) tell the newform orbits apart, with the
    label of the j-th prime; (0, None) for at most one orbit, None if the stored traces do not
    suffice or are missing."""
    if len(forms) <= 1:
        return (0, None)
    if not all(f.get("traces") and f.get("hecke_primes") for f in forms):
        return None
    primes = min((f["hecke_primes"] for f in forms), key=len)
    if not all(f["hecke_primes"][:len(primes)] == primes for f in forms):
        return None
    for j in range(1, len(primes) + 1):
        if len({tuple(f["traces"][:j]) for f in forms}) == len(forms):
            return (j, primes[j - 1])
    return None


@hmf_page.route("/<field>/<level>/<weight>/")
def hmf_weight(field, level, weight):
    """All the spaces of a level and weight, summed over the characters: the counterpart of the
    classical page of M_k(Gamma1(N)), such as /ModularForm/GL2/Q/holomorphic/31/2/."""
    if (not FIELD_RE.match(field) or not re.match(r"^\d+\.\d+$", level)
            or not re.match(r"^\d+(\.\d+)*$", weight)):
        abort(404)
    wt = [int(x) for x in weight.split(".")]
    spaces = list(db[SPACE_TABLE].search({"field_label": field, "level_label": level, "weight": wt},
                                         sort=["char_orbit_letters"]))
    if not spaces:
        abort(404, "No spaces of level %s and weight %s over %s in the database" % (level, weight, field))
    cusp = [S for S in spaces if S.get("is_cuspidal", True)]
    eis = [S for S in spaces if not S.get("is_cuspidal", True)]
    forms, allforms = {}, []
    for f in db[FORM_TABLE].search({"space_label": {"$in": [S["label"] for S in cusp if S["new_dim"]]}},
                                   ["label", "space_label", "dim", "traces", "hecke_primes"], sort=["orbit_index"]):
        forms.setdefault(f["space_label"], []).append((f["label"], url_space(f["label"]), f["dim"]))
        allforms.append(f)
    degrees = {o["label"]: o["degree"] for o in db[ORBIT_TABLE].search(
        {"label": {"$in": [S["char_orbit_label"] for S in cusp]}}, ["label", "degree"])}
    rows = []
    for S in cusp:
        rows.append({"label": S["label"], "url": url_space(S["label"]), "char": S["char_orbit_label"],
                     "char_url": url_char_orbit(S["char_orbit_label"]), "order": S["char_order"],
                     "degree": degrees.get(S["char_orbit_label"]), "new_dim": S["new_dim"],
                     "computed": S["forms_computed"], "forms": forms.get(S["label"], [])})

    def total(L, key):
        return sum(S[key] or 0 for S in L)
    dims = {"cusp": (total(cusp, "cusp_dim"), total(cusp, "new_dim"), total(cusp, "old_dim")),
            "eis": (total(eis, "eis_dim"), total(eis, "new_dim"), total(eis, "old_dim")) if eis else None}
    if eis:
        dims["all"] = tuple(a + b for a, b in zip(dims["cusp"], dims["eis"]))
    # the trace form: the sum of the traces of the spaces, when every nonzero new space has them
    newsp = [S for S in cusp if S["new_dim"]]
    primes, traces = [], []
    if newsp and all(S.get("traces") and S["hecke_primes"] == newsp[0]["hecke_primes"] for S in newsp):
        primes = newsp[0]["hecke_primes"][:NSHOW]
        traces = [sum(S["traces"][i] for S in newsp) for i in range(len(primes))]
    old = old_gamma1_decomposition(field, level, wt) if dims["cusp"][2] else []
    computed = all(S["forms_computed"] for S in newsp)
    info = {"field": field_with_gen(field), "level": level_tex(field, level), "level_label": level,
            "level_norm": spaces[0]["level_norm"], "weight": weight_tex(wt), "dims": dims, "rows": rows,
            "nonzero": len(newsp), "num_forms": sum(len(r["forms"]) for r in rows) if computed else None,
            "num_chars": len(cusp), "primes": primes, "traces": traces,
            "trace_bound": trace_bound(allforms) if computed else None,
            "old": [(lab, url_weight(field, lab, wt), d, m) for lab, d, m in old],
            "old_complete": sum(d * m for _, d, m in old) == dims["cusp"][2]}
    label = "%s-%s-%s" % (field, level, weight)
    properties = [("Label", label), ("Field", field_pretty(field)), ("Level", level),
                  ("Level norm", str(spaces[0]["level_norm"])), ("Weight", weight_tex(wt)),
                  ("Character orbits", str(len(cusp))), ("Nonzero newspaces", str(len(newsp))),
                  ("Cusp dimension", str(dims["cusp"][0])), ("New dimension", str(dims["cusp"][1]))]
    if info["num_forms"] is not None:
        properties.append(("Newform orbits", str(info["num_forms"])))
    friends = [("All spaces of level %s" % level, url_for("hmf.hmf_level", field=field, level=level)),
               ("Hilbert modular forms over %s" % field, url_for("hmf.hmf_field", field=field)),
               ("Ray class group %s-%s" % (field, level),
                url_for("characters.hecke_group", field=field, modulus=level))]
    return render_template("hmf_weight_page.html", info=info,
                           title="Hilbert modular forms of level %s and weight (%s) over %s"
                           % (level, ", ".join(map(str, wt)), field),
                           properties=properties, friends=friends,
                           bread=bread_field(field, [(level, url_for("hmf.hmf_level", field=field, level=level)),
                                                     (weight, " ")]),
                           learnmore=learnmore_list())


@cached_function
def nf_from_label(field):
    coeffs = db.nf_fields.lookup(field, projection="coeffs")
    return NumberField(PolynomialRing(QQ, "w")(coeffs), "w")


def ideal_divisors(N):
    """The integral ideals dividing N, from its factorization."""
    divs = [N.number_field().ideal(1)]
    for P, e in N.factor():
        divs = [D * P**i for D in divs for i in range(e + 1)]
    return divs


def old_decomposition(S):
    """The old subspace of S as a sum over the new subspaces S' at the proper divisors M of the level,
    with the character inducing the same primitive one, each with multiplicity the number of divisors
    of N/M: a list of (S' label, new dim of S', multiplicity) with new dim > 0, sorted by level.
    Three queries: the primitive character, its orbits at the divisors, and their spaces."""
    field, eis = S["field_label"], not S.get("is_cuspidal", True)
    K = nf_from_label(field)
    N = ideal_from_label(K, S["level_label"])
    divs = {ideal_label(M): M for M in ideal_divisors(N) if M != N}
    prim = db[ORBIT_TABLE].lookup(S["char_orbit_label"], projection="primitive_orbit_label")
    if prim is None:
        return None
    wt = ".".join(map(str, S["weight"]))
    labels = {}
    for r in db[ORBIT_TABLE].search({"field_label": field, "modulus_label": {"$in": list(divs)},
                                     "primitive_orbit_label": prim}, ["modulus_label", "label"]):
        lab = r["modulus_label"]   # M is divisible by the conductor
        labels["%s-%s-%s-%s%s" % (field, lab, wt, "E-" if eis else "", r["label"].split("-")[-1])] = divs[lab]
    out = []
    for r in db[SPACE_TABLE].search({"label": {"$in": list(labels)}, "new_dim": {"$gt": 0}}, ["label", "new_dim"]):
        M = labels[r["label"]]
        out.append((r["label"], r["new_dim"], len(ideal_divisors(N / M)), M.norm()))
    out.sort(key=lambda t: (t[3], t[0]))
    return [t[:3] for t in out]


@hmf_page.route("/<field>/<level>/<weight>/<char>/")
def hmf_space(field, level, weight, char):
    label = "%s-%s-%s-%s" % (field, level, weight, char)
    S = db[SPACE_TABLE].lookup(label)
    if S is None:
        abort(404, "No space with label %s in the database" % label)
    forms = list(db[FORM_TABLE].search({"space_label": label}, sort=["orbit_index"]))
    for f in forms:
        f["url"] = url_space(f["label"])
        f["field"] = coefficient_field(f["field_poly"])
    eis = not S.get("is_cuspidal", True)
    if eis:
        for f in forms:
            f["eta_url"], f["psi_url"] = url_char_orbit(f["eis_eta_orbit"]), url_char_orbit(f["eis_psi_orbit"])
    info = {"S": S, "eis": eis, "forms": forms, "field": field_with_gen(field), "level": level_tex(field, level),
            "weight": weight_tex(S["weight"]), "char_url": url_char_orbit(S["char_orbit_label"]),
            "primes": S["hecke_primes"][:NSHOW], "space_traces": (S.get("traces") or [])[:NSHOW],
            "trace_bound": trace_bound(forms) if S.get("forms_computed") else None}
    if S["old_dim"]:
        old = old_decomposition(S)
        if old is not None:
            info["old"] = [(lab, url_space(lab), d, m) for lab, d, m in old]
            info["old_complete"] = sum(d * m for _, _, d, m in info["old"]) == S["old_dim"]
    add_conductors(info, field, S, eis)
    properties = [("Label", label), ("Field", field_pretty(field)), ("Level", level),
                  ("Weight", weight_tex(S["weight"])), ("Character", S["char_orbit_label"]),
                  ("Character order", str(S["char_order"])),
                  ("Type", "Eisenstein series" if eis else "cusp forms"),
                  ("New dimension", str(S["new_dim"])), ("Old dimension", str(S["old_dim"])),
                  ("Newforms", "not computed" if S["num_forms"] is None else str(S["num_forms"]))]
    properties += conductor_props(info)
    other = "%s-%s-%s-%s" % (field, level, weight, char[2:] if eis else "E-" + char)
    O = db[SPACE_TABLE].lookup(other, ["cusp_dim", "eis_dim", "new_dim", "old_dim"])
    cuspS, eisS = (O, S) if eis else (S, O)
    dims = {}
    if cuspS:
        dims["cusp"] = (cuspS["cusp_dim"], cuspS["new_dim"], cuspS["old_dim"])
    if eisS:
        dims["eis"] = (eisS["eis_dim"], eisS["new_dim"], eisS["old_dim"])
    if cuspS and eisS:
        dims["all"] = tuple(a + b for a, b in zip(dims["cusp"], dims["eis"]))
    info["dims"] = dims
    info["char_field"] = r"\(\Q\)" if S["char_order"] <= 2 else r"\(\Q(\zeta_{%d})\)" % S["char_order"]
    info["weight_url"] = url_weight(field, level, S["weight"])
    friends = [("Character %s" % S["char_orbit_label"], url_char_orbit(S["char_orbit_label"])),
               ("All spaces of level %s and weight %s" % (level, weight), url_weight(field, level, S["weight"])),
               ("All spaces of level %s" % level, url_for("hmf.hmf_level", field=field, level=level))]
    if O:
        friends.append(("%s %s" % ("Cusp forms" if eis else "Eisenstein series", other), url_space(other)))
    return render_template("hmf_space_page.html", info=info, title="Space %s" % label,
                           properties=properties, friends=friends,
                           bread=bread_field(field, [
                                        (level, url_for("hmf.hmf_level", field=field, level=level)),
                                        (weight, url_weight(field, level, S["weight"])), (char, " ")]),
                           learnmore=learnmore_list())


@hmf_page.route("/<field>/<level>/<weight>/<char>/<orbit>/<int:c>/<int:j>/")
def hmf_embedding(field, level, weight, char, orbit, c, j):
    flabel = "%s-%s-%s-%s-%s" % (field, level, weight, char, orbit)
    label = "%s-%d.%d" % (flabel, c, j)
    e = db[CC_TABLE].lookup(label) if CC_TABLE in db.tablenames else None
    f = db[FORM_TABLE].lookup(flabel)
    if e is None or f is None:
        abort(404, "No embedding with label %s in the database" % label)
    from math import cos, sin, pi as PI
    k0 = max(f["weight"])
    rows = []
    aps, apns, alphas = [], [], []
    for p, a, t in zip(f["hecke_primes"], e["ap_normalized"], e["angles"]):
        n = int(p.split(".")[0])
        aps.append([x * n**((k0 - 1) / 2) for x in a])
        apns.append(a)
        row = {"p": p, "norm": n, "ap": complex_cols(aps[-1]), "apn": complex_cols(a), "angle": None}
        if t is not None:
            row["angle"] = angle_str(t, 8)
            alphas.append([cos(2 * PI * t), sin(2 * PI * t)])
            row["alpha"] = complex_cols(alphas[-1])
        rows.append(row)
    # as on the classical pages, a column of real numbers takes one cell per row, not three
    real_cols = {"ap": all_real(aps), "apn": all_real(apns), "alpha": all_real(alphas)}
    info = {"e": e, "f": f, "rows": rows, "real_cols": real_cols, "field": field_with_gen(field), "level": level_tex(field, level),
            "weight": weight_tex(f["weight"]), "newform_url": url_space(flabel),
            "char_url": url_char_orbit(f["char_orbit_label"]),
            "root": complex_tex([e["embedding_root_real"], e["embedding_root_imag"]], digits=12),
            "dual_url": url_embedding(e["dual_label"]) if e.get("dual_label") else None}
    L = db[LFUNC_TABLE].lookup(label) if LFUNC_TABLE in db.tablenames else None
    info["L"] = lfunction_info(L) if L else None
    properties = [("Label", label), ("Field", field_pretty(field)), ("Level", level),
                  ("Weight", weight_tex(f["weight"])), ("Character", e["char_label"]),
                  ("Newform orbit", flabel), ("Dual embedding", e.get("dual_label") or "")]
    friends = [("Newform orbit %s" % flabel, url_space(flabel)),
               ("Character %s" % f["char_orbit_label"], url_char_orbit(f["char_orbit_label"]))]
    if e.get("dual_label") and e["dual_label"] != label:
        friends.append(("Dual embedding %s" % e["dual_label"], info["dual_url"]))
    if L:
        info["L"]["page"] = url_embedding_lfunction(label)
        if not L.get("lmfdb_label"):
            friends.append(("L-function", info["L"]["page"]))
    if info["L"] and info["L"]["url"]:
        friends.append(("L-function %s" % info["L"]["label"], info["L"]["url"]))
    return render_template("hmf_embedding_page.html", info=info, title="Hilbert cusp form %s" % label,
                           properties=properties, friends=friends,
                           bread=bread_field(field, [
                               (level, url_for("hmf.hmf_level", field=field, level=level)),
                               (weight, " "), (char, url_space(flabel.rsplit("-", 1)[0])),
                               (orbit, url_space(flabel)), ("%d.%d" % (c, j), " ")]),
                           learnmore=learnmore_list())


def url_embedding_lfunction(label):
    """/L/ModularForm/GL2/TotallyReal/<field>/<level>/<weight>/<char>/<orbit>/<c>/<j>/"""
    flabel, cj = label.rsplit("-", 1)
    c, j = cj.split(".")
    field, level, weight, char, orbit = SPACE_RE.match(flabel).groups()
    return url_for("l_functions.l_function_hmf_embedding_page", field=field, level=level, weight=weight,
                   char=char, orbit=orbit, c=int(c), j=int(j))


@hmf_page.route("/<field>/<level>/<weight>/<char>/<orbit>/download/<download_type>")
def hmf_newform_download(field, level, weight, char, orbit, download_type):
    label = "%s-%s-%s-%s-%s" % (field, level, weight, char, orbit)
    f = db[FORM_TABLE].lookup(label)
    if f is None or download_type not in ("magma", "sage"):
        abort(404)
    h = db[HECKE_TABLE].lookup(label)
    if h["field_poly"] is None:
        abort(404, "No eigenvalues are stored for %s, which has dimension %s > 20" % (label, f["dim"]))
    text = (newform_magma if download_type == "magma" else newform_sage)(f, h)
    response = make_response(text)
    response.headers["Content-type"] = "text/plain"
    return response


@hmf_page.route("/newform_data/<label>")
def hmf_newform_data(label):
    if not SPACE_RE.match(label) or db[FORM_TABLE].lookup(label, "label") is None:
        abort(404, "No newform with label %s in the database" % label)
    slabel = label.rsplit("-", 1)[0]
    return datapage([label, label, slabel], [FORM_TABLE, HECKE_TABLE, SPACE_TABLE],
                    title="Hilbert newform data - %s" % label,
                    bread=bread([(label, url_space(label)), ("Data", " ")]))


def complex_tex(z, digits=6):
    """TeX of a complex number [re, im] to the given number of significant digits."""
    re_, im_ = z
    def fmt(x):
        if abs(x) < 10**-(digits + 2):
            return "0"
        return ("%%.%dg" % digits) % x
    if abs(im_) < 10**-(digits + 2):
        return fmt(re_)
    if abs(re_) < 10**-(digits + 2):
        return "%si" % fmt(im_)
    return "%s %s %si" % (fmt(re_), "-" if im_ < 0 else "+", fmt(abs(im_)))


def complex_cols(z, digits=6):
    """A complex number [re, im] as the three cells (real part, sign, imaginary part) of a
    table of class complex-cols, as on the classical embedded newform pages."""
    re_, im_ = z
    eps = 10**-(digits + 2)
    def fmt(x):
        return (("%%.%dg" % digits) % x).replace("-", "&minus;")
    xzero, yzero = abs(re_) < eps, abs(im_) < eps
    if xzero and yzero:
        return ("", "0", "")
    real = "" if xzero else fmt(re_)
    if yzero:
        return (real, "", "")
    op = "" if xzero and im_ > 0 else ("+" if im_ > 0 else "&minus;")
    y = fmt(abs(im_))
    return (real, op, "%s<em>i</em>" % ("" if y == "1" else y))


def all_real(zs, digits=6):
    """Whether the column of complex numbers [re, im] can be shown as one real column."""
    return all(abs(z[1]) < 10**-(digits + 2) for z in zs)


def angle_str(t, digits=6):
    """Satake angle to the given number of places, without a sign on 0; empty at bad
    primes (t is None)."""
    if t is None:
        return ""
    s = "%.*f" % (digits, t)
    return s.lstrip("-") if s.lstrip("-0.") == "" else s


def zplot_svg(delta, values, width=640, height=200):
    """An inline SVG of Z(t) for t = 0, delta, 2 delta, ..., with axes, ticks at the integers."""
    if not delta or not values:
        return None
    tmax = delta * (len(values) - 1)
    ymax = max(abs(v) for v in values) or 1
    pad = 30
    X = lambda t: pad + (width - 2 * pad) * t / tmax
    Y = lambda y: height / 2 - (height / 2 - 10) * y / ymax
    pts = " ".join("%.1f,%.1f" % (X(i * delta), Y(v)) for i, v in enumerate(values))
    ticks = "".join('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#888"/>'
                    '<text x="%.1f" y="%.1f" font-size="10" text-anchor="middle">%d</text>'
                    % (X(t), height / 2 - 3, X(t), height / 2 + 3, X(t), height / 2 + 14, t)
                    for t in range(0, int(tmax) + 1, max(1, int(tmax) // 10)))
    return ('<svg width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-label="Z(t)">'
            '<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="#888"/>%s'
            '<polyline fill="none" stroke="#1f4e8c" stroke-width="1.2" points="%s"/>'
            '<text x="%d" y="12" font-size="11">Z(t)</text><text x="%d" y="%.1f" font-size="11">t</text></svg>'
            % (width, height, width, height, pad, height / 2, width - pad, height / 2, ticks, pts,
               pad + 4, width - pad + 6, height / 2 + 4))


def lfunction_info(L):
    """Display data for a row of LFUNC_TABLE."""
    eps = [float(x) for x in L["root_number"]] if L.get("root_number") else None
    if eps is None:
        sign = None
    elif abs(eps[1]) < 1e-20 and abs(abs(eps[0]) - 1) < 1e-20:
        sign = "%+d" % round(eps[0])
    else:
        sign = complex_tex(eps, digits=10)
    k0 = L["motivic_weight"] + 1
    # the central character, the Conrey label in the prelabel degree-conductor-character-...
    cc = L["prelabel"].split("-")[2] if L.get("prelabel") else None
    q, n = map(int, cc.split(".")) if cc else (None, None)
    return {"label": L.get("lmfdb_label"),
            "central_character": cc,
            "central_character_url": url_for("characters.render_Dirichletwebpage", modulus=q, number=n) if cc else None,
            "url": url_for("l_functions.by_full_label", label=L["lmfdb_label"]) if L.get("lmfdb_label") else None,
            "degree": L["degree"], "conductor": L["conductor"], "motivic_weight": L["motivic_weight"],
            "gamma": r"\cdot".join(r"\Gamma_\mathbb{C}(s + %s)" % (str(n // 2) if n % 2 == 0 else r"\tfrac{%d}{2}" % n)
                                   for n in L["nu_real_doubled"]),
            "k0": k0, "sign": sign, "rank": L.get("rank"),
            "leading": ("%.20s" % L["leading_term"]) if L.get("leading_term") else None,
            "zeros": [("%.15s" % z) for z in (L.get("positive_zeros") or [])],
            "dual_zeros": [("%.15s" % z) for z in (L.get("dual_zeros") or [])],
            "self_dual": L["self_dual"], "nmax": L.get("nmax"),
            "rh_unconfirmed": bool((L.get("errors") or 0) & ERR_RH),
            "other_errors": (L.get("errors") or 0) & ~ERR_RH,
            "plot": zplot_svg(L.get("plot_delta"), L.get("plot_values"))}


def url_embedding(label):
    """URL of an embedding label <newform label>-<c>.<j>."""
    flabel, cj = label.rsplit("-", 1)
    c, j = cj.split(".")
    field, level, weight, char, orbit = SPACE_RE.match(flabel).groups()
    return url_for("hmf.hmf_embedding", field=field, level=level, weight=weight, char=char, orbit=orbit, c=c, j=j)


def embedding_rows(f, cc, nprimes, lfuncs=None):
    """For each embedding: label, url, root (TeX), iota(a_P) at the first nprimes primes (TeX),
    from the normalized values a_P / N(P)^((k0-1)/2), and its L-function (label, url, rank) when
    lfuncs, a dict from embedding labels to rows of LFUNC_TABLE, has one."""
    lfuncs = lfuncs or {}
    k0 = max(f["weight"])
    norms = [int(p.split(".")[0]) for p in f["hecke_primes"][:nprimes]]
    out = []
    for e in cc:
        aps = [[x * n**((k0 - 1) / 2) for x in a] for a, n in zip(e["ap_normalized"], norms)]
        root = [e["embedding_root_real"], e["embedding_root_imag"]]
        out.append({"label": e["label"], "url": url_embedding(e["label"]), "char": e["char_label"],
                    "root": complex_cols(root), "root_z": root,
                    "aps": [complex_cols(a) for a in aps], "aps_z": aps,
                    "angles": [angle_str(t) for t in e["angles"][:nprimes]],
                    "L": lfunc_link(lfuncs.get(e["label"]))})
    return out


def embedding_real_cols(rows):
    """For the embeddings table: whether the root column and each a_P column are real."""
    if not rows:
        return {"root": True, "aps": []}
    return {"root": all_real([r["root_z"] for r in rows]),
            "aps": [all_real([r["aps_z"][i] for r in rows]) for i in range(len(rows[0]["aps_z"]))]}


def lfunc_link(L):
    """For a row of LFUNC_TABLE: the url of its page here, its analytic rank, and the label and
    url of the same L-function in the LMFDB when there is one; None without a row."""
    if not L:
        return None
    return {"page": url_embedding_lfunction(L["label"]), "rank": L.get("rank"),
            "label": L.get("lmfdb_label"),
            "url": url_for("l_functions.by_full_label", label=L["lmfdb_label"]) if L.get("lmfdb_label") else None}


def siegel_url(label):
    """The URL of a Siegel newform label, in the scheme before the relabel by type, g.F.N.k.j.c.x
    (2.K.275.3.0.a.d at /ModularForm/GSp/Q/2/K/275/3.0/a/d), or after it, g.F.N.k.j.T.c.x
    (2.K.275.3.0.G.a.d at /ModularForm/GSp/Q/2/K/275/3.0/G/a/d); None for anything else."""
    parts = label.split(".")
    if len(parts) not in (7, 8) or not all(parts):
        return None
    g, fam, N, k, j = parts[:5]
    return "/ModularForm/GSp/Q/%s/%s/%s/%s.%s/%s" % (g, fam, N, k, j, "/".join(parts[5:]))


@hmf_page.route("/<field>/<level>/<weight>/<char>/<orbit>/")
def hmf_newform(field, level, weight, char, orbit):
    slabel = "%s-%s-%s-%s" % (field, level, weight, char)
    label = "%s-%s" % (slabel, orbit)
    f = db[FORM_TABLE].lookup(label)
    if f is None:
        abort(404, "No newform with label %s in the database" % label)
    h = db[HECKE_TABLE].lookup(label)
    S = db[SPACE_TABLE].lookup(slabel)
    dim = f["dim"]
    # as for classical modular forms, an orbit of dimension > 20 has only the traces of its
    # eigenvalues and its Atkin-Lehner signs (export_body.m, evcap)
    capped = h["field_poly"] is None
    if capped:
        evs = [(p, None, t) for p, t in zip(f["hecke_primes"], f["traces"])]
        al = [(p, "?" if sg is None else ("+1" if sg > 0 else "-1")) for p, sg in f.get("atkin_lehner") or []]
    else:
        evs = [(p, elt_tex(e) if len(h["field_poly"]) > 2 else elt_tex(e[:1]), t)
               for p, e, t in zip(h["hecke_primes"], h["eigenvalues"], f["traces"])]
        al = [(p, elt_tex(e) if len(h["field_poly"]) > 2 else elt_tex(e[:1]))
              for p, e in h.get("al_eigenvalues") or []]
    eis = not f.get("is_cuspidal", True)
    info = {"f": f, "S": S, "eis": eis, "capped": capped, "field": field_with_gen(field), "level": level_tex(field, level),
            "weight": weight_tex(f["weight"]), "char_url": url_char_orbit(f["char_orbit_label"]),
            "coeff_field": ("a field of degree %s (not computed)" % dim) if capped else coefficient_field(f["field_poly"]),
            "beta_poly": None if capped else poly_tex(h["field_poly"]), "evs": evs, "space_url": url_space(slabel),
            "qexp": qexpansion(field, h, f["weight"]),
            "al": al,
            "field_poly": poly_tex(db.nf_fields.lookup(field, projection="coeffs"), var="w")}
    if eis:
        info["eta_url"], info["psi_url"] = url_char_orbit(f["eis_eta_orbit"]), url_char_orbit(f["eis_psi_orbit"])
        if h.get("eis_constant_terms"):
            big = len(h["field_poly"]) > 2
            info["const_inf"] = [(bb, elt_tex(c) if big else elt_tex(c[:1])) for bb, c in h["eis_constant_terms"]]
        if f.get("eis_cusp_constant"):
            qe, qp = f["eis_signs"]
            # orbit labels are field-conductor-letters: eta and psi are primitive
            psi_cond = f["eis_psi_orbit"].split("-")[1]
            info["const_cusp"] = {"kappa": kappa_tex(f["eis_cusp_constant"]),
                                  "signs": r"\,".join(t for t in (sign_tex("-\\gamma", qe), sign_tex("\\alpha", qp)) if t),
                                  "psi_cond": psi_cond}
    if not eis:
        cc = list(db[CC_TABLE].search({"hecke_orbit_label": label}, sort=["embedding_m"], limit=NEMB)) \
            if CC_TABLE in db.tablenames else []
        lfuncs = {L["label"]: L for L in db[LFUNC_TABLE].search({"hecke_orbit_label": label},
                                                                 ["label", "lmfdb_label", "rank"])} \
            if LFUNC_TABLE in db.tablenames else {}
        info["embeddings"] = embedding_rows(f, cc, min(NSHOW_EMB, len(f["hecke_primes"])), lfuncs)
        info["has_lfunc"] = any(e["L"] for e in info["embeddings"])
        info["emb_real"] = embedding_real_cols(info["embeddings"])
        # without embedding rows, the L-functions are still listed
        info["lfunctions"] = [dict(lfunc_link(L), embedding=lab.rsplit("-", 1)[1])
                              for lab, L in sorted(lfuncs.items())] if not cc else []
        info["nembeddings"] = dim
    info["self_twists"] = [(c, url_char_orbit(c)) for c in f.get("self_twists") or []]
    if eis:
        info["eis_lfunctions"] = eisenstein_lfunctions(f, field)
    else:
        info["sato_tate"] = sato_tate_display(sato_tate_label(f["weight"], f["char_order"], f.get("is_cm")))
    # twist minimality: yes / a twist of the minimal twist by psi / not determined
    if "is_twist_minimal" in f:
        m = f.get("minimal_twist")
        info["twist_minimal"] = {
            "value": f.get("is_twist_minimal"),
            "minimal": (m, url_space(m)) if m and m != label else None,
            "char": (f["minimal_twist_char"], url_char_orbit(f["minimal_twist_char"])) if f.get("minimal_twist_char") else None}
    # inner twists (sigma, chi): by the primitive orbit of chi, with multiplicity
    if f.get("inner_twist_count") is not None:
        orders = {o["label"]: o["order"] for o in db[ORBIT_TABLE].search(
            {"label": {"$in": [o for o, _ in f["inner_twists"]]}}, ["label", "order"])}
        info["inner_twists"] = [{"orbit": o, "url": url_char_orbit(o), "mult": m, "order": orders.get(o)}
                                for o, m in f["inner_twists"]]
    # twists g = f (x) psi among the cusp forms of the tables (twists.py)
    if not eis and TWISTS_TABLE in db.tablenames:
        tw = list(db[TWISTS_TABLE].search({"source": label}, ["target", "twist_char", "multiplicity",
                                                              "twist_char_conductor", "twist_char_order",
                                                              "target_level_norm", "target_is_minimal"]))
        info["twists"] = [dict(t, target_url=url_space(t["target"]), char_url=url_char_orbit(t["twist_char"]))
                          for t in sorted(tw, key=lambda t: (t["target_level_norm"], t["target"], t["twist_char"]))]
    bcs = f.get("base_change") or []
    if any(t is None for _, t in bcs):
        # f is itself a base change: its twists that are base changes add nothing
        bcs = [(g, t) for g, t in bcs if t is None]
    info["base_change"] = [(g, url_cmf(g), t, t and url_char_orbit(t)) for g, t in bcs]
    add_conductors(info, field, f, eis)
    properties = [("Label", label), ("Field", field_pretty(field)), ("Level", level),
                  ("Weight", weight_tex(f["weight"])), ("Character", f["char_orbit_label"]),
                  ("Type", "Eisenstein series" if eis else "cusp form"),
                  ("Dimension", str(dim)),
                  ("Galois-invariant traces", {True: "yes", False: "no", None: "n/a"}[f["is_galois_invariant"]])]
    properties += conductor_props(info)
    if f.get("fricke_sign") is not None:
        properties.append(("Fricke sign", r"\(%s1\)" % ("+" if f["fricke_sign"] > 0 else "-")))
    if not eis:
        yesno = {True: "yes", False: "no", None: "not determined"}
        properties += [("CM", yesno[f.get("is_cm")]), ("Base change", yesno[f.get("is_base_change")])]
        properties.append(("Sato-Tate group", info["sato_tate"]))
    friends = [("Newspace %s" % slabel, url_space(slabel)),
               ("Character %s" % f["char_orbit_label"], url_char_orbit(f["char_orbit_label"]))]
    friends += [("Modular form %s" % g, url) for g, url, _, _ in info["base_change"]]
    # objects with the same L-function: the isogeny class of elliptic curves over F matched by
    # traces (ec_class), and the other instances of the L-function in the LMFDB, found from the
    # previous Hilbert newform page and from the LMFDB labels of our L-functions (genus 2 curves,
    # classical newforms, ...); our own and the previous Hilbert newform pages are left out
    related = []
    if f.get("ec_class"):
        nf, cond, iso = f["ec_class"].split("-")
        related.append("EllipticCurve/%s/%s/%s" % (nf, cond, iso))
    if f.get("lmfdb_label"):
        old = url_old_hmf(f["lmfdb_label"])
        friends.append(("Hilbert newform %s (previous data)" % f["lmfdb_label"], url_old_hmf(f["lmfdb_label"], legacy=True)))
        Lfun = get_lfunction_by_url(old.lstrip("/"))
        if Lfun:
            related += get_instances_by_Lhash_and_trace_hash(Lfun["Lhash"], Lfun["degree"], Lfun["trace_hash"])
            friends.append(("L-function", url_for("l_functions.l_function_hmf_page", field=field,
                                                  label=f["lmfdb_label"], character="0", number="0")))
    if not eis:
        Llabels = [L["lmfdb_label"] for L in lfuncs.values() if L.get("lmfdb_label")]
        if Llabels:
            related += list(db.lfunc_instances.search({"label": {"$in": Llabels}}, "url"))
    related = [u if isinstance(u, str) else u["url"] for u in related]
    friends += names_and_urls(related, exclude={u for u in related if u.startswith("ModularForm/GL2/TotallyReal/")})
    if f.get("siegel_lift"):
        # paramodular lift, matched by eigenvalues (siegel_lifts.py)
        url = siegel_url(f["siegel_lift"])
        if url:
            friends.append(("Siegel modular form %s" % f["siegel_lift"], url))
    dl = lambda t: url_for("hmf.hmf_newform_download", field=field, level=level, weight=weight, char=char,
                           orbit=orbit, download_type=t)
    downloads = ([] if capped else [("Newform to Magma", dl("magma")), ("Eigenvalues to Sage", dl("sage"))]) \
        + [("Underlying data", url_for("hmf.hmf_newform_data", label=label))]
    return render_template("hmf_newform_page.html", info=info,
                           title="Hilbert %s newform %s" % ("Eisenstein" if eis else "cusp", label),
                           properties=properties, friends=friends, downloads=downloads,
                           bread=bread_field(field, [
                                        (level, url_for("hmf.hmf_level", field=field, level=level)),
                                        (weight, " "), (char, url_space(slabel)), (orbit, " ")]),
                           learnmore=learnmore_list())
