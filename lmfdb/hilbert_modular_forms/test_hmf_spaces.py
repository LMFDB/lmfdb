# Tests for the Hilbert modular form space and newform pages (proof of concept:
# Q(sqrt5), tables hmf_newspaces_test, hmf_newforms_test, hmf_hecke_nf_test).

from lmfdb.tests import LmfdbTest

BASE = "/ModularForm/GL2/TotallyReal/"


class HMFSpacesTest(LmfdbTest):

    def text(self, path, status=200):
        r = self.tc.get(path, follow_redirects=True)
        assert r.status_code == status, (path, r.status_code)
        return r.get_data(as_text=True)

    def test_space_index(self):
        t = self.text(BASE + "spaces/")
        for s in ["Browse", "Search", "Find", "search newforms"]:
            assert s in t

    def test_newform_index(self):
        t = self.text(BASE + "newforms/")
        for s in ["Browse", "Search", "Find", "search spaces"]:
            assert s in t
        assert "Diagram search" not in t

    def test_level(self):
        t = self.text(BASE + "2.2.5.1/31.1/")
        assert "2.2.5.1-31.1-2.2-a" in t

    def test_space(self):
        t = self.text(BASE + "2.2.5.1/49.1/3.3/b/")
        for orbit in "abc":
            assert "2.2.5.1-49.1-3.3-b-" + orbit in t
        assert 'href="/Character/Hecke/2.2.5.1/49.1/b"' in t

    def test_space_not_computed(self):
        # character space with oldforms: dimensions only, newforms not computed
        # the level (8) example: cusp dimension 6, of which 4 old
        t = self.text(BASE + "2.2.5.1/64.1/3.3/h/")
        assert "not been computed" in t
        assert r'\(6\)</td><td class="center">\(2\)</td><td class="center">\(4\)' in t

    def test_newform(self):
        t = self.text(BASE + "2.2.5.1/49.1/3.3/b/c/")
        assert r"\sqrt{-10}" in t
        assert "x^{2} + 90" in t
        t = self.text(BASE + "2.2.5.1/31.1/2.2/a/a/")
        assert "Hecke eigenvalues" in t

    def test_nonparallel_newform(self):
        t = self.text(BASE + "2.2.5.1/11.1/2.4/a/a/")
        assert "(2, 4)" in t
        assert "Galois-invariant traces:" not in t

    def test_space_search(self):
        t = self.text(BASE + "spaces/?weight=3,3&char_order=2")
        assert "2.2.5.1-9.1-3.3-b" in t
        t = self.text(BASE + "spaces/?level_norm=31")
        assert "2.2.5.1-31.1-2.2-a" in t

    def test_newform_search(self):
        assert "of 137 matches" in self.text(BASE + "newforms/?coefficient_field=Q")
        assert "(6 matches)" in self.text(BASE + "newforms/?dim=3-4&weight=3,3")
        assert "of 79 matches" in self.text(BASE + "newforms/?weight=2,4")
        assert "2.2.5.1-49.1-3.3-b-c" in self.text(BASE + "newforms/?coefficient_field=2.0.40.1")
        t = self.text(BASE + "newforms/?char_order=2&search_type=List&sort_order=dim")
        assert "Results" in t

    def test_bad_input(self):
        for path, msg in [("newforms/?coefficient_field=foo", "is not a field label"),
                          ("newforms/?coefficient_field=9.9.9.9", "There is no number field"),
                          ("newforms/?weight=x", "is not a valid weight"),
                          ("spaces/?weight=x", "is not a valid weight")]:
            assert msg in self.text(BASE + path), path
        t = self.text(BASE + "newforms/?coefficient_field=%3Cb%3Ex")
        assert "&lt;b&gt;x" in t and "<b>x" not in t

    def test_jump_and_random(self):
        r = self.tc.get(BASE + "newforms/?jump=2.2.5.1-49.1-3.3-b-c")
        assert r.status_code == 302 and r.location.endswith(BASE + "2.2.5.1/49.1/3.3/b/c/")
        r = self.tc.get(BASE + "spaces/?jump=2.2.5.1-31.1-2.2-a")
        assert r.location.endswith(BASE + "2.2.5.1/31.1/2.2/a/")
        assert self.tc.get(BASE + "newforms/?search_type=Random").status_code in (302, 307)

    def test_missing(self):
        self.text(BASE + "2.2.5.1/31.1/2.2/z/", status=404)
        self.text(BASE + "2.2.5.1/31.1/2.2/a/z/", status=404)

    def test_old_pages(self):
        # the existing HMF pages still work beside the new ones
        t = self.text(BASE + "2.2.5.1/holomorphic/2.2.5.1-31.1-a")
        assert "2.2.5.1-31.1-a" in t
