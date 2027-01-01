import re
from urllib.parse import quote

from lmfdb.tests import LmfdbTest

class CmfTest(LmfdbTest):
    def runTest(self):
        pass

    def test_expression_divides(self):
        # checks search of conductors dividing 1000
        self.check_args('/ModularForm/GL2/Q/holomorphic/?level_type=divides&level=1000&is_cuspidal=no', '40.2.E.f.a')

    def test_browse_page(self):
        r"""
        Check that browsing has the added option Is cuspidal
        """
        data = self.tc.get("/ModularForm/GL2/Q/holomorphic/").get_data(as_text=True)
        assert 'Is cuspidal' in data

    def test_dynamic_stats(self):
        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/dynamic_stats?char_order=2&col1=level&buckets1=1-1000%2C1001-10000&proportions=recurse&col2=weight&buckets2=1-8%2C9-316&search_type=DynStats&is_cuspidal=Any")
        data = page.get_data(as_text=True)
        # Cusp forms and Eisenstein series together; test_cmf.test_dynamic_stats has the cusp forms alone
        for x in ["19943", "24174", "6448", "30.67%", "16.84%", "13.26%"]:
            assert x in data

    def test_sidebar(self):
        data = self.tc.get("/ModularForm/GL2/Q/holomorphic/Labels").get_data(as_text=True)
        assert 'Labels for classical modular forms' in data
        # Making sure that this is the version containing Eisenstein labels
        assert 'Eisenstein' in data
        data = self.tc.get("/ModularForm/GL2/Q/holomorphic/Completeness").get_data(as_text=True)
        assert "Completeness of classical modular form data" in data
        # Making sure that this is the version containing Eisenstein information
        assert "Eisenstein newforms" in data
        data = self.tc.get("/ModularForm/GL2/Q/holomorphic/Reliability").get_data(as_text=True)
        assert "Reliability of classical modular form data" in data
        # Making sure that this is the version containing Eisenstein information
        assert "Eisenstein newforms" in data
        data = self.tc.get("/ModularForm/GL2/Q/holomorphic/Source").get_data(as_text=True)
        assert "Source of classical modular form data" in data
        # Making sure that this is the version containing Eisenstein information
        assert "Eisenstein newforms" in data
    
    def test_eisenstein_space_downloads(self):
        """
        Trace and data pages of Eisenstein Gamma1 spaces N.k.E and newspaces N.k.E.c,
        whose labels have as many parts as those of cuspidal newspaces and newforms.
        """
        P = '/ModularForm/GL2/Q/holomorphic/'
        # The trace form of E_4 has a_n = sigma_3(n)
        for label in ['1.4.E', '1.4.E.a']:
            page = self.tc.get(P + 'download_traces/' + label)
            assert page.status_code == 200
            assert '[0, 1, 9, 28, 73, 126, 252, 344, 585, 757,' in page.get_data(as_text=True)
        for url in ['download_traces/13.2.E', 'download_traces/13.2.E.e', 'data/1.4.E', 'data/13.2.E']:
            assert self.tc.get(P + url).status_code == 200
        assert self.tc.get(P + 'data/1.70.E').status_code == 404

    def test_eisenstein_lfunction(self):
        """
        L-function pages of Eisenstein newforms, put together from the stored
        Dirichlet L-functions of their two characters.
        """
        L = '/L/ModularForm/GL2/Q/holomorphic/'
        # E_6: zeta(s) zeta(s-5), which vanishes at the center s = 3 since zeta(-2) = 0
        data = self.tc.get(L + '1/6/E/a/a/').get_data(as_text=True)
        assert r'L(s,f) = \zeta(s)\, \zeta(s-5)' in data
        assert r'\varepsilon = -1' in data
        assert 'Analytic rank' in data and r'<td>\(1\)</td>' in data
        assert 'center \\(s = 3\\)' in data
        # the explanations are in the knowl lfunction.eisenstein, not on the page
        assert 'Fricke involution' not in data and 'trivial zero of a factor' not in data
        # E_2(z) - 11 E_2(11z) has an extra Euler factor at 11, and is its own dual
        data = self.tc.get(L + '11/2/E/a/a/').get_data(as_text=True)
        assert r'\left(1 - 11^{1-s}\right) \zeta(s)\, \zeta(s-1)' in data
        assert r'\Lambda(s) = \Lambda(2-s)' in data
        # characters of different moduli: the dual series swaps them
        data = self.tc.get(L + '40/2/E/f/a/').get_data(as_text=True)
        assert r'L(s,\chi_{8}(5,\cdot))\, L(s-1,\chi_{5}(4,\cdot))' in data
        assert r'\left(\tfrac{5}{8}\right)^{1/2}' in data
        assert '/L/ModularForm/GL2/Q/holomorphic/40/2/E/f/b/29/1/' in data
        assert '/L/1/2e3/8.5/r0/0/0' in data
        # the newform page links to its L-function
        data = self.tc.get('/ModularForm/GL2/Q/holomorphic/1/6/E/a/a/').get_data(as_text=True)
        assert '/L/ModularForm/GL2/Q/holomorphic/1/6/E/a/a/' in data
        # a Galois orbit of dimension 2 has an L-function for each embedding, not for the orbit
        assert self.tc.get(L + '13/2/E/e/a/').status_code == 404
        assert self.tc.get(L + '1/70/E/a/a/').status_code == 404

    def test_lfunction_invalid_urls(self):
        r"""
        L-function URLs of Eisenstein newforms or embeddings not in the database give
        a 404, not a server error.
        """
        from lmfdb.lfunctions.EisensteinLfunction import (
            EisensteinLfunctionError, _character_pair, _parse_dirichlet_url)
        L = '/L/ModularForm/GL2/Q/holomorphic/'
        for url in ['13/2/E/e/z/', '13/2/E/e/a/4/99/', '13/2/E/e/a/5/1/', '13/3/E/e/a/4/1/', '7/4/E/a/a/']:
            assert self.tc.get(L + url).status_code == 404, url
        # the data the pages are built from, if incomplete, raises the error handled as a 404
        for bad in ['Character/Dirichlet/13', 'Character/Hecke/13/4']:
            try:
                _parse_dirichlet_url(bad)
                assert False, bad
            except EisensteinLfunctionError:
                pass
        try:
            _character_pair({'label': '13.2.E.e.a', 'dim': 2, 'embedded_related_objects': None},
                            {'label': '13.2.E.e.a.4.1', 'embedding_m': 1})
            assert False
        except EisensteinLfunctionError:
            pass

    def test_badp(self):
        data = self.tc.get("/ModularForm/GL2/Q/holomorphic/?level_primes=7&count=100&is_cuspidal=no").get_data(as_text=True)
        assert '7.2.E.a.a' in data
        assert '21.2.E.g.d' in data
    
    def test_level_bread(self):
        # At the moment testing data with Nk^2 <= 1000
        # update when loading more data
        page = self.tc.get('/ModularForm/GL2/Q/holomorphic/248/?is_cuspidal=no',
                           follow_redirects=True)
        assert '248.2.E.bc.d' in page.get_data(as_text=True)
        assert r'\Q(\zeta_{15})' in page.get_data(as_text=True)
        assert '248.2.E.v.d' in page.get_data(as_text=True)
        assert r'\Q(\zeta_{10})' in page.get_data(as_text=True)
        assert '248.2.E.q.d' in page.get_data(as_text=True)
        assert r'\Q(\sqrt{-3})' in page.get_data(as_text=True)
        page = self.tc.get('/ModularForm/GL2/Q/holomorphic/248/?weight=10&level=9&is_cuspidal=Any', follow_redirects=True)
        assert 'Results (7 matches)' in page.get_data(as_text=True)
        assert '9.10.E.c.b' in page.get_data(as_text=True)
        assert '1023' in page.get_data(as_text=True)

    def test_many(self):
        r"""
        The pages of the Eisenstein spaces `/{N}/{k}/E/` with `N k^2 \le 4000` and `k > 1`, each
        listing all its newforms. By default, a deterministic sample of about 90 spaces (those
        of level at most 2 and weight at most 12, and every 40th of the others), which takes about
        a minute; set the environment variable ``LMFDB_EISENSTEIN_FULL_SWEEP=1`` to check all
        2,500 or so of them (about 40 minutes), before a release.
        """
        import os
        from collections import defaultdict
        from lmfdb import db
        full = os.environ.get('LMFDB_EISENSTEIN_FULL_SWEEP') == '1'
        newforms = defaultdict(list)
        for f in db.mf_newforms_eis.search({'is_cuspidal': False, 'weight': {'$gt': 1}}, ['label', 'level', 'weight']):
            newforms[f['level'], f['weight']].append(f['label'])
        spaces = [(N, k) for k in range(2, 64) for N in range(1, 4000 // k**2 + 1)]
        if not full:
            spaces = [(N, k) for i, (N, k) in enumerate(spaces) if (N <= 2 and k <= 12) or i % 40 == 0]
        assert len(spaces) > 80
        for N, k in spaces:
            url = "/ModularForm/GL2/Q/holomorphic/{0}/{1}/E/".format(N, k)
            rv = self.tc.get(url, follow_redirects=True)
            self.assertTrue(rv.status_code == 200, "Request failed for {0}".format(url))
            page = rv.get_data(as_text=True)
            assert '%s.%s' % (N, k) in page, url
            for label in newforms[N, k]:
                assert label in page, (url, label)

    def test_favorite(self):
        r"""
        Jump box and direct URLs for canonical Eisenstein newforms and newspaces (cf. test_cmf.test_favorite).
        """
        favorite_newform_eis_labels = [
            [('1.4.E.a.a','First Level 1 form'),
             ('1.6.E.a.a','First weight 6 form'),
             ('2.2.E.a.a','First weight 2 form'),
            ],
            [
            ]
        ]
        favorite_space_eis_labels = [
            [
                ('1.4.E.a', 'E4 trivial-character Eisenstein newspace'),
                ('1.6.E.a', 'E6 trivial-character Eisenstein newspace'),
                ('2.2.E.a', 'First level-2 weight-2 Eisenstein newspace'),
            ],
        ]
        for l in favorite_newform_eis_labels:
            for elt, desc in l:
                page = self.tc.get("/ModularForm/GL2/Q/holomorphic/?jump=%s" % elt, follow_redirects=True)
                assert ("Newform orbit %s" % elt) in page.get_data(as_text=True)
                # redirect to the same page
                page = self.tc.get("/ModularForm/GL2/Q/holomorphic/%s" % elt, follow_redirects=True)
                assert ("Newform orbit %s" % elt) in page.get_data(as_text=True)
        for l in favorite_space_eis_labels:
            for elt, desc in l:
                page = self.tc.get("/ModularForm/GL2/Q/holomorphic/?jump=%s" % elt, follow_redirects=True)
                assert elt in page.get_data(as_text=True)
                # redirect to the same page
                assert "Space of modular forms of " in page.get_data(as_text=True)
                page = self.tc.get("/ModularForm/GL2/Q/holomorphic/%s" % elt, follow_redirects=True)
                assert elt in page.get_data(as_text=True)
                assert "Space of modular forms of " in page.get_data(as_text=True)

    def test_tracehash(self):
        for t, l in [[403497602495279600, '1.4.E.a.a'], [0, 'not found']]:
            page = self.tc.get("/ModularForm/GL2/Q/holomorphic/?jump=%%23%d" % t, follow_redirects=True)
            assert l in page.get_data(as_text=True)

    def test_jump(self):
        for j, l in [['13.2.E','13.2.E.c.a'], # testing Eisenstein labels vs dirichlet character labels - 'e' vs 'E'
                     ['13.2.e', '13.2.e.a'], 
                     ['2.2.E.1.a', '3.6.a.a'], # 3.6.a.a appears as the example for the jump box
                     ['55.3.E.d', '55.3.E.d'], 
                     # ['55.3.E.54', '55.3.E.d'], # This was done for cmf only for backward compatibility - so we do not support it for eisenstein
                     ['20.5.E', '20.5.E'], 
                     ['yes&is_cuspidal=no','2.2.E.a.a'], 
                     ['yes&weight=3&is_cuspidal=no','3.3.E.b.a'], 
                     ['yes&weight=-2&is_cuspidal=no', 'There are no newforms specified by the query']]:
            page = self.tc.get("/ModularForm/GL2/Q/holomorphic/?jump=%s" % j, follow_redirects=True)
            assert l in page.get_data(as_text=True)

    def test_failure(self):
        r"""
        Check that bad inputs are handled correctly
        """
        page = self.tc.get('/ModularForm/GL2/Q/holomorphic/983/2000/E/c/a/', follow_redirects=True) 
        assert "Level and weight too large" in page.get_data(as_text=True)
        assert "for non trivial character." in page.get_data(as_text=True)
        page = self.tc.get('/ModularForm/GL2/Q/holomorphic/1000/4000/E/a/a/', follow_redirects=True)
        assert "Level and weight too large" in page.get_data(as_text=True)
        assert " for trivial character." in page.get_data(as_text=True)
        page = self.tc.get('/ModularForm/GL2/Q/holomorphic/100/2/E/a/a/', follow_redirects=True)
        assert "The newform 100.2.E.a.a is not in the database" in page.get_data(as_text=True)
        page = self.tc.get('/ModularForm/GL2/Q/holomorphic/?level=1000&weight=3-&is_cuspidal=no', follow_redirects=True)
        assert "No matches" in page.get_data(as_text=True)

    def test_E4(self):
        r"""
        Check that E4 is ok....
        """
        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/1/4/E/")
        assert '1.4.E.a.a' in page.get_data(as_text=True)
        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/1/4/E/a/")
        assert '1.4.E.a.a' in page.get_data(as_text=True)
        assert '240' in page.get_data(as_text=True)
        assert '344' in page.get_data(as_text=True)
        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/1/4/E/a/a/")
        assert '1/240' in page.get_data(as_text=True)
        assert '9 q^{2}' in page.get_data(as_text=True)

    def test_level2(self):
        r"""
        Check that the weight 2 form of level 2 works.
        """
        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/2/2/E/a/a/")
        assert '24' in page.get_data(as_text=True)
        assert '4 q^{3}' in page.get_data(as_text=True)

    def test_triv_character(self):
        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/9/4/E/a/a/")
        assert r'344 q^{7}' in page.get_data(as_text=True)
        assert r'288 q^{3}' not in page.get_data(as_text=True) # Verifying this is not the level 1 E4 form
        assert '1134' in page.get_data(as_text=True)
        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/25/8/E/a/a/")
        assert '2113665 q^{8}' in page.get_data(as_text=True)
        assert '36130444' in page.get_data(as_text=True)

    def test_non_triv_character(self):
        r"""
        Check that non-trivial characters are also working.
        """
        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/13/2/E/e/a/")
        assert r'\Q(\sqrt{-3})' in page.get_data(as_text=True)
        assert r'7 q^{6}' in page.get_data(as_text=True)
        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/25/4/E/b/a/")
        assert r'1514 q^{9}' in page.get_data(as_text=True)
        assert r'\Q(\sqrt{-1})' in page.get_data(as_text=True)
        assert r'25' in page.get_data(as_text=True)

    def test_get_args(self):
        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/13/10/E/b/")
        assert '40353606' in page.get_data(as_text=True)
        assert '-40353606' in page.get_data(as_text=True)

    def test_empty(self):
        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/2/8/E/a/")
        assert 'The following table gives the dimensions of various' in page.get_data(as_text=True)
        assert 'subspaces' in page.get_data(as_text=True)
        assert r'\(M_{8}(\Gamma_0(2))\)' in page.get_data(as_text=True)
        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/12/3/E/a/")
        assert 'weight is odd while the character is ' in page.get_data(as_text=True)
        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/12/6/E/a/")
        page_text = page.get_data(as_text=True)
        for elt in ['Decomposition', r'E_{6}^{\mathrm{old}}(\Gamma_0(12))', 'lower level spaces']:
            assert elt in page_text
        # Sublevel 1 contributes the weight-6 Eisenstein series E_6 as a newform.
        assert r'E_{6}^{\mathrm{new}}(\Gamma_0(1))' in page_text

    def test_not_in_db(self):
        # The following redirects to "ModularForm/GL2/Q/holomorphic/12000/12/E/"
        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/12000/12/E/")
        assert 'Space not in database' in page.get_data(as_text=True)
        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/12000/12/E/a/")
        assert 'Space 12000.12.E.a not found' in page.get_data(as_text=True)

    def test_character_validation(self):
        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/12/10/E/e/")
        assert 'Space 12.10.E.e not found' in page.get_data(as_text=True)
        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/12/10/E/c/")
        assert 'since the weight is even while the character is' in page.get_data(as_text=True)

    def test_decomposition(self):
        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/6/12/E/", follow_redirects=True)
        assert r'Decomposition</a> of \(E_{12}^{\mathrm{old}}(\Gamma_1(6))\)' in page.get_data(as_text=True)
        page = self.tc.get('ModularForm/GL2/Q/holomorphic/38/9/E/')
        for elt in map(str,[378, 120, 258, 342, 120, 222, 36]):
            assert elt in page.get_data(as_text=True)
        for elt in ['Decomposition', r"E_{9}^{\mathrm{old}}(\Gamma_1(38))", "lower level spaces"]:
            assert elt in page.get_data(as_text=True)
        decomposition = r"""
<div class="center">
  \( E_{9}^{\mathrm{old}}(\Gamma_1(38)) \cong \) <a href=/ModularForm/GL2/Q/holomorphic/1/9/E/>\(E_{9}^{\mathrm{new}}(\Gamma_1(1))\)</a>\(^{\oplus 4}\)\(\oplus\)<a href=/ModularForm/GL2/Q/holomorphic/2/9/E/>\(E_{9}^{\mathrm{new}}(\Gamma_1(2))\)</a>\(^{\oplus 2}\)\(\oplus\)<a href=/ModularForm/GL2/Q/holomorphic/19/9/E/>\(E_{9}^{\mathrm{new}}(\Gamma_1(19))\)</a>\(^{\oplus 2}\)
</div>
"""
        assert decomposition in page.get_data(as_text=True)
        page = self.tc.get('ModularForm/GL2/Q/holomorphic/19/6/E', follow_redirects=True)
        assert r'Decomposition</a> of \(E_{6}^{\mathrm{new}}(\Gamma_1(19))\)' in page.get_data(as_text=True)
        for elt in map(str,[84,82,2,66,0,18,16,2]):
            assert elt in page.get_data(as_text=True)
        for elt in ['19.6.E.a', '19.6.E.c', '19.6.E.e']:
            assert elt in page.get_data(as_text=True)
            if elt != '19.6.E.a':
                assert elt + '.a' in page.get_data(as_text=True)
                assert elt + '.b' in page.get_data(as_text=True)

    # is_maximal test awaits updating the column is_maximal in the table mf_newforms_eis

    def test_dim_table(self):
        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/?weight=12&level=23&search_type=Dimensions&is_cuspidal=no", follow_redirects=True)
        assert 'Dimension search results' in page.get_data(as_text=True)
        assert '20' in page.get_data(as_text=True) # Level 23, Weight 12

        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/?weight=12&level=1-100&search_type=Dimensions&is_cuspidal=no", follow_redirects=True)
        assert 'Dimension search results' in page.get_data(as_text=True)
        assert '20' in page.get_data(as_text=True) # Level 23, Weight 12

        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/?search_type=Dimensions&is_cuspidal=no", follow_redirects=True)
        assert 'Dimension search results' in page.get_data(as_text=True)
        assert '1-12' in page.get_data(as_text=True)
        assert '1-24' in page.get_data(as_text=True)
        assert '20' in page.get_data(as_text=True) # Level 23, Weight 12

        page = self.tc.get('/ModularForm/GL2/Q/holomorphic/?level=1-100&weight=1-20&search_type=Dimensions&is_cuspidal=no', follow_redirects=True)
        assert '22' in page.get_data(as_text=True) # Level 23, Weight 13
        assert '20' in page.get_data(as_text=True) # Level 23, Weight 12
        assert 'Dimension search results' in page.get_data(as_text=True)

        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/?level=900-1100&weight=1-12&char_order=2-&search_type=Dimensions&is_cuspidal=no", follow_redirects=True)
        assert '1120' in page.get_data(as_text=True) # Level 999, Weight 1
        assert '512' in page.get_data(as_text=True) # Level 1000, Weight 1

        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/?level=900-1100&weight=1-12&char_order=1&search_type=Dimensions&is_cuspidal=no", follow_redirects=True)
        assert 'Dimension search results' in page.get_data(as_text=True)
        assert '0' in page.get_data(as_text=True)

        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/?level=1002&weight=1&char_order=2-&search_type=Dimensions&is_cuspidal=no", follow_redirects=True)
        assert 'Dimension search results' in page.get_data(as_text=True)
        assert 'n/a' in page.get_data(as_text=True)

        page = self.tc.get('/ModularForm/GL2/Q/holomorphic/?level=7,10&weight_parity=odd&char_parity=odd&count=50&search_type=Dimensions&is_cuspidal=no')
        for elt in map(str,[0,1,3,5,7,9,11,6]):
            assert elt in page.get_data(as_text=True)
        assert 'Dimension search results' in page.get_data(as_text=True)

        page = self.tc.get('/ModularForm/GL2/Q/holomorphic/?weight_parity=odd&level=1-1000&weight=1-100&search_type=Dimensions&is_cuspidal=no')
        assert 'Error: Table too large: must have at most 10000 entries' in page.get_data(as_text=True)

        #the other dim table
        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/10/2/E/")
        assert '7' in page.get_data(as_text=True)
        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/12/2/E/")
        for elt in map(str,[9,4,5]):
            assert elt in page.get_data(as_text=True)
        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/59/8/E/")
        for elt in map(str,[1044, 1042, 2, 986, 0, 58, 56]):
            assert elt in page.get_data(as_text=True)
        for elt in ['59.8.E.a', '59.8.E.c', '59.8.E.c.a', '59.8.E.c.b']:
            assert elt in page.get_data(as_text=True)

    def test_character_parity(self):
        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/12/10/E/c/")
        assert 'since the weight is even while the character is' in page.get_data(as_text=True)
        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/12/3/E/a/")
        assert 'since the weight is odd while the character is' in page.get_data(as_text=True)

    def test_character_values_eisenstein(self):
        r"""
        Character values table on Eisenstein newform pages for nontrivial Dirichlet character
        (cf. ``test_cmf.test_character_values``). For trivial character the table is omitted
        by the template (``char_order == 1``).

        Embedded Eisenstein pages with nontrivial character are not asserted here: the
        embedded template can fail before the character-values block (separate issue).
        """
        # Dimension 1, quadratic character: one generator for \((\mathbb Z/9\mathbb Z)^\times\).
        data = self.tc.get('/ModularForm/GL2/Q/holomorphic/3/3/E/b/a/').get_data(as_text=True)
        character_values_table = r"""
<table class="ntdata">
  <tbody>
        <tr>
      <td class="dark border-right border-bottom">\(n\)</td>
      <td class="light border-bottom">\(2\)</td>    </tr>
    <tr>
      <td class="dark border-right">\(\chi(n)\)</td>
      <td class="light">\(-1\)</td>    </tr>
  </tbody>
</table>
"""
        assert character_values_table in data

        # Dimension 2, order-6 character: value on a generator mod 13.
        data = self.tc.get('/ModularForm/GL2/Q/holomorphic/13/2/E/e/a/').get_data(as_text=True)
        character_values_table = r"""
<table class="ntdata">
  <tbody>
        <tr>
      <td class="dark border-right border-bottom">\(n\)</td>
      <td class="light border-bottom">\(2\)</td>    </tr>
    <tr>
      <td class="dark border-right">\(\chi(n)\)</td>
      <td class="light">\(\zeta_{6}\)</td>    </tr>
  </tbody>
</table>
"""
        assert character_values_table in data

        # Trivial character: no "Character values" section.
        data = self.tc.get('/ModularForm/GL2/Q/holomorphic/1/4/E/a/a/').get_data(as_text=True)
        assert '<h2>Character values</h2>' not in data

    def test_hecke_charpolys_eisenstein(self):
        r"""
        Hecke characteristic polynomial block on Eisenstein newform pages
        (cf. ``test_cmf2.test_hecke_charpolys``).  For E_{psi,phi},
        a_p = psi(p) + phi(p) p^(k-1), and F_p(T) is the norm of T - a_p
        to the coefficient field.
        """
        test_data = {
            '1/4/E/a/a': [r'\( T - 9 \)', r'\( T - 28 \)', r'\( T - 344 \)'],      # sigma_3(p) = 1 + p^3
            '11/2/E/a/a': [r'\( T - 3 \)', r'\( T - 4 \)', r'\( T - 1 \)'],   # 1 + p; a_11 = 1
            '13/2/E/e/a': [r'\( T^{2} - 4T + 7 \)', r'\( (T + 4)^{2} \)', r'\( (T - 1)^{2} \)'],  # p = 2, 5, 13
        }
        for label, polys in test_data.items():
            page = self.tc.get('/ModularForm/GL2/Q/holomorphic/%s/' % label, follow_redirects=True)
            assert page.status_code == 200, label
            t = page.get_data(as_text=True)
            assert 'Hecke characteristic polynomials' in t, label
            for poly in polys:
                assert poly in t, (label, poly)

    def test_character_pair_eisenstein(self):
        r"""
        Eisenstein newform pages name the characters of `E_{\psi,\varphi}`,
        `a_n = \sum_{m \mid n} \psi(n/m) \varphi(m) m^{k-1}`, and cusp forms do not.
        """
        for label, psi, phi in [
                ('1/4/E/a/a', '1.a', '1.a'),     # E_4
                ('13/2/E/e/a', '1.a', '13.e'),
                ('35/2/E/f/a', '7.b', '5.c'),    # both characters nontrivial
                ('25/4/E/b/a', '5.c', '5.c'),
                ]:
            t = self.tc.get('/ModularForm/GL2/Q/holomorphic/%s/' % label,
                            follow_redirects=True).get_data(as_text=True)
            i = t.index(r'E_{\psi,\varphi}')
            row = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', t[i:t.index('</tr>', i)]))
            assert r'\([\psi] = \) %s and \([\varphi] = \) %s' % (psi, phi) in row, (label, row)
        # prime level, weight 2: the newform comes from the quasimodular E_2
        t = self.tc.get('/ModularForm/GL2/Q/holomorphic/7/2/E/a/a/',
                        follow_redirects=True).get_data(as_text=True)
        assert r'E_2(z) - 7 E_2(7z)' in t
        t = self.tc.get('/ModularForm/GL2/Q/holomorphic/11/2/a/a/',
                        follow_redirects=True).get_data(as_text=True)
        assert r'E_{\psi,\varphi}' not in t

    def test_dimension_eisenstein_one(self):
        r"""
        List-search correctness for **dimension 1** Eisenstein newforms
        (cf. ``test_cmf2.test_dimension``; fork issue #87).

        Checks stable ``Results (...)`` phrasing, expected labels, and (where
        the list UI exposes it) the Atkin--Lehner column header ``A-L`` at
        composite level (e.g. \(N=11\)); it is omitted for the pure level-one
        range below.
        """
        # Unique match: one dim-1 Eisenstein newform at each \((N,k)\).
        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/?level=1&weight=4&dim=1&is_cuspidal=no',
            follow_redirects=True).get_data(as_text=True)
        assert 'Results (unique match)' in page
        assert '1.4.E.a.a' in page

        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/?level=2&weight=2&dim=1&is_cuspidal=no',
            follow_redirects=True).get_data(as_text=True)
        assert 'Results (unique match)' in page
        assert '2.2.E.a.a' in page

        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/?level=11&weight=2&dim=1&is_cuspidal=no',
            follow_redirects=True).get_data(as_text=True)
        assert 'Results (unique match)' in page
        assert '11.2.E.a.a' in page
        assert 'A-L' in page

        # Exactly two Galois orbits at \((3,3)\) with ``dim=1``.
        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/?level=3&weight=3&dim=1&is_cuspidal=no',
            follow_redirects=True).get_data(as_text=True)
        assert 'Results (displaying both matches)' in page
        assert '3.3.E.b.a' in page
        assert '3.3.E.b.b' in page

        # Several dim-1 Eisenstein lines at level 1 (same spirit as ``test_dimension`` count + A-L UI).
        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/?level=1&weight=2-10&dim=1&is_cuspidal=no',
            follow_redirects=True).get_data(as_text=True)
        assert 'Results (4 matches)' in page
        for lab in ['1.4.E.a.a', '1.6.E.a.a', '1.8.E.a.a', '1.10.E.a.a']:
            assert lab in page

    def test_underlying_data_eisenstein(self):
        r"""
        Raw ``/data/<label>`` pages for Eisenstein labels (``mf_data`` route).

        Eisenstein uses ``N.k.E.\cdots`` with 2--7 dot-separated segments; the
        route must dispatch to the same ``mf_*_eis`` tables as the HTML
        newform pages (cf. ``test_cmf.test_underlying_data``). Portrait rows
        may be absent on thin mirrors, so we do not require embedded PNGs.
        """
        data = self.tc.get('/ModularForm/GL2/Q/holomorphic/data/1.4').get_data(as_text=True)
        assert 'mf_gamma1_eis' in data and 'newspace_dims' in data
        assert 'mf_gamma1_portraits' in data

        data = self.tc.get('/ModularForm/GL2/Q/holomorphic/data/1.4.E.a').get_data(as_text=True)
        assert ('mf_newspaces_eis' in data and 'num_forms' in data
                and 'mf_newspace_portraits' in data)

        # Rational level-1 orbit omits ``hecke_ring_character_values`` in ``mf_hecke_nf_eis``; use a nontrivial field example.
        # ``mf_twists_nf`` / ``mf_hecke_charpolys`` may have no rows on thin mirrors; only require the table links.
        data = self.tc.get('/ModularForm/GL2/Q/holomorphic/data/13.2.E.e.a').get_data(as_text=True)
        assert ('mf_newforms_eis' in data and 'field_disc_factorization' in data
                and 'mf_hecke_nf_eis' in data and 'hecke_ring_character_values' in data
                and 'mf_newspaces_eis' in data and 'num_forms' in data
                and 'mf_twists_nf' in data and 'mf_hecke_charpolys' in data
                and 'mf_newform_portraits' in data
                and 'mf_hecke_traces_eis' in data and 'trace_an' in data)

        # Embedded label has seven segments: ``N.k.E.char.hecke.conrey.embedding``.
        data = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/data/13.2.E.e.a.4.1').get_data(as_text=True)
        assert ('mf_newforms_eis' in data and 'field_disc_factorization' in data
                and 'mf_hecke_cc_eis' in data and 'an_normalized' in data
                and 'mf_newspaces_eis' in data and 'num_forms' in data
                and 'mf_twists_cc' in data and 'source_label' in data
                and 'mf_hecke_charpolys' in data
                and 'mf_newform_portraits' in data
                and 'mf_hecke_traces_eis' in data and 'trace_an' in data)

    def test_stats(self):
        r"""
        Statistics page loads for CMF (includes Eisenstein in global counts).
        """
        page = self.tc.get("/ModularForm/GL2/Q/holomorphic/stats")
        data = page.get_data(as_text=True)
        assert "Classical modular forms: Statistics" in data
        assert "Distribution" in data
        assert "proportion" in data

    def test_download_qexp_eisenstein(self):
        r"""
        Sage q-expansion downloads compile and match stored coefficients (cf. test_cmf2.test_download_qexp).
        """
        for label, exp in [
                ['1.4.E.a.a', '[9, 28, 73, 126]'],
                ['2.2.E.a.a', '[1, 4, 1, 6]'],
                ['3.3.E.b.a', '[-3, 1, 13, -24]'],
                ['11.2.E.a.a', '[3, 4, 7, 6]'],
                ['25.4.E.b.a', '[9*a, -28*a, -73, 0]'],
                ['9.4.E.a.a', '[-9, 0, 73, -126]'],
                ['1.6.E.a.a', '[33, 244, 1057, 3126]'],
                ]:
            sage_code = self.tc.get(
                '/ModularForm/GL2/Q/holomorphic/download_qexp/%s' % label,
                follow_redirects=True).get_data(as_text=True)
            assert "make_data" in sage_code
            assert "aps_data" in sage_code
            sage_code += "\n\nout = str(make_data().list()[2:6])\n"
            out = self.check_sage_compiles_and_extract_var(sage_code, 'out')
            assert str(out) == exp, (label, out, exp)
        for label in ['47.2.E.c.a']:
            page = self.tc.get(
                '/ModularForm/GL2/Q/holomorphic/download_qexp/{}'.format(label),
                follow_redirects=True)
            assert 'q-expansion not available for newform {}'.format(label) in page.get_data(as_text=True)
        # nontrivial coefficient field: only require successful compilation
        label = '13.2.E.e.a'
        sage_code = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/download_qexp/%s' % label,
            follow_redirects=True).get_data(as_text=True)
        assert "make_data" in sage_code
        sage_code += "\n\nout = str(make_data().O(20))\n"
        out = self.check_sage_compiles_and_extract_var(sage_code, 'out')
        assert 'q' in out and len(out) > 10

    def test_download_qexp_eisenstein_invalid_label(self):
        for label in ['safeboating', 'invalid.label', '11.2.E', '11.2.E.a']:
            page = self.tc.get(
                '/ModularForm/GL2/Q/holomorphic/download_qexp/%s' % label,
                follow_redirects=True)
            assert 'Invalid label: {}'.format(label) in page.get_data(as_text=True)

    def test_download_newform_eisenstein(self):
        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/download_newform/1.4.E.a.a',
            follow_redirects=True).get_data(as_text=True)
        assert '"label": "1.4.E.a.a"' in page
        assert '"level": 1' in page
        assert '"weight": 4' in page

    def test_download_traces_eisenstein(self):
        r"""
        Trace downloads for Gamma1 labels and Eisenstein newspaces (cf. test_cmf2.test_download).
        """
        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/download_traces/248.2',
            follow_redirects=True).get_data(as_text=True)
        assert 'Trace form for 248.2' in page
        assert '[0, 1020,' in page
        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/download_traces/13.2.E.e.a',
            follow_redirects=True).get_data(as_text=True)
        assert 'Trace form for 13.2.E.e.a' in page
        assert '[0, 2, 4, -1,' in page

        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/download_newspace/11.2.E.a',
            follow_redirects=True).get_data(as_text=True)
        assert 'Stored data for newspace 11.2.E.a' in page
        assert '"label": "11.2.E.a"' in page

        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/download_traces/11.2.E.a.maria.josefina',
            follow_redirects=True).get_data(as_text=True)
        assert 'Invalid label' in page
        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/download_traces/4021.2.E',
            follow_redirects=True).get_data(as_text=True)
        assert 'Label not found:' in page

    def test_expression_level_eisenstein(self):
        r"""
        Arithmetic level expressions work for Eisenstein searches (cf. test_cmf2.test_expression_level).
        """
        self.check_args(
            '/ModularForm/GL2/Q/holomorphic/?level_type=divides&level=1000&is_cuspidal=no',
            '40.2.E.f.a')

    def test_invalid_format_parameter_eisenstein(self):
        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/1/4/E/a/a/?format=txt',
            follow_redirects=True)
        data = page.get_data(as_text=True)
        assert "Invalid format parameter" in data
        assert "txt" in data
        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/2/2/E/a/a/?format=embed',
            follow_redirects=True)
        data = page.get_data(as_text=True)
        assert "Invalid format parameter" not in data

    def test_download_search_eisenstein(self):
        r"""
        Search-result downloads with ``is_cuspidal=no`` (twin of ``test_cmf2.test_download_search``).
        """
        q = {'level': 1, 'weight': 4, 'is_cuspidal': False}
        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/?Submit=sage&download=1&query='
            + quote(str(q))
            + '&search_type=Traces',
            follow_redirects=True,
        ).get_data(as_text=True)
        assert '1.4.E.a.a' in page
        assert '[1, 9, 28, 73, 126' in page

        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/?Submit=sage&download=1&query='
            + quote(str(q)),
            follow_redirects=True,
        ).get_data(as_text=True)
        assert '1.4.E.a.a' in page
        assert '"1.4.E.a.a"' in page or "'1.4.E.a.a'" in page
        assert '1.1.1.1' in page
        assert '[9, 28, 126, 344]' in page

        qspaces = {'level': 4, 'weight': 2, 'is_cuspidal': False}
        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/?Submit=gp&download=1&query='
            + quote(str(qspaces))
            + '&search_type=Spaces',
            follow_redirects=True,
        ).get_data(as_text=True)
        assert '4.2.E.a' in page
        assert '4.2.E.b' in page

    def test_random_eisenstein(self):
        r"""
        Random newform pages constrained to Eisenstein (twin of ``test_cmf2.test_random``).
        """

        def check(page):
            data = page.get_data(as_text=True)
            assert 'Newform orbit' in data, data[:200]
            assert 'parameters' in data, data[:200]
            assert 'Properties' in data, data[:200]
            assert 'Newform' in data, data[:200]
            assert 'expansion' in data, data[:200]
            assert '.E.' in data, data[:500]

        for _ in range(15):
            page = self.tc.get(
                '/ModularForm/GL2/Q/holomorphic/?is_cuspidal=no&search_type=Random',
                follow_redirects=True,
            )
            check(page)

        for w in ('2', '4'):
            page = self.tc.get(
                '/ModularForm/GL2/Q/holomorphic/?weight=%s&is_cuspidal=no&search_type=Random'
                % w,
                follow_redirects=True,
            )
            check(page)

        for lev in ('2-20',):
            page = self.tc.get(
                '/ModularForm/GL2/Q/holomorphic/?level=%s&is_cuspidal=no&search_type=Random'
                % lev,
                follow_redirects=True,
            )
            check(page)

    def test_trivial_searches_eisenstein(self):
        r"""
        Small stable list searches with ``is_cuspidal=no`` (subset of ``test_cmf2.test_trivial_searches``).
        """
        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/?search_type=List&level=2&weight=2&is_cuspidal=no',
            follow_redirects=True,
        ).get_data(as_text=True)
        assert 'Results' in page
        assert '2.2.E.a.a' in page

        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/?search_type=List&level=1&weight=4&is_cuspidal=no',
            follow_redirects=True,
        ).get_data(as_text=True)
        assert 'Results' in page
        assert '1.4.E.a.a' in page

        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/?search_type=List&level=3&weight=3&is_cuspidal=no',
            follow_redirects=True,
        ).get_data(as_text=True)
        assert 'Results' in page
        assert '3.3.E.b.a' in page

    def test_download_magma_eisenstein(self):
        r"""
        Magma download for Eisenstein newforms (twin of ``test_cmf2.test_download_magma``).

        Covers degree-one (rational ``a_0``) and higher-dimensional (power-basis ``a_0``
        via ``ConvertToHeckeField``). Scripts use ``EisensteinSubspace(ModularForms(...))``
        and the stored constant term when building the truncated vector for ``Solution``.
        """
        for label, expected, extra_substrings in [
                (
                    '1.4.E.a.a',
                    (
                        '1/240 + q + 9*q^2 + 28*q^3 + 73*q^4 + 126*q^5 + 252*q^6 + '
                        '344*q^7 + 585*q^8 + 757*q^9 + 1134*q^10 + 1332*q^11 + O(q^12)'
                    ),
                    (
                        'EisensteinSubspace(ModularForms(chi, 4))',
                        'eisenstein_a0 := Kf!eisenstein_a0_rat',
                    ),
                ),
                (
                    '7.2.E.c.a',
                    (
                        # E_{1,chi}, chi = 7.c, chi(3) = -nu: a_n = sum_{m | n} chi(m) m,
                        # a_0 = -B_{2,chi}/4
                        '1/7*(-nu - 2) + q + (2*nu - 1)*q^2 + (-3*nu + 1)*q^3 + '
                        '(-2*nu - 1)*q^4 + (5*nu - 4)*q^5 + (-nu + 5)*q^6 + q^7 + '
                        '(-2*nu + 7)*q^8 + (6*nu - 8)*q^9 + (-3*nu - 6)*q^10 + '
                        '(-11*nu + 1)*q^11 + O(q^12)'
                    ),
                    (
                        'EisensteinSubspace(ModularForms(chi, 2))',
                        'raw_eisenstein_a0',
                        'ConvertToHeckeField(raw_eisenstein_a0',
                    ),
                ),
        ]:
            page = self.tc.get(
                '/ModularForm/GL2/Q/holomorphic/download_newform_to_magma/%s' % label,
                follow_redirects=True,
            ).get_data(as_text=True)
            makenewform = 'MakeNewformModFrm_%s' % '_'.join(label.split('.'))
            assert makenewform in page
            assert 'function qexpCoeffs()' in page
            for s in extra_substrings:
                assert s in page, 'missing %r in Magma download for %s' % (s, label)
            magma_code = page + '\n' + '%s();\n' % makenewform
            self.assert_if_magma(expected, magma_code, mode='equal')

    def test_satake_and_embeddings_eisenstein(self):
        r"""
        Satake-parameter views and embedded newform pages using ``mf_hecke_cc_eis``
        (cf. ``test_cmf.test_satake`` for cuspidal forms).
        """
        # Orbit page: Satake parameters and angles (trivial character, one embedding).
        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/1/4/E/a/a/?format=satake&n=2-5',
            follow_redirects=True)
        assert page.status_code == 200
        t = page.get_data(as_text=True)
        # alpha_p = phi(p) p^((k-1)/2), beta_p = psi(p) p^(-(k-1)/2): for E_4, p^(3/2) and p^(-3/2)
        assert 'alpha_{2}' in t
        assert '2.82843' in t and '5.19615' in t and '11.1803' in t
        assert '0.353553' in t

        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/1/4/E/a/a/?format=satake_angle&n=2-5',
            follow_redirects=True)
        assert page.status_code == 200
        t = page.get_data(as_text=True)
        assert r'\theta_{2}' in t or 'theta_{2}' in t

        # Level 2 weight 2 (E_2(z) - 2 E_2(2z)): alpha_p = sqrt(p), beta_p = 1/sqrt(p).
        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/2/2/E/a/a/?format=satake&n=2-7',
            follow_redirects=True)
        assert page.status_code == 200
        t = page.get_data(as_text=True)
        assert '2.2.E.a.a' in t
        assert '1.73205' in t and '0.577350' in t

        # Nontrivial character: two embeddings share coefficient field \(\Q(\sqrt{-3})\).
        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/13/2/E/e/a/?format=satake&n=2-7',
            follow_redirects=True)
        assert page.status_code == 200
        t = page.get_data(as_text=True)
        assert '13.2.E.e.a' in t
        # psi = 1.a, phi = 13.e: alpha_2 = phi(2) sqrt(2) = sqrt(2) e^(pi i/3), beta_2 = 1/sqrt(2)
        assert '1.22474' in t
        assert '0.707107' in t

        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/13/2/E/e/a/?format=satake_angle&n=2-7',
            follow_redirects=True)
        assert page.status_code == 200
        t = page.get_data(as_text=True)
        assert r'0.333333\pi' in t

        # Embedded pages with nontrivial character (assaferan/lmfdb#93)
        for url in ['13/2/E/e/a/4/1', '25/4/E/b/a/24/1']:
            page = self.tc.get('/ModularForm/GL2/Q/holomorphic/%s/' % url, follow_redirects=True)
            assert page.status_code == 200, url
            # the "Embedding" breadcrumb keeps the automorphic type E
            crumb = re.search(r'href="([^"]*)">\s*Embedding', page.get_data(as_text=True)).group(1)
            assert '/E/' in crumb, crumb
            assert self.tc.get(crumb, follow_redirects=True).status_code == 200, crumb

        # Embedded newform page: complex \(q\)-expansion from cc data.
        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/1/4/E/a/a/1/1/',
            follow_redirects=True)
        assert page.status_code == 200
        t = page.get_data(as_text=True)
        assert 'Embedded newform 1.4.E.a.a.1.1' in t
        assert 'q' in t and 'O(q' in t

    def test_cmf2_search_twins_eisenstein(self):
        r"""
        Eisenstein twins of selected ``test_cmf2`` list / search checks
        (``test_dimension``, ``test_traces``, ``test_parity``, ``test_AL_search``,
        ``test_Fricke_signs_search``, ``test_is_self_dual``, ``test_coefficient_fields``).
        """
        # Dimension-style list (level 1 has several weight-\(k\) Eisenstein lines, dim 1).
        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/?level=1&weight=2-10&dim=1&is_cuspidal=no',
            follow_redirects=True).get_data(as_text=True)
        assert 'Results (4 matches)' in page
        assert '1.4.E.a.a' in page

        # Traces search: small level range, weight 2, dim 1 (cf. ``test_traces``).
        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/?level=1-3&weight=2&dim=1'
            '&search_type=Traces&is_cuspidal=no&count=30',
            follow_redirects=True).get_data(as_text=True)
        assert 'Results (displaying both matches)' in page
        assert '2.2.E.a.a' in page

        # Parity filters (``test_parity``).
        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/?weight_parity=even&char_parity=even&is_cuspidal=no',
            follow_redirects=True).get_data(as_text=True)
        assert '2.2.E.a.a' in page or '1.4.E.a.a' in page
        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/?weight_parity=odd&char_parity=odd&is_cuspidal=no',
            follow_redirects=True).get_data(as_text=True)
        assert '3.3.E.b.a' in page
        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/?weight_parity=even&char_parity=even&weight=3&is_cuspidal=no',
            follow_redirects=True).get_data(as_text=True)
        assert 'No matches' in page

        # Atkin--Lehner column on a list of spaces with trivial character (``test_AL_search``).
        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/?level=7&char_order=1&is_cuspidal=no',
            follow_redirects=True).get_data(as_text=True)
        assert 'A-L' in page

        # Fricke sign column (``test_Fricke_signs_search``).
        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/?level=11&weight=2&dim=1&is_cuspidal=no',
            follow_redirects=True).get_data(as_text=True)
        assert 'Fricke' in page

        # Self-dual filter (``test_is_self_dual``).
        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/?is_self_dual=yes&is_cuspidal=no',
            follow_redirects=True).get_data(as_text=True)
        assert 'Results' in page
        assert '2.2.E.a.a' in page

        # Coefficient field displayed on a newspace browse page (``test_coefficient_fields``).
        page = self.tc.get(
            '/ModularForm/GL2/Q/holomorphic/7/2/E/c/',
            follow_redirects=True).get_data(as_text=True)
        assert r'\Q(\sqrt{-3})' in page
