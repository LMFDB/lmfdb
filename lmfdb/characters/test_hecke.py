# Tests for the Hecke character pages (proof of concept: Q(sqrt5), Q(sqrt3) and
# Q(sqrt10), tables char_hecke_groups_test and char_hecke_orbits_test).

import re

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
        assert re.search(r"Primitive(</a>)?:</td><td>yes</td>", t)
        # an imprimitive character links to the primitive one inducing it
        t = self.text(BASE + "2.2.5.1/45.1/c/1")
        assert 'href="/Character/Hecke/2.2.5.1/5.1/b/1">2.2.5.1-5.1-b.1' in t

    def test_layout(self):
        # the sections of the Dirichlet character pages
        for path in [BASE + "2.2.5.1/45.1/f", BASE + "2.2.5.1/45.1/f/2"]:
            t = self.text(path)
            for s in ["Basic properties", "Related number fields", "Field of values", "Kernel field"]:
                assert s in t, (path, s)
        t = self.text(BASE + "2.2.5.1/45.1/c/1")
        assert 'no, induced from <a href="/Character/Hecke/2.2.5.1/5.1/b/1">' in t
        assert r"\infty_{1}" in t and r"\infty_{2}" in t   # ramified at both real places

    def test_label_urls(self):
        # a label in place of the path, as for Dirichlet characters
        for label, target in [("2.2.5.1-45.1", BASE + "2.2.5.1/45.1/"), ("2.2.5.1-45.1-f", BASE + "2.2.5.1/45.1/f"),
                              ("2.2.5.1-45.1-f.2", BASE + "2.2.5.1/45.1/f/2"),
                              ("2.2.5.1", BASE + "?field_label=2.2.5.1")]:
            r = self.tc.get(BASE + label)
            assert r.status_code in (301, 302) and r.headers["Location"].endswith(target), label
        assert self.tc.get(BASE + "junk").status_code == 404

    def test_hmf_links(self):
        # the group links to the HMF level page, an orbit and its characters to the spaces
        # with that nebentypus (cusp forms and Eisenstein series)
        t = self.text(BASE + "2.2.5.1/20.1/")
        assert 'href="/ModularForm/GL2/TotallyReal/2.2.5.1/20.1/"' in t
        url = "/ModularForm/GL2/TotallyReal/spaces/?char_orbit_label=2.2.5.1-20.1-b&amp;is_cuspidal=any"
        for path in ["2.2.5.1/20.1/b", "2.2.5.1/20.1/b/1"]:
            assert url in self.text(BASE + path)
        t = self.text(url.replace("&amp;", "&"))
        assert "displaying both matches" in t
        # the refine form keeps the character, so "Search again" does too
        assert 'name="char_orbit_label"' in t and 'value="2.2.5.1-20.1-b"' in t
        assert "2.2.5.1-20.1-3.3-b" in t and "2.2.5.1-20.1-3.3-E-b" in t
        # no link where there are no spaces: an orbit of signature (+, -), which needs a
        # weight (k1, k2) with k1 - k2 odd (none in the data), and a modulus beyond the
        # levels computed
        assert "with this character" not in self.text(BASE + "2.2.5.1/31.1/b")
        assert "Hilbert modular forms" not in self.text(BASE + "2.2.5.1/304.1/")

    def values(self, path):
        # the table of values at the first primes, as {prime label: value}
        t = self.text(BASE + path)
        t = t[t.index("First values"):]
        head, vals = re.findall(r"<tr>(.*?)</tr>", t, re.S)[:2]
        return dict(zip(re.findall(r"\\\((.*?)\\\)", head), re.findall(r"\\\((.*?)\\\)", vals)[1:]))

    def test_sign_character(self):
        # Q(sqrt3): h = 1, h+ = 2.  The character of modulus (1) infinity is the sign
        # of the norm of a generator (the fundamental unit 2 + sqrt3 has norm 1):
        # 1 + sqrt3, sqrt3, 1 + 2 sqrt3, 2 + 3 sqrt3 have negative norm, 13 = 4^2 - 3
        t = self.text(BASE + "2.2.12.1/1.1/b/1")
        assert r"\((-, -)\)" in t
        v = self.values("2.2.12.1/1.1/b/1")
        assert [v[p] for p in ["2.1", "3.1", "11.1", "11.2", "13.1", "13.2", "23.1"]] == ["-1"] * 4 + ["1"] * 2 + ["-1"]

    def test_class_group_character(self):
        # Q(sqrt10): h = h+ = 2.  The class group character is -1 exactly at the
        # nonprincipal primes: those of norm 2, 3, 5, 13 are not principal, 31 = 11^2 - 10 * 3^2
        v = self.values("2.2.40.1/1.1/b/1")
        assert [v[p] for p in ["2.1", "3.1", "3.2", "5.1", "13.1", "31.1", "31.2"]] == ["-1"] * 5 + ["1"] * 2
        t = self.text(BASE + "2.2.40.1/1.1/b/1")
        assert r"\((+, +)\)" in t

    def test_search(self):
        t = self.text(BASE + "?order=4&field_label=2.2.5.1")
        assert "of 96 matches" in t
        t = self.text(BASE + "?modulus_norm=45")
        assert "2.2.5.1-45.1-f" in t

    def test_kernel_field(self):
        # 5.1-b, odd at both real places with conductor (sqrt5): Q(zeta_5)
        t = self.text(BASE + "2.2.5.1/5.1/b")
        assert "Kernel field" in t and "4.0.125.1" in t and "/NumberField/4.0.125.1" in t
        # signature (+,-): two real places
        assert "4.2.775.1" in self.text(BASE + "2.2.5.1/31.1/b/1")
        # degree 12, not in the LMFDB; degree 36, polredbest
        assert "the degree 12 field defined by" in self.text(BASE + "2.2.5.1/139.1/d")
        assert "not the polredabs one" in self.text(BASE + "2.2.5.1/199.1/f")

    def test_lfunction(self):
        # the L-function of a primitive character is at /L/ followed by the character's path
        L = "/L/Character/Hecke/2.2.5.1/"
        # 5.1-b.1 (conductor 25 = 5 * 5): not in the LMFDB's L-function database
        t = self.tc.get(L + "5.1/b/1/").get_data(as_text=True)
        assert "L-function of the Hecke character 2.2.5.1-5.1-b.1" in t
        assert "Functional equation" in t and "Euler product" in t and "4.13290370521" in t
        assert "/Character/Hecke/2.2.5.1/5.1/b/1" in t
        # 11.1-b.1 is 2-55-55.54-c0-0-0 there: its URL redirects to that page
        r = self.tc.get(L + "11.1/b/1/")
        assert r.status_code == 301 and r.headers["Location"].endswith("/L/2/55/55.54/c0/0/0")
        # an imprimitive character redirects to the primitive one inducing it
        r = self.tc.get(L + "25.1/b/1/")
        assert r.status_code == 302 and r.headers["Location"].endswith(L + "5.1/b/1/")
        # the trivial character's L-function is the Dedekind zeta function: no page here
        assert self.tc.get(L + "1.1/a/1/").status_code == 404
        # the character pages show it and link to it
        t = self.tc.get("/Character/Hecke/2.2.5.1/5.1/b/1").get_data(as_text=True)
        assert L + "5.1/b/1/" in t and "Analytic rank" in t
        t = self.tc.get("/Character/Hecke/2.2.5.1/25.1/b/1").get_data(as_text=True)
        assert "induced from the primitive character" in t and L + "5.1/b/1/" in t
        t = self.tc.get("/Character/Hecke/2.2.5.1/11.1/b/1").get_data(as_text=True)
        assert "/L/2-55-55.54-c0-0-0" in t

    def test_signature_search(self):
        # modulus 31 over Q(sqrt5): the quadratic characters at 31.1 and 31.2 have signatures +- and -+
        t = self.text(BASE + "?field_label=2.2.5.1&modulus_norm=31&signature=%2B-")
        assert "2.2.5.1-31.1-b" in t and "2.2.5.1-31.2-b" not in t and "2.2.5.1-31.1-a" not in t
        t = self.text(BASE + "?field_label=2.2.5.1&modulus_norm=31&signature=(-,%2B)")
        assert "2.2.5.1-31.2-b" in t and "2.2.5.1-31.1-b" not in t
        assert "of 183 matches" in self.text(BASE + "?field_label=2.2.5.1&signature=%2B-")
        assert "is not a signature" in self.text(BASE + "?signature=odd")

    def test_jump(self):
        r = self.tc.get(BASE + "?jump=2.2.5.1-31.1-b.1")
        assert r.status_code == 302 and r.location.endswith("/Character/Hecke/2.2.5.1/31.1/b/1")
        r = self.tc.get(BASE + "?jump=nonsense")
        assert r.status_code == 302 and r.location.endswith("/Character/Hecke/")

    def test_missing(self):
        self.text(BASE + "2.2.5.1/999.9/", status=404)
        self.text(BASE + "2.2.5.1/45.1/z", status=404)
        self.text(BASE + "2.2.5.1/45.1/f/9", status=404)
        # the L-function of a character that is not there, and of the trivial character
        self.text("/L/Character/Hecke/2.2.5.1/45.1/b/99/", status=404)
        self.text("/L/Character/Hecke/2.2.5.1/1.1/a/1/", status=404)
