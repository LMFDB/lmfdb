# Tests for the Hilbert modular form space and newform pages (proof of concept:
# Q(sqrt5), tables hmf_newspaces_test, hmf_newforms_test, hmf_hecke_nf_test).

import re

from lmfdb.tests import LmfdbTest
from lmfdb.hilbert_modular_forms.hmf_spaces import siegel_url

BASE = "/ModularForm/GL2/TotallyReal/"


class HMFSpacesTest(LmfdbTest):

    def text(self, path, status=200):
        r = self.tc.get(path, follow_redirects=True)
        assert r.status_code == status, (path, r.status_code)
        return r.get_data(as_text=True)

    def test_landing(self):
        t = self.text(BASE)
        for s in ["Browse", "newforms", "newspaces", "Search", "Find", "Previous data"]:
            assert s in t
        assert re.search(r"currently contains [\d,]+ Galois orbits of Hilbert newforms", t)
        for f in ["2.2.5.1", "2.2.12.1", "2.2.40.1"]:
            assert 'href="%s%s/"' % (BASE, f) in t
        # the previous landing page, and its search, still work
        assert r"\sqrt{2}" in self.text(BASE + "old/")
        assert "2.2.5.1-31.1-a" in self.text(BASE + "?field_label=2.2.5.1")

    def test_learnmore(self):
        # page titles (the knowls are beta, so their text only shows on beta)
        for page, title in [("Source", "Source and acknowledgments for Hilbert modular form data"),
                            ("Completeness", "Completeness of Hilbert modular form data"),
                            ("Reliability", "Reliability of Hilbert modular form data"),
                            ("Labels", "Labels for Hilbert modular forms")]:
            t = self.text(BASE + page)
            assert title in t
            assert 'href="%s%s"' % (BASE, page) not in t   # not in its own Learn more box
        # every page of the section links to them
        t = self.text(BASE + "2.2.5.1/31.1/2.2/a/a/")
        assert 'href="%sReliability"' % BASE in t
        # the previous data keeps its own
        for page in ["Source", "Completeness", "Reliability", "Labels", "stats"]:
            self.text(BASE + "old/" + page)

    def test_stats(self):
        t = self.text(BASE + "stats")
        assert "Distribution of" in t
        assert "newforms" in t and "Eisenstein series" in t
        # entries link to searches by field label, fields in order of discriminant
        assert "field_label=2.2.5.1&amp;weight=2,2" in t
        assert t.index(r"\Q(\sqrt{5})") < t.index(r"\Q(\sqrt{3})") < t.index(r"\Q(\sqrt{10})")

    def test_space_decompositions(self):
        t = self.text(BASE + "2.2.5.1/100.1/4.4/a/")
        # the old space as a sum of new spaces at lower levels, with multiplicities d(N/M)
        assert "Decomposition of the old subspace" in t
        for lab, m in [("2.2.5.1-4.1-4.4-a", 3), ("2.2.5.1-5.1-4.4-a", 4), ("2.2.5.1-20.1-4.4-a", 2),
                       ("2.2.5.1-25.1-4.4-a", 2)]:
            assert re.search(re.escape(lab) + r"</a>\\\(\^\{\\oplus %d \}" % m, t), lab
        assert "not in the database yet" not in t
        # trace form row: the space traces at the first primes
        assert "Trace form" in t
        # Eisenstein spaces: the old part comes from E-spaces
        t = self.text(BASE + "2.2.5.1/124.1/2.2/E-a/")
        assert "2.2.5.1-1.1-2.2-E-a</a>" in t and r"E_k^{\mathrm{old}}" in t

    def test_jump(self):
        for label, target in [("2.2.5.1", BASE + "2.2.5.1/"), ("2.2.5.1-31.1", BASE + "2.2.5.1/31.1/"),
                              ("2.2.5.1-31.1-2.2-a", BASE + "2.2.5.1/31.1/2.2/a/"),
                              ("2.2.5.1-31.1-2.2-a-a", BASE + "2.2.5.1/31.1/2.2/a/a/"),
                              ("2.2.5.1-31.1-a", BASE + "2.2.5.1/holomorphic/2.2.5.1-31.1-a")]:
            r = self.tc.get(BASE + "spaces/?jump=" + label)
            assert r.status_code == 302 and r.headers["Location"].endswith(target), label
        assert 'name="jump"' in self.text(BASE)

    def test_weight_page(self):
        # all the spaces of a level and weight, as the classical page of M_k(Gamma1(N))
        t = self.text(BASE + "2.2.5.1/124.1/2.2/")
        for s in ["2.2.5.1-124.1-2.2-a-a", "2.2.5.1-124.1-2.2-c-a", "Trace form", "Nonzero newspaces"]:
            assert s in t
        # dimensions: cusp forms 9 = 7 new + 2 old; the old part is the newform of level 31.1, twice
        assert r'<td>Cusp forms</td><td class="center">\(9\)</td><td class="center">\(7\)</td><td class="center">\(2\)</td>' in t
        assert 'href="%s2.2.5.1/31.1/2.2/"' % BASE in t and r"^{\oplus 2}" in t
        assert "does not account" not in t
        # links to it from the space, level and field pages
        assert 'href="%s2.2.5.1/124.1/2.2/"' % BASE in self.text(BASE + "2.2.5.1/124.1/2.2/a/")
        assert 'href="%s2.2.5.1/124.1/2.2/"' % BASE in self.text(BASE + "2.2.5.1/124.1/")
        assert 'href="%s2.2.5.1/124.1/2.2/"' % BASE in self.text(BASE + "2.2.5.1/")
        assert self.tc.get(BASE + "2.2.5.1/124.1/9.9/").status_code == 404

    def test_layout(self):
        # the sections of the classical newspace and newform pages
        t = self.text(BASE + "2.2.5.1/124.1/2.2/c/")
        for s in ["Defining parameters", "Character field", "Modular forms", "Eisenstein series"]:
            assert s in t, s
        t = self.text(BASE + "2.2.5.1/124.1/2.2/c/a/")
        assert t.index("Newspace parameters") < t.index("Newform invariants") < t.index("Embeddings")

    def test_page_fixes(self):
        # w is defined where the ideals written in terms of it first appear
        for path in ["2.2.5.1/124.1/", "2.2.5.1/124.1/2.2/", "2.2.5.1/124.1/2.2/c/", "2.2.5.1/124.1/2.2/c/a/"]:
            assert r"where \(w\) is a root of \(w^{2} - w - 1\)" in self.text(BASE + path), path
        # Eisenstein series: the analytic conductors of L(eta, s) and L(psi, s), here both zeta of Q(sqrt5)
        t = self.text(BASE + "2.2.5.1/1.1/2.2/E-a/a/")
        assert "not defined for" in t and r"\(1.078 \cdot 10^{-4}\)" in t
        # no Fricke sign for a nontrivial character
        assert ">n/a<" in self.text(BASE + "newforms/?field_label=2.2.5.1&char_order=3")

    def test_trace_bound(self):
        # one newform orbit: trace bound 0; the level-and-weight page has its own
        assert re.search(r"Trace bound(</a>)?:</td><td>\\\(0\\\)", self.text(BASE + "2.2.5.1/124.1/2.2/c/"))
        t = self.text(BASE + "2.2.5.1/124.1/2.2/")
        assert "Trace bound" in t and "not determined" not in t.split("Trace bound", 1)[1][:300]

    def test_review_fixes(self):
        # statistics links: forms_computed and num_forms are parsed, including ranges
        # (unfiltered, the cusp spaces with computed newforms are "at least 1000")
        assert "at least 1000" in self.text(BASE + "spaces/?forms_computed=True")
        for q, n in [("num_forms=2", 337), ("num_forms=5-8", 109)]:
            t = re.sub("<[^>]+>", "", self.text(BASE + "spaces/?forms_computed=True&" + q))
            assert "of %d matches" % n in t, q
        # the Eisenstein download pairs psi with eta against the eigenvalues, and sets chi = eta psi
        t = self.text(BASE + "2.2.40.1/9.1/2.2/E-a/a/download/magma")
        assert "assert #pairs eq 1;" in t and "chi := Extend(eta, GN) * Extend(psi, GN);" in t

    def test_label_urls(self):
        # a label in place of the path, as for classical modular forms
        for label, target in [("2.2.5.1-31.1", BASE + "2.2.5.1/31.1/"),
                              ("2.2.5.1-31.1-2.2", BASE + "2.2.5.1/31.1/2.2/"),
                              ("2.2.5.1-31.1-2.2-a", BASE + "2.2.5.1/31.1/2.2/a/"),
                              ("2.2.5.1-31.1-2.2-a-a", BASE + "2.2.5.1/31.1/2.2/a/a/")]:
            r = self.tc.get(BASE + label + "/")
            assert r.status_code == 302 and r.headers["Location"].endswith(target), label
        assert self.tc.get(BASE + "nonsense/").status_code == 404

    def test_embedding_lfunction(self):
        # 2.2.5.1-31.1-2.2-a-a is the newform of the elliptic curve 2.2.5.1-31.1-a, L-function 4-775-1.1-c1e2-0-0
        t = self.text(BASE + "2.2.5.1/31.1/2.2/a/a/1/1/")
        assert "L-function" in t and "/L/4-775-1.1-c1e2-0-0" in t
        assert "3.6789914757923" in t and "0.359928959498039" in t and "<svg" in t
        assert "Turing" in t
        assert "Central character" in t and "/Character/Dirichlet/1/1" in t
        # an embedding with a nontrivial central character
        t = self.text(BASE + "2.2.5.1/20.1/3.3/b/a/1/1/")
        assert "/Character/Dirichlet/5/4" in t
        # no row (level beyond the L-functions computed): no section
        t = self.text(BASE + "2.2.5.1/155.1/2.2/a/a/1/1/")
        assert "Analytic rank" not in t

    def test_character_search(self):
        # the cusp newforms with nebentypus the cubic character 2.2.5.1-49.1-c: one orbit, in
        # weight (2,2) (the Eisenstein series need is_cuspidal); a malformed label is refused
        t = self.text(BASE + "newforms/?char_orbit_label=2.2.5.1-49.1-c")
        assert "2.2.5.1-49.1-2.2-c-a" in t and "2.2.5.1-49.1-3.3-b" not in t and "-E-c-" not in t
        t = self.text(BASE + "newforms/?char_orbit_label=2.2.5.1-49.1-c&is_cuspidal=any")
        assert "2.2.5.1-49.1-4.4-E-c-b" in t
        t = self.text(BASE + "spaces/?char_orbit_label=49.1-b")
        assert "is not a Hecke character orbit label" in t

    def test_lfunction_search(self):
        # at 31.1 over Q(sqrt5), only 4.4-a-a has analytic rank 1; the others have rank 0
        t = self.text(BASE + "newforms/?field_label=2.2.5.1&level_norm=31&analytic_rank=1")
        assert "2.2.5.1-31.1-4.4-a-a" in t and "2.2.5.1-31.1-4.4-a-b" not in t and "2.2.5.1-31.1-4.2-a-a" not in t
        t = self.text(BASE + "newforms/?field_label=2.2.5.1&level_norm=31&has_lfunc=yes&analytic_rank=0")
        assert "2.2.5.1-31.1-4.4-a-b" in t and "2.2.5.1-31.1-4.2-a-a" in t and "2.2.5.1-31.1-4.4-a-a" not in t
        # no L-functions at level norm 155, beyond the levels computed; all of them at 64
        t = self.text(BASE + "newforms/?field_label=2.2.5.1&level_norm=155&has_lfunc=no")
        assert "2.2.5.1-155.1-2.2-a-a" in t
        t = self.text(BASE + "newforms/?field_label=2.2.5.1&level_norm=155&has_lfunc=yes")
        assert "2.2.5.1-155.1-2.2-a-a" not in t
        t = self.text(BASE + "newforms/?field_label=2.2.5.1&level_norm=64&has_lfunc=yes")
        assert "2.2.5.1-64.1-2.2-d-a" in t
        t = self.text(BASE + "newforms/?has_lfunc=no&analytic_rank=1")
        assert "an analytic rank needs an L-function" in t

    def test_inner_twists(self):
        from lmfdb.hilbert_modular_forms.hmf_spaces import has_inner_twists
        if not has_inner_twists():
            self.skipTest("no inner twist columns")
        S = BASE + "newforms/?field_label=2.2.12.1&level_norm=13&weight=2,2&search_type=List"
        # 2.2.12.1-13.1-2.2-a-a twists by the character of conductor 1 nontrivial at both
        # real places: f (x) chi is its Galois conjugate
        t = self.text(S + "&has_inner_twist=yes")
        assert "2.2.12.1-13.1-2.2-a-a" in t
        assert "2.2.12.1-13.1-2.2-a-a" in self.text(S + "&inner_twist_count=2")
        assert "2.2.12.1-13.1-2.2-a-a" not in self.text(S + "&has_inner_twist=no")
        # the newform page lists them
        t = self.text(BASE + "2.2.12.1/13.1/2.2/a/a/")
        assert 'id="inner_twists"' in t and "2.2.12.1-1.1-b" in t

    def test_analytic_conductor(self):
        from lmfdb.hilbert_modular_forms.hmf_spaces import analytic_conductor, nk2
        # 2.2.5.1-31.1-2.2-a-a has the L-function 4-775-1.1-c1e2-0-0, of analytic conductor
        # 775 (e^-gamma / 2 pi)^4 = 0.049414..., as stored in lfunc_lfunctions
        assert abs(analytic_conductor("2.2.5.1", 31, [2, 2]) - 0.0494146719479) < 1e-9
        assert nk2(31, [2, 4]) == 31 * 4 * 16
        t = self.text(BASE + "2.2.5.1/31.1/2.2/a/")
        assert "Analytic conductor" in t and "0.049" in t and "= 496" in t
        t = self.text(BASE + "2.2.5.1/31.1/2.2/a/a/")
        assert "Analytic conductor" in t and "0.049" in t
        # Eisenstein spaces: only the level and weight quantity
        t = self.text(BASE + "2.2.5.1/9.1/2.2/E-a/")
        assert "= 144" in t
        t = self.text(BASE + "newforms/?field_label=2.2.5.1&level_norm=31&showcol=analytic_conductor.nk2")
        assert "0.049" in t and "496" in t

    def test_nk2_search(self):
        from lmfdb.hilbert_modular_forms.hmf_spaces import has_nk2, FORM_TABLE, SPACE_TABLE
        if not (has_nk2(FORM_TABLE) and has_nk2(SPACE_TABLE)):
            self.skipTest("no nk2 column")
        # 31 * 2^2 * 2^2 = 496
        t = self.text(BASE + "newforms/?field_label=2.2.5.1&nk2=496&search_type=List")
        assert "2.2.5.1-31.1-2.2-a-a" in t and "2.2.5.1-41.1-2.2-a-a" not in t
        t = self.text(BASE + "spaces/?field_label=2.2.5.1&nk2=496")
        assert "2.2.5.1-31.1-2.2-a" in t
        # sorting by nk2 puts 19.1-2.4-a-a (1216) before 5.1-4.4-a-a (1280), the reverse of the level order
        t = self.text(BASE + "newforms/?field_label=2.2.5.1&nk2=1200-2400&sort_order=nk2&search_type=List")
        assert t.index("2.2.5.1-19.1-2.4-a-a") < t.index("2.2.5.1-5.1-4.4-a-a")
        t = self.text(BASE + "newforms/?field_label=2.2.5.1&nk2=1200-2400&search_type=List")
        assert t.index("2.2.5.1-5.1-4.4-a-a") < t.index("2.2.5.1-19.1-2.4-a-a")

    def test_twist_minimal(self):
        from lmfdb.hilbert_modular_forms.hmf_spaces import has_twist_minimal
        if not has_twist_minimal():
            self.skipTest("no twist minimality columns")
        # 2.2.12.1-36.1-2.2-a-a is the twist of 2.2.12.1-16.1-2.2-a-a by 2.2.12.1-12.1-d
        t = self.text(BASE + "2.2.12.1/36.1/2.2/a/a/")
        assert "Twist minimal" in t and "2.2.12.1-16.1-2.2-a-a" in t and "2.2.12.1-12.1-d" in t
        t = self.text(BASE + "2.2.12.1/16.1/2.2/a/a/")
        assert "Twist minimal" in t
        S = BASE + "newforms/?field_label=2.2.12.1&level_norm=36&weight=2,2&search_type=List"
        assert "2.2.12.1-36.1-2.2-a-a" in self.text(S + "&is_twist_minimal=no")
        assert "2.2.12.1-36.1-2.2-a-a" not in self.text(S + "&is_twist_minimal=yes")

    def test_sato_tate(self):
        # 1.2.3.c1 = SU(2): weight (2,2), trivial character, no CM
        t = self.text(BASE + "2.2.5.1/31.1/2.2/a/a/")
        assert "Sato-Tate group" in t and r"\mathrm{SU}(2)" in t and "1.2.3.c1" in t
        # CM in weight (3,3) with a quadratic character: 2.2.1.d2 = U(1)[D_2]
        t = self.text(BASE + "2.2.5.1/109.1/3.3/b/a/")
        assert r"\mathrm{U}(1)[D_{2}]" in t and "2.2.1.d2" in t
        t = self.text(BASE + "newforms/?field_label=2.2.5.1&level_norm=109&weight=3,3&showcol=sato_tate")
        assert "2.2.1.d2" in t

    def test_eisenstein_lfunctions(self):
        # E = zeta_F(s) zeta_F(s - 1)
        t = self.text(BASE + "2.2.5.1/1.1/2.2/E-a/a/")
        assert "/L/NumberField/2.2.5.1/" in t and "L(\\psi, s - 1)" in t
        # eta trivial, psi in an orbit of order 3: one pair per psi
        t = self.text(BASE + "2.2.5.1/49.1/2.2/E-c/a/")
        assert "2.2.5.1-49.1-c.1" in t and "2.2.5.1-49.1-c.2" in t
        assert "/L/Character/Hecke/2.2.5.1/49.1/c/1/" in t
        # both characters of order 4: the pairs are left to Galois conjugation
        t = self.text(BASE + "2.2.40.1/9.1/2.2/E-a/a/")
        assert "2.2.40.1-3.1-c.1" in t and "2.2.40.1-3.1-c.2" in t

    def test_related_objects(self):
        # the isogeny class matched by traces; ec_nfcurves labels the conductor (w+7) 55.2, we 55.1
        t = self.text(BASE + "2.2.5.1/55.1/2.2/a/a/")
        assert "/EllipticCurve/2.2.5.1/55.2/a" in t
        t = self.text(BASE + "2.2.5.1/31.1/2.2/a/a/")
        assert "/EllipticCurve/2.2.5.1/31.1/a" in t
        # through the LMFDB label of its L-function, 4-50e2-1.1-c1e2-0-1: a genus 2 curve over Q
        t = self.text(BASE + "2.2.5.1/100.1/2.2/a/b/")
        assert "/Genus2Curve/Q/2500/a" in t

    def test_siegel_lift(self):
        # f of weight (2,4) and its conjugate of weight (4,2) at 11.2 lift to one form in the orbit
        # /ModularForm/GSp/Q/2/K/275/3.0/a/d before the relabel by type, .../3.0/G/a/d after it
        for url in ("2.2.5.1/11.1/2.4/a/a/", "2.2.5.1/11.2/4.2/a/a/"):
            assert re.search(r"/ModularForm/GSp/Q/2/K/275/3\.0/(G/)?a/d(?!\w)", self.text(BASE + url))
        assert siegel_url("2.K.275.3.0.a.d") == "/ModularForm/GSp/Q/2/K/275/3.0/a/d"
        assert siegel_url("2.K.275.3.0.G.a.d") == "/ModularForm/GSp/Q/2/K/275/3.0/G/a/d"
        assert siegel_url("2.K.275.3.0") is None
        # its lift would be at K(400), which smf_newforms does not cover
        assert "/ModularForm/GSp/" not in self.text(BASE + "2.2.5.1/16.1/2.4/a/a/")

    def test_twists(self):
        # the class of 64.1-a-a: its three twists at 256.1, by the characters of conductor 16.1
        t = self.text(BASE + "2.2.5.1/256.1/2.2/a/a/")
        assert 'id="twists"' in t
        for g, c in (("64.1-2.2-a-a", "16.1-d"), ("256.1-2.2-a-b", "16.1-b"), ("256.1-2.2-a-c", "16.1-c")):
            assert "2.2.5.1-" + g in t and "2.2.5.1-" + c in t
        # over Q(sqrt 3), the twist at the same level by the narrow class character 1.1-b
        t = self.text(BASE + "2.2.12.1/100.1/2.2/a/a/")
        assert "2.2.12.1-100.1-2.2-a-b" in t and "2.2.12.1-1.1-b" in t
        # a twist-minimal form with no twists in the database
        assert "has no twists among the cusp forms" in self.text(BASE + "2.2.5.1/31.1/2.2/a/a/")

    def test_lfunction_page(self):
        # L-function pages are at /L/ followed by the object's path, as elsewhere in the LMFDB
        LB = "/L" + BASE
        # rational Euler factors, rank 2 (a pair of conjugate levels, one L-function)
        t = self.text(LB + "2.2.5.1/149.1/4.4/a/a/1/1/")
        assert "3.0437514803" in t and "2.2.5.1-149.2-4.4-a-a" in t
        # one the LMFDB's L-function database has: the URL redirects to its page there
        r = self.tc.get(LB + "2.2.5.1/31.1/2.2/a/a/1/1/")
        assert r.status_code == 301 and r.headers["Location"].endswith("/L/4/775/1.1/c1e2/0/0")
        # one it does not have: 2.2.5.1-124.1-2.4-a-a, rank 1
        # rendered by the generic L-function page
        t = self.text(LB + "2.2.5.1/124.1/2.4/a/a/1/1/")
        assert "L-function of the Hilbert cusp form 2.2.5.1-124.1-2.4-a-a-1.1" in t
        assert "Functional equation" in t and "Euler product" in t and "Selberg data" in t
        assert "2.71795824004" in t and "Analytic rank" in t and "not determined" in t
        # Origins: the embedding
        assert BASE + "2.2.5.1/124.1/2.4/a/a/1/1" in t
        # its zeros and Z-plot routes work too
        assert self.tc.get("/L/Zeros" + BASE + "2.2.5.1/124.1/2.4/a/a/1/1/").status_code == 200
        assert self.tc.get("/L/Plot" + BASE + "2.2.5.1/124.1/2.4/a/a/1/1/").status_code == 200
        # linked from the newform and embedding pages
        assert LB + "2.2.5.1/100.1/4.4/a/a/1/1/" in self.text(BASE + "2.2.5.1/100.1/4.4/a/a/")
        assert LB + "2.2.5.1/100.1/4.4/a/a/1/1/" in self.text(BASE + "2.2.5.1/100.1/4.4/a/a/1/1/")
        # an L-function whose form has no embedding rows is linked from the newform page
        assert LB + "2.2.5.1/124.1/2.4/a/a/1/1/" in self.text(BASE + "2.2.5.1/124.1/2.4/a/a/")
        # no row, no page
        assert self.tc.get(LB + "2.2.5.1/155.1/2.2/a/a/1/1/").status_code == 404

    def test_newform_lfunction_links(self):
        # the embedding table links each embedding's L-function, when there is one
        t = self.text(BASE + "2.2.5.1/31.1/2.2/a/a/")
        assert "/L/4-775-1.1-c1e2-0-0" in t and "4-775-1.1-c1e2-0-0" in t and "Rank" in t
        # no L-function rows at level norm 155: no column
        t = self.text(BASE + "2.2.5.1/155.1/2.2/a/a/")
        assert "/L/4-" not in t and "analytic_rank" not in t

    def test_embeddings(self):
        # 2.2.5.1-64.1-2.2-d-a: coefficient field Q(sqrt-3), beta^2 = -12, quadratic character
        t = self.text(BASE + "2.2.5.1/64.1/2.2/d/a/")
        assert "Embeddings" in t and r"\iota(\beta)" in t and "Satake angles" in t
        # complex values in three cells, as on the classical pages: iota(beta) = +-3.4641 i
        assert 'class="table-scroll-wrapper"' in t and "complex-cols" in t
        assert '<td class="op">&minus;</td><td class="nowrap imag">3.4641<em>i</em></td>' in t
        assert '<td class="op"></td><td class="nowrap imag">3.4641<em>i</em></td>' in t
        assert BASE + "2.2.5.1/64.1/2.2/d/a/1/2/" in t
        assert "-0.000000" not in t and "0.000000" in t   # a_P = 0 at 29.1: angle 0, no sign
        t = self.text(BASE + "2.2.5.1/64.1/2.2/d/a/1/1/")
        assert "Embedding of a Hilbert newform" in t and "2.2.5.1-64.1-d.1" in t
        assert "3.46410161514i" in t                # iota(beta)
        assert "0.14102355" in t                    # theta at 5.1
        assert "2.2.5.1-64.1-2.2-d-a-1.2" in t      # dual embedding
        # real coefficient field: the embedding is its own dual
        t = self.text(BASE + "2.2.5.1/31.1/2.2/a/a/1/1/")
        assert "2.2.5.1-31.1-2.2-a-a-1.1" in t and "-0.375" not in t
        assert self.tc.get(BASE + "2.2.5.1/64.1/2.2/d/a/1/9/").status_code == 404

    def test_random(self):
        for r in ["random_newform/", "random_space/"]:
            assert self.tc.get(BASE + r).status_code == 307
            self.text(BASE + r)

    def test_field_grid(self):
        t = self.text(BASE + "2.2.12.1/")
        assert "Dimensions</a> of new cusp forms" in t
        assert "Narrow class number" in t
        # level 16.1 in weight (2,2): new cusp dimension 3, summed over the characters (each
        # form counted once: before hilbertmodularforms#612 the spaces of chi and chi*eta,
        # eta the narrow class character, both held the forms of both)
        row = re.search(r'<td><a href="[^"]*/2\.2\.12\.1/16\.1/">16\.1</a></td>(.*?)</tr>', t, re.S).group(1)
        cells = re.findall(r'<td class="center">\s*(?:<a[^>]*>)?(?:<span[^>]*>)?([0-9]+|<small)', row)
        assert cells[0] == "3", cells
        t = self.text(BASE + "2.2.12.1/?type=eis&char=trivial")
        assert "Dimensions</a> of new Eisenstein series" in t
        self.text(BASE + "2.2.5.2/", status=404)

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

    def test_space_with_oldforms(self):
        # nontrivial character of conductor (8) at level 64.1: cusp dimension 6, of which 4 old
        # (hilbertmodularforms#607: the old space at a prime dividing the conductor)
        t = self.text(BASE + "2.2.5.1/64.1/3.3/h/")
        assert r'\(6\)</td><td class="center">\(2\)</td><td class="center">\(4\)' in t
        assert "2.2.5.1-64.1-3.3-h-a" in t
        assert "not been computed" not in t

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

    def test_qexpansion(self):
        # Q(sqrt 3) has narrow class number 2, and the different is not narrowly
        # principal: the ideal 1.1 lies in the component of 2.1, with nu = 1/2 + w/6
        t = self.text(BASE + "2.2.12.1/13.1/2.2/a/a/")
        assert r"\(\mathfrak{b} = 1.1\)" in t and r"\(\mathfrak{b} = 2.1\)" in t
        assert r"w^{2} - 3" in t
        i = t.index(r"\(\mathfrak{b} = 2.1\)")
        assert r"<td>1.1</td><td>\(\frac{1}{2} + \frac{1}{6}w\)</td><td>\(1\)</td>" in t[i:]
        # a_n on the component of 1.1 are rational multiples of sqrt 2 (inner twist)
        assert r"\(\beta\)" in t[:i]
        t = self.text(BASE + "2.2.5.1/31.1/2.2/a/a/")
        assert r"f_{\mathfrak{b}} = q^{\frac{2}{5} + \frac{1}{5}w} - 3 q^{\frac{4}{5} + \frac{2}{5}w}" in t
        t = self.text(BASE + "2.2.5.1/11.1/2.4/a/a/")
        assert r"\sum_{\mathfrak{n}} a_\mathfrak{n}\,\nu^{(k-k_0)/2}" in t

    def test_atkin_lehner(self):
        # weight 2, level 31.1 prime: w = +1, so a_31 = -1, and the Fricke sign is +1
        t = self.text(BASE + "2.2.5.1/31.1/2.2/a/a/")
        assert "Atkin&ndash;Lehner eigenvalues" in t
        assert 'knowl="mf.hilbert.fricke" kwargs="">Fricke sign</a>: \\(+1\\)' in t
        # nontrivial character: no Atkin-Lehner section
        assert "Atkin&ndash;Lehner" not in self.text(BASE + "2.2.5.1/49.1/3.3/b/c/")

    def test_atkin_lehner_search(self):
        # level 124.1 = p_2 p_31 over Q(sqrt5), weight (2,4): one form for each pair of signs but -,-
        url = BASE + "newforms/?field_label=2.2.5.1&level_norm=124&weight=2,4&atkin_lehner="
        t = self.text(url + "4.1%2B,31.1-")
        assert "2.2.5.1-124.1-2.4-a-b" in t and "2.2.5.1-124.1-2.4-a-a" not in t and "2.2.5.1-124.1-2.4-a-c" not in t
        t = self.text(url + "4.1-")
        assert "2.2.5.1-124.1-2.4-a-c" in t and "2.2.5.1-124.1-2.4-a-b" not in t
        t = self.text(url + "4.1-&showcol=atkin_lehner")
        assert "4.1: &minus;, 31.1: +" in t
        assert "is not a list of Atkin-Lehner signs" in self.text(url + "4.1")

    def test_fricke_search(self):
        assert "of 315 matches" in self.text(BASE + "newforms/?field_label=2.2.5.1&fricke_sign=-1")

    def test_eisenstein_level(self):
        # level (3) over Q(sqrt5): weight 2 Eisenstein space of dimension 2, all old
        t = self.text(BASE + "2.2.5.1/9.1/")
        assert "Eisenstein series" in t
        assert "2.2.5.1-9.1-2.2-E-a" in t
        t = self.text(BASE + "2.2.5.1/9.1/2.2/E-a/")
        # the dimensions of the Eisenstein series: total 2, new 0, old 2
        assert "Defining parameters" in t
        assert re.search(r'Eisenstein series(</a>)?</td><td class="center">\\\(2\\\)</td><td class="center">\\\(0\\\)</td><td class="center">\\\(2\\\)', t)
        assert "2.2.5.1-9.1-2.2-a" in t  # the cusp space as a friend

    def test_eisenstein_newform(self):
        # E_2(eta, eta) for the sign character eta of level 1 over Q(sqrt3): a_p = -(1 + N(p)) at 2.1 and 3.1
        t = self.text(BASE + "2.2.12.1/1.1/2.2/E-a/a/")
        assert r"\(E_k(\eta, \psi)\) with \(k = 2\)" in t
        assert 'href="/Character/Hecke/2.2.12.1/1.1/b"' in t
        assert r"\(-3\)" in t and r"\(-4\)" in t
        assert "Atkin&ndash;Lehner" not in t

    def test_eisenstein_constant_terms(self):
        # E_4 over Q(sqrt5): constant term zeta_F(-3)/4 = 1/240 at infinity, and kappa = 1/240
        t = self.text(BASE + "2.2.5.1/1.1/4.4/E-a/a/")
        assert "Constant terms" in t
        assert r"f_{\mathfrak{b}} = \frac{1}{240} + q^{" in t
        assert r"\kappa = \frac{1}{240}" in t
        # eta = psi of conductor 5.1: no constant term at infinity, kappa = -sqrt(5)/25 on the stratum 5.1
        t = self.text(BASE + "2.2.5.1/25.1/2.2/E-a/a/")
        assert r"\kappa = -\frac{\sqrt{5}}{25}" in t
        assert "is 5.1, the conductor" in t
        assert r"\operatorname{sgn} \mathrm{N}(-\gamma)" in t
        # E_2(eta, eta) over Q(sqrt3), eta the sign character of level 1: the two components
        # have constant terms -/+ zeta_F(-1)/4 = -/+ 1/24
        t = self.text(BASE + "2.2.12.1/1.1/2.2/E-a/a/")
        assert re.search(r'<td>1\.1</td>\s*<td class="center">\\\(-\\frac\{1\}\{24\}\\\)</td>', t)
        assert re.search(r'<td>2\.1</td>\s*<td class="center">\\\(\\frac\{1\}\{24\}\\\)</td>', t)
        # cusp forms have no constant term section
        assert "Constant terms" not in self.text(BASE + "2.2.5.1/31.1/2.2/a/a/")

    def test_eisenstein_search(self):
        Q5 = BASE + "newforms/?field_label=2.2.5.1"
        assert "of 880 matches" in self.text(Q5)  # cusp forms by default
        assert "of 237 matches" in self.text(Q5 + "&is_cuspidal=no")
        assert "at least 1000" in self.text(Q5 + "&is_cuspidal=any")  # 880 + 237: past 1000 the count is lazy
        assert "of 350 matches" in self.text(BASE + "spaces/?field_label=2.2.12.1&is_cuspidal=no")

    def test_base_change(self):
        # base change of 15.2.a.a (and of its twist 75.2.a.b by chi_5), matched with the existing page,
        # whose L-function brings in the elliptic curve
        t = self.text(BASE + "2.2.5.1/45.1/2.2/a/a/")
        assert "base change of <a href=\"/ModularForm/GL2/Q/holomorphic/15/2/a/a/\">15.2.a.a</a>" in t
        assert "/ModularForm/GL2/TotallyReal/2.2.5.1/holomorphic/2.2.5.1-45.1-a" in t
        assert 'href="/EllipticCurve/2.2.5.1/45.1/a"' in t
        # and the existing page links back
        assert "2.2.5.1-45.1-2.2-a-a" in self.text(BASE + "2.2.5.1/holomorphic/2.2.5.1-45.1-a")
        # a twist of a base change that is not one itself
        t = self.text(BASE + "2.2.5.1/256.1/2.2/a/b/")
        assert "of the base change of" in t

    def test_cm(self):
        t = self.text(BASE + "2.2.5.1/81.1/2.2/a/a/")
        assert 'href="/Character/Hecke/2.2.5.1/9.1/b"' in t
        assert "(48 matches)" in self.text(BASE + "newforms/?field_label=2.2.40.1&is_cm=yes")
        assert "of 86 matches" in self.text(BASE + "newforms/?field_label=2.2.5.1&is_base_change=yes")

    def test_downloads(self):
        t = self.text(BASE + "2.2.5.1/49.1/3.3/b/c/download/magma")
        for x in ["NN := ideal<ZF", "HilbertCuspForms(F, NN, chi, k)", "function make_newform()", "heckeEigenvalues"]:
            assert x in t
        t = self.text(BASE + "2.2.5.1/31.1/2.2/a/a/download/sage")
        assert "AL_eigenvalues[ZF.ideal(" in t and "hecke_eigenvalues = dict(" in t
        t = self.text(BASE + "2.2.12.1/1.1/2.2/E-a/a/download/magma")
        assert "EisensteinSeries(" in t and "eta :=" in t
        self.text(BASE + "2.2.5.1/31.1/2.2/a/a/download/pdf", status=404)

    def test_data_page(self):
        t = self.text(BASE + "newform_data/2.2.5.1-31.1-2.2-a-a")
        assert "hmf_hecke_nf_test" in t

    def test_space_search(self):
        t = self.text(BASE + "spaces/?field_label=2.2.5.1&weight=3,3&char_order=2")
        assert "2.2.5.1-9.1-3.3-b" in t
        t = self.text(BASE + "spaces/?field_label=2.2.5.1&level_norm=31")
        assert "2.2.5.1-31.1-2.2-a" in t

    def test_newform_search(self):
        # counts restricted to one field, so that loading other fields does not change them
        Q5 = BASE + "newforms/?field_label=2.2.5.1&"
        assert "of 226 matches" in self.text(Q5 + "coefficient_field=Q")
        assert "(10 matches)" in self.text(Q5 + "dim=3-4&weight=3,3")
        assert "of 147 matches" in self.text(Q5 + "weight=2,4")
        assert "of 73 matches" in self.text(BASE + "newforms/?field_label=2.2.12.1&coefficient_field=Q&weight=2,2")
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
        self.text(BASE + "notafield/", status=404)
        self.text(BASE + "2.2.5.1/x/", status=404)
        self.text(BASE + "2.2.5.1/9999.1/", status=404)
        self.text(BASE + "newform_data/2.2.5.1-31.1-2.2-a-z", status=404)
        self.text(BASE + "newform_data/nonsense", status=404)

    def test_bad_jump(self):
        t = self.text(BASE + "newforms/?jump=nonsense")
        assert "nonsense</span> is not a valid field, level, space or newform label" in t
        r = self.tc.get(BASE + "newforms/?jump=2.2.5.1-31.1")
        assert r.location.endswith(BASE + "2.2.5.1/31.1/")
        r = self.tc.get(BASE + "newforms/?jump=2.2.5.1")
        assert r.location.endswith(BASE + "2.2.5.1/")

    def test_lfunction_rows_on_the_fly(self):
        # Without the PoC L-function tables, the rows are converted from the computed ones by
        # poc_to_lfunc, which also built those tables: the two must agree.
        from lmfdb import db
        from lmfdb.lfunctions import LfunctionPoC as P
        keys = ["Lhash", "label", "origin", "degree", "conductor", "central_character", "rational",
                "self_dual", "conjugate", "root_number", "order_of_vanishing", "motivic_weight",
                "gamma_factors", "mu_real", "nu_real_doubled", "coefficient_field", "euler_factors",
                "bad_primes", "positive_zeros"]
        urls = ["ModularForm/GL2/TotallyReal/2.2.5.1/31.1/2.2/a/a/1/1",          # in the LMFDB
                "ModularForm/GL2/TotallyReal/2.2.5.1/49.1/3.3/b/c/1/1",          # not: non-trivial character
                "Character/Hecke/2.2.5.1/31.1/b/1",                              # in the LMFDB (155.154)
                "Character/Hecke/2.2.12.1/49.1/f/1"]                              # not
        stored = {}
        for url in urls:
            inst = P.poc_instance(url)
            assert inst is not None, url
            stored[url] = (inst, P.poc_lfunction(inst["Lhash"]), P.poc_instances(inst["Lhash"]))
        saved = (P.POC_LFUNC_TABLE, P.POC_INSTANCE_TABLE)
        P.POC_LFUNC_TABLE = P.POC_INSTANCE_TABLE = "no_such_table"
        compared = 0
        try:
            for url in urls:
                inst0, row0, insts0 = stored[url]
                inst = P.poc_instance(url)
                assert inst["Lhash"] == inst0["Lhash"] and inst["label"] == inst0["label"], url
                if not inst["Lhash"].startswith("poc-"):
                    continue   # an L-function the LMFDB has: its own row is used in both cases
                row = P.poc_lfunction(inst["Lhash"])
                for k in keys:
                    a, b = row.get(k), row0.get(k)
                    if k in ("euler_factors", "positive_zeros") and row["coefficient_field"] == "CDF":
                        assert len(a) == len(b), (url, k)
                        continue
                    if k == "positive_zeros":
                        assert all(abs(float(x) - float(y)) < 1e-10 for x, y in zip(a, b)), (url, k)
                        continue
                    assert a == b, (url, k, a, b)
                assert url in [i["url"] for i in P.poc_instances(inst["Lhash"])]
                assert P.object_name(P.poc_instances(inst["Lhash"])[0])
                compared += 1
        finally:
            P.POC_LFUNC_TABLE, P.POC_INSTANCE_TABLE = saved
        assert compared == 2 and db[P.POC_LFUNC_TABLE].count() > 0

    def test_old_pages(self):
        # the existing HMF pages still work beside the new ones
        t = self.text(BASE + "2.2.5.1/holomorphic/2.2.5.1-31.1-a")
        assert "2.2.5.1-31.1-a" in t
