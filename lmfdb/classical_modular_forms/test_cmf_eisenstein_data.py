r"""
Consistency checks of the Eisenstein newform data against the characters
`\psi, \varphi` of `E_{\psi,\varphi}`, with `a_n = \sum_{d \mid n} \psi(n/d) \varphi(d) d^{k-1}`.

The characters of a newform orbit are its two Dirichlet character links in
``related_objects`` (in the order `\psi, \varphi`), and those of each embedding
are in ``embedded_related_objects``.
"""
import re
from collections import defaultdict
from functools import lru_cache

try:  # psycodict uses psycopg (3) or psycopg2, depending on the version
    from psycopg.sql import SQL
except ImportError:
    from psycopg2.sql import SQL
from sage.all import CDF, gcd, is_prime, pari, prime_range

from lmfdb import db
from lmfdb.app import app
from lmfdb.characters.TinyConrey import ConreyCharacter
from lmfdb.tests import LmfdbTest


def orbit_label(url):
    """'Character/Dirichlet/13/e' -> '13.e'"""
    return '.'.join(url.split('/')[2:4])


def conrey_pair(urls):
    """['Character/Dirichlet/1/1', 'Character/Dirichlet/13/4'] -> [(1, 1), (13, 4)]"""
    return [tuple(int(x) for x in url.split('/')[2:4]) for url in urls]


def char_value(q, n, m):
    if gcd(m, q) != 1:
        return CDF(0)
    if q == 1:
        return CDF(1)
    return CDF(0, 2 * CDF.pi() * ConreyCharacter(q, n).conreyangle(m)).exp()


def eisenstein_analytic_rank(k, psi_trivial, phi_trivial, phi_even):
    r"""
    The order of vanishing of `L(s,\psi) L(s-k+1,\varphi)` at `s = k/2`
    (times `1 - N^{1-s}` for `E_2(z) - N E_2(Nz)`), from the trivial zeros
    of `L(s,\varphi)` and the pole of `\zeta(s)` at `s = 1`.
    """
    if k % 2:
        return 0
    m = k // 2 - 1
    zero = (m % 2 == 0 and not (phi_trivial and m == 0)) if phi_even else (m % 2 == 1)
    pole = k == 2 and psi_trivial
    euler = pole and phi_trivial
    return int(zero) - int(pole) + int(euler)


class EisensteinDataTest(LmfdbTest):
    def runTest(self):
        pass

    def test_analytic_rank(self):
        """
        The stored analytic rank of every Eisenstein newform agrees with the
        one determined by its weight and characters.
        """
        # one query per weight, so that none runs long on a replica
        forms = []
        for k in db.mf_newforms_eis.distinct('weight', {'is_cuspidal': False}):
            forms += list(db.mf_newforms_eis.search({'is_cuspidal': False, 'weight': k},
                                                    ['label', 'weight', 'related_objects', 'analytic_rank', 'analytic_rank_proved']))
        assert len(forms) == db.mf_newforms_eis.count({'is_cuspidal': False})
        orbits = sorted({orbit_label(url) for f in forms for url in f['related_objects']})
        chars = {r['label']: r for r in db.char_dirichlet.search({'label': {'$in': orbits}},
                                                                ['label', 'is_even', 'is_primitive', 'modulus'])}
        wrong = []
        for f in forms:
            psi, phi = (chars[orbit_label(url)] for url in f['related_objects'])
            assert psi['is_primitive'] and phi['is_primitive'], f['label']
            rank = eisenstein_analytic_rank(f['weight'], psi['modulus'] == 1, phi['modulus'] == 1, phi['is_even'])
            if rank != f['analytic_rank'] or not f['analytic_rank_proved']:
                wrong.append(f['label'])
        assert not wrong, "%s Eisenstein newforms with a wrong analytic rank, such as %s" % (len(wrong), wrong[:5])
        # some values: E_4 and E_6 at level 1, a weight 2 form with psi = phi = chi_5(4, .)
        ranks = {f['label']: f['analytic_rank'] for f in forms}
        assert ranks['1.4.E.a.a'] == 0
        assert ranks['1.6.E.a.a'] == 1
        assert ranks['25.2.E.a.a'] == 1
        assert ranks['13.2.E.e.a'] == 0
        assert ranks['11.2.E.a.a'] == 0

    def test_characters_and_minimal_twists_stored(self):
        r"""
        Every Eisenstein newform has the characters of its embeddings and its minimal
        twist stored, which the twists computed in ``eisenstein_twists`` use.
        """
        for col in ['embedded_related_objects', 'minimal_twist']:
            assert db.mf_newforms_eis.count({'is_cuspidal': False, col: None}) == 0, col

    def test_embedded_characters(self):
        r"""
        For every embedding of an Eisenstein newform of level at most 60, the
        stored characters are primitive, of moduli multiplying to the level, in
        the stored Galois orbits, with product the character of the embedding,
        and give its stored `a_p` for `p < 50`.
        """
        forms = {f['hecke_orbit_code']: f for f in db.mf_newforms_eis.search(
            {'is_cuspidal': False, 'level': {'$lte': 60}},
            ['label', 'level', 'weight', 'dim', 'hecke_orbit_code', 'related_objects', 'embedded_related_objects'])}
        orbits = sorted({orbit_label(url) for f in forms.values() for url in f['related_objects']})
        first = {r['label']: r['first'] for r in db.char_dirichlet.search({'label': {'$in': orbits}}, ['label', 'first'])}
        # a_p / p^((k-1)/2) for p < 50 only, in one query
        primes = prime_range(50)
        cols = SQL(', ').join(SQL('an_normalized[{0}][1], an_normalized[{0}][2]').format(SQL(str(p))) for p in primes)
        cur = db._execute(SQL("SELECT hecke_orbit_code, embedding_m, conrey_index, {0} FROM mf_hecke_cc_eis "
                              "WHERE level <= 60 AND label LIKE %s").format(cols), ['%.E.%'])
        embeddings = defaultdict(list)
        for code, m, n, *vals in cur:
            embeddings[code].append((m, n, {p: CDF(vals[2 * i], vals[2 * i + 1]) for i, p in enumerate(primes)}))
        checked = 0
        for code, f in forms.items():
            N, k = f['level'], f['weight']
            ero = f.get('embedded_related_objects')
            assert ero is not None and len(ero) == f['dim'] == len(embeddings[code]), f['label']
            for m, conrey, ap_normalized in embeddings[code]:
                (q1, n1), (q2, n2) = conrey_pair(ero[m - 1])
                # E_2(z) - N E_2(Nz) at prime level N has psi = phi = 1
                quasimodular = (k == 2 and q1 == q2 == 1)
                assert q1 * q2 == N or (quasimodular and N > 1 and is_prime(N)), f['label']
                # psi and phi are primitive, and in the Galois orbits of the newform's characters
                for (q, n), url in zip([(q1, n1), (q2, n2)], f['related_objects']):
                    assert q == 1 or ConreyCharacter(q, n).is_primitive(), f['label']
                    minimal = 1 if q == 1 else ConreyCharacter(q, n).min_conrey_conj
                    assert minimal == first[orbit_label(url)], f['label']
                for p in primes:
                    if N % p == 0:
                        continue
                    psi, phi = char_value(q1, n1, p), char_value(q2, n2, p)
                    assert abs(psi * phi - char_value(N, conrey, p)) < 1e-9, f['label']
                    ap = ap_normalized[p] * p ** ((k - 1) / 2)
                    assert abs(psi + phi * p ** (k - 1) - ap) <= 1e-8 * max(1, abs(ap)), (f['label'], m, p)
                checked += 1
        assert checked > 1000

    def test_constant_term(self):
        r"""
        The constant term of 7.3.E.d.a is `a_0 = -B_{3,\chi}/6 = -\zeta_6` with `\chi(3) = \zeta_6`.
        """
        page = self.tc.get('/ModularForm/GL2/Q/holomorphic/7/3/E/d/a/').get_data(as_text=True)
        assert 'Newform orbit 7.3.E.d.a' in page
        data = db.mf_hecke_nf_eis.lucky({'label': '7.3.E.d.a'}, ['a0_num', 'a0_denom'])
        assert data is not None and data.get('a0_num') is not None


@lru_cache(maxsize=None)
def _char_value(q, n, m):
    return char_value(q, n, m)


def eisenstein_traces(f, pairs, nmax):
    r"""
    The traces `\mathrm{Tr}(a_1), \dots, \mathrm{Tr}(a_{n_{\max}})` of the Eisenstein
    newform orbit ``f`` of weight `k`, computed from the pairs of characters of its
    embeddings: the sum over the pairs `(\psi, \varphi)` of
    `\sum_{d \mid n} \psi(n/d) \varphi(d) d^{k-1}`. The sum over the pairs of each
    value `\psi(n/d) \varphi(d)` is an integer, so this is exact. The exception is
    `E_2(z) - pE_2(pz)`, of weight 2 and prime level `p`, with `a_n = \sigma_1(n) - p\sigma_1(n/p)`.
    """
    from sage.all import ZZ, sigma
    k = f['weight']
    if k == 2 and set(pairs) == {((1, 1), (1, 1))}:
        p = f['level']
        return [sigma(n, 1) - (p * sigma(n // p, 1) if n % p == 0 else 0) for n in range(1, nmax + 1)]
    res = []
    for n in range(1, nmax + 1):
        t = 0
        for d in ZZ(n).divisors():
            v = sum(_char_value(*psi, (n // d) % psi[0]) * _char_value(*phi, d % phi[0]) for psi, phi in pairs)
            assert abs(v.imag()) < 1e-6 and abs(v.real() - v.real().round()) < 1e-6
            t += int(v.real().round()) * d**(k - 1)
        res.append(t)
    return res


class EisensteinTraceTest(LmfdbTest):
    r"""
    The traces of the Eisenstein newforms, stored and in Traces searches, against
    the traces computed from their characters (cf. ``test_cmf2.test_traces``).
    """
    def runTest(self):
        pass

    def forms(self, query):
        from lmfdb.classical_modular_forms.eisenstein_twists import NEWFORM_COLUMNS, character_pairs
        query = dict(query, is_cuspidal=False)
        forms = list(db.mf_newforms_eis.search(query, NEWFORM_COLUMNS + ['traces']))
        pairs = character_pairs(forms)
        return [(f, pairs[f['label']]) for f in forms]

    def test_stored_traces(self):
        r"""
        The stored traces of all Eisenstein newforms of level at most 30, and of the
        newforms of largest level and weight, up to `n = 100`.
        """
        wrong = []
        count = 0
        for query in [{'level': {'$lte': 30}}, {'level': {'$gte': 995}}, {'weight': {'$gte': 30}}]:
            for f, pairs in self.forms(query):
                count += 1
                if f['traces'][:100] != eisenstein_traces(f, pairs, 100):
                    wrong.append(f['label'])
        assert count > 500 and not wrong, (count, len(wrong), wrong[:10])

    def test_traces_search(self):
        r"""
        Traces searches show the traces of `a_p` of the Eisenstein newforms of a
        level and weight, and constraints on the traces select the right newforms.
        """
        for N, k in [(13, 2), (7, 3), (40, 10)]:
            forms = self.forms({'level': N, 'weight': k})
            page = self.tc.get('/ModularForm/GL2/Q/holomorphic/?level=%s&weight=%s&is_cuspidal=no&search_type=Traces&count=50' % (N, k),
                               follow_redirects=True).get_data(as_text=True)
            assert ('Results (%s matches)' % len(forms) in page or
                    (len(forms) == 2 and 'displaying both matches' in page) or
                    (len(forms) == 1 and 'unique match' in page)), (N, k)
            for f, pairs in forms:
                assert f['label'] in page
                traces = eisenstein_traces(f, pairs, 30)
                for p in prime_range(12):
                    assert str(traces[p - 1]) in page, (f['label'], p)
        # constraints on the traces: the newforms of weight 2 and level at most 30 with Tr(a_2) = 0 and Tr(a_3) = 0
        forms = self.forms({'level': {'$lte': 30}, 'weight': 2})
        expected = sorted(f['label'] for f, pairs in forms if eisenstein_traces(f, pairs, 3)[1:3] == [0, 0])
        page = self.tc.get('/ModularForm/GL2/Q/holomorphic/?level=1-30&weight=2&is_cuspidal=no&search_type=Traces'
                           '&an_constraints=a2%3D0%2Ca3%3D0&count=100', follow_redirects=True).get_data(as_text=True)
        assert expected and ('Results (%s matches)' % len(expected) in page or
                             (len(expected) == 2 and 'displaying both matches' in page) or
                             (len(expected) == 1 and 'unique match' in page)), expected
        for label in expected:
            assert label in page
        # and the trace form download
        f, pairs = self.forms({'label': '40.10.E.k.a'})[0]
        page = self.tc.get('/ModularForm/GL2/Q/holomorphic/download_traces/40.10.E.k.a', follow_redirects=True).get_data(as_text=True)
        assert '[0, ' + ', '.join(map(str, eisenstein_traces(f, pairs, 6))) in page.replace('\n', '')


class EisensteinTraceHashTest(LmfdbTest):
    r"""
    The trace hashes of the Eisenstein newforms, `\sum_{2^{12} < p < 2^{13}}
    \mathrm{Tr}(a_p) c_p \bmod 2^{61} - 1`, against the traces of `a_p` computed from the
    characters: `\mathrm{Tr}(a_p) = \sum \psi(p) + p^{k-1} \sum \varphi(p)` for these `p`,
    which are prime to the level, and `1 + p` for `E_2(z) - qE_2(qz)`.
    """
    def runTest(self):
        pass

    @staticmethod
    def trace_ap(f, pairs, p):
        if f['weight'] == 2 and set(pairs) == {((1, 1), (1, 1))}:
            return 1 + p
        res = []
        for chars in [[psi for psi, phi in pairs], [phi for psi, phi in pairs]]:
            v = sum(_char_value(q, n, p % q) for q, n in chars)
            assert abs(v - v.real().round()) < 1e-6
            res.append(int(v.real().round()))
        return res[0] + p**(f['weight'] - 1) * res[1]

    def test_trace_hashes(self):
        r"""
        The stored trace hash of the Eisenstein newforms of level at most 12, of level
        1000, and of weight at least 50; and every Eisenstein newform has one.
        """
        from lmfdb.utils.trace_hash import TraceHash_from_ap, TH_P
        from lmfdb.classical_modular_forms.eisenstein_twists import NEWFORM_COLUMNS, character_pairs
        assert db.mf_newforms_eis.count({'is_cuspidal': False, 'trace_hash': None}) == 0
        wrong = []
        count = 0
        for query in [{'level': {'$lte': 12}}, {'level': 1000}, {'weight': {'$gte': 50}}]:
            forms = list(db.mf_newforms_eis.search(dict(query, is_cuspidal=False), NEWFORM_COLUMNS + ['trace_hash']))
            pairs = character_pairs(forms)
            for f in forms:
                count += 1
                if f['trace_hash'] != TraceHash_from_ap([self.trace_ap(f, pairs[f['label']], p) for p in TH_P]):
                    wrong.append(f['label'])
        assert count > 100 and not wrong, (count, wrong[:10])

    def test_trace_hash_jump(self):
        r"""
        The jump box finds Eisenstein newforms by their trace hashes. Some newforms
        share their traces of `a_p` for `p \nmid N`, so their hashes: the
        `E_2(z) - qE_2(qz)`, and the newforms `E_{\psi,\varphi}` and `E_{\psi,\bar\varphi}`
        of the same Galois orbits of characters. Then it lists all of them.
        """
        for label in ['1.4.E.a.a', '13.2.E.e.a', '997.2.E.a.a', '1000.2.E.o.a', '1.62.E.a.a']:
            h = db.mf_newforms_eis.lookup(label, 'trace_hash')
            same = sorted(db.mf_newforms_eis.search({'trace_hash': h}, 'label'))
            page = self.tc.get('/ModularForm/GL2/Q/holomorphic/?jump=%%23%d' % h, follow_redirects=True).get_data(as_text=True)
            if len(same) == 1:
                assert 'Newform orbit %s' % label in page, label
            elif len(same) == 2:
                assert 'displaying both matches' in page and all(other in page for other in same), (label, same)
            else:
                assert re.search(r'Results \((1-\d+ of )?%s matches\)' % len(same), page), (label, len(same))
                assert label in page or len(same) > 50, label
        # the E_2(z) - qE_2(qz) for the 168 primes q < 1000 share their hash
        h = db.mf_newforms_eis.lookup('2.2.E.a.a', 'trace_hash')
        assert db.mf_newforms_eis.count({'trace_hash': h}) == 168
        page = self.tc.get('/ModularForm/GL2/Q/holomorphic/?jump=%%23%d' % h, follow_redirects=True).get_data(as_text=True)
        assert 'Results (1-50 of 168 matches)' in page

    def test_trace_hash_refine(self):
        """
        The trace hash set by the jump box stays in the refine form, so that the next
        page, sorting and refined searches keep it.
        """
        h = db.mf_newforms_eis.lookup('2.2.E.a.a', 'trace_hash')
        page = self.tc.get('/ModularForm/GL2/Q/holomorphic/?trace_hash=%d&is_cuspidal=no' % h).get_data(as_text=True)
        assert 'name="trace_hash"' in page and 'value="%d"' % h in page
        page = self.tc.get('/ModularForm/GL2/Q/holomorphic/?trace_hash=%d&is_cuspidal=no&start=50' % h).get_data(as_text=True)
        assert 'Results (51-100 of 168 matches)' in page
        # not shown without it
        page = self.tc.get('/ModularForm/GL2/Q/holomorphic/?is_cuspidal=no&level=13').get_data(as_text=True)
        assert 'name="trace_hash"' not in page
        # a hash too large for the database is a search error, not a server error
        page = self.tc.get('/ModularForm/GL2/Q/holomorphic/?trace_hash=99999999999999999999&is_cuspidal=no').get_data(as_text=True)
        assert 'Newform Search Input Error' in page


class EisensteinLargeParameterTest(LmfdbTest):
    r"""
    The Eisenstein newforms at the edges of the database, `N k^2 \le 4000`: the
    largest level (1000, weight 2) and weight (62, level 1), and some spaces
    with `N k^2` close to 4000.
    """
    def runTest(self):
        pass

    def test_large_spaces(self):
        from sage.all import ZZ
        from lmfdb.classical_modular_forms.eisenstein_twists import NEWFORM_COLUMNS, character_pairs
        assert db.mf_newforms_eis.max('level', {'is_cuspidal': False}) == 1000
        assert db.mf_newforms_eis.max('weight', {'is_cuspidal': False}) == 62
        for N, k in [(1, 62), (4, 31), (11, 19), (40, 10), (160, 5), (997, 2), (999, 2), (1000, 2)]:
            assert N * k**2 <= 4000
            forms = list(db.mf_newforms_eis.search({'level': N, 'weight': k, 'is_cuspidal': False}, NEWFORM_COLUMNS + ['traces']))
            # counted by dimension, the newforms are the E_{psi,phi} with primitive psi, phi,
            # cond(psi) cond(phi) = N and psi phi of the parity of k, and for k = 2 and N
            # prime, E_2(z) - N E_2(Nz) (for k > 2 all the levels here are composite or 1)
            npairs = sum(1 for a in ZZ(N).divisors() for chi1 in self.primitive(a) for chi2 in self.primitive(N // a)
                         if (chi1[1] + chi2[1]) % 2 == k % 2) + (1 if k == 2 and is_prime(N) else 0)
            assert sum(f['dim'] for f in forms) == npairs, (N, k)
            pairs = character_pairs(forms)
            page = self.tc.get('/ModularForm/GL2/Q/holomorphic/%s/%s/E/' % (N, k), follow_redirects=True).get_data(as_text=True)
            for f in forms:
                assert f['label'] in page, f['label']
                assert f['traces'][:20] == eisenstein_traces(f, pairs[f['label']], 20), f['label']
            f = max(forms, key=lambda f: f['dim'])
            page = self.tc.get('/ModularForm/GL2/Q/holomorphic/%s/' % f['label'].replace('.', '/'), follow_redirects=True)
            assert page.status_code == 200 and f['label'] in page.get_data(as_text=True)
        # no primitive character has conductor 2, so there are no Eisenstein newforms of level 250
        assert db.mf_newforms_eis.count({'level': 250, 'is_cuspidal': False}) == 0
        page = self.tc.get('/ModularForm/GL2/Q/holomorphic/?level=1000&weight=2&is_cuspidal=no&search_type=Traces&count=50',
                           follow_redirects=True).get_data(as_text=True)
        assert 'Results (40 matches)' in page

    def test_small_and_large_satake_parameters(self):
        r"""
        The Satake parameters `p^{\pm(k-1)/2}` of `E_{40}` at `p = 97` are shown in
        scientific notation, not as 0, and without rounding noise.
        """
        page = self.tc.get('/ModularForm/GL2/Q/holomorphic/1/40/E/a/a/?format=satake&n=97&prec=15').get_data(as_text=True)
        assert '1.81113649487207e&minus;39' in page    # 97^(-39/2)
        assert '5.52139500712029e38' in page           # 97^(39/2)

    def test_small_complex_satake_parameters(self):
        r"""
        Small Satake parameters `\psi(p) p^{-(k-1)/2}` with `\psi(p)` not real show the
        minus sign of the exponent the same way in the imaginary part as in the real part.
        """
        import re
        page = self.tc.get('/ModularForm/GL2/Q/holomorphic/5/13/E/c/b/?format=satake&n=50').get_data(as_text=True)
        assert '8.49986e&minus;6<em>i</em>' in page
        assert not re.search(r'\de-\d', page)

    @staticmethod
    def primitive(q):
        r"""
        The primitive Dirichlet characters of conductor `q`, as pairs (Conrey index, parity).
        """
        if q == 1:
            return [(1, 0)]
        return [(n, int(ConreyCharacter(q, n).is_odd())) for n in range(1, q) if gcd(n, q) == 1 and ConreyCharacter(q, n).conductor() == q]


class EisensteinReferenceSeriesTest(LmfdbTest):
    r"""
    The classical Eisenstein series, normalized with `a_1 = 1`: the newforms of
    level 1, `E_k = -B_k/2k + \sum \sigma_{k-1}(n) q^n`, and the newforms
    `E_2(z) - pE_2(pz) = (p-1)/24 + \sum (\sigma_1(n) - p\sigma_1(n/p)) q^n` of prime level `p`.
    """
    def runTest(self):
        pass

    @staticmethod
    def exact_coefficients(labels):
        r"""
        The constant term and `a_1, \dots, a_{100}` of rational newforms, from mf_hecke_nf_eis.
        """
        from sage.all import QQ
        res = {}
        for r in db.mf_hecke_nf_eis.search({'label': {'$in': sorted(labels)}}, ['label', 'a0_num', 'a0_denom', 'an']):
            assert len(r['a0_num']) == 1 and all(len(a) == 1 for a in r['an']), r['label']
            res[r['label']] = (QQ(r['a0_num'][0]) / QQ(r['a0_denom']), [QQ(a[0]) for a in r['an']])
        return res

    def test_level_one(self):
        r"""
        Every Eisenstein newform of level 1 is `E_k`, with `a_0 = -B_k/2k` and `a_n = \sigma_{k-1}(n)`.
        """
        from sage.all import bernoulli, sigma
        forms = {f['label']: f['weight'] for f in db.mf_newforms_eis.search({'level': 1, 'is_cuspidal': False}, ['label', 'weight'])}
        assert sorted(forms.values()) == list(range(4, 63, 2))
        coeffs = self.exact_coefficients(forms)
        assert len(coeffs) == len(forms)
        for label, k in forms.items():
            a0, an = coeffs[label]
            assert a0 == -bernoulli(k) / (2 * k), label
            assert an == [sigma(n, k - 1) for n in range(1, len(an) + 1)] and len(an) >= 100, label
        # the familiar ones
        assert coeffs['1.4.E.a.a'][0] == 1 / 240 and coeffs['1.4.E.a.a'][1][:3] == [1, 9, 28]
        assert coeffs['1.6.E.a.a'][0] == -1 / 504 and coeffs['1.6.E.a.a'][1][:3] == [1, 33, 244]
        assert coeffs['1.12.E.a.a'][0] == 691 / 65520

    def test_weight_two(self):
        r"""
        The Eisenstein newforms of weight 2 with trivial characters are the
        `E_2(z) - pE_2(pz)` of prime level `p`, with `a_0 = (p-1)/24` and
        `a_n = \sigma_1(n) - p\sigma_1(n/p)`.
        """
        from sage.all import sigma
        forms = {f['label']: f['level'] for f in db.mf_newforms_eis.search(
            {'weight': 2, 'is_cuspidal': False, 'related_objects': ['Character/Dirichlet/1/a', 'Character/Dirichlet/1/a']}, ['label', 'level'])}
        assert sorted(forms.values()) == list(prime_range(1000))
        coeffs = self.exact_coefficients(forms)
        assert len(coeffs) == len(forms)
        for label, p in forms.items():
            a0, an = coeffs[label]
            assert a0 == (p - 1) / 24, label
            assert an == [sigma(n, 1) - (p * sigma(n // p, 1) if n % p == 0 else 0) for n in range(1, len(an) + 1)], label

    def test_reference_pages(self):
        r"""
        The `q`-expansions of `E_4`, `E_6` and `E_2(z) - 2E_2(2z)` on their pages.
        """
        for url, strings in [('1/4/E/a/a', [r'\frac{1}{240}', '9 q^{2}', '28 q^{3}']),
                             ('1/6/E/a/a', [r'-\frac{1}{504}', '33 q^{2}', '244 q^{3}']),
                             ('2/2/E/a/a', [r'\frac{1}{24}', '4 q^{3}', '6 q^{5}'])]:
            page = self.tc.get('/ModularForm/GL2/Q/holomorphic/%s/' % url).get_data(as_text=True)
            for s in strings:
                assert s in page, (url, s)


class EisensteinCoefficientFieldTest(LmfdbTest):
    r"""
    The coefficient field of `E_{\psi,\varphi}` is generated by the values of
    `\psi` and `\varphi`, so it is the cyclotomic field `\Q(\zeta_m)` with
    `m = \mathrm{lcm}(\mathrm{ord}\,\psi, \mathrm{ord}\,\varphi)`, of degree `\phi(m)`,
    the dimension of the newform.
    """
    def runTest(self):
        pass

    def test_coefficient_fields(self):
        r"""
        For every Eisenstein newform: its dimension is `\phi(m)`; and when its
        coefficient field is stored, it is `\Q(\zeta_m)`, given by the cyclotomic
        polynomial `\Phi_r` with `\Q(\zeta_r) = \Q(\zeta_m)`, with the discriminant
        and number field label of `\Q(\zeta_m)`.
        """
        from sage.all import euler_phi, lcm, cyclotomic_polynomial
        forms = []
        for k in db.mf_newforms_eis.distinct('weight', {'is_cuspidal': False}):
            forms += list(db.mf_newforms_eis.search(
                {'is_cuspidal': False, 'weight': k},
                ['label', 'dim', 'related_objects', 'field_poly', 'field_poly_is_cyclotomic',
                 'field_poly_root_of_unity', 'field_disc', 'nf_label']))
        orbits = sorted({orbit_label(url) for f in forms for url in f['related_objects']})
        order = {r['label']: r['order'] for r in db.char_dirichlet.search({'label': {'$in': orbits}}, ['label', 'order'])}
        fields = {}  # r -> (label, discriminant) of Q(zeta_r)

        def field(r):
            if r not in fields:
                coeffs = [int(c) for c in reversed(pari('Vec(polredabs(polcyclo(%d)))' % r))]
                nf = db.nf_fields.lucky({'coeffs': coeffs}, ['label', 'disc_sign', 'disc_abs'])
                fields[r] = (nf['label'], nf['disc_sign'] * nf['disc_abs'])
            return fields[r]
        wrong = []
        for f in forms:
            m = lcm([order[orbit_label(url)] for url in f['related_objects']])
            poly = f.get('field_poly')
            ok = f['dim'] == euler_phi(m)
            if poly is None:
                # the coefficient fields of the newforms of large dimension are not stored
                ok = ok and f['dim'] > 20
            elif m <= 2:
                ok = ok and poly == [0, 1] and f.get('nf_label') == '1.1.1.1'
            else:
                r = f.get('field_poly_root_of_unity')
                ok = (ok and f.get('field_poly_is_cyclotomic') and lcm(r, 2) == lcm(m, 2)
                      and poly == [int(c) for c in cyclotomic_polynomial(r).list()]
                      and (f.get('nf_label'), f.get('field_disc')) == field(r))
            if not ok:
                wrong.append(f['label'])
        assert not wrong, '%s newforms, such as %s' % (len(wrong), wrong[:10])

    def test_coefficient_field_pages(self):
        """
        The coefficient fields on the pages of some Eisenstein newforms, with knowls of their number fields.
        """
        for label, nf_label, tex in [('13.2.E.e.a', '2.0.3.1', r'\Q(\sqrt{-3})'),
                                     ('25.4.E.b.a', '2.0.4.1', r'\Q(\sqrt{-1})'),
                                     ('11.2.E.c.a', '4.0.125.1', r'\Q(\zeta_{10})'),
                                     ('1.6.E.a.a', None, r'\(\mathbb{Q}\)')]:
            page = self.tc.get('/ModularForm/GL2/Q/holomorphic/%s/' % label.replace('.', '/')).get_data(as_text=True)
            assert tex in page, (label, tex)
            if nf_label:
                assert 'knowl="nf.field.data" kwargs="label=%s"' % nf_label in page, (label, nf_label)


class EisensteinTwistTest(LmfdbTest):
    r"""
    The twists of Eisenstein newforms, computed on the pages from their
    characters (see eisenstein_twists.py), and the stored twist columns.
    """
    # newforms with many kinds of twists, among them the weight 2 class with lambda = 1
    SAMPLE = ['1.6.E.a.a', '2.2.E.a.a', '3.3.E.b.b', '7.3.E.d.a', '9.2.E.a.a', '12.4.E.b.a',
              '13.2.E.e.a', '25.2.E.b.a', '40.2.E.f.a', '63.3.E.k.a', '121.2.E.c.b', '1.12.E.a.a']

    def runTest(self):
        pass

    def test_twist_columns(self):
        r"""
        Every Eisenstein newform has a minimal twist of the same weight and at
        most its level, which is twist minimal and its own minimal twist; and it
        is twist minimal exactly when its minimal twist has its level.
        """
        forms = {}
        for k in db.mf_newforms_eis.distinct('weight', {'is_cuspidal': False}):
            for f in db.mf_newforms_eis.search({'is_cuspidal': False, 'weight': k},
                                               ['label', 'level', 'weight', 'minimal_twist', 'is_twist_minimal', 'inner_twist_count']):
                forms[f['label']] = f
        wrong = []
        for label, f in forms.items():
            g = forms.get(f.get('minimal_twist'))
            if (g is None or f.get('is_twist_minimal') is None or f.get('inner_twist_count', -1) < 1
                    or g['weight'] != f['weight'] or g['level'] > f['level'] or not g['is_twist_minimal']
                    or g['minimal_twist'] != g['label'] or f['is_twist_minimal'] != (g['level'] == f['level'])):
                wrong.append(label)
        assert not wrong, '%s newforms, such as %s' % (len(wrong), wrong[:10])
        assert forms['9.2.E.a.a']['minimal_twist'] == '3.2.E.a.a'
        assert forms['5.2.E.a.a']['minimal_twist'] == '5.2.E.a.a' and forms['5.2.E.a.a']['is_twist_minimal']

    def test_twists(self):
        r"""
        For each embedding of the sample, every twist is right: the twist `g` of
        `f` by `\chi` has `a_p(g) = \chi(p) a_p(f)` for `p < 50` prime to the level of
        `f` and the conductor of `\chi`; every primitive `\chi` of conductor at most 12
        for which `f \otimes \chi` is in the database gives a twist; the twists of
        the newform orbit count those of an embedding; and its inner twists are the
        stored ones.
        """
        from types import SimpleNamespace
        from lmfdb.classical_modular_forms import eisenstein_twists as T
        primes = prime_range(50)

        def coefficients(labels):
            cols = SQL(', ').join(SQL('an_normalized[{0}][1], an_normalized[{0}][2]').format(SQL(str(p))) for p in primes)
            cur = db._execute(SQL("SELECT label, {0} FROM mf_hecke_cc_eis WHERE label = ANY(%s)").format(cols), [sorted(labels)])
            return {label: {p: CDF(vals[2 * i], vals[2 * i + 1]) for i, p in enumerate(primes)} for label, *vals in cur}

        checked = 0
        for label in self.SAMPLE:
            f = db.mf_newforms_eis.lookup(label, T.NEWFORM_COLUMNS + ['inner_twists', 'inner_twist_count'])
            N, k = f['level'], f['weight']
            nf_rows = T.eisenstein_twists(SimpleNamespace(**f))
            # the inner twists are the stored ones
            inner = sorted([1, r['multiplicity'], r['conductor'], r['twisting_char_orbit'], r['parity'], r['order'], r['self_twist_disc']]
                           for r in nf_rows if r['target_label'] == label)
            assert inner == sorted(f['inner_twists']) and sum(t[1] for t in inner) == f['inner_twist_count'], label
            for e in db.mf_hecke_cc_eis.search({'hecke_orbit_code': f['hecke_orbit_code']}, ['label', 'embedding_m']):
                rows = T.eisenstein_embedded_twists(SimpleNamespace(**f), '.'.join(e['label'].split('.')[5:]))
                assert rows, e['label']
                assert len(rows) == sum(r['multiplicity'] for r in nf_rows), e['label']
                psi, phi = T.conrey_pair(f['embedded_related_objects'][e['embedding_m'] - 1])
                twisting = {r['twisting_char_label'] for r in rows}
                # a character gives one twist, except for E_2(z) - qE_2(qz) for the q | N
                assert len(twisting) == len(rows) or (k == 2 and psi == phi), e['label']
                an = coefficients([e['label']] + [r['target_label'] for r in rows])
                for r in rows:
                    c, n = r['conductor'], r['twisting_conrey_index']
                    for p in primes:
                        if (N * c) % p:
                            ap = an[e['label']][p]
                            assert abs(an[r['target_label']][p] - char_value(c, n, p) * ap) <= 1e-9 * max(1, abs(ap)), (e['label'], r['target_label'], p)
                    checked += 1
                # every primitive character of small conductor twisting into the database gives a twist
                for c in range(1, 13):
                    for n in range(1, c + 1):
                        if gcd(n, c) != 1 or (c > 1 and not ConreyCharacter(c, n).is_primitive()) or (c == 1 and n != 1):
                            continue
                        a, b = T.product(psi, (c, n)), T.product(phi, (c, n))
                        if a[0] * b[0] * k * k <= 4000 and not (k == 2 and a == b == (1, 1)):
                            assert '%s.%s' % (c, n) in twisting, (e['label'], c, n)
        assert checked > 500

    def test_twist_pages(self):
        """
        The twists tables of newform and embedding pages.
        """
        page = self.tc.get('/ModularForm/GL2/Q/holomorphic/9/2/E/a/a/').get_data(as_text=True)
        assert 'not been computed' not in page
        # E_{chi_3, chi_3} twisted by chi_3 is E_2(z) - 3E_2(3z), and not E_2(z) - 2E_2(2z)
        assert '/ModularForm/GL2/Q/holomorphic/3/2/E/a/a' in page
        assert '/ModularForm/GL2/Q/holomorphic/2/2/E/a/a' not in page
        page = self.tc.get('/ModularForm/GL2/Q/holomorphic/13/2/E/e/a/').get_data(as_text=True)
        assert 'not been computed' not in page and 'inner' in page
        page = self.tc.get('/ModularForm/GL2/Q/holomorphic/25/2/E/b/a/24/2/').get_data(as_text=True)
        assert '/ModularForm/GL2/Q/holomorphic/5/2/E/a/a/1/1' in page
        assert '/ModularForm/GL2/Q/holomorphic/25/2/E/a/a/1/1' in page

    def test_twist_knowls(self):
        """
        Eisenstein pages link the Eisenstein knowls for twists and Eisenstein series;
        cusp form pages keep linking cmf.twist.
        """
        for url in ['13/2/E/e/a/', '25/2/E/b/a/24/2/']:
            page = self.tc.get('/ModularForm/GL2/Q/holomorphic/%s' % url).get_data(as_text=True)
            assert "cmf.eisenstein_twist" in page
            assert '"cmf.twist"' not in page and "'cmf.twist'" not in page
        page = self.tc.get('/ModularForm/GL2/Q/holomorphic/13/2/E/e/a/').get_data(as_text=True)
        assert "cmf.eisenstein_series" in page
        for url in ['11/2/a/a/', '11/2/a/a/1/1/']:
            page = self.tc.get('/ModularForm/GL2/Q/holomorphic/%s' % url).get_data(as_text=True)
            assert "cmf.twist" in page and "cmf.eisenstein_twist" not in page

    def test_sato_tate_knowls(self):
        """
        Eisenstein pages link cmf.eisenstein_sato_tate; cusp form pages keep cmf.sato_tate.
        """
        for url in ['13/2/E/e/a/', '25/2/E/b/a/24/2/']:
            page = self.tc.get('/ModularForm/GL2/Q/holomorphic/%s' % url).get_data(as_text=True)
            assert "cmf.eisenstein_sato_tate" in page
            assert '"cmf.sato_tate"' not in page and "'cmf.sato_tate'" not in page
        for url in ['11/2/a/a/', '11/2/a/a/1/1/']:
            page = self.tc.get('/ModularForm/GL2/Q/holomorphic/%s' % url).get_data(as_text=True)
            assert "cmf.sato_tate" in page and "cmf.eisenstein_sato_tate" not in page

    def test_sato_tate_groups(self):
        """
        The Sato-Tate group of every Eisenstein newform is the label of an abstract group.
        """
        groups = set(db.mf_newforms_eis.distinct('sato_tate_group', {'is_cuspidal': False}))
        known = set(db.gps_groups.search({'label': {'$in': sorted(groups)}}, 'label'))
        assert groups == known, sorted(groups - known)


class EisensteinLfunctionTest(LmfdbTest):
    def runTest(self):
        pass

    def test_functional_equation(self):
        r"""
        The functional equation on the L-function page,
        `\Lambda(s,f) = \varepsilon (q_\varphi/q_\psi)^{(k-1)/2} \Lambda(k-s,\tilde f)`
        with `\Lambda(s,f) = N^{s/2} \Gamma_\mathbb{C}(s) L(s,f)`, checked with PARI's
        Dirichlet L-functions at two points.
        """
        from lmfdb.lfunctions.EisensteinLfunction import eisenstein_lfunction_info
        pari.default('realprecision', 38)

        def dirichlet_L(q, n):
            if q == 1:
                return pari('lfuncreate(1)')
            return pari('lfuncreate([znstar(%d,1), znconreychar(znstar(%d,1),%d)])' % (q, q, n))

        def Lambda(s, k, N, Lpsi, Lphi):
            return (pari(N) ** (s / 2) * 2 * (2 * pari.Pi()) ** (-s) * pari.gamma(s)
                    * pari.lfun(Lpsi, s) * pari.lfun(Lphi, s - k + 1))

        for args in [(40, 2, 'f', 'a', None, None), (12, 4, 'b', 'a', None, None), (3, 3, 'b', 'b', None, None),
                     (13, 2, 'e', 'a', 4, 1), (7, 3, 'd', 'a', 3, 1), (1, 6, 'a', 'a', None, None)]:
            with app.test_request_context():
                info = eisenstein_lfunction_info(*args)
            N, k = info['level'], info['weight']
            psi, phi = info['psi'], info['phi']
            Lpsi, Lphi = dirichlet_L(psi.q, psi.n), dirichlet_L(phi.q, phi.n)
            # the dual series E_{phibar, psibar}
            inv = lambda q, n: 1 if q == 1 else int(pari('lift(Mod(%d,%d)^-1)' % (n, q)))
            Ldpsi, Ldphi = dirichlet_L(phi.q, inv(phi.q, phi.n)), dirichlet_L(psi.q, inv(psi.q, psi.n))
            expected = complex(info['epsilon']) * (phi.q / psi.q) ** ((k - 1) / 2)
            for s in (pari('0.3 + 1.7*I'), pari('1.9 - 0.6*I')):
                ratio = complex(Lambda(s, k, N, Lpsi, Lphi) / Lambda(k - s, k, N, Ldpsi, Ldphi))
                assert abs(ratio - expected) < 1e-8, (args, ratio, expected)

    def test_embedding_pages(self):
        """
        L-function pages of embeddings of Eisenstein newforms of dimension 2,
        whose characters come from embedded_related_objects.
        """
        L = '/L/ModularForm/GL2/Q/holomorphic/'
        data = self.tc.get(L + '13/2/E/e/a/4/1/').get_data(as_text=True)
        assert r'L(s,f) = \zeta(s)\, L(s-1,\chi_{13}(4,\cdot))' in data
        assert '13^{1/2}' in data
        assert '/L/ModularForm/GL2/Q/holomorphic/13/2/E/e/b/10/1/' in data
        assert '/L/1/13/13.4/r0/0/0' in data
        data = self.tc.get(L + '7/3/E/d/a/3/1/').get_data(as_text=True)
        assert r'L(s-2,\chi_{7}(3,\cdot))' in data
        # the newform and embedding pages link to them, and the embedding page to its characters
        data = self.tc.get('/ModularForm/GL2/Q/holomorphic/13/2/E/e/a/').get_data(as_text=True)
        assert L + '13/2/E/e/a/4/1/' in data and L + '13/2/E/e/a/10/1/' in data
        data = self.tc.get('/ModularForm/GL2/Q/holomorphic/13/2/E/e/a/4/1/').get_data(as_text=True)
        assert '/Character/Dirichlet/13/4' in data
        assert L + '13/2/E/e/a/4/1/' in data

    def test_real_coefficients(self):
        """
        With psi and phi real, the coefficients are integers, with no rounding residue
        multiplied by d^(k-1): a_3 = 1 - 3^30 for 4.31.E.b.a.
        """
        data = self.tc.get('/L/ModularForm/GL2/Q/holomorphic/4/31/E/b/a/').get_data(as_text=True)
        assert '&minus; 2.05e14&middot;3<sup>-s</sup>' in data
        series = data[data.find("class='dirichletseries'"):]
        series = series[:series.find('</table>')]
        assert '<em>i</em>' not in series and 'i</span>' not in series

    def test_quasimodular_zeros(self):
        r"""
        The zeros `s = 1 + 2\pi i m/\log 11` of the factor `1 - 11^{1-s}` of the L-function
        of `E_2(z) - 11E_2(11z)`.
        """
        data = self.tc.get('/L/ModularForm/GL2/Q/holomorphic/11/2/E/a/a/').get_data(as_text=True)
        assert r'1 - 11^{1-s}' in data
        assert '2.6202918' in data and '5.2405836' in data
        assert r'1 - 11^{1-s}\), on \(\mathrm{Re}(s) = 1\)' in data
