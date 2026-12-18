import re
from flask import url_for
from urllib.parse import urlencode
from markupsafe import escape
from sage.all import (
    Factorization,
    Integer,
    latex,
    ZZ,
    QQ,
    factor,
    PolynomialRing,
    TermOrder,
    matrix
)
from . import coeff_to_poly
################################################################################
#  latex/math rendering utilities
################################################################################


def raw_typeset(raw, typeset='', extra='', compressed=False):
    r"""
    Return a span with typeset material which will toggle to raw material
    when an icon is clicked on.

    The raw version can be a string, or a sage object which will stringify
    properly.

    If the typeset version can be gotten by just applying latex to the raw
    version, the typeset version can be omitted.

    If there is a string to appear between the toggled text and the icon,
    it can be given in the argument extra

    If one of these appear on a page, then the icon to toggle all of them
    on the page will appear in the upper right corner of the body of the
    page.
    """
    if not typeset:
        typeset = r'\({}\)'.format(latex(raw))

    typeset = f'<span class="tset-container">{typeset}</span>'
    # clean white space
    raw = re.sub(r'\s+', ' ', str(raw).strip())
    raw = f'<textarea readonly rows="1" cols="{len(raw)}" class="raw-container">{raw}</textarea>'

    # the doublesclick behavior is set on load in javascript
    out = f"""
<span class="raw-tset-container tset {"compressed" if compressed else ""}">
    {typeset}
    {raw}
    {extra}
    <span class="raw-tset-copy-btn" onclick="copyrawcontainer(this)">
        <img alt="Copy content"
        class="tset-icon">
    </span>
    <span class="raw-tset-toggle" onclick="iconrawtset(this)">
        <img alt="Toggle raw display"
        class="tset-icon">
    </span>
</span>"""
    return out

def display_knowl(kid, title=None, kwargs={}, strong=False):
    """
    Allows for the construction of knowls from python code
    (to be displayed using the ``safe`` flag in jinja);
    the only difference with the KNOWL macro is that
    there will be no edit link for authenticated users.
    """
    from lmfdb.knowledge.knowl import knowl_title
    from flask_login import current_user
    from lmfdb.users.pwdmanager import userdb
    ktitle = knowl_title(kid)
    if ktitle is None:
        # Knowl not found
        if current_user.is_authenticated and userdb.can_read_write_userdb():
            if title is None:
                return f"""<span class="knowl knowl-error">'{kid}'<a href="{ url_for('knowledge.edit', ID=kid) }">Create it</a>. </span>"""
            else:
                if strong:
                    title = f"<strong>{title}</strong>"
                return f"""<a href="{ url_for('knowledge.edit', ID=kid) }"><span class="knowl knowl-error">{title}</span></a>"""
        elif title is None:
            return f"""<span class="knowl knowl-error">'{kid}'</span>"""
        else:
            return title
    else:
        if title is None:
            if len(ktitle) == 0:
                title = kid
            else:
                title = ktitle
        if len(title) > 0:
            if strong:
                title = f"<strong>{title}</strong>"
            return '<a title="{0} [{1}]" knowl="{1}" kwargs="{2}">{3}</a>'.format(ktitle, kid, urlencode(kwargs), title)
        else:
            return ''

def web_latex(x, enclose=True):
    r"""
    Convert input to latex string unless it's a string or unicode. The key word
    argument `enclose` indicates whether to surround the string with
    `\(` and `\)` to tag it as an equation in html.

    Note:
    if input is a factored ideal, use web_latex_ideal_fact instead.

    Example:
    >>> x = var('x')
    >>> web_latex(x**23 + 2*x + 1)
    '\\( x^{23} + 2 \\, x + 1 \\)'
    """
    if isinstance(x, str):
        return x
    return rf"\( {latex(x)} \)" if enclose else f" {latex(x)} "


def compress_int(n, cutoff=15, sides=2, negative_space=True):
    res = str(n)
    minus_width = 1 if '-' in res else 0
    if len(res) > cutoff+minus_width:
        if negative_space:
            short = res[:sides + minus_width] + r'\!\cdots\!' + res[-sides:]
        else:
            short = res[:sides + minus_width] + r'\cdots ' + res[-sides:]
        return short, True
    else:
        return res, False

def compress_expression(expression, cutoff=15, sides=2):
    r"""
    Takes a string and any numbers (consecutive digits) longer than
    cutoff gets replaced
    """
    return re.sub(r'\d+', lambda a: compress_int(str(a.group()),cutoff, sides)[0], expression)

def bigint_knowl(n, cutoff=20, max_width=70, sides=2):
    short, shortened = compress_int(n, cutoff=cutoff, sides=sides)
    if shortened:
        lng = r"<div style='word-break: break-all'>%s</div>" % n
        return r'<a title="[bigint]" knowl="dynamic_show" kwargs="%s">\(%s\)</a>' % (lng, short)
    else:
        return r'\(%s\)' % n

def too_big(L, threshold):
    r"""
    INPUT:

    - ``L`` -- nested lists of integers
    - ``threshold`` -- an integer

    OUTPUT:

    Whether any integer in ``L`` is at least ``threshold``
    """
    if isinstance(L, (list, tuple)):
        return any(too_big(x, threshold) for x in L)
    return L >= threshold

def make_bigint(s, cutoff=20, max_width=70):
    r"""
    INPUT:

    - ``s`` -- A string, the latex representation of an integer or polynomial.
      It should include outer \( and \).
    - ``cutoff`` -- an integer

    OUTPUT:

    The string ``s`` with integers at least 10^cutoff replaced by bigint_knowls.
    """
    Zmatcher = re.compile(r'([0-9]{%s,})' % (cutoff + 1))

    def knowl_replacer(M):
        a = bigint_knowl(int(M.group(1)), cutoff, max_width=max_width)
        if a[0:2] == r'<a':
            return r'\)' + a + r'\('
        else:
            return a
    return Zmatcher.sub(knowl_replacer, s)


def bigpoly_knowl(f, nterms_cutoff=8, bigint_cutoff=12, var='x'):
    lng = web_latex(coeff_to_poly(f, var))
    if bigint_cutoff:
        lng = make_bigint(lng, bigint_cutoff, max_width=70)
    if len([c for c in f if c != 0]) > nterms_cutoff:
        short = "%s^{%s}" % (latex(coeff_to_poly([0,1], var)), len(f) - 1)
        i = len(f) - 2
        while i >= 0 and f[i] == 0:
            i -= 1
        if i >= 0: # nonzero terms
            if f[i] > 0:
                short += r" + \cdots"
            else:
                short += r" - \cdots"
#        return r'<a title="[poly]" knowl="dynamic_show" kwargs="%s">\(%s\)</a>'%(lng, short)
        return r'<a title=&quot;[poly]&quot; knowl=&quot;dynamic_show&quot; kwargs=&quot;%s&quot;>\(%s\)</a>' % (lng,short)
    else:
        return lng

def factor_base_factorization_latex(fbf, cutoff=0):
    """
    cutoff is the threshold for compressing large integers
    cutoff = 0 means we do not compress them
    """
    if len(fbf) == 0:
        return '1'
    ans = ''
    sign = 1
    for p, e in fbf:
        pdisp = str(p)
        if cutoff:
            pdisp = compress_int(p, cutoff)[0]
        if p == -1:
            if (e % 2) == 1:
                sign *= -1
        elif e == 1:
            ans += r'\cdot %s' % pdisp
        elif e != 0:
            ans += r'\cdot %s^{%d}' % (pdisp, e)
    # get rid of the initial '\cdot '
    ans = ans[6:]
    return '- ' + ans if sign == -1 else ans

def pos_int_and_factor(n, factor_base=None):
    """
    Display a positive integer in both decimal and factored for (just
    decimal if n=1 or n is prime).
    Also accounts for the possibility that n needs a bigint knowl
    factor_base is a list of primes containing all primes dividing n
    (but need not equal that list of primes exactly)
    """
    if n == 1:
        return "$1$"
    n = ZZ(n)
    if factor_base:
        factors = [(p, ZZ(n).valuation(p)) for p in factor_base]
        factors = [(z[0], z[1]) for z in factors if z[1] > 0]

        def power_prime(p, exponent):
            if exponent == 1:
                return " " + str(p) + " "
            else:
                return " " + str(p) + "^{" + str(exponent) + "}"
        latexfactors = r" \cdot ".join(power_prime(p, val) for p, val in factors)
    else:
        factors = n.factor()
        latexfactors = latex(factors)
    if len(factors) == 1 and factors[0][1] == 1:
        return bigint_knowl(n, sides=3)
    else:
        return bigint_knowl(n, sides=3) + rf"\(\medspace =  {latexfactors} \)"


def polyquo_knowl(f, disc=None, unit=1, cutoff=None):
    quo = "x^{%s}" % (len(f) - 1)
    i = len(f) - 2
    while i >= 0 and f[i] == 0:
        i -= 1
    if i >= 0: # nonzero terms
        if f[i] > 0:
            quo += r" + \cdots"
        else:
            quo += r" - \cdots"
    short = r'\mathbb{Q}[x]/(%s)' % (quo)
    long = r'Defining polynomial: %s' % escape(raw_typeset_poly(f))
    if disc is not None:
        if isinstance(disc, list):
            long += '\n<br>\nDiscriminant: \\(%s\\)' % (factor_base_factorization_latex(disc))
        else:
            long += '\n<br>\nDiscriminant: \\(%s\\)' % (Factorization(disc, unit=unit)._latex_())
    return r'<a title="[poly]" knowl="dynamic_show" kwargs="%s">\(%s\)</a>' % (long, short)


def web_latex_factored_integer(x, enclose=True, equals=False):
    r"""
    Given any x that can be converted to a ZZ, creates latex string representing x in factored form
    Returns 0 for 0, replaces -1\cdot with -.

    If equals=true returns latex string for x = factorization but omits "= factorization" if abs(x)=0,1,prime
    """
    x = ZZ(x)
    if abs(x) in [0,1] or abs(x).is_prime():
        return web_latex(x, enclose=enclose)
    if equals:
        s = web_latex(factor(x), enclose=False).replace(r"-1 \cdot","-")
        s = " %s = %s " % (x, s)
    else:
        s = web_latex(factor(x), enclose=False).replace(r"-1 \cdot","-")
    return r"\( %s \)" % s if enclose else s

def web_latex_ideal_fact(x, enclose=True):
    r"""
    Convert input factored ideal to latex string.  The key word argument
    `enclose` indicates whether to surround the string with `\(` and
    `\)` to tag it as an equation in html.

    sage puts many parentheses around latex representations of factored ideals.
    This function removes excessive parentheses.

    Example:
    >>> x = var('x')
    >>> K = NumberField(x**2 - 5, 'a')
    >>> a = K.gen()
    >>> I = K.ideal(2/(5+a)).factor()
    >>> print(latex(I))
    (\left(-a\right))^{-1}
    >>> web_latex_ideal_fact(I)
    '\\( \\left(-a\\right)^{-1} \\)'
    """
    y = web_latex(x, enclose=enclose)
    y = y.replace(r"(\left(", r"\left(")
    y = y.replace(r"\right))", r"\right)")
    return y


def web_latex_split_on(x, on=['+', '-']):
    r"""
    Convert input into a latex string. A different latex surround `\(` `\)` is
    used, with splits occurring at `on` (+ - by default).

    Example:
    >>> x = var('x')
    >>> web_latex_split_on(x**2 + 1)
    '\\( x^{2} \\) + \\(  1 \\)'
    """
    if isinstance(x, str):
        return x
    else:
        A = rf"\( {latex(x)} \)"
        for s in on:
            A = A.replace(s, r'\) ' + s + r' \( ')
    return A


# web_latex_split_on was not splitting polynomials, so we make an expanded version
def web_latex_split_on_pm(x):
    r"""
    Convert input into a latex string, with specific handling of expressions
    including `+` and `-`.

    Example:
    >>> x = var('x')
    >>> web_latex_split_on_pm(x**2 + 1)
    '\\(x^{2} \\) \\(\\mathstrut +\\mathstrut  1 \\)'
    """
    on = ['+', '-']
    try:
        A = r"\(" + x + r"\)"  # assume we are given LaTeX to split on
    except Exception:
        A = r"\( %s \)" % latex(x)

       # need a more clever split_on_pm that inserts left and right properly
    A = A.replace(r"\left", "")
    A = A.replace(r"\right", "")
    for s in on:
        # A = A.replace(s, r'\) ' + s + r' \( ')
        # A = A.replace(s, r'\) ' + r' \( \mathstrut ' + s )
        A = A.replace(s, r'\)' + r' \(\mathstrut ' + s + r'\mathstrut ')
    # the above will be re-done using a more sophisticated method involving
    # regular expressions.  Below fixes bad spacing when the current approach
    # encounters terms like (-3+x)
    for s in on:
        A = A.replace(r'(\) \(\mathstrut ' + s, '(' + s)
    A = A.replace(r'( {}', r'(')
    A = A.replace(r'(\) \(', r'(')
    A = A.replace(r'\(+', r'\(\mathstrut+')
    A = A.replace(r'\(-', r'\(\mathstrut-')
    A = A.replace(r'(  ', r'(')
    A = A.replace(r'( ', r'(')

    return A
    # return web_latex_split_on(x)

def web_latex_split_on_re(x, r='(q[^+-]*[+-])'):
    r"""
    Convert input into a latex string, with splits into separate latex strings
    occurring on given regex `r`.
    CAUTION: this gives a different result than web_latex_split_on_pm

    Example:
    >>> x = var('x')
    >>> web_latex_split_on_re(x**2 + 1)
    '\\(x^{2} \\) \\(\\mathstrut+  1 \\)'
    """

    def insert_latex(s):
        return s.group(1) + r'\) \('

    if isinstance(x, str):
        return x
    else:
        A = r"\( %s \)" % latex(x)
        c = re.compile(r)
        A = A.replace(r'+', r'\) \( {}+ ')
        A = A.replace(r'-', r'\) \( {}- ')
#        A = A.replace('\left(','\left( {}\\right.') # parentheses needs to be balanced
#        A = A.replace('\\right)','\left.\\right)')
        A = A.replace(r'\left(',r'\bigl(')
        A = A.replace(r'\right)',r'\bigr)')
        A = c.sub(insert_latex, A)

    # the above will be re-done using a more sophisticated method involving
    # regular expressions.  Below fixes bad spacing when the current approach
    # encounters terms like (-3+x)
    A = A.replace(r'( {}', r'(')
    A = A.replace(r'(\) \(', r'(')
    A = A.replace(r'\(+', r'\(\mathstrut+')
    A = A.replace(r'\(-', r'\(\mathstrut-')
    A = A.replace(r'(  ', r'(')
    A = A.replace(r'( ', r'(')
    A = A.replace(r'+\) \(O', r'+O')
    return A

def compress_multipolynomial(poly, threshold=100, decreasing=True):
    R = poly.parent().base_ring()
    assert R is ZZ
    if poly == 0:
        return '0'
    plus = r" + "
    minus = r" - "
    cdots = r" + \cdots "

    monomials = sorted(poly.monomials())
    if decreasing:
        monomials.reverse()
    coefficients = [poly.monomial_coefficient(m) for m in monomials]
    # figure out how much space the first and last coefficient take

    last_coeff = coefficients[-1]
    last_monomial = monomials[-1]
    # tsetend is the typeset code coming from the last term
    tsetend = plus if last_coeff > 0 else minus
    if abs(last_coeff) != 1 or last_monomial == 1:
        short, shortened = compress_int(abs(last_coeff))
        tsetend += short
    monomial_length = 0
    if last_monomial != 1:
        monomial = latex(last_monomial)
        tsetend += monomial
        monomial_length += len(monomial)

    tset = ""
    for c, m in zip(coefficients[:-1], monomials[:-1]):
        #if tset and len(tset) + len(tsetend) - monomial_length > threshold:
        if tset and len(tset) + len(tsetend) > threshold:

            tset += cdots
            break

        short, shortened = compress_int(abs(c))
        if shortened and tset:
            tset += cdots
            break

        if c > 0:
            if tset: # don't need the + for the leading coefficient
                tset += plus
        elif c < 0:
            tset += minus
        else:
            continue

        if abs(c) != 1:
            tset += compress_int(abs(c))[0] + " "

        if m == 1:
            monomial = "1" if abs(c) == 1 else ""
        else:
            monomial = latex(m)

        monomial_length += len(monomial)
        tset += monomial

    tset += tsetend
    if tset.startswith(plus): # single monomial polynomials
        tset = tset[len(plus):]
    return tset

def compress_polynomial(poly, threshold, decreasing=True):
    return compress_multipolynomial(poly, threshold, decreasing=decreasing)

def raw_typeset_int(n, cutoff=80, sides=3, extra=''):
    """
    Raw/typeset for integers with configurable parameters
    """
    compv, compb = compress_int(n, cutoff=cutoff, sides=sides)
    return raw_typeset(n, rf'\({compv}\)', extra=extra, compressed=compb)

def raw_typeset_poly(coeffs,
                     denominator=1,
                     var='x',
                     superscript=True,
                     compress_threshold=100,
                     decreasing=True,
                     final_rawvar=None,
                     **kwargs):
    """
    Generate a raw_typeset string a given integral polynomial, or a linear combination
    (using subscripts instead of exponents).  In either case, the constant term is printed
    without a variable.
    It compresses the typeset latex if raw string is too  long.

    INPUT:

    - ``coeffs`` -- a list of integers
    - ``denominator`` -- a integer
    - ``var`` -- a variable name, we count on sage to properly convert it to latex
    - ``superscript`` -- whether to use superscripts (as opposed to subscripts)
    - ``compress_threshold`` -- the number of characters by which we would need to reduce the output of the typeset"""
    if denominator == 1:
        denominatorraw = denominatortset = ""
    else:
        denominatortset = denominatorraw = f"/ {denominator}"

    R = PolynomialRing(ZZ, var)
    tset_var = latex(R.gen())
    raw_var = var
    poly = R(coeffs)
    if poly == 0:
        return r"\(0\)"
    raw = str(poly)

    # figure out if we will compress the polynomial
    compress_poly = len(raw) + len(denominatorraw) > compress_threshold
    if compress_poly:
        denominatortset = f"/ {compress_int(denominator)[0]}"

    if compress_poly:
        tset = compress_polynomial(
            poly,
            compress_threshold - len(denominatortset),
            decreasing)
    else:
        if decreasing:
            tset = latex(poly)
        else:
            # to lazy to reverse it by hand
            Rfake = PolynomialRing(ZZ, [f'{raw_var}fake', raw_var], order=TermOrder('M(0,-1,0,-1)'))
            polytoprint = Rfake({(0, i): c for i, c in enumerate(poly)})
            tset = latex(polytoprint)

    if not superscript:
        raw = raw.replace('^', '').replace(raw_var + " ", raw_var + "1 ")
        tset = tset.replace('^', '_').replace(tset_var + " ", tset_var + "_1 ")
        # in case the last replace doesn't trigger because is at the end
        if raw.endswith(raw_var):
            raw += "1"
        if tset.endswith(tset_var):
            tset += "_1"

    if denominator != 1:
        tset = f"( {tset} ) {denominatortset}"
        raw = f"({raw}) {denominatorraw}"

    if final_rawvar:
        raw = raw.replace(var, final_rawvar)

    return raw_typeset(raw, rf'\( {tset} \)', compressed=r'\cdots' in tset, **kwargs)

def raw_typeset_poly_factor(factors, # list of pairs (f,e)
                            compress_threshold=20, # this is per factor
                            total_threshold=80, # this is the total length
                            decreasing=True,
                            **kwargs):
    if len(factors) == 0:
        return r"\( 1 \)"
    if len(factors) == 1 and factors[0][1] == 1:
        coeffs = factors[0][0].list()
        var = str(factors[0][0].parent().gen())
        return raw_typeset_poly(
            coeffs,
            var=var,
            compress_threshold=compress_threshold,
            decreasing=decreasing,
            **kwargs)
    raw = []
    tset = []
    total = 0
    for f, e in factors:
        if e == 0:
            continue
        elif e == 1:
            eraw = etset = ""
        else:
            eraw = f"^{e}"
            etset = f"^{{{e}}}"
        rawf = str(f).replace(" ", "")
        tsetf = compress_polynomial(f, compress_threshold, decreasing)
        if '+' in rawf or '-' in rawf:
            raw.append(f'({rawf}){eraw}')
            tset.append(f'({tsetf}){etset}')
        else:
            raw.append(f'{rawf}{eraw}')
            tset.append(f'{tsetf}{etset}')
        total += len(tset[-1])

    if len(tset) > 2 and total > total_threshold:
        total = len(tset[0]) + len(tset[-1])
        for i, tsetfe in enumerate(tset[1:-1], 1):
            total += len(tsetfe)
            if total > total_threshold:
                break
        tset[i:-1] = [r"\cdots"]
    tset = " ".join(tset)
    raw = "*".join(raw)
    return raw_typeset(raw, rf'\( {tset} \)', compressed=r'\cdots' in tset, **kwargs)

def raw_typeset_matrix(M, # matrix
                       compress_threshold=10, # compression if the number of rows/cols is larger than this
                       keep=5, # if compressed, keep this number of initial rows/cols
                       **kwargs):
    # For now, we don't compress individual entries
    raw = "[[" + "],\n[".join(",".join(str(c) for c in row) for row in M) + "]]"
    if M.nrows() <= compress_threshold and M.ncols() <= compress_threshold:
        return raw_typeset(raw, rf'\( {latex(M)} \)', compressed=False, **kwargs)
    tset = []
    if M.nrows() > compress_threshold:
        rows = list(M)[:keep] + [M[-1]]
    else:
        rows = list(M)
    if M.ncols() > compress_threshold:
        rows = [[str(c) for c in row[:keep]] + [r"\cdots"] + [str(row[-1])] for row in rows]
        ncols = keep + 2
    else:
        rows = [[str(c) for c in row] for row in rows]
        ncols = M.ncols()
    if M.nrows() > compress_threshold:
        if M.ncols() > compress_threshold:
            rows[-1:-1] = [[r"\vdots"] * keep + [r"\ddots", r"\vdots"]]
        else:
            rows[-1:-1] = [[r"\vdots"] * M.ncols()]
    tset = r"\left(\begin{array}{%s}%s\end{array}\right)" % ("r"*ncols, " \\\\\n".join(" & ".join(row) for row in rows))
    return raw_typeset(raw, rf'\( {tset} \)', compressed=True, **kwargs)


def raw_typeset_qexp(coeffs_list,
                     compress_threshold=200,
                     coeff_compress_threshold=30,
                     var=r"\beta",
                     final_rawvar='b',
                     superscript=False,
                     a0_denom=1,
                     **kwargs):
    plus = r" + "
    minus = r" - "

    rawvar = var.lstrip("\\")
    R = PolynomialRing(ZZ, rawvar)

    def rawtset_coeff(i, coeffs, pivot=1):
        poly = R(coeffs)
        if poly == 0:
            return "", ""
        rawq = f" * q^{i}" if i > 1 else " * q" if i == 1 else ""
        tsetq = f" q^{{{i}}}" if i > 1 else " q" if i == 1 else ""
        raw = str(poly)
        if poly in [1, -1] and (i > 0):
            rawq = f"q^{i}" if i > 1 else "q"
            if poly == -1:
                return minus + rawq, minus + tsetq
            elif i > pivot:
                return plus + rawq, plus + tsetq
            else:
                return rawq, tsetq
        else:
            tset = compress_polynomial(
                poly,
                coeff_compress_threshold,
                decreasing=True)
            if (i == 0) and (a0_denom != 1):
                if poly.is_constant() and poly[0] < 0:
                    # a negative rational constant term: -\frac{1}{504}, not \frac{ - 1}{504}
                    tset = compress_polynomial(-poly, coeff_compress_threshold, decreasing=True)
                    tset = f"-\\frac{{{tset}}}{{{a0_denom}}}"
                else:
                    tset = f"\\frac{{{tset}}}{{{a0_denom}}}"
                raw += f"/{a0_denom}"
        if not superscript:
            raw = raw.replace('^', '').replace(rawvar + " ", rawvar + "1 ")
            tset = tset.replace('^', '_').replace(var + " ", var + "_1 ")
            # in case the last replace doesn't trigger because is at the end
            if raw.endswith(rawvar):
                raw += "1"
            if tset.endswith(var):
                tset += "_1"
        if poly.number_of_terms() == 1:
            if i > pivot:
                if raw.startswith('-'):
                    raw = minus + raw[1:]
                else:
                    raw = plus + raw
                    tset = plus + tset
        else:
            tset = f"({tset})"
            raw = f"({raw})"
            if i > pivot:
                raw = plus + raw
                tset = plus + tset
        if i > 0:
            raw += rawq
            tset += tsetq
        return raw, tset

    tset = ''
    raw = ''
    add_to_tset = True
    lastt = None
    # finding the pivot - for new cusp forms this will always be 1,
    # but for Eisenstein series and perhaps other power series, could differ.
    for i, coeffs in enumerate(coeffs_list):
        if not (coeffs is None):
            if (type(coeffs) == list and not all([c == 0 for c in coeffs])) or (type(coeffs) in [int, Integer] and (coeffs != 0)):
                pivot = i
                break
    
    for i, coeffs in enumerate(coeffs_list):
        r, t = rawtset_coeff(i, coeffs, pivot=pivot)
        if t:
            lastt = t
        raw += r
        if add_to_tset:
            tset += t
        if add_to_tset and (len(tset) > compress_threshold):
            add_to_tset = False
            lastt = None
    else:
        if lastt and not add_to_tset:
            tset += r"+ \cdots "
            tset += lastt

    tset += rf'+O(q^{{{len(coeffs_list)}}})'
    raw = raw.lstrip(" ")
    # use final_rawvar
    raw = raw.replace(rawvar, final_rawvar)

    return raw_typeset(raw, rf'\( {tset} \)', compressed=r'\cdots' in tset, **kwargs)

def compress_poly_Q(rawpoly,
                     var='x',
                     compress_threshold=100):
    """
    Generate a raw_typeset string a polynomial over Q
    The typeset compresses each numerator and denominator
    """
    R = PolynomialRing(QQ, var)
    sagepol = R(rawpoly)
    coefflist = sagepol.coefficients(sparse=False)
    d = len(coefflist)

    def frac_string(frac):
        if frac.denominator() == 1:
            return compress_int(frac.numerator())[0]
        return r'\frac{%s}{%s}' % (compress_int(frac.numerator(), negative_space=False)[0], compress_int(frac.denominator(), negative_space=False)[0])

    tset = ''
    for j in range(1, d + 1):
        csign = coefflist[d - j].sign()
        if csign:
            cabs = coefflist[d - j].abs()
            if csign > 0:
                tset += '+'
            else:
                tset += '-'
            if cabs != 1 or d == j:
                tset += frac_string(cabs)
            if d > j:
                if d - j == 1:
                    tset += var
                else:
                    tset += r'%s^{%s}' % (var, d - j)
    return tset[1:]


# copied here from hilbert_modular_forms.hilbert_modular_form as it
# started to cause circular imports:
greek_re = re.compile(r"\b(alpha|beta|gamma|delta|epsilon|zeta|eta|theta|iota|kappa|lambda|mu|nu|xi|omicron|pi|rho|sigma|tau|upsilon|phi|chi|psi|omega)\b")
subscript_re = re.compile(r"([A-Za-z]+)(\d+)")
rat_re = re.compile(r"\b(\d+)/(\d+)\b")
exp_re = re.compile(r"\^(-\d+|\d\d+)\b")
def teXify_pol(pol_str, greek_vars=False, subscript_vars=False):  # TeXify a polynomial (or other string containing polynomials)
    if not isinstance(pol_str, str):
        pol_str = str(pol_str)

    if greek_vars:
        # Add backslashes to greek variables
        pol_str = greek_re.sub(r"\\\g<1>", pol_str)

    if subscript_vars:
        # If digits directly follow letter, make them subscripts
        pol_str = subscript_re.sub(r"\g<1>_{\g<2>}", pol_str)

    # Remove explicit multiplication symbols
    o_str = pol_str.replace('*', ' ')

    # Make a/b into a latex fraction when a and b are numbers
    o_str = rat_re.sub(r"\\frac{\g<1>}{\g<2>}", o_str)

    # Wrap negative and multidigit exponents in braces
    o_str = exp_re.sub(r"^{\g<1>}", o_str)

    return o_str


def to_ordinal(n):
    a = (n % 100) // 10
    if a == 1:
        return '%sth' % n
    b = n % 10
    if b == 1:
        return '%sst' % n
    elif b == 2:
        return '%snd' % n
    elif b == 3:
        return '%srd' % n
    else:
        return '%sth' % n


def add_space_if_positive(texified_pol):
    r"""
    Add a space if texified_pol is positive to match alignment of positive and
    negative coefficients.

    Examples:
    >>> add_space_if_positive('1')
    '\phantom{-}1'
    >>> add_space_if_positive('-1')
    '-1'
    """
    if texified_pol[0] == '-':
        return texified_pol
    return r"\phantom{-}" + texified_pol


def sparse_cyclotomic_to_latex(n, dat):
    r"""
    Take an element of Q(zeta_n) given in the form [[c1,e1],[c2,e2],...]
    and return sum_{j=1}^k cj zeta_n^ej in latex form as it is given
    (converting to sage will rewrite the element in terms of a basis)
    """
    dat.sort(key=lambda p: p[1])
    ans = ''
    z = r'\zeta_{%d}' % n
    for p in dat:
        if p[0] == 0:
            continue
        if p[1] == 0:
            if p[0] == 1 or p[0] == -1:
                zpart = '1'
            else:
                zpart = ''
        elif p[1] == 1:
            zpart = z
        else:
            zpart = z+r'^{'+str(p[1])+'}'
        # Now the coefficient

        if p[0] == 1:
            ans += '+' + zpart
        elif p[0] == -1:
            ans += '-' + zpart
        else:
            ans += '{:+d}'.format(p[0]) + zpart
    ans = ans.lstrip("+")
    if ans == '':
        return '0'
    return ans


def sparse_cyclotomic_to_mathml(n, dat):
    r"""
    Take an element of Q(zeta_n) given in the form [[c1,e1],[c2,e2],...]
    and return sum_{j=1}^k cj zeta_n^ej in mathml form as it is given
    (converting to sage will rewrite the element in terms of a basis)
    """
    dat.sort(key=lambda p: p[1])
    minus = "<mo>&#x02212;</mo>"
    plus = "<mo>&#x0002B;</mo>"
    if n == 4:
        zeta = "<mi>i</mi>"
    elif n < 10: # will be wrapped in <msub> or <msubsup> below
        zeta = f"<mi>&#x003B6;</mi><mn>{n}</mn>"
    else:
        zeta = f"<mi>&#x003B6;</mi><mrow><mn>{n}</mn></mrow>"

    def zetapow(k):
        if k == 0:
            return "<mn>1</mn>"
        elif n == 4:
            # zeta = i has no subscript index, so higher powers (which can occur
            # when the input is not reduced to a basis) are shown as superscripts.
            if k == 1:
                return zeta
            if k < 0:
                return f"<msup>{zeta}<mrow>{minus}<mn>{-k}</mn></mrow></msup>"
            return f"<msup>{zeta}<mn>{k}</mn></msup>"
        if k == 1:
            return f"<msub>{zeta}</msub>"
        if 1 < k < 10:
            return f"<msubsup>{zeta}<mn>{k}</mn></msubsup>"
        if k < 0:
            return f"<msubsup>{zeta}<mrow>{minus}<mn>{-k}</mn></mrow></msubsup>"
        return f"<msubsup>{zeta}<mrow><mn>{k}</mn></mrow></msubsup>"
    ans = ''
    for c, e in dat:
        if c == 0:
            continue
        if e == 0:
            if c == 1 or c == -1:
                zpart = "<mn>1</mn>"
            else:
                zpart = ""
        else:
            zpart = zetapow(e)

        # Now the coefficient
        if c == 1:
            ans += plus + zpart
        elif c == -1:
            ans += minus + zpart
        elif c > 0:
            ans += plus + f"<mn>{c}</mn>" + zpart
        else:
            ans += minus + f"<mn>{-c}</mn>" + zpart
    if ans.startswith(plus):
        ans = ans[len(plus):]
    if not ans:
        ans = "<mn>0</mn>"

    # We omit xmlns="http://www.w3.org/1998/Math/MathML" since rendering seems to work without it, and we have a bunch of math tags
    return f'<math display="inline"><mrow>{ans}</mrow></math>'

def integer_to_mathml(n):
    if n >= 0:
        n = f"<mn>{n}</mn>"
    else:
        n = f"<mo>&#x02212;</mo><mn>{-n}</mn>"
    return f'<math display="inline"><mrow>{n}</mrow></math>'

def dispZmat(mat):
    r""" Display a matrix with integer entries
    """
    s = r'\begin{pmatrix}'
    for row in mat:
        rw = '& '.join(str(z) for z in row)
        s += rw + '\\\\'
    s += r'\end{pmatrix}'
    return s


def dispcyclomat(n, mat):
    s = r'\begin{pmatrix}'
    for row in mat:
        rw = '& '.join(sparse_cyclotomic_to_latex(n, z) for z in row)
        s += rw + '\\\\'
    s += r'\end{pmatrix}'
    return s


def list_to_latex_matrix(li):
    r"""
    Given a list of lists representing a matrix, output a latex representation
    of that matrix as a string.

    Example:
    >>> list_to_latex_matrix([[1,0],[0,1]])
    '\\left(\\begin{array}{rr}1 & 0\\\\0 & 1\\end{array}\\right)'
    """
    dim = len(li[0])
    mm = r"\left(\begin{array}{" + dim * "r" + "}"
    mm += r"\\".join(" & ".join(str(a) for a in row) for row in li)
    mm += r'\end{array}\right)'
    return mm


def dispZmat_from_list(a_list, dim):
    r"""Display a matrix with integer entries from a list
    """
    num_entries = len(a_list)
    assert num_entries == dim ** 2
    output = [a_list[i:i + dim] for i in range(0, dim**2, dim)]
    return matrix(output)
