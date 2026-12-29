
from lmfdb.tests import LmfdbTest
from lmfdb import db

class SatoTateGroupTest(LmfdbTest):

    # All tests should pass
    #
    def test_main(self):
        L = self.tc.get('/SatoTateGroup/')
        assert 'Browse' in L.get_data(as_text=True) and 'U(1)' in L.get_data(as_text=True) and 'U(1)_2' in L.get_data(as_text=True) and 'SU(2)' in L.get_data(as_text=True) and 'Rational' in L.get_data(as_text=True)

    def test_by_label(self):
        L = self.tc.get('/SatoTateGroup/?jump=1.4.A.1.1a', follow_redirects=True)
        assert 'USp(4)' in L.get_data(as_text=True) and '223412' in L.get_data(as_text=True)
        L = self.tc.get('/SatoTateGroup/?jump=1.4.USp(4)', follow_redirects=True)
        assert '1.4.A.1.1a' in L.get_data(as_text=True) and '223412' in L.get_data(as_text=True)
        L = self.tc.get('/SatoTateGroup/?jump=1.2.N(U(1))', follow_redirects=True)
        assert '1.2.B.2.1a' in L.get_data(as_text=True) and '462' in L.get_data(as_text=True)
        L = self.tc.get('/SatoTateGroup/?jump=0.1.37', follow_redirects=True)
        assert '0.1.37' in L.get_data(as_text=True) and 'mu(185)' in L.get_data(as_text=True)
        L = self.tc.get('/SatoTateGroup/?jump=0.1.mu(37)', follow_redirects=True)
        assert '0.1.37' in L.get_data(as_text=True) and 'mu(185)' in L.get_data(as_text=True)

    def test_direct_access(self):
        L = self.tc.get('/SatoTateGroup/1.4.G_{3,3}', follow_redirects=True)
        assert '1.4.B.1.1a' in L.get_data(as_text=True)
        L = self.tc.get('/SatoTateGroup/G_{3,3}', follow_redirects=True)
        assert '1.4.B.1.1a' in L.get_data(as_text=True)
        L = self.tc.get('/SatoTateGroup/1.4.SU(2)xSU(2)', follow_redirects=True)
        assert '1.4.B.1.1a' in L.get_data(as_text=True)
        L = self.tc.get('/SatoTateGroup/SU(2)XSU(2)', follow_redirects=True)
        assert '1.4.B.1.1a' in L.get_data(as_text=True)
        L = self.tc.get('/SatoTateGroup/banana', follow_redirects=True)
        assert 'The database currently contains' in L.get_data(as_text=True)
        L = self.tc.get('/SatoTateGroup/1.4.B.1.1a')
        assert 'SU(2)xSU(2)' in L.get_data(as_text=True)
        L = self.tc.get('/SatoTateGroup/0.1.mu(37)', follow_redirects=True)
        assert '0.1.37' in L.get_data(as_text=True)
        L = self.tc.get('/SatoTateGroup/0.1.37')
        assert 'mu(37)' in L.get_data(as_text=True)

    def test_browse(self):
        L = self.tc.get('/SatoTateGroup/?identity_component=U(1)')
        assert 'both matches' in L.get_data(as_text=True)
        L = self.tc.get('/SatoTateGroup/?weight=1&degree=4&include_irrational=yes&components=48')
        assert 'unique match' in L.get_data(as_text=True)
        L = self.tc.get('SatoTateGroup/?components=48&include_irrational=yes')
        assert '27 matches' in L.get_data(as_text=True)
        L = self.tc.get('SatoTateGroup/?degree=1&start=1000&count=25&include_irrational=yes')
        assert '1001-1025 of' in L.get_data(as_text=True)
        L = self.tc.get('SatoTateGroup/?degree=1')
        assert 'both matches' in L.get_data(as_text=True)
        L = self.tc.get('SatoTateGroup/?count=47')
        assert '1-47' in L.get_data(as_text=True)

    def test_moments(self):
        L = self.tc.get('/SatoTateGroup/1.4.B.1.1a')
        assert '187348' in L.get_data(as_text=True)

    def test_subgroups(self):
        L = self.tc.get('/SatoTateGroup/1.4.F.6.1a')
        assert 'C_2' in L.get_data(as_text=True) and 'C_3' in L.get_data(as_text=True)
        assert 'D_{6,1}' in L.get_data(as_text=True) and 'D_6' in L.get_data(as_text=True) and 'J(D_3)' in L.get_data(as_text=True) and 'O' in L.get_data(as_text=True)

    def test_event_probabilities(self):
        L = self.tc.get('/SatoTateGroup/1.4.F.48.48a')
        assert '23' in L.get_data(as_text=True)

    def test_completeness(self):
        import sys
        L = self.tc.get('/SatoTateGroup/?weight=1&degree=2')
        assert '3 matches' in L.get_data(as_text=True)
        data = list(db.gps_st.search({'weight': 1, 'degree': 2}, projection='label'))
        assert len(data) == 3
        print()
        for label in data:
            sys.stdout.write("{}...".format(label))
            sys.stdout.flush()
            L = self.tc.get('/SatoTateGroup/' + label)
            assert label in L.get_data(as_text=True) and 'Moment sequences' in L.get_data(as_text=True)
        L = self.tc.get('/SatoTateGroup/?weight=1&degree=4')
        assert 'of 52' in L.get_data(as_text=True)
        data = list(db.gps_st.search({'weight': 1, 'degree': 4}, projection='label'))
        assert len(data) == 52

        for label in data:
            sys.stdout.write("{}...".format(label))
            sys.stdout.flush()
            L = self.tc.get('/SatoTateGroup/' + label)
            assert label in L.get_data(as_text=True) and 'Moment sequences' in L.get_data(as_text=True)
        L = self.tc.get('/SatoTateGroup/?components=9999&include_irrational=yes')
        assert 'unique match' in L.get_data(as_text=True) and 'mu(9999)' in L.get_data(as_text=True)

    def test_trace_zero_density(self):
        L = self.tc.get('/SatoTateGroup/?trace_zero_density=1')
        assert 'No matches' in L.get_data(as_text=True)
        L = self.tc.get('/SatoTateGroup/?trace_zero_density=1/4')
        assert '1.4.E.4.1a' in L.get_data(as_text=True)
        L = self.tc.get('/SatoTateGroup/?trace_zero_density=19/24')
        assert '1.4.F.24.14a' in L.get_data(as_text=True)

    def test_favorites(self):
        for label in [ '1.2.1.2.1a','1.2.3.1.1a', '1.4.1.12.4d', '1.4.3.6.2a', '1.4.6.1.1a', '1.4.10.1.1a' ]:
            L = self.tc.get('/SatoTateGroup/'+label, follow_redirects=True)
            assert "Moment sequences" in L.get_data(as_text=True)
        for label in [ '1.2.B.2.1a','1.2.A.1.1a', '1.4.F.12.4d', '1.4.E.6.2a', '1.4.B.1.1a', '1.4.A.1.1a' ]:
            L = self.tc.get('/SatoTateGroup/'+label)
            assert "Moment sequences" in L.get_data(as_text=True)

    def test_underlying_data(self):
        data = self.tc.get('/SatoTateGroup/data/1.6.L.8.3j').get_data(as_text=True)
        assert ('gps_st0' in data and 'character_diagonal' in data
                and 'symplectic_form' in data
                and 'gps_groups' in data and 'number_normal_subgroups' in data)
        page = self.tc.get('/SatoTateGroup/0.1.2').get_data(as_text=True)
        assert 'Underlying data' not in page

    def test_issue_6691_fixed(self):
        """Test that issue #6691 is fixed: labels with non-numeric component group parts don't crash"""
        # The specific URL from issue #6691 that was causing ValueError
        page = self.tc.get('/SatoTateGroup/1.2.A.c13284')
        data = page.get_data(as_text=True)
        # Check that the page loads correctly and shows a supergroup
        assert '1.2.A.c26568' in data

    def test_degree4_higher_weight(self):
        # the groups of abelian surfaces in odd weight w: same group, same moments
        L = self.tc.get('/SatoTateGroup/3.4.A.1.1a').get_data(as_text=True)
        assert 'USp(4)' in L and '223412' in L and 'Moment sequences' in L
        assert 'Underlying data' not in L and 'Hodge circle' not in L
        L = self.tc.get('/SatoTateGroup/13.4.B.2.1a').get_data(as_text=True)
        assert 'N(\\mathrm{SU}(2)\\times\\mathrm{SU}(2))' in L and 'of weight 13' in L and '13.4.B.1.1a' in L
        L = self.tc.get('/SatoTateGroup/3.4.USp(4)', follow_redirects=True).get_data(as_text=True)
        assert '3.4.A.1.1a' in L
        L = self.tc.get('/SatoTateGroup/5.4.N(SU(2)xSU(2))', follow_redirects=True).get_data(as_text=True)
        assert '5.4.B.2.1a' in L
        # even weight, unknown letters: not found
        L = self.tc.get('/SatoTateGroup/2.4.A.1.1a', follow_redirects=True).get_data(as_text=True)
        assert 'not the label of a Sato-Tate group' in L
        L = self.tc.get('/SatoTateGroup/3.4.Z.1.1a', follow_redirects=True).get_data(as_text=True)
        assert 'not the label of a Sato-Tate group' in L

    def test_degree4_new_groups(self):
        # SU(2) x {1} (Saito-Kurokawa lifts): a_1 = 2 + t is the trace, as for mu(n); Catalan moments
        L = self.tc.get('/SatoTateGroup/3.4.G.1.1a').get_data(as_text=True)
        assert 'SO}(1)_2' in L and '$1430$' in L and '$-1430$' not in L and 'Moment sequences' in L
        # not the Sato-Tate group of a pure motive: the page says so
        assert 'does not contain $-I_4$' in L and 'Saito-Kurokawa' in L and 'does not have complex multiplication' in L
        L = self.tc.get('/SatoTateGroup/3.4.H.2.1a').get_data(as_text=True)
        assert '3.4.H.1.1a' in L and '$1780$' in L and 'Pr}[a_1=2]=1/2' in L and 'Pr}[a_2=2]=1/2' in L
        assert 'has complex multiplication, the resulting' in L
        # the same group as that of the graded pieces, each normalized by its own weight
        assert 'each piece normalized by its own weight' in L and 'Tate twists' in L
        L = self.tc.get('/SatoTateGroup/3.4.I.1.1a').get_data(as_text=True)
        assert '$16384$' in L and 'Pr}[a_1=4]=1' in L and 'Pr}[a_2=6]=1' in L
        # the trivial group does not come from Saito-Kurokawa lifts
        assert 'Saito-Kurokawa' not in L
        # weight w = 2k - 3 with k odd, or k < 4: no Siegel Eisenstein series of trivial character
        assert 'real powers of $p$' in L and 'For example' not in L
        L = self.tc.get('/SatoTateGroup/1.4.I.1.1a').get_data(as_text=True)
        assert 'real powers of $p$' in L and 'For example' not in L
        # k even: the parameters are p^(+-w/2), p^(+-1/2)
        L = self.tc.get('/SatoTateGroup/9.4.I.1.1a').get_data(as_text=True)
        assert 'weight $k = 6$' in L and 'p^{\\pm 9/2}, p^{\\pm 1/2}' in L
        # the same sign as the trivial group of degree 1
        L = self.tc.get('/SatoTateGroup/0.1.1').get_data(as_text=True)
        assert 'Pr}[a_1=1]=1' in L
        # the groups of weight 1 with letters A-F carry no such note
        L = self.tc.get('/SatoTateGroup/3.4.A.1.1a').get_data(as_text=True)
        assert 'Arthur' not in L
        L = self.tc.get('/SatoTateGroup/7.4.SU(2)xSO(1)_2', follow_redirects=True).get_data(as_text=True)
        assert '7.4.G.1.1a' in L

    def test_degree4_knowls(self):
        from lmfdb.app import app
        from lmfdb.sato_tate_groups.main import st_anchor, st_knowl, st_name
        with app.test_request_context():
            self._degree4_knowls(st_anchor, st_knowl, st_name)

    def _degree4_knowls(self, st_anchor, st_knowl, st_name):
        assert st_anchor('3.4.B.2.1a') == r'$N(\mathrm{SU}(2)\times\mathrm{SU}(2))$'
        assert st_anchor('3.4.G.1.1a') == r'$\mathrm{SU}(2)\times\mathrm{SO}(1)_2$'
        assert st_name('3.4.A.1.1a')[0] == r'\mathrm{USp}(4)'
        K = st_knowl('5.4.I.1.1a')
        assert 'SO}(1)_4' in K and '5.4.I.1.1a' in K
        K = st_knowl('3.4.E.1.1a')
        assert 'E_1' in K
