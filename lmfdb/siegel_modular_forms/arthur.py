# -*- coding: utf-8 -*-
r"""
Siegel modular forms of degree n > 2 (level 1, scalar weight k: Ikeda and Miyawaki lifts).

Pure functions, without database access: the weight and motivic weight of a degree, and the
spin and standard L-functions of a form as products of L-functions of classical newforms, read
off from its Arthur parameter (smf_newforms.arthur_parameter).

The Arthur parameter of a form of degree n and level 1 is a formal sum of pieces pi[d] whose
standard representations add up to the 2n+1 dimensional representation of the dual group
SO(2n+1).  It is stored as a list of pairs [name, d], d the dimension of the representation of
the Arthur SL(2), name one of

  * '1'                 the trivial representation (dimension 1, d odd),
  * 'N.k.a.x'           a classical newform f of weight k (dimension 2, d even),
  * 'sym2:N.k.a.x'      the symmetric square (adjoint) of a classical newform g (dimension 3, d odd).

For instance the Ikeda lift of degree 4 and weight 12 of f = 1.20.a.a has parameter
[['1.20.a.a', 4], ['1', 1]], and the Miyawaki lift of degree 3 and weight 12 of (f, g) =
(1.20.a.a, 1.12.a.a) has parameter [['1.20.a.a', 2], ['sym2:1.12.a.a', 1]].

In the arithmetic normalization (the default, as on the pages of degree 2) the spin L-function of
a form of degree n and weight k has degree 2^n and motivic weight w = nk - n(n+1)/2, the standard
L-function degree 2n+1 and motivic weight 2w; in the analytic normalization both are centered at
s = 1/2.  A classical newform f of weight k has
L(f, s) of motivic weight k - 1, and L(Sym^a f, s) of motivic weight a(k-1).
"""
from collections import Counter
from itertools import product

TRIVIAL = '1'
SYM2_PREFIX = 'sym2:'


def degree_of_label(label):
    """The degree n of a Siegel modular form or space label n.F.N.k...."""
    return int(label.split('.')[0])


def is_scalar_degree(degree):
    """Whether the weights of the stored forms of this degree are scalar (only k): degree > 2
    (None: degree 2)"""
    return degree is not None and int(degree) > 2


def weight_display(weight, degree=2):
    """The weight as shown on the pages: (k,j) in degree 2, k in degree > 2 (stored as [k, 0])"""
    weight = list(weight)
    if is_scalar_degree(degree):
        return str(weight[0])
    return '(' + ', '.join(str(w) for w in weight) + ')'


def motivic_weight(degree, weight):
    """The motivic weight of the spin L-function of a form of weight (k, j) (degree 2) or k
    (stored as [k, 0], any degree n): 2k+j-3 in degree 2, nk - n(n+1)/2 in degree n."""
    n = int(degree)
    k = int(weight[0])
    j = int(weight[1]) if len(weight) > 1 else 0
    if n == 2:
        return 2 * k + j - 3
    if j:
        raise ValueError("Only scalar weights are supported in degree %s" % n)
    return n * k - n * (n + 1) // 2


def parse_piece(name):
    """('trivial', None), ('f', label) or ('sym2', label) for a name of an Arthur parameter piece"""
    name = str(name).strip()
    if name in (TRIVIAL, '', 'None'):
        return ('trivial', None)
    if name.lower().startswith(SYM2_PREFIX):
        return ('sym2', name[len(SYM2_PREFIX):])
    if len(name.split('.')) != 4:
        raise ValueError("Invalid Arthur parameter piece %s" % name)
    return ('f', name)


def cmf_weight(label):
    """The weight k of the classical newform N.k.a.x"""
    return int(label.split('.')[1])


def parse_arthur_parameter(param, degree=None):
    """
    The Arthur parameter as a list of (kind, label, d), kind in 'trivial', 'f', 'sym2'.
    Checks that the pieces are orthogonal and of total dimension 2n+1 when the degree n is given.
    """
    pieces = []
    for item in param:
        name, d = item[0], int(item[1])
        kind, label = parse_piece(name)
        if d < 1:
            raise ValueError("Invalid SL(2) dimension %s" % d)
        # orthogonal pieces: an odd dimensional orthogonal piece times SL(2) of odd dimension,
        # or a symplectic one (f) times SL(2) of even dimension
        if (kind == 'f') != (d % 2 == 0):
            raise ValueError("The piece %s[%s] is not orthogonal" % (name, d))
        pieces.append((kind, label, d))
    if degree is not None:
        dim = sum({'trivial': 1, 'f': 2, 'sym2': 3}[kind] * d for kind, _, d in pieces)
        if dim != 2 * int(degree) + 1:
            raise ValueError("The Arthur parameter has dimension %s, not %s" % (dim, 2 * int(degree) + 1))
    return pieces


def _forms(pieces):
    """The distinct classical newforms in the pieces, in order of appearance"""
    forms = []
    for kind, label, _ in pieces:
        if label is not None and label not in forms:
            forms.append(label)
    return forms


def _standard_weights(pieces, forms):
    """The weights of the standard representation restricted to prod_h SL(2)_h x SL(2)_Arthur, as
    vectors (exponent of the Satake parameter of each form h, exponent of the Arthur parameter)"""
    r = len(forms)
    weights = []
    for kind, label, d in pieces:
        for i in range(d):
            t = d - 1 - 2 * i
            if kind == 'trivial':
                weights.append((0,) * r + (t,))
            else:
                c = forms.index(label)
                for e in ((1, -1) if kind == 'f' else (2, 0, -2)):
                    v = [0] * r
                    v[c] = e
                    weights.append(tuple(v) + (t,))
    return weights


def _decompose(weights):
    """The irreducible representations (highest weights) of a product of copies of SL(2) whose
    weights (vectors of integers) are the multiset weights"""
    left = Counter(weights)
    highest = []
    while sum(left.values()):
        lam = max((w for w, m in left.items() if m > 0 and all(x >= 0 for x in w)),
                  key=lambda w: (sum(w), w))
        highest.append(lam)
        for w in product(*[range(-a, a + 1, 2) for a in lam]):
            if left[w] <= 0:
                raise ValueError("The weights are not those of a representation")
            left[w] -= 1
    return highest


def _spin_weights(pieces, forms):
    """The weights of the spin representation of Spin(2n+1) restricted along the parameter"""
    std = _standard_weights(pieces, forms)
    zero = (0,) * (len(forms) + 1)
    std.remove(zero)
    # pair the weights x, -x: the positive halves x_1, ..., x_n
    rest = Counter(std)
    halves = []
    for w in sorted(std, reverse=True):
        if rest[w] <= 0:
            continue
        neg = tuple(-x for x in w)
        if w == zero:
            # the zero weights come in pairs (x, -x) with x = 0
            if rest[w] < 2:
                raise ValueError("Unpaired zero weight")
            rest[w] -= 2
        else:
            if rest[neg] <= 0:
                raise ValueError("Unpaired weight %s" % (w,))
            rest[w] -= 1
            rest[neg] -= 1
        halves.append(w)
    spin = []
    for signs in product((1, -1), repeat=len(halves)):
        s = [sum(e * w[c] for e, w in zip(signs, halves)) for c in range(len(zero))]
        if any(x % 2 for x in s):
            raise ValueError("The spin representation does not factor through the parameter")
        spin.append(tuple(x // 2 for x in s))
    return spin


def l_factors(param, degree, weight, which='spin', normalization='arithmetic'):
    """
    The L-function of the form as a product: a list of (sym, shift), one for each factor
    L(sym, s + shift), where sym is a tuple of pairs (label, a) meaning the tensor product of the
    Sym^a of the classical newforms, () for the Riemann zeta function.  which is 'spin' or 'std'.

    normalization 'arithmetic' (as on the pages of degree 2): the spin L-function has motivic
    weight w = nk - n(n+1)/2, the standard L-function motivic weight 2w (in degree 2 it is
    Lambda^2 of the spin L-function without the similitude), i.e. it is the analytic one at s - w;
    the factors are the arithmetic L-functions, the shifts integers.
    normalization 'analytic': both are centered at s = 1/2, the factors are the analytic
    L-functions (centered at s = 1/2), the shifts b/2 - i half-integers (Fractions).
    """
    from fractions import Fraction
    n = int(degree)
    pieces = parse_arthur_parameter(param, n)
    forms = _forms(pieces)
    w = motivic_weight(n, weight)
    if which == 'spin':
        weights = _spin_weights(pieces, forms)
        w_L = w
    elif which == 'std':
        weights = _standard_weights(pieces, forms)
        w_L = 2 * w
    else:
        raise ValueError("which must be 'spin' or 'std'")
    if normalization not in ('arithmetic', 'analytic'):
        raise ValueError("normalization must be 'arithmetic' or 'analytic'")
    factors = []
    for lam in _decompose(weights):
        sym = tuple((forms[c], a) for c, a in enumerate(lam[:-1]) if a)
        b = lam[-1]
        w_pi = sum(a * (cmf_weight(h) - 1) for h, a in sym)
        for i in range(b + 1):
            if normalization == 'analytic':
                # the Arthur SL(2) gives L^an(pi, s + b/2 - i)
                shift = Fraction(b, 2) - i
                factors.append((sym, int(shift) if shift.denominator == 1 else shift))
                continue
            # L^an(pi, s) = L(pi, s + w_pi/2) and L(F, s) = L^an(F, s - w_L/2)
            if (w_pi - w_L + b) % 2:
                raise ValueError("Half-integral shift")
            factors.append((sym, (w_pi - w_L + b) // 2 - i))
    # zeta first, then by the symmetric powers, then by decreasing shift
    factors.sort(key=lambda f: (len(f[0]), f[0], -f[1]))
    return factors


def l_degree(sym):
    """The degree of L(sym, s)"""
    d = 1
    for _, a in sym:
        d *= a + 1
    return d


def _shift_tex(shift):
    if shift == 0:
        return 's'
    a = abs(shift)
    t = str(a) if getattr(a, 'denominator', 1) == 1 else r'\tfrac{%s}{%s}' % (a.numerator, a.denominator)
    return ('s + %s' if shift > 0 else 's - %s') % t


def l_factor_tex(sym, shift, names=None):
    """TeX of L(sym, s + shift); names maps a label to its name in the formula (default the label)"""
    if not sym:
        return r'\zeta(%s)' % _shift_tex(shift)
    names = names or {}
    parts = []
    for h, a in sym:
        nm = names.get(h, r'\mathrm{%s}' % h)
        parts.append(nm if a == 1 else r'\mathrm{Sym}^{%d} %s' % (a, nm))
    return r'L(%s, %s)' % (r' \otimes '.join(parts), _shift_tex(shift))


def l_product_tex(param, degree, weight, which='spin', names=None, normalization='arithmetic'):
    """TeX of the product of the L-functions of l_factors"""
    return r'\,'.join(l_factor_tex(sym, shift, names) for sym, shift in l_factors(param, degree, weight, which, normalization))


def arthur_parameter_tex(param, names=None):
    r"""TeX of the parameter as a sum f[4] \oplus 1 ..."""
    names = names or {}
    out = []
    for kind, label, d in parse_arthur_parameter(param):
        if kind == 'trivial':
            nm = r'\mathbf{1}'
        else:
            nm = names.get(label, r'\mathrm{%s}' % label)
            if kind == 'sym2':
                nm = r'\mathrm{Sym}^2 %s' % nm
        out.append(nm if d == 1 else r'%s[%d]' % (nm, d))
    return r' \oplus '.join(out)


def classical_labels(param):
    """The labels of the classical newforms in the parameter, in order of appearance"""
    return _forms(parse_arthur_parameter(param))


def sym_power_ap(ap, k, p, a):
    """The coefficient of p^(-s) in L(Sym^a f, s) for a classical newform f of weight k with
    eigenvalue ap at p: the complete symmetric polynomial h_a of the roots of T^2 - ap T + p^(k-1)"""
    h0, h1 = 1, ap
    if a == 0:
        return h0
    for _ in range(a - 1):
        h0, h1 = h1, ap * h1 - p**(k - 1) * h0
    return h1


def l_coefficient_p(param, degree, weight, p, cmf_ap, which='spin'):
    """
    The coefficient of p^(-s) of the L-function of l_factors, a prime p, from the eigenvalues
    cmf_ap[label] at p of the classical newforms (exact numbers: integers, or elements of a common
    number field).  For the spin L-function it is the eigenvalue lambda_p of T(p).
    """
    from fractions import Fraction
    total = 0
    for sym, shift in l_factors(param, degree, weight, which, 'arithmetic'):
        c = 1
        for h, a in sym:
            c *= sym_power_ap(cmf_ap[h], cmf_weight(h), p, a)
        # L(pi, s + shift) has p^(-s) coefficient a_p(pi) p^(-shift)
        total += c * (p**(-shift) if shift <= 0 else Fraction(1, p**shift))
    return total
