"""
Pages for finite-order Hecke characters of number fields (proof of concept).

The data lives in two tables, one row per narrow ray class group Cl(n oo)
and one row per Galois orbit of characters; see
scripts/hecke_characters/hecke_chars.py for how the labels are defined.
Individual characters are computed from the first character of their orbit.
"""

import re
from math import gcd

from flask import render_template, url_for, request, redirect, abort

from lmfdb import db
from lmfdb.utils import (
    to_dict, flash_error, SearchArray, TextBox, YesNoBox, CountBox,
    parse_bool, parse_ints, search_wrap)
from lmfdb.utils.search_parsing import SearchParsingError
from lmfdb.utils.search_columns import SearchColumns, MathCol, LinkCol, CheckCol, ProcessedCol
from lmfdb.number_fields.web_number_field import field_pretty, nf_display_knowl
from lmfdb.characters import characters_page

# Proof-of-concept tables
GROUP_TABLE = "char_hecke_groups_test"
ORBIT_TABLE = "char_hecke_orbits_test"

# Proof-of-concept Hilbert modular form spaces, whose nebentypus is a character of Cl(N oo)
HMF_SPACE_TABLE = "hmf_newspaces_test"

# Number of display primes shown in tables
NSHOW = 12

LABEL_RE = re.compile(r"^(\d+\.\d+\.\d+\.\d+)-(\d+\.\d+)(?:-([a-z]+)(?:\.(\d+))?)?$")


def groups():
    return db[GROUP_TABLE]


def orbits():
    return db[ORBIT_TABLE]


def bread(tail=[]):
    return [("Characters", url_for(".render_characterNavigation")),
            ("Hecke", url_for(".hecke_index"))] + tail


def url_hecke(label):
    m = LABEL_RE.match(label)
    field, modulus, orbit, index = m.groups()
    if orbit is None:
        return url_for(".hecke_group", field=field, modulus=modulus)
    if index is None:
        return url_for(".hecke_orbit", field=field, modulus=modulus, orbit=orbit)
    return url_for(".hecke_character", field=field, modulus=modulus, orbit=orbit, index=int(index))


def zeta_tex(a, d):
    """TeX for exp(2 pi i a/d)."""
    if a is None:
        return "0"
    g = gcd(a, d)
    a, d = a // g, d // g
    if d == 1:
        return "1"
    if d == 2:
        return "-1"
    if d == 4:
        return "i" if a == 1 else "-i"
    return r"\zeta_{%s}^{%s}" % (d, a) if a != 1 else r"\zeta_{%s}" % d


def signature_tex(sig):
    return "(" + ", ".join("+" if s > 0 else "-" for s in sig) + ")"


def ideal_tex(gens):
    return r"\(" + "(" + ", ".join(g.replace("*", "") for g in gens) + ")" + r"\)"


def modulus_tex(G):
    """The modulus n oo: the ideal times every real place."""
    r = int(G["field_label"].split(".")[1])
    return ideal_tex(G["modulus_gens"]) + (r"\(\,\infty\)" if r else "")


def field_knowl(field_label):
    return nf_display_knowl(field_label, field_pretty(field_label))


def members(orbit):
    """The characters of an orbit, in index order, as exponent vectors.

    Each entry is (k, values at display primes, values at generators): the
    character is the k-th power of the first one.
    """
    d = orbit["order"]
    rep = orbit["rep_prime_values"]
    out = []
    for k in range(1, d + 1):
        if gcd(k, d) != 1:
            continue
        vals = [None if a is None else (k * a) % d for a in rep]
        gvals = [(k * a) % d for a in orbit["rep_gen_values"]]
        out.append((k, vals, gvals))
    out.sort(key=lambda t: [a for a in t[1] if a is not None])
    return out


def poly_tex(coeffs, var="x"):
    """TeX for the polynomial with these coefficients, constant term first."""
    terms = []
    for i in range(len(coeffs) - 1, -1, -1):
        c = int(coeffs[i])
        if c == 0:
            continue
        mono = "" if i == 0 else (var if i == 1 else "%s^{%d}" % (var, i))
        a = abs(c)
        body = str(a) if (a != 1 or i == 0) else ""
        terms.append(("-" if c < 0 else "+", body + mono))
    if not terms:
        return "0"
    s = ("-" if terms[0][0] == "-" else "") + terms[0][1]
    return s + "".join(" %s %s" % t for t in terms[1:])


def kernel_field_html(o):
    """The field cut out by the characters of the orbit: a link to its number field page when
    the LMFDB has it, else its defining polynomial; None when not computed."""
    lab = o.get("kernel_field_label")
    coeffs = o.get("kernel_field_coeffs")
    if lab:
        return nf_display_knowl(lab, field_pretty(lab))
    if coeffs:
        note = "not in the LMFDB" if o.get("kernel_field_polredabs") else "a reduced polynomial, not the polredabs one"
        return r"the degree %d field defined by \(%s\) (%s)" % (len(coeffs) - 1, poly_tex(coeffs), note)
    return None


def kernel_friends(o):
    lab = o.get("kernel_field_label")
    return [("Kernel field %s" % lab, url_for("number_fields.by_label", label=lab))] if lab else []


def orbit_from_url(field, modulus, orbit):
    label = "%s-%s-%s" % (field, modulus, orbit)
    rec = orbits().lookup(label)
    if rec is None:
        abort(404, "No Hecke character orbit with label %s in the database" % label)
    return rec


def group_from_url(field, modulus):
    label = "%s-%s" % (field, modulus)
    rec = groups().lookup(label)
    if rec is None:
        abort(404, "No ray class group with label %s in the database" % label)
    return rec


def value_rows(group, orbit, mems):
    """Rows of a table of characters: label, values at generators, values at primes."""
    rows = []
    for i, (k, vals, gvals) in enumerate(mems):
        rows.append({
            "label": "%s.%d" % (orbit["label"], i + 1),
            "url": url_hecke("%s.%d" % (orbit["label"], i + 1)),
            "gens": [zeta_tex(a, orbit["order"]) for a in gvals],
            "primes": [zeta_tex(a, orbit["order"]) for a in vals[:NSHOW]],
        })
    return rows


###############################################################################
# Search
###############################################################################

hecke_columns = SearchColumns([
    LinkCol("label", "character.hecke", "Label", url_hecke, align="left"),
    ProcessedCol("field_label", "nf", "Field", field_knowl, align="center"),
    ProcessedCol("modulus_label", "character.hecke", "Modulus", lambda x: x, align="center"),
    MathCol("modulus_norm", "character.hecke", "Modulus norm"),
    ProcessedCol("conductor_label", "character.hecke", "Conductor", lambda x: x, align="center"),
    MathCol("order", "character.hecke", "Order"),
    ProcessedCol("signature", "character.hecke", "Signature", lambda s: r"\(%s\)" % signature_tex(s), align="center"),
    CheckCol("is_primitive", "character.hecke", "Primitive"),
    CheckCol("is_real", "character.hecke", "Real"),
])


class HeckeSearchArray(SearchArray):
    noun = "character orbit"
    plural_noun = "character orbits"
    sorts = [("", "modulus", ["field_label", "modulus_norm", "modulus_label", "orbit_index"]),
             ("order", "order", ["order", "field_label", "modulus_norm", "modulus_label", "orbit_index"]),
             ("conductor", "conductor", ["conductor_norm", "field_label", "modulus_norm", "modulus_label", "orbit_index"])]
    jump_example = "2.2.5.1-31.1-b"
    jump_egspan = "e.g. 2.2.5.1-31.1-b or 2.2.5.1-45.1"

    def __init__(self):
        field = TextBox(name="field_label", label="Field", knowl="nf",
                        example="2.2.5.1")
        modulus = TextBox(name="modulus_norm", label="Modulus norm",
                          knowl="character.hecke", example="31", example_span="31 or 1-100")
        conductor = TextBox(name="conductor_norm", label="Conductor norm",
                            knowl="character.hecke", example="31", example_span="31 or 1-100")
        order = TextBox(name="order", label="Order", knowl="character.hecke",
                        example="3", example_span="3 or 2-6")
        primitive = YesNoBox(name="is_primitive", label="Primitive", knowl="character.hecke")
        real = YesNoBox(name="is_real", label="Real", knowl="character.hecke")
        signature = TextBox(name="signature", label="Signature", knowl="character.hecke",
                            example="+-", example_span="+- or ++: the sign at each real place, in order")
        count = CountBox()
        self.browse_array = [[field, modulus], [conductor, order], [primitive, real], [signature], [count]]
        self.refine_array = [[field, modulus, conductor, order], [primitive, real, signature]]


def hecke_jump(info):
    label = info.get("jump", "").strip()
    if LABEL_RE.match(label):
        return redirect(url_hecke(label))
    flash_error("%s is not a valid Hecke character label", label)
    return redirect(url_for(".hecke_index"))


@search_wrap(
    table=db[ORBIT_TABLE] if ORBIT_TABLE in db.tablenames else None,
    title="Hecke character search results",
    err_title="Hecke character search input error",
    columns=hecke_columns,
    shortcuts={"jump": hecke_jump},
    bread=lambda: bread([("Search results", " ")]),
    url_for_label=url_hecke,
)
def hecke_search(info, query):
    if info.get("field_label"):
        query["field_label"] = info["field_label"].strip()
    parse_ints(info, query, "modulus_norm")
    parse_ints(info, query, "conductor_norm")
    parse_ints(info, query, "order")
    parse_bool(info, query, "is_primitive")
    parse_bool(info, query, "is_real")
    if info.get("signature"):
        # the signs at the real places, as stored: e.g. +- for [1, -1]
        sig = re.sub(r"[\s,()\[\]]", "", info["signature"])
        if not sig or not set(sig) <= set("+-"):
            flash_error("%s is not a signature; give the sign at each real place, e.g. +-", info["signature"])
            raise SearchParsingError("%s is not a signature" % info["signature"])
        query["signature"] = [1 if c == "+" else -1 for c in sig]


@characters_page.route("/Hecke/")
def hecke_index():
    if request.args:
        info = to_dict(request.args, search_array=HeckeSearchArray())
        return hecke_search(info)
    info = to_dict(request.args, search_array=HeckeSearchArray())
    fields = sorted(groups().distinct("field_label"))
    info["fields"] = [(f, field_knowl(f), url_for(".hecke_index", field_label=f)) for f in fields]
    info["norm_list"] = ["1-20", "21-50", "51-100", "101-500"]
    info["order_list"] = list(range(1, 9))
    return render_template("hecke_navigate.html", info=info, title="Hecke characters",
                           bread=bread(), learnmore=[])


###############################################################################
# Object pages
###############################################################################

@characters_page.route("/Hecke/<field>/<modulus>/")
def hecke_group(field, modulus):
    G = group_from_url(field, modulus)
    orbs = list(orbits().search({"group_label": G["label"]}, sort=["orbit_index"]))
    rows = []
    for o in orbs:
        mems = members(o)
        rows.append({
            "label": o["label"], "url": url_hecke(o["label"]),
            "order": o["order"], "size": o["degree"],
            "conductor": o["conductor_label"], "signature": signature_tex(o["signature"]),
            "primitive": o["is_primitive"],
            "gens": [zeta_tex(a, o["order"]) for a in mems[0][2]],
        })
    cyc = G["cyc"]
    structure = r"\(%s\)" % (r" \times ".join(r"C_{%s}" % c for c in cyc) if cyc else "C_1")
    properties = [("Label", G["label"]),
                  ("Field", field_pretty(G["field_label"])),
                  ("Modulus", modulus_tex(G)),
                  ("Structure", structure),
                  ("Order", str(G["num_chars"])),
                  ("Orbits", str(G["num_orbits"]))]
    info = {"G": G, "rows": rows, "structure": structure,
            "field": field_knowl(G["field_label"]), "modulus": modulus_tex(G),
            "gens": list(zip(G["gens"], G["gen_orders"]))}
    return render_template("hecke_group.html", info=info, title="Ray class group %s" % G["label"],
                           properties=properties,
                           friends=[("Number field %s" % field, url_for("number_fields.by_label", label=field))]
                           + hmf_friends(field, modulus),
                           bread=bread([(field, url_for(".hecke_index", field_label=field)),
                                        (modulus, " ")]),
                           learnmore=[])


def hmf_friends(field, modulus, orbit_label=None):
    """Links to the Hilbert modular form spaces of level the modulus, with this character
    orbit if one is given; empty when there are none (F not totally real, or no data)."""
    if HMF_SPACE_TABLE not in db.tablenames:
        return []
    spaces = db[HMF_SPACE_TABLE]
    query = {"field_label": field, "level_label": modulus}
    if orbit_label is not None:
        query["char_orbit_label"] = orbit_label
    if not spaces.exists(query):
        return []
    if orbit_label is None:
        return [("Hilbert modular forms of level %s" % modulus,
                 url_for("hmf.hmf_level", field=field, level=modulus))]
    return [("Hilbert modular forms with this character",
             url_for("hmf.hmf_spaces_index", char_orbit_label=orbit_label, is_cuspidal="any"))]


def orbit_properties(o):
    return [("Label", o["label"]),
            ("Field", field_pretty(o["field_label"])),
            ("Modulus", o["modulus_label"]),
            ("Conductor", o["conductor_label"]),
            ("Order", str(o["order"])),
            ("Orbit size", str(o["degree"])),
            ("Signature", r"\(%s\)" % signature_tex(o["signature"])),
            ("Primitive", "yes" if o["is_primitive"] else "no"),
            ("Real", "yes" if o["is_real"] else "no")]


@characters_page.route("/Hecke/<field>/<modulus>/<orbit>")
def hecke_orbit(field, modulus, orbit):
    o = orbit_from_url(field, modulus, orbit)
    G = group_from_url(field, modulus)
    mems = members(o)
    info = {"o": o, "G": G, "rows": value_rows(G, o, mems),
            "primes": G["display_primes"][:NSHOW],
            "field": field_knowl(o["field_label"]), "modulus": modulus_tex(G),
            "primitive_url": url_hecke(o["primitive_orbit_label"]),
            "kernel_field": kernel_field_html(o)}
    return render_template("hecke_orbit.html", info=info, title="Hecke character orbit %s" % o["label"],
                           properties=orbit_properties(o),
                           friends=[("Ray class group %s" % G["label"], url_hecke(G["label"]))]
                           + kernel_friends(o) + hmf_friends(field, modulus, o["label"]),
                           bread=bread([(field, url_for(".hecke_index", field_label=field)),
                                        (modulus, url_hecke(G["label"])), (orbit, " ")]),
                           learnmore=[])


@characters_page.route("/Hecke/<field>/<modulus>/<orbit>/<int:index>")
def hecke_character(field, modulus, orbit, index):
    o = orbit_from_url(field, modulus, orbit)
    G = group_from_url(field, modulus)
    mems = members(o)
    if not 1 <= index <= len(mems):
        abort(404, "The orbit %s has %d characters" % (o["label"], len(mems)))
    k, vals, gvals = mems[index - 1]
    d = o["order"]
    label = "%s.%d" % (o["label"], index)
    # the inverse character: power -k
    inv_k = (-k) % d if d > 1 else 1
    inv_index = [i for i, m in enumerate(mems) if m[0] == inv_k][0] + 1
    # the primitive character inducing this one: the k-th power of the one
    # inducing the first character of the orbit
    po = o if o["is_primitive"] else orbits().lookup(o["primitive_orbit_label"])
    pmems = members(po)
    kp = pmems[int(o["primitive_label"].rsplit(".", 1)[1]) - 1][0]
    pidx = [i for i, m in enumerate(pmems) if m[0] == (kp * k) % d or d == 1][0] + 1
    primitive_label = "%s.%d" % (po["label"], pidx)
    info = {"o": o, "G": G, "label": label,
            "gens": [(p, zeta_tex(a, d)) for p, a in zip(G["gens"], gvals)],
            "primes": [(p, zeta_tex(a, d)) for p, a in zip(G["display_primes"], vals)],
            "field": field_knowl(o["field_label"]), "modulus": modulus_tex(G),
            "conjugate": "%s.%d" % (o["label"], inv_index),
            "conjugate_url": url_hecke("%s.%d" % (o["label"], inv_index)),
            "orbit_url": url_hecke(o["label"]),
            "primitive_label": primitive_label,
            "primitive_url": url_hecke(primitive_label),
            "kernel_field": kernel_field_html(o)}
    properties = [("Label", label)] + orbit_properties(o)[1:]
    return render_template("hecke_character.html", info=info, title="Hecke character %s" % label,
                           properties=properties,
                           friends=[("Galois orbit %s" % o["label"], url_hecke(o["label"])),
                                    ("Ray class group %s" % G["label"], url_hecke(G["label"]))]
                           + kernel_friends(o) + hmf_friends(field, modulus, o["label"]),
                           bread=bread([(field, url_for(".hecke_index", field_label=field)),
                                        (modulus, url_hecke(G["label"])),
                                        (orbit, url_hecke(o["label"])), (str(index), " ")]),
                           learnmore=[])
