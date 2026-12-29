r"""
Twists of Eisenstein newforms, computed from their characters.

The Eisenstein newform `E_{\psi,\varphi}` of weight `k`, with `\psi, \varphi`
primitive and `a_n = \sum_{d \mid n} \psi(n/d) \varphi(d) d^{k-1}`, twisted by a
primitive character `\chi` is `E_{(\psi\chi)^*, (\varphi\chi)^*}`, where `^*`
denotes the primitive character inducing.  So the twists of `E_{\psi,\varphi}`
are the `E_{\alpha,\beta}` of the same weight with
`(\alpha\bar\beta)^* = \lambda = (\psi\bar\varphi)^*`, by `\chi = (\alpha\bar\psi)^*`.

The one exception is weight 2 with `\lambda = 1`, where there is no Eisenstein
newform of level 1, and instead the quasimodular `E^{(q)} = E_2(z) - qE_2(qz)`
of every prime level `q` has characters `\psi = \varphi = 1`.  Since
`a_q(E^{(q)}) = 1` but `\sigma_1(q) = 1 + q`, the twist of a newform `f` of level
`N` with `\lambda = 1` by `\chi` with `(\psi\chi)^* = 1` is `E^{(q)}` for the
primes `q \mid N`.

Unlike twists of cusp forms, these are not stored in mf_twists_nf and
mf_twists_cc, but computed here in the same format from the characters stored
with each Eisenstein newform: ``embedded_related_objects`` gives the pair
`(\psi,\varphi)` of every embedding, and for the newforms without stored
embeddings, ``related_objects`` gives the Galois orbits of `\psi` and `\varphi`.
The other members of the twist class are found through the stored
``minimal_twist``.
"""
from collections import Counter
from functools import lru_cache
from math import gcd

from sage.all import pari, euler_phi, prime_divisors

from lmfdb import db

NEWFORM_COLUMNS = ['label', 'level', 'weight', 'dim', 'char_orbit_index', 'char_orbit_label', 'hecke_orbit',
                   'hecke_orbit_code', 'is_twist_minimal', 'minimal_twist', 'related_objects', 'embedded_related_objects']


@lru_cache(maxsize=None)
def _znstar(q):
    return pari('znstar(%d,1)' % q)


@lru_cache(maxsize=None)
def primitive(q, n):
    r"""
    The Conrey label `(c, m)` of the primitive character inducing `\chi_q(n, \cdot)`.
    """
    if q == 1 or n % q == 1:
        return (1, 1)
    f = pari('my(f = znconreyconductor(znstar(%d,1), %d, &p)); [if(type(f) == "t_VEC", f[1], f), p]' % (q, n))
    c = int(f[0])
    return (c, 1 if c == 1 else int(pari.znconreyexp(_znstar(c), f[1])))


@lru_cache(maxsize=None)
def induce(q, n, Q):
    r"""
    The Conrey number modulo `Q` of the character induced by `\chi_q(n, \cdot)`, for `q \mid Q`.
    """
    if q == Q:
        return n
    if q == 1:
        return 1
    return int(pari.znconreyexp(_znstar(Q), pari.zncharinduce(_znstar(q), pari.znconreylog(_znstar(q), n), _znstar(Q))))


def product(a, b, conjugate=False):
    r"""
    The Conrey label of the primitive character inducing `ab`, or `a\bar b`, for Conrey labels `a, b`.
    """
    (q1, n1), (q2, n2) = a, b
    Q = q1 * q2 // gcd(q1, q2)
    if Q == 1:
        return (1, 1)
    m1, m2 = induce(q1, n1, Q), induce(q2, n2, Q)
    if conjugate:
        m2 = pow(m2, -1, Q)
    return primitive(Q, m1 * m2 % Q)


@lru_cache(maxsize=None)
def order(q, n):
    return 1 if q == 1 else int(pari('znorder(Mod(%d,%d))' % (n, q)))


@lru_cache(maxsize=None)
def galois_orbit(q, n):
    r"""
    The sorted Conrey numbers of the Galois conjugates of `\chi_q(n, \cdot)`.
    """
    if q == 1:
        return (1,)
    o = order(q, n)
    return tuple(sorted({pow(n, a, q) for a in range(1, o + 1) if gcd(a, o) == 1}))


def is_odd(q, n):
    return q > 1 and bool(pari.zncharisodd(_znstar(q), pari.znconreylog(_znstar(q), n)))


def conrey_pair(urls):
    """['Character/Dirichlet/1/1', 'Character/Dirichlet/13/4'] -> ((1, 1), (13, 4))"""
    return tuple(tuple(int(x) for x in url.split('/')[2:4]) for url in urls)


def _orbit_label(url):
    """'Character/Dirichlet/13/e' -> '13.e'"""
    return '.'.join(url.split('/')[2:4])


def galois_conjugates(pair):
    r"""
    The Galois conjugates `(\psi^a, \varphi^a)` of a pair of characters.
    """
    (q1, n1), (q2, n2) = pair
    m = order(q1, n1) * order(q2, n2) // gcd(order(q1, n1), order(q2, n2))
    return {((q1, pow(n1, a, q1) if q1 > 1 else 1), (q2, pow(n2, a, q2) if q2 > 1 else 1))
            for a in range(1, m + 1) if gcd(a, m) == 1}


def character_pairs(newforms):
    r"""
    For each newform (a dictionary with the columns ``NEWFORM_COLUMNS``), the set
    of pairs `(\psi, \varphi)` of its embeddings, as Conrey labels.
    """
    res = {}
    missing = [f for f in newforms if not f.get('embedded_related_objects')]
    if missing:
        labels = {_orbit_label(url) for f in missing for url in f['related_objects']}
        labels.update('%s.%s' % (f['level'], f['char_orbit_label']) for f in missing)
        first = {r['label']: (r['modulus'], r['first'])
                 for r in db.char_dirichlet.search({'label': {'$in': sorted(labels)}}, ['label', 'modulus', 'first'])}
    for f in newforms:
        ero = f.get('embedded_related_objects')
        if ero:
            res[f['label']] = {conrey_pair(urls) for urls in ero}
            continue
        # the newforms without stored embeddings are the only ones in their newspace with
        # their Galois orbits of characters, so any pair in those orbits with product in
        # the character orbit of the newform is one of its pairs
        (q1, n1), (q2, n2) = [first[_orbit_label(url)] for url in f['related_objects']]
        N, target = first['%s.%s' % (f['level'], f['char_orbit_label'])]
        for m2 in galois_orbit(q2, n2):
            m = induce(q1, n1, N) * induce(q2, m2, N) % N if N > 1 else 1
            if min(galois_orbit(N, m)) == target:
                res[f['label']] = galois_conjugates(((q1, n1), (q2, m2)))
                break
    return res


def _is_quasimodular(f, pairs):
    return f['weight'] == 2 and pairs[f['label']] == {((1, 1), (1, 1))}


def _class_members(newform, pair):
    r"""
    The Eisenstein newforms in the database that are twists of ``newform``, whose
    characters are ``pair``, and ``newform`` itself; or None if its minimal twist is
    not known.
    """
    if newform['weight'] == 2 and pair[0] == pair[1]:
        # lambda = 1 in weight 2: the E_{alpha,alpha}, of square level, and the E^{(q)} for q | N
        levels = sorted({c * c for c in range(2, 101)} | {int(q) for q in prime_divisors(newform["level"])})
        return list(db.mf_newforms_eis.search({'weight': 2, 'is_cuspidal': False, 'level': {'$in': levels}}, NEWFORM_COLUMNS))
    if not newform.get('minimal_twist'):
        return None
    return list(db.mf_newforms_eis.search({'minimal_twist': newform['minimal_twist'], 'is_cuspidal': False}, NEWFORM_COLUMNS))


def _twists_of_pair(newform, pair, members, pairs):
    r"""
    The triples ``(g, p, chi)`` with ``g`` in ``members``, ``p`` a pair of characters
    of ``g``, and ``chi`` the primitive character twisting the embedding of
    ``newform`` with characters ``pair`` into the embedding of ``g`` with ``p``.
    """
    k = newform['weight']
    lam = product(pair[0], pair[1], conjugate=True)
    for g in members:
        if g['weight'] != k or g['label'] not in pairs:
            continue
        if _is_quasimodular(g, pairs) and newform['level'] % g['level']:
            continue
        for p in pairs[g['label']]:
            if product(p[0], p[1], conjugate=True) == lam:
                yield g, p, product(p[0], pair[0], conjugate=True)


def _dirichlet_orbits(characters):
    r"""
    The rows of char_dirichlet of the Galois orbits of the given characters, keyed by the characters.
    """
    firsts = {chi: (chi[0], galois_orbit(*chi)[0]) for chi in characters}
    rows = {}
    for r in db.char_dirichlet.search({'modulus': {'$in': sorted({q for q, _ in firsts.values()})},
                                       'first': {'$in': sorted({n for _, n in firsts.values()})}},
                                      ['label', 'modulus', 'first', 'orbit', 'order', 'is_even']):
        rows[r['modulus'], r['first']] = r
    return {chi: rows[firsts[chi]] for chi in characters}


def _source_data(newform):
    return {col: getattr(newform, col, None) for col in NEWFORM_COLUMNS}


def eisenstein_twists(newform):
    r"""
    The twists of the Eisenstein newform orbit ``newform`` (a WebNewform), as
    rows in the format of mf_twists_nf; empty if they cannot be computed.
    """
    f = _source_data(newform)
    pair = min(character_pairs([f])[f['label']])
    members = _class_members(f, pair)
    if members is None:
        return []
    pairs = character_pairs(members)
    counts = Counter()
    targets = {}
    for g, _, chi in _twists_of_pair(f, pair, members, pairs):
        orbit = (chi[0], galois_orbit(*chi)[0])
        counts[g['label'], orbit] += 1
        targets[g['label']] = g
    chars = _dirichlet_orbits(list({orbit for _, orbit in counts}))
    rows = []
    for (label, orbit), mult in counts.items():
        g, r = targets[label], chars[orbit]
        rows.append({'source_label': f['label'], 'target_label': label, 'multiplicity': mult,
                     'twisting_char_label': r['label'], 'twisting_char_orbit': r['orbit'],
                     'conductor': orbit[0], 'order': r['order'], 'degree': int(euler_phi(r['order'])),
                     'parity': 1 if r['is_even'] else -1, 'weight': f['weight'],
                     'target_level': g['level'], 'target_char_orbit': g['char_orbit_index'],
                     'target_hecke_orbit': g['hecke_orbit'], 'target_dim': g['dim'],
                     'target_is_minimal': g.get('is_twist_minimal'), 'twist_class_label': f.get('minimal_twist'),
                     'self_twist_disc': 1 if (orbit[0] == 1 and label == f['label']) else 0})
    return rows


def eisenstein_embedded_twists(newform, embedding_label):
    r"""
    The twists of the embedding ``embedding_label`` (such as '13.1') of the
    Eisenstein newform ``newform`` (a WebNewform), as rows in the format of
    mf_twists_cc; empty if they cannot be computed.
    """
    f = _source_data(newform)
    ero = f.get('embedded_related_objects')
    emb = db.mf_hecke_cc_eis.lucky({'label': '%s.%s' % (f['label'], embedding_label)}, ['embedding_m'])
    if not ero or emb is None:
        return []
    pair = conrey_pair(ero[emb['embedding_m'] - 1])
    members = _class_members(f, pair)
    if members is None:
        return []
    members = [g for g in members if g.get('embedded_related_objects')]
    pairs = character_pairs(members)
    twists = list(_twists_of_pair(f, pair, members, pairs))
    # the labels of the target embeddings
    index = {(g['hecke_orbit_code'], m): (g, m) for g, p, _ in twists
             for m, urls in enumerate(g['embedded_related_objects'], 1) if conrey_pair(urls) == p}
    embeddings = {}
    for e in db.mf_hecke_cc_eis.search({'hecke_orbit_code': {'$in': sorted({code for code, _ in index})}},
                                       ['label', 'hecke_orbit_code', 'embedding_m', 'conrey_index']):
        if (e['hecke_orbit_code'], e['embedding_m']) in index:
            g, m = index[e['hecke_orbit_code'], e['embedding_m']]
            embeddings[g['label'], conrey_pair(g['embedded_related_objects'][m - 1])] = e
    minimal = sorted((e['conrey_index'], int(e['label'].split('.')[-1]), e['label'])
                     for (label, _), e in embeddings.items() if label == f.get('minimal_twist'))
    class_label = minimal[0][2] if minimal else None
    rows = []
    for g, p, (c, n) in twists:
        e = embeddings.get((g['label'], p))
        if e is None:
            continue
        o = order(c, n)
        rows.append({'source_label': '%s.%s' % (f['label'], embedding_label), 'target_label': e['label'],
                     'twisting_char_label': '%s.%s' % (c, n), 'twisting_conrey_index': n, 'conductor': c,
                     'order': o, 'degree': int(euler_phi(o)), 'parity': -1 if is_odd(c, n) else 1,
                     'weight': f['weight'], 'target_level': g['level'], 'target_dim': g['dim'],
                     'target_hecke_orbit_code': g['hecke_orbit_code'], 'target_conrey_index': e['conrey_index'],
                     'target_embedding_index': int(e['label'].split('.')[-1]),
                     'target_is_minimal': g.get('is_twist_minimal'), 'twist_class_label': class_label})
    return rows
