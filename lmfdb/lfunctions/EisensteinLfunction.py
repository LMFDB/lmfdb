r"""
L-functions of Eisenstein newforms.

The Eisenstein newform `f = E_{\psi,\varphi}` of weight `k` and level
`N = q_\psi q_\varphi`, with `\psi` and `\varphi` primitive and

.. MATH::

    a_n = \sum_{d \mid n} \psi(n/d) \varphi(d) d^{k-1},

has L-function `L(s,f) = L(s,\psi) L(s-k+1,\varphi)`, a product of two
Dirichlet L-functions that are in the database.  So the page of `L(s,f)` is
put together from the two stored Dirichlet L-functions, and nothing about
`L(s,f)` itself is stored.

The one exception is `E_2(z) - N E_2(Nz)` at prime level `N` (`\psi = \varphi = 1`,
`k = 2`), whose L-function is `(1 - N^{1-s}) \zeta(s) \zeta(s-1)`.

With `\Lambda(s,f) = N^{s/2} \Gamma_\mathbb{C}(s) L(s,f)`, the functional
equations of the two Dirichlet L-functions give

.. MATH::

    \Lambda(s, E_{\psi,\varphi}) = \varepsilon \, (q_\varphi/q_\psi)^{(k-1)/2} \,
    \Lambda(k-s, E_{\bar\varphi,\bar\psi}),
    \qquad
    \varepsilon = (-1)^{(k-a-b)/2} \varepsilon_\psi \varepsilon_\varphi,

where `a, b \in \{0,1\}` are the parities of `\psi, \varphi` and
`\varepsilon_\chi` is the root number of `L(s,\chi)`.  The dual series
`E_{\bar\varphi,\bar\psi}` is the image of `f` under the Fricke involution;
it is in the same newspace as `f`, but in general it is not the complex
conjugate of `f`.
"""

import math

from flask import url_for
from sage.all import CDF, QQ, CyclotomicField, Integer, ZZ, divisors, gcd, lcm

from lmfdb import db
from lmfdb.characters.TinyConrey import ConreyCharacter
from lmfdb.utils import display_float, str_to_CBF
from .Lfunctionutilities import lfuncDShtml, styleTheSign

NUM_COEFFS = 30
NUM_ZEROS = 6

CMF_URL = '/ModularForm/GL2/Q/holomorphic/'


class EisensteinLfunctionError(ValueError):
    pass


def _dirichlet_url(q, n):
    return 'Character/Dirichlet/%s/%s' % (q, n)


def _parse_dirichlet_url(url):
    """'Character/Dirichlet/13/4' -> (13, '4')"""
    parts = url.strip('/').split('/')
    if len(parts) != 4 or parts[:2] != ['Character', 'Dirichlet']:
        raise EisensteinLfunctionError('Unexpected character link %s' % url)
    return int(parts[2]), parts[3]


class DirichletFactor():
    r"""
    The Dirichlet character `\chi_q(n,\cdot)`, and its L-function as stored in the database.
    """
    def __init__(self, q, n):
        self.q, self.n = int(q), int(n)
        self.chi = ConreyCharacter(self.q, self.n)
        self.parity = 1 if (self.q > 1 and self.chi.is_odd()) else 0
        Lhash = db.lfunc_instances.lucky({'url': _dirichlet_url(self.q, self.n)}, 'Lhash')
        data = None if Lhash is None else db.lfunc_lfunctions.lucky(
            {'Lhash': Lhash}, ['label', 'root_number', 'positive_zeros', 'conjugate', 'self_dual'])
        if data is None:
            raise EisensteinLfunctionError('The L-function of the Dirichlet character %s.%s is not in the database' % (self.q, self.n))
        self.label = data['label']
        self.root_number = CDF(str_to_CBF(data['root_number']))
        self.positive_zeros = [float(z) for z in data['positive_zeros']]
        if data['self_dual']:
            self.negative_zeros = self.positive_zeros
        else:
            conj = db.lfunc_lfunctions.lucky({'Lhash': data['conjugate']}, 'positive_zeros')
            self.negative_zeros = [] if conj is None else [float(z) for z in conj]

    @property
    def texname(self):
        return r'\chi_{%d}(%d,\cdot)' % (self.q, self.n)

    @property
    def is_trivial(self):
        return self.q == 1

    def lname(self, arg):
        """The TeX name of this L-function at ``arg``, which is zeta for the trivial character."""
        if self.is_trivial:
            return r'\zeta(%s)' % arg
        return r'L(%s,%s)' % (arg, self.texname)

    @property
    def euler_coefficient(self):
        """The TeX of chi(p), to multiply a power of p by in an Euler factor."""
        return '' if self.is_trivial else r'%s(p)\, ' % self.texname

    @property
    def lfunction_url(self):
        if self.q == 1:
            return url_for('l_functions.l_function_riemann_page')
        # as url_for_lfunction, but with the blueprint named, for use outside the L-function pages
        kwargs = dict(zip(('degree', 'conductor', 'character', 'gamma_real', 'gamma_imag', 'index'), self.label.split('-')))
        kwargs['degree'] = int(kwargs['degree'])
        return url_for('l_functions.by_label', **kwargs)

    @property
    def character_url(self):
        return url_for('characters.render_Dirichletwebpage', modulus=self.q, number=self.n)

    @property
    def order(self):
        return 1 if self.q == 1 else int(self.chi.order)

    def value(self, m, K, M):
        r"""
        The exact value `\chi(m)` in ``K``, the cyclotomic field of the ``M``-th roots
        of unity, where `M` is a multiple of the order of `\chi`.
        """
        if gcd(m, self.q) != 1:
            return K(0)
        if self.q == 1:
            return K(1)
        return K.gen() ** ZZ(self.chi.conreyangle(m) * M)

    def zeros_display(self, shift):
        """
        The first few zeros as an html string, with the imaginary parts of the
        zeros below the real axis first, as on other L-function pages.
        """
        neg = ['&minus;' + display_float(z, 8, 'round') for z in reversed(self.negative_zeros[:NUM_ZEROS])]
        pos = [display_float(z, 8, 'round') for z in self.positive_zeros[:NUM_ZEROS]]
        return {'shift': shift,
                'negative': ', '.join(neg),
                'positive': ', '.join(pos)}


class _CoefficientHolder():
    """The attributes lfuncDShtml reads, for an arithmetically normalized series."""
    def __init__(self, coeffs, real):
        self.dirichlet_coefficients_arithmetic = coeffs
        self.dirichlet_coefficients = coeffs
        self.selfdual = real
        self.htmlname_arithmetic = '<em>L</em>(<em>s</em>)'


def _lookup_embedding(newform, embedding_label=None, embedding_m=None):
    query = {'hecke_orbit_code': newform['hecke_orbit_code']}
    if embedding_label is not None:
        query = {'label': embedding_label}
    if embedding_m is not None:
        query['embedding_m'] = embedding_m
    return db.mf_hecke_cc_eis.lucky(query, ['label', 'embedding_m', 'conrey_index'])


def _character_pair(newform, embedding):
    r"""
    The pair `(\psi,\varphi)` of the given embedding of ``newform``, as DirichletFactor objects.
    """
    if newform['dim'] == 1:
        # psi and phi are real, so each Galois orbit of characters has one element
        pair = []
        for url in newform['related_objects']:
            q, orbit = _parse_dirichlet_url(url)
            first = db.char_dirichlet.lucky({'label': '%s.%s' % (q, orbit)}, 'first')
            if first is None:
                raise EisensteinLfunctionError('Character orbit %s.%s not found' % (q, orbit))
            pair.append((q, first))
    else:
        ero = newform.get('embedded_related_objects')
        if not ero or len(ero) < embedding['embedding_m']:
            raise EisensteinLfunctionError('The characters of the embedding %s are not yet in the database' % embedding['label'])
        pair = [_parse_dirichlet_url(url) for url in ero[embedding['embedding_m'] - 1]]
    if len(pair) != 2:
        raise EisensteinLfunctionError('Expected two characters for %s' % newform['label'])
    return [DirichletFactor(q, n) for q, n in pair]


def _dual_embedding(newform, psi, phi):
    r"""
    The label of the embedding of `E_{\bar\varphi,\bar\psi}`, which is in the same newspace.
    """
    want = [_dirichlet_url(phi.q, _inverse(phi)), _dirichlet_url(psi.q, _inverse(psi))]
    psi_orbit = newform['related_objects'][0]
    phi_orbit = newform['related_objects'][1]
    for nf in db.mf_newforms_eis.search(
            {'level': newform['level'], 'weight': newform['weight'],
             'char_orbit_label': newform['char_orbit_label'], 'is_cuspidal': False},
            ['label', 'dim', 'hecke_orbit_code', 'related_objects', 'embedded_related_objects']):
        if nf['related_objects'] != [phi_orbit, psi_orbit]:
            continue
        if nf['dim'] == 1:
            emb = _lookup_embedding(nf, embedding_m=1)
            return None if emb is None else emb['label']
        for m, urls in enumerate(nf.get('embedded_related_objects') or [], 1):
            if list(urls) == want:
                emb = _lookup_embedding(nf, embedding_m=m)
                return None if emb is None else emb['label']
    return None


def _inverse(factor):
    if factor.q == 1:
        return 1
    return int(Integer(factor.n).inverse_mod(factor.q))


def _embedding_url(embedding_label):
    return CMF_URL + embedding_label.replace('.', '/') + '/'


def eisenstein_lfunction_info(level, weight, char_orbit_label, hecke_orbit, character=None, number=None):
    label = '%s.%s.E.%s.%s' % (level, weight, char_orbit_label, hecke_orbit)
    newform = db.mf_newforms_eis.lookup(label, ['label', 'level', 'weight', 'dim', 'analytic_rank', 'is_cuspidal',
                                               'char_orbit_label', 'hecke_orbit_code', 'related_objects',
                                               'embedded_related_objects'])
    if newform is None or newform['is_cuspidal']:
        raise EisensteinLfunctionError('There is no Eisenstein newform %s in the database' % label)
    if character is None:
        if newform['dim'] != 1:
            raise EisensteinLfunctionError('The newform %s has dimension %s; see the L-functions of its embeddings' % (label, newform['dim']))
        embedding = _lookup_embedding(newform, embedding_m=1)
    else:
        embedding = _lookup_embedding(newform, embedding_label='%s.%s.%s' % (label, character, number))
    if embedding is None:
        raise EisensteinLfunctionError('There is no embedding of %s with this label in the database' % label)

    N, k = ZZ(newform['level']), ZZ(newform['weight'])
    psi, phi = _character_pair(newform, embedding)
    # E_2(z) - N E_2(Nz) at prime level N: an extra Euler factor (1 - N^(1-s)) at N
    quasimodular = (k == 2 and N > 1 and psi.q == 1 and phi.q == 1)

    # coefficients, in the arithmetic normalization
    # computed exactly in Q(zeta_m), m the lcm of the orders of psi and phi: in floating
    # point, the rounding error of a character value is multiplied by d^(k-1)
    M = lcm(psi.order, phi.order)
    K = CyclotomicField(M)
    coeffs = []
    for n in range(1, NUM_COEFFS + 1):
        an = sum(psi.value(n // d, K, M) * phi.value(d, K, M) * d**(k - 1) for d in divisors(n))
        if quasimodular and n % N == 0:
            m = n // N
            an -= N * sum(d for d in divisors(m))
        coeffs.append(an)
    # the coefficients are integers when psi and phi are real
    real = all(a in QQ for a in coeffs)
    coeffs = [Integer(QQ(a)) if real else CDF(a) for a in coeffs]

    if quasimodular:
        sign = CDF(1)
        dual_label = embedding['label']
    else:
        sign = (-1)**((k - psi.parity - phi.parity) // 2) * psi.root_number * phi.root_number
        dual_label = _dual_embedding(newform, psi, phi)
    sign = CDF(round(float(sign.real()), 12), round(float(sign.imag()), 12))

    if quasimodular:
        factorization_tex = r'L(s,f) = \left(1 - %d^{1-s}\right) \zeta(s)\, \zeta(s-1)' % N
        euler_tex = (r'L(s,f) = \left(1 - %d^{-s}\right)^{-1} \prod_{p \neq %d} \left(1 - p^{-s}\right)^{-1}\left(1 - p^{1-s}\right)^{-1}'
                     % (N, N))
    else:
        factorization_tex = r'L(s,f) = %s\, %s' % (psi.lname('s'), phi.lname('s-%d' % (k - 1)))
        euler_tex = (r'L(s,f) = \prod_p \left(1 - %sp^{-s}\right)^{-1}\left(1 - %sp^{%d-s}\right)^{-1}'
                     % (psi.euler_coefficient, phi.euler_coefficient, k - 1))
    if quasimodular:
        fe_tex = r'\Lambda(s) = %d^{s/2}\, \Gamma_{\mathbb{C}}(s)\, L(s,f), \qquad \Lambda(s) = \Lambda(%d-s)' % (N, k)
    else:
        ratio = ZZ(phi.q) / ZZ(psi.q)
        exponent = ZZ(k - 1) / 2
        if ratio == 1:
            ratio_tex = ''
        elif exponent == 1:
            ratio_tex = _frac_tex(ratio) + ' '
        else:
            base = _frac_tex(ratio) if ratio in ZZ else r'\left(%s\right)' % _frac_tex(ratio)
            ratio_tex = r'%s^{%s} ' % (base, exponent)
        conductor_tex = '' if N == 1 else r'%d^{s/2}\, ' % N
        fe_tex = (r'\Lambda(s,f) = %s\Gamma_{\mathbb{C}}(s)\, L(s,f), \qquad '
                  r'\Lambda(s,f) = \varepsilon\, %s\Lambda(%d-s,\tilde f)' % (conductor_tex, ratio_tex, k))

    elabel = embedding['label']
    friends = [('Modular form ' + elabel, _embedding_url(elabel))]
    if quasimodular:
        friends.append(('Riemann zeta function', url_for('l_functions.l_function_riemann_page')))
    else:
        for factor in (psi, phi):
            name = 'Riemann zeta function' if factor.is_trivial else 'L-function ' + factor.label
            if (name, factor.lfunction_url) not in friends:
                friends.append((name, factor.lfunction_url))
        for factor in (psi, phi):
            if not factor.is_trivial and (factor is psi or factor.n != psi.n or factor.q != psi.q):
                friends.append((r'Dirichlet character \(%s\)' % factor.texname, factor.character_url))
    if dual_label is not None and dual_label != elabel:
        friends.append(('Dual L-function', '/L' + _embedding_url(dual_label)))

    zeros = []
    if quasimodular:
        zeta = psi
        zeros.append(dict(zeta.zeros_display(r'\tfrac12'), name=r'\zeta(s)'))
        zeros.append(dict(zeta.zeros_display(r'\tfrac32'), name=r'\zeta(s-1)'))
        # 1 - N^(1-s) vanishes at s = 1 + 2 pi i m / log N; at m = 0 it cancels the pole of zeta(s)
        t = [2 * m * math.pi / math.log(N) for m in range(1, NUM_ZEROS + 1)]
        zeros.append({'shift': '1', 'name': r'1 - %d^{1-s}' % N,
                      'negative': ', '.join('&minus;' + display_float(z, 8, 'round') for z in reversed(t)),
                      'positive': ', '.join(display_float(z, 8, 'round') for z in t)})
    else:
        zeros.append(dict(psi.zeros_display(r'\tfrac12'), name=psi.lname('s')))
        zeros.append(dict(phi.zeros_display(_frac_tex(k - ZZ(1) / 2)), name=phi.lname('s-%d' % (k - 1))))

    info = {
        'title': 'L-function of the Eisenstein newform ' + elabel,
        'label': elabel,
        'newform_label': label,
        'newform_url': _embedding_url(elabel),
        'weight': k,
        'level': N,
        'degree': 2,
        'motivic_weight': k - 1,
        'center': _frac_tex(k / ZZ(2)),
        'rank': newform['analytic_rank'],
        'sign': '$' + styleTheSign(sign) + '$',
        'epsilon': sign,
        'quasimodular': quasimodular,
        'psi': psi, 'phi': phi,
        # the distinct factors, to describe each once
        'factors': [psi] if (quasimodular or (psi.q, psi.n) == (phi.q, phi.n)) else [psi, phi],
        'dirichlet': lfuncDShtml(_CoefficientHolder(coeffs, real), 'arithmetic'),
        'factorization': factorization_tex,
        'eulerproduct': euler_tex,
        'functionalequation': fe_tex,
        'dual_label': dual_label,
        'dual_url': None if dual_label is None else '/L' + _embedding_url(dual_label),
        'self_dual_fe': dual_label == elabel,
        'zeros': zeros,
        'friends': friends,
        'character': embedding['conrey_index'],
    }
    info['properties'] = [
        ('Label', elabel),
        ('Degree', '$2$'),
        ('Conductor', '$%s$' % N),
        ('Sign', info['sign']),
        ('Motivic weight', '$%s$' % (k - 1)),
        ('Primitive', 'no'),
        ('Analytic rank', '$%s$' % newform['analytic_rank']),
    ]
    info['bread'] = [('L-functions', url_for('l_functions.index')),
                     (elabel, ' ')]
    return info


def _frac_tex(x):
    x = ZZ(x) if x in ZZ else x
    if x in ZZ:
        return str(x)
    return r'\tfrac{%s}{%s}' % (x.numerator(), x.denominator())
