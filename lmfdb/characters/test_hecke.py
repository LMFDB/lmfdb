# Tests for the Hecke character pages (proof of concept: Q(sqrt5), tables
# char_hecke_groups_test and char_hecke_orbits_test).

from lmfdb.tests import LmfdbTest

BASE = "/Character/Hecke/"


class HeckeCharacterTest(LmfdbTest):

    def text(self, path, status=200):
        r = self.tc.get(path, follow_redirects=True)
        assert r.status_code == status, (path, r.status_code)
        return r.get_data(as_text=True)

    def test_index(self):
        t = self.text(BASE)
        for s in ["Browse", "Search", "Find", "2.2.5.1"]:
            assert s in t

    def test_group(self):
        t = self.text(BASE + "2.2.5.1/45.1/")
        assert r"C_{4} \times C_{2}" in t
        for orbit in "abcdef":
            assert "2.2.5.1-45.1-" + orbit in t
        assert "2.2.5.1-45.1-g" not in t
        # the canonical generators are the primes 4.1 and 11.1
        assert r"\mathfrak{p}_{ 4.1 }" in t and r"\mathfrak{p}_{ 11.1 }" in t

    def test_trivial_group(self):
        t = self.text(BASE + "2.2.5.1/1.1/")
        assert "2.2.5.1-1.1-a" in t

    def test_orbit(self):
        t = self.text(BASE + "2.2.5.1/45.1/f")
        assert "2.2.5.1-45.1-f.1" in t and "2.2.5.1-45.1-f.2" in t

    def test_character(self):
        t = self.text(BASE + "2.2.5.1/45.1/f/2")
        # conjugate, orbit and inducing primitive character
        assert 'href="/Character/Hecke/2.2.5.1/45.1/f/1">2.2.5.1-45.1-f.1' in t
        assert 'href="/Character/Hecke/2.2.5.1/45.1/f"' in t
        assert "(primitive)" in t
        # an imprimitive character links to the primitive one inducing it
        t = self.text(BASE + "2.2.5.1/45.1/c/1")
        assert 'href="/Character/Hecke/2.2.5.1/5.1/b/1">2.2.5.1-5.1-b.1' in t

    def test_search(self):
        t = self.text(BASE + "?order=4&field_label=2.2.5.1")
        assert "of 96 matches" in t
        t = self.text(BASE + "?modulus_norm=45")
        assert "2.2.5.1-45.1-f" in t

    def test_jump(self):
        r = self.tc.get(BASE + "?jump=2.2.5.1-31.1-b.1")
        assert r.status_code == 302 and r.location.endswith("/Character/Hecke/2.2.5.1/31.1/b/1")
        r = self.tc.get(BASE + "?jump=nonsense")
        assert r.status_code == 302 and r.location.endswith("/Character/Hecke/")

    def test_missing(self):
        self.text(BASE + "2.2.5.1/999.9/", status=404)
        self.text(BASE + "2.2.5.1/45.1/z", status=404)
        self.text(BASE + "2.2.5.1/45.1/f/9", status=404)
