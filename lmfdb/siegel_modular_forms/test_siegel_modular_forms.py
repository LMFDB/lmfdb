"""
Tests for the rewritten Siegel modular forms pages (smf_* tables).

The data on devmirror is provisional and only partially loaded, so tests
that depend on database content use runtime skip guards rather than
failing when a table or label has not been loaded yet.

Recovered content from the pre-rewrite tests
--------------------------------------------
The old test_siegel_modular_forms.py exercised the smf_samples-based pages
(families Sp4Z, Sp4Z_2, Sp4Z_j, Gamma0_N, Kp, Sp6Z, Sp8Z).  Wherever the
same mathematical object exists in the new smf_* tables, its assertions
have been ported below with values re-verified against the database and
against the classical formulas (see test_igusa_cusp_forms,
test_eisenstein_series, test_klingen_eisenstein, test_maass_spezialschar,
test_paramodular_277, test_sp4z_dimension_tables, test_gamma0_2_dimensions,
test_gamma0_3_and_gamma2_totals).
The old Sp4Z scalar dimension table (Igusa's numbers), the old
M_{k,2}(Gamma_0(2)) table and the old Gamma0_3 total dim M_20(Gamma_0(3)) = 74
agree exactly with the new smf_newspaces data.

Content of the old tests that is NOT recoverable on the new pages
(re-add if/when the data or features return):
 * Sample pages driven by db.smf_samples (129 samples: Sp4Z 97, Sp4Z_2 12,
   Sp8Z 10, Sp6Z 2, Kp 8).  The rewrite has no sample routes; smf_samples,
   smf_ev and smf_fc still exist on devmirror but are unused by the code.
 * Sp4Z.24_E (weight 24 Siegel Eisenstein): eigenvalue 35184384671745
   (= 1 + 2^22 + 2^23 + 2^45), the ev_index=19/fc_det UI, Fourier
   coefficients such as (0, 0, 25), and mod-p reduction (1000000007 ->
   384425457).  Scalar level-1 data now stops at weight 20; the same
   eigenvalue formula is asserted at weight 12 in test_eisenstein_series.
 * Sp4Z.18_Maass eigenvalue "-144a + 135840" (= 135768 - b with
   b = 72*sqrt(2356201)): the newform 2.S.1.18.0.a.c exists (its defining
   polynomial x^2 - x - 589050 is asserted below), but smf_hecke_nf stores
   its lambda_2 as 135768 + 196607*b, i.e. the Eisenstein summand
   2^16 + 2^17 = 196608 was added to BOTH coordinates instead of only the
   rational one, so the displayed eigenvalue disagrees with the classical
   value and is not asserted.  Its Fourier coefficients ("10a - 8340",
   dets (1,1,1), (2,2,2)) and the modulus-reduction UI are also gone.
 * Sp4Z.56_Ups ("interesting cusp form", "6085 bytes", "7912968 bytes"):
   no weight-56 data.
 * Kp weight-2 Poor--Yuen samples 2_PY2_{277,349,353,389,461,523,587+-}:
   the new paramodular (K) data starts at weight (3, 0).
 * Sp6Z (Miyawaki lifts, "Miyawaki (1)") and Sp8Z (Ikeda/Miyawaki lifts,
   "Other_II (2)"): no degree > 2 data in smf_newforms/smf_newspaces.
 * Old dimension-table families with no new counterpart: Gamma1_2 (no
   Gamma_1(N) family), Gamma0_4 (dim M_20 = 192), Gamma0_4_psi_4
   (dim M_40 = 495) and Gamma0_4_half (non-cusp 129 at k = 20): level 4,
   characters and half-integral weight are absent; Gamma0_3_psi_3
   (dim M_19 = 68): no nontrivial character orbits at level 3.
 * Gamma_2 tables decomposed by Sp(4,F_2) = S_6 irreps (columns 111111,
   3111, ...): the new pages show the dimensions of the whole space and of
   its new and old parts, not the S_6 decomposition.  The totals of the
   scalar-valued spaces are asserted in test_gamma0_3_and_gamma2_totals.
Additionally, the deleted lmfdb/siegel_modular_forms/test_smf.py was a
byte-identical stray copy (commit c0fdb6f551, Aug 2022) of
classical_modular_forms/test_cmf.py; all of its GL(2) assertions live on
in lmfdb/classical_modular_forms/, so nothing Siegel was lost with it.
"""

import ast
import re

from lmfdb.tests import LmfdbTest
from lmfdb import db


def _strip_strings(text):
    """The text with the contents of double-quoted strings removed"""
    return re.sub(r'"(?:[^"\\]|\\.)*"', '""', text)


def _check_download_syntax(lang, data):
    """
    Check that a downloaded file is well formed: Sage parses with ``ast``; for Magma and gp the
    brackets (outside strings and comments) balance, every statement ends with a semicolon, and
    no Python None or NULL is left.
    """
    if lang == "sage":
        ast.parse(data)
        return
    comment = {"magma": "//", "gp": "\\\\"}[lang]
    pairs = {")": "(", "]": "[", "}": "{"}
    code = "\n".join(line for line in _strip_strings(data).split("\n")
                     if not line.lstrip().startswith(comment))
    if lang == "magma":
        assert code.count("[*") == code.count("*]"), code[:500]
    stack = []
    for ch in code:
        if ch in "([{":
            stack.append(ch)
        elif ch in pairs:
            assert stack and stack.pop() == pairs[ch], (lang, code[:500])
    assert not stack, (lang, code[:500])
    for word in ["None", "NULL"]:
        assert not re.search(r"\b%s\b" % word, code), (lang, word, code[:500])
    assert "\\" not in code, (lang, code[:500])
    # every top-level assignment is ended by a semicolon, and nothing follows the last one
    assign = {"magma": ":=", "gp": "="}[lang]
    depth, last, assignments, ends = 0, 0, 0, 0
    for i, ch in enumerate(code):
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif depth == 0 and code.startswith(assign, i):
            assert assignments == ends, (lang, code[last:i][:300])
            assignments += 1
        elif ch == ";" and depth == 0:
            ends += 1
            last = i + 1
    assert assignments == ends and code[last:].strip() == "", (lang, code[last:][:300])


class SmfTest(LmfdbTest):
    def check(self, url, text):
        data = self.tc.get("/ModularForm/GSp/Q/" + url, follow_redirects=True).get_data(as_text=True)
        # Match against both the raw page (for links) and a tag-stripped
        # version (for text that is interrupted by knowl links or line breaks)
        html = re.sub(r"\s+", " ", data)
        stripped = re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", data))
        if not isinstance(text, list):
            text = [text]
        for t in text:
            t = re.sub(r"\s+", " ", t)
            assert t in html or t in stripped, (
                "expected string '%s' not found in page /ModularForm/GSp/Q/%s"
                % (t, url)
            )
        return data

    def need_forms(self, label=None):
        if not db.smf_newforms.count():
            self.skipTest("smf_newforms not yet loaded on devmirror")
        if label is not None and not db.smf_newforms.label_exists(label):
            self.skipTest("%s not in smf_newforms on devmirror" % label)

    def need_spaces(self, label=None):
        if not db.smf_newspaces.count():
            self.skipTest("smf_newspaces not yet loaded on devmirror")
        if label is not None and not db.smf_newspaces.label_exists(label):
            self.skipTest("%s not in smf_newspaces on devmirror" % label)

    def test_browse_page(self):
        r"""
        Check the top-level browse page for Siegel modular forms
        """
        self.need_forms()
        self.check("", [
            "Siegel modular forms",
            "The database currently contains",
            "Browse newforms",
            "Browse newspaces",
            "By weight",
            "By level",
            "Some interesting newforms",
            "random newform",
            "paramodular",
            "/ModularForm/GSp/Q/stats",
            "provisional",
        ])

    def test_random_page(self):
        """
        Test 3 random newform pages
        """
        self.need_forms()
        for _ in range(3):
            self.check("random/", ["Newform orbit", "Newspace parameters", "Automorphic type"])

    def test_random_space(self):
        """
        Test a random newspace page
        """
        self.need_spaces()
        self.check("random_space/", "Space of Siegel modular forms")

    def test_newform_pages(self):
        """
        Test some specific newform pages, including scalar and vector-valued
        weights, all three families, and dimension larger than 1
        """
        # Siegel family (Sp(4,Z)), scalar weight 12
        self.need_forms("2.S.1.12.0.a.a")
        self.check("2/S/1/12.0/a/a/", [
            "Newform orbit 2.S.1.12.0.a.a",
            "Newspace parameters",
            "Newform invariants",
            "(12, 0)",
        ])
        # principal family, vector-valued weight (2,12), Yoshida lift
        self.need_forms("2.P.2.2.12.a.a")
        self.check("2/P/2/2.12/a/a/", [
            "Newform orbit 2.P.2.2.12.a.a",
            "principal",
            "(2, 12)",
            "Automorphic type",
            "Dirichlet series",
            "53460",  # coefficient of 5^{-s} in the spin L-series
        ])
        # paramodular family
        self.need_forms("2.K.568.3.0.a.c")
        self.check("2/K/568/3.0/a/c/", [
            "Newform orbit 2.K.568.3.0.a.c",
            "paramodular",
            "568 = 2^{3} \\cdot 71",
            "General type (G)",
        ])
        # dimension 2 form
        self.need_forms("2.K.1.4.20.a.a")
        self.check("2/K/1/4.20/a/a/", ["Newform orbit 2.K.1.4.20.a.a", "Dimension"])
        # vector-valued Siegel family form
        self.need_forms("2.S.1.4.8.a.a")
        self.check("2/S/1/4.8/a/a/", "Newform orbit 2.S.1.4.8.a.a")

    def test_space_pages(self):
        """
        Test newspace pages, including the dimension and decomposition tables
        """
        self.need_spaces("2.K.568.3.0.a")
        self.check("2/K/568/3.0/a/", [
            "Space of Siegel modular forms of level 568 and weight (3, 0)",
            "Defining parameters",
            "Cusp forms",
            "Saito-Kurokawa lifts (P)",
            "General type (G)",
            "Atkin-Lehner",
            "newform subspaces",
            "2.K.568.3.0.a.a",
        ])
        self.need_spaces("2.S.1.12.0.a")
        self.check("2/S/1/12.0/a/", [
            "Space of Siegel modular forms of level 1 and weight (12, 0)",
            "M_{12,0}",
        ])

    def test_dimension_tables(self):
        """
        Test the dimension tables for newforms and for spaces
        """
        self.need_forms()
        self.need_spaces()
        self.check("?search_type=Dimensions&degree=2&family=K", [
            "Dimension search results",
            "The dimensions shown below are for the space of newforms",
            "n/a",
        ])
        self.check("?search_type=Dimensions&degree=2&family=K&weight=3&level=1-24", [
            "Dimension search results",
            "(3, 0)",
        ])
        self.check("?search_type=SpaceDimensions&degree=2&family=K", [
            "Dimension search results",
            "The dimensions shown are for spaces of modular forms",
            "All modular forms",
            "New cusp forms",
            "Old Eisenstein series",
        ])

    def test_newform_search(self):
        """
        Test the newform search results
        """
        self.need_forms("2.K.568.3.0.a.c")
        self.check("?search_type=List&family=K&weight=3&level=568", [
            "Siegel newform search results",
            "Results (",
            "2.K.568.3.0.a.c",
        ])
        self.check("2/", ["Siegel newform search results", "Results ("])
        self.check("2/K/", ["Siegel newform search results", "Results ("])

    def test_space_search(self):
        """
        Test the newspace search results
        """
        self.need_spaces()
        self.check("?search_type=Spaces&degree=2&family=K&level=1-100", [
            "Newspace search results",
            "Results (",
            "2.K.",
        ])

    def test_space_search_aldims(self):
        """
        The Atkin-Lehner dimensions of the new subspace, in the sign-vector
        order of the space page: in S_{3,0}^new(K(161)), of dimension 17, the
        classes (w_7, w_23) = (+,+), (+,-), (-,+), (-,-) have dimensions
        0, 11, 6, 0, of which 0, 3, 1, 0 are of general type (the old
        Saito-Kurokawa lifts are not counted).  The space page puts each
        dimension under its signs.
        """
        self.need_spaces("2.K.161.3.0.a")
        self.check("?search_type=Spaces&degree=2&family=K&level=161&weight=3", [
            "AL-dims.",
            r"\(0\)+\(11\)+\(6\)+\(0\)",
        ])
        self.check("2/K/161/3.0/a/", [
            r"\(+\) \(-\) $-$ \(11\) \(3\)",
            r"\(-\) \(+\) $-$ \(6\) \(1\)",
            r"Minus space \(-\) \(17\) \(4\)",
        ])

    def test_trace_search(self):
        """
        Test the trace search results
        """
        self.need_forms()
        self.check("?search_type=Traces&degree=2&family=K&level=1-20", [
            "search results",
            "Results (",
        ])

    def test_stats(self):
        """
        Test the statistics page
        """
        self.need_forms()
        self.check("stats", [
            "Siegel modular forms: Statistics",
            "Distribution of levels and absolute dimension",
            "newforms",
            "Newforms of degree 2.",
        ])
        # the table counts the forms of degree 2 and its cells link to searches of degree 2
        from lmfdb.siegel_modular_forms.siegel_modular_form import SMF_stats
        assert all(attr.get('constraint', {}).get('degree') == 2 for attr in SMF_stats.stat_list)
        # (the urls of every cell, also those with no count, e.g. while the stats with this
        # constraint are not yet stored; the totals have a link only once they count something,
        # and the totals over all the levels have no level in it)
        with self.app.test_request_context():
            grid = SMF_stats().distributions[0]['grid']
        cells = [cell['query'] for _, row in grid for cell in row if cell.get('query')]
        assert cells and all("degree=2" in u for u in cells), cells[:5]
        inner = [cell['query'] for _, row in grid for cell in row
                 if cell.get('query') and cell.get('extraclass') not in ('totalrow', 'totalcorner')]
        assert inner and all("level=" in u for u in inner), inner[:5]
        # the counts are over all types, the searches default to type G: the cells ask for all
        assert all("aut_rep_type=any" in u for u in cells), cells[:5]

    def test_dynamic_stats(self):
        """
        Test the dynamic statistics page
        """
        self.need_forms()
        self.check(
            "dynamic_stats?col1=level&buckets1=1-100%2C101-999&proportions=recurse"
            "&col2=dim&buckets2=1-4%2C5-1000&search_type=DynStats",
            "Dynamic statistics",
        )

    def test_jump(self):
        """
        Test the jump box, including error messages
        """
        self.need_forms("2.S.1.12.0.a.a")
        self.check("?jump=2.S.1.12.0.a.a", "Newform orbit 2.S.1.12.0.a.a")
        self.check("?jump=2.K.568.3.0.a", "Space of Siegel modular forms of level 568")
        self.check("?jump=maria", "is not a valid newform or space label")

    def test_not_found(self):
        """
        Check that missing labels and invalid families give proper errors
        """
        self.check("?jump=2.K.9999.3.0.a.z", "Newform 2.K.9999.3.0.a.z not found")
        self.check("2/K/9999/3.0/a/", "Space 2.K.9999.3.0.a not found")
        page = self.tc.get("/ModularForm/GSp/Q/2/X/", follow_redirects=True)
        assert page.status_code == 404

    def test_downloads(self):
        """
        Test the download links that appear on newform and newspace pages
        """
        self.need_forms("2.P.2.2.12.a.a")
        self.check("download_traces/2.P.2.2.12.a.a", "[0, 1, 0, -600, 4096, -53460")
        self.check("download_newform/2.P.2.2.12.a.a", [
            "Stored data for newform 2.P.2.2.12.a.a",
            '"analytic_rank_proved"',
        ])
        self.need_spaces("2.K.568.3.0.a")
        self.check("download_newspace/2.K.568.3.0.a", [
            "Stored data for newspace 2.K.568.3.0.a",
            '"ALdims"',
        ])

    def test_fourier_coefficients(self):
        """
        Fourier coefficients of paramodular newforms of levels 31 (weight 4) and 101 (weight 3,
        dimension 9), on the newform page and in the Sage download
        """
        self.need_forms("2.K.101.3.0.a.b")
        if not db.smf_qexp_coeffs.exists({"hecke_orbit_code": db.smf_newforms.lookup("2.K.101.3.0.a.b", "hecke_orbit_code")}):
            self.skipTest("Fourier coefficients of 2.K.101.3.0.a.b not loaded on devmirror")
        self.check("2/K/31/4.0/a/a/", ["Fourier coefficients", "[1, -11, 31]", "Fourier coefficients to Sage"])
        self.check("2/K/101/3.0/a/b/", r"23 - 2 \beta_{1} - 2 \beta_{2} - \beta_{3} - \beta_{4} + 2 \beta_{6}")
        self.check("download_qexp/2.K.101.3.0.a.b", [
            "fourier_data = [[[1, -20, 101], [23, -2, -2, -1, -1, 0, 2, -3, -3]]",
            "a(T') = (alpha delta - beta gamma)^k a(T), here with k = 3",
        ])
        # an orbit whose Fourier coefficients cannot generate the coefficient ring: they are
        # written in the basis 1, gamma of the larger order O'
        self.need_forms("2.K.69.3.0.a.b")
        self.check("2/K/69/3.0/a/b/", [r"of an order \(\mathcal{O}' \supseteq \mathcal{O}\) of index \(2\)", r"\frac{1}{2} + \frac{1}{2} \beta", r"1 - \gamma"])
        # an orbit whose Fourier coefficients generate a non-principal ideal of O'
        self.need_forms("2.K.109.3.0.a.b")
        self.check("2/K/109/3.0/a/b/", [r"(not principal)", r"\([\mathcal{O}' : J] = 8\)"])
        self.check("download_qexp/2.K.109.3.0.a.b", ["least index [O' : J] = 8", "ideal_data = "])

    def test_fourier_normalization_condition(self):
        """
        The line on what the normalization of the stored Fourier coefficients rests on
        (smf_hecke_nf.qexp_normalization): GRH, the rational scaling, or nothing
        """
        from lmfdb.siegel_modular_forms.web_newform import WebNewform
        f = WebNewform.__new__(WebNewform)
        with self.app.test_request_context():       # display_knowl needs the request (current_user)
            for kind, text in [('GRH', 'assumes GRH'), ('rational', 'only a rational scaling')]:
                f.fourier_normalization_kind = kind
                line = f.fourier_normalization_condition()
                assert text in line and 'normalization' in line, (kind, line)
            for kind in ['unconditional', None]:
                f.fourier_normalization_kind = kind
                assert f.fourier_normalization_condition() == "", kind
        # on the newform page, once the column is in the database: 2.K.101.3.0.a.b has a Hecke
        # field of degree 9 (GRH), 2.K.31.4.0.a.a is rational (unconditional: no line)
        if 'qexp_normalization' not in db.smf_hecke_nf.search_cols:
            self.skipTest("smf_hecke_nf.qexp_normalization not in the database yet")
        self.need_forms("2.K.101.3.0.a.b")
        self.need_forms("2.K.31.4.0.a.a")
        code = db.smf_newforms.lookup("2.K.101.3.0.a.b", "hecke_orbit_code")
        if not db.smf_qexp_coeffs.exists({"hecke_orbit_code": code}):
            self.skipTest("Fourier coefficients of 2.K.101.3.0.a.b not loaded")
        kind = db.smf_hecke_nf.lucky({"hecke_orbit_code": code}, "qexp_normalization")
        if kind != "GRH":
            self.skipTest("qexp_normalization of 2.K.101.3.0.a.b is %r, not 'GRH'" % kind)
        self.check("2/K/101/3.0/a/b/", "assumes GRH")
        self.not_check_args("/ModularForm/GSp/Q/2/K/31/4.0/a/a/", "assumes GRH")

    def test_vector_fourier_coefficients(self):
        """
        Fourier coefficients of a vector-valued newform (weight det^3 Sym^2): the coefficients are
        columns of components, with the convention stated, and the download gives the components
        """
        self.need_forms("2.K.26.3.2.a.a")
        if not db.smf_qexp_coeffs.exists({"hecke_orbit_code": db.smf_newforms.lookup("2.K.26.3.2.a.a", "hecke_orbit_code")}):
            self.skipTest("Fourier coefficients of 2.K.26.3.2.a.a not loaded on devmirror")
        self.check("2/K/26/3.2/a/a/", [
            "Fourier coefficients",
            r"the column of the coefficients of \(x^{2}, xy, y^{2}\)",
            'knowl="mf.siegel.fourier_coefficients.vector_valued"',
            r"\begin{pmatrix} 1 \\ -10 \\ 26 \end{pmatrix}",
        ])
        self.check("download_qexp/2.K.26.3.2.a.a", [
            "weight = [3, 2]",
            "fourier_data = [[[1, -10, 26], [[1], [-10], [26]]], [[1, -14, 52], [[-1], [26], [-130]]]",
        ])
        # a(T) at forms that are not stored reduced, through the lookup on the page: in the class
        # of [1, -10, 26], the first by a matrix of determinant 1, the second of determinant -1
        self.check("2/K/26/3.2/a/a/?T=1,42,442", [
            r"\( a([1, 42, 442]) = \begin{pmatrix} 1 \\ 42 \\ 442 \end{pmatrix} \)",
        ])
        self.check("2/K/26/3.2/a/a/?T=1,10,26", [
            r"\( a([1, 10, 26]) = \begin{pmatrix} -1 \\ -10 \\ -26 \end{pmatrix} \)",
        ])

    def test_underlying_data(self):
        """
        Test the underlying data pages
        """
        self.need_forms("2.P.2.2.12.a.a")
        self.check("data/2.P.2.2.12.a.a", [
            "Newform data - 2.P.2.2.12.a.a",
            "smf_newforms",
            "smf_hecke_nf",
        ])
        self.need_spaces("2.K.568.3.0.a")
        self.check("data/2.K.568.3.0.a", [
            "Newspace data - 2.K.568.3.0.a",
            "smf_newspaces",
        ])

    def test_interesting(self):
        """
        Test the interesting newforms and newspaces pages
        """
        self.check("interesting_newforms", "Some interesting newforms")
        self.check("interesting_spaces", "Some interesting newspaces")

    def test_sidebar(self):
        """
        Test the learn-more pages
        """
        self.check("Completeness", "Completeness of Siegel modular form data")
        self.check("Source", "Source of Siegel modular form data")
        self.check("Reliability", "Reliability of Siegel modular form data")
        self.check("Labels", "Labels for Siegel modular forms")

    # ------------------------------------------------------------------
    # Mathematical content recovered from the pre-rewrite sample pages
    # (see the module docstring for the items that could not be ported).
    # All eigenvalues below were re-verified against classical formulas:
    # for a Saito-Kurokawa lift of f in S_{2k-2}(1) the spin coefficient
    # is a_p(f) + p^{k-2} + p^{k-1}, for the Klingen-Eisenstein series of
    # f in S_{k+j}(1) it is a_p(f)(1 + p^{k-2}), and for the weight-k
    # Siegel Eisenstein series it is 1 + p^{k-2} + p^{k-1} + p^{2k-3}.
    # ------------------------------------------------------------------

    def test_igusa_cusp_forms(self):
        """
        The Igusa cusp forms chi_10 and chi_12 (the weight-10 and weight-12
        cusp forms for Sp(4,Z)), which are Saito-Kurokawa lifts of the
        elliptic newforms 1.18.a.a and 1.22.a.a
        """
        self.need_forms("2.S.1.10.0.a.b")
        self.check("2/S/1/10.0/a/b/", [
            "Newform orbit 2.S.1.10.0.a.b",
            "Saito-Kurokawa Lift (P)",
            # lambda_2 = -528 + 2^8 + 2^9, lambda_3 = -4284 + 3^8 + 3^9,
            # lambda_5 = -1025850 + 5^8 + 5^9
            "1 + 240 * 2^{-s} + 21960 * 3^{-s}",
            "1317900 * 5^{-s}",
            "Modular form 1.18.a.a",
        ])
        self.need_forms("2.S.1.12.0.a.c")
        self.check("2/S/1/12.0/a/c/", [
            "Newform orbit 2.S.1.12.0.a.c",
            "Saito-Kurokawa Lift (P)",
            # lambda_2 = -288 + 2^10 + 2^11, lambda_3 = -128844 + 3^10 + 3^11,
            # lambda_5 = 21640950 + 5^10 + 5^11
            "1 + 2784 * 2^{-s} + 107352 * 3^{-s}",
            "80234700 * 5^{-s}",
            "Modular form 1.22.a.a",
        ])
        self.check("download_traces/2.S.1.12.0.a.c",
                   "[0, 1, 2784, 107352, 4441088, 80234700")

    def test_eisenstein_series(self):
        """
        The Siegel Eisenstein series of weight 12 for Sp(4,Z).  This ports
        the old Sp4Z.24_E eigenvalue test (weight 24 is not in the new
        data): the eigenvalue formula 1 + p^{k-2} + p^{k-1} + p^{2k-3} gave
        35184384671745 for k=24, p=2 and gives 2100225 for k=12, p=2.
        """
        self.need_forms("2.S.1.12.0.a.a")
        self.check("2/S/1/12.0/a/a/", [
            "Newform orbit 2.S.1.12.0.a.a",
            "Siegel-Eisenstein (F)",
            # 1 + 2^10 + 2^11 + 2^21 and 1 + 3^10 + 3^11 + 3^21
            "1 + 2100225 * 2^{-s} + 10460589400 * 3^{-s}",
            "476837216796876 * 5^{-s}",
        ])

    def test_klingen_eisenstein(self):
        """
        Klingen-Eisenstein series in the vector-valued spaces M_{10,2} and
        M_{10,10} for Sp(4,Z), attached to the elliptic newforms 1.12.a.a
        (Delta) and 1.20.a.a; this recovers the old Sp4Z_2/Sp4Z_j browse
        pages with sharper content
        """
        self.need_forms("2.S.1.10.2.a.a")
        self.check("2/S/1/10.2/a/a/", [
            "Newform orbit 2.S.1.10.2.a.a",
            "Klingen-Eisenstein (Q)",
            # tau(2)(1 + 2^8) = -6168, tau(3)(1 + 3^8) = 1653624
            "1 - 6168 * 2^{-s} + 1653624 * 3^{-s}",
            "Modular form 1.12.a.a",
        ])
        self.need_forms("2.S.1.10.10.a.a")
        self.check("2/S/1/10.10/a/a/", [
            "Newform orbit 2.S.1.10.10.a.a",
            "Klingen-Eisenstein (Q)",
            # a_2(1.20.a.a)(1 + 2^8) = 456*257, a_3(1.20.a.a)(1 + 3^8) = 50652*6562
            "1 + 117192 * 2^{-s} + 332378424 * 3^{-s}",
            "Modular form 1.20.a.a",
        ])

    def test_maass_spezialschar(self):
        """
        The old Sp4Z.18_Maass sample: the weight-18 Maass spezialschar
        (Saito-Kurokawa) eigenform with coefficient field
        Q[x]/(x^2 - x - 589050), the lift of the elliptic newform 1.34.a.a.
        (Its stored Hecke eigenvalues are not asserted; see the module
        docstring.)
        """
        self.need_forms("2.S.1.18.0.a.c")
        self.check("2/S/1/18.0/a/c/", [
            "Newform orbit 2.S.1.18.0.a.c",
            "(18, 0)",
            "Saito-Kurokawa Lift (P)",
            "x^{2} - x - 589050",
            "Modular form 1.34.a.a",
        ])

    def test_paramodular_277(self):
        """
        Weight-3 paramodular forms of level 277 (the level emphasized on
        the old Kp browse page): dim S_3(K(277)) = 56 = 33 (Saito-Kurokawa)
        + 23 (general type), with Atkin-Lehner/Fricke split 1/55, and the
        rational general-type eigenform 2.K.277.3.0.a.a
        """
        self.need_spaces("2.K.277.3.0.a")
        self.check("2/K/277/3.0/a/", [
            "S_{3,0}(K(277))",
            "Cusp forms 56 0 56",
            "Saito-Kurokawa lifts (P) 33 0 33",
            "General type (G) 23 0 23",
            r"\(+\) \(1\) \(1\) \(-\) \(55\) \(22\)",
            "2.K.277.3.0.a.a",
        ])
        self.need_forms("2.K.277.3.0.a.a")
        # the Dirichlet series, or the link to the L-function once the LMFDB has it
        lfun = db.lfunc_instances.lucky({'url': 'ModularForm/GSp/Q/2/K/277/3.0/a/a'}, 'label')
        self.check("2/K/277/3.0/a/a/", [
            "Newform orbit 2.K.277.3.0.a.a",
            "General type (G)",
            ("L-function %s" % lfun) if lfun else "1 - 5 * 2^{-s} - 10 * 3^{-s} + 7 * 4^{-s}",
        ])

    def test_sp4z_dimension_tables(self):
        """
        Numeric dimension tables for scalar-valued Siegel modular forms of
        level 1 (Igusa's classical dimensions, as served by the old Sp4Z
        dimension table): dim M_k(Sp(4,Z)) for k = 4..20 is
        1,0,1,0,1,0,2,0,3,0,2,0,4,0,4,0,5 and the newform dimensions
        include dim S_10 = dim S_12 = 1
        """
        self.need_spaces("2.S.1.12.0.a")
        self.need_forms("2.S.1.12.0.a.a")
        # space dimensions (full spaces M_{k,0}(Sp(4,Z)))
        self.check("?search_type=SpaceDimensions&degree=2&family=S&level=1&weight=1-20", [
            "The dimensions shown are for spaces of modular forms",
            "(4, 0) 1 (5, 0) 0 (6, 0) 1 (7, 0) 0 (8, 0) 1 (9, 0) 0 (10, 0) 2 (11, 0) 0 (12, 0) 3",
            "(14, 0) 2 (15, 0) 0 (16, 0) 4 (17, 0) 0 (18, 0) 4 (19, 0) 0 (20, 0) 5",
        ])
        # newform dimensions (there are no scalar-valued forms of odd weight below 35)
        self.check("?search_type=Dimensions&degree=2&family=S&level=1&weight=6-20&aut_rep_type=any", [
            "The dimensions shown below are for the space of newforms",
            "(10, 0) 2 (11, 0) 0 (12, 0) 3",
            "(16, 0) 4 (17, 0) 0 (18, 0) 4 (19, 0) 0 (20, 0) 5",
        ])
        # the weight-12 space page: 3 = Eisenstein (F) + Klingen (Q) + Maass (P),
        # with the eigenvalue columns of the decomposition table
        self.check("2/S/1/12.0/a/", [
            "M_{12,0}",
            "2.S.1.12.0.a.a", "2.S.1.12.0.a.b", "2.S.1.12.0.a.c",
            "2100225",  # Siegel Eisenstein lambda_2
            "-24600",   # Klingen-Eisenstein lambda_2 = tau(2)(1 + 2^10)
            "2784",     # chi_12 lambda_2
        ])
        self.check("2/S/1/10.0/a/", [
            "M_{10,0}",
            "131841",   # Siegel Eisenstein lambda_2 = 1 + 2^8 + 2^9 + 2^17
            "240",      # chi_10 lambda_2
        ])
        # old browse pages Sp4Z_2/10/ and Sp4Z_j/10/10/
        self.need_spaces("2.S.1.10.2.a")
        self.check("2/S/1/10.2/a/", "M_{10,2}")
        self.need_spaces("2.S.1.10.10.a")
        self.check("2/S/1/10.10/a/", "M_{10,10}")

    def test_paramodular_dimension_table(self):
        """
        Weight-3 paramodular newform dimensions around level 277
        """
        self.need_spaces("2.K.277.3.0.a")
        self.check("?search_type=Dimensions&degree=2&family=K&weight=3&level=270-280&aut_rep_type=any", [
            "Level 270 271 272 273 274 275 276 277 278 279 280",
            "(3, 0) 16 48 19 31 33 30 14 56 25 29 19",
        ])

    def test_gamma0_3_and_gamma2_totals(self):
        """
        Total dimensions of scalar-valued spaces: dim M_20(Gamma_0(3)) = 74, as in
        the old Gamma0_3 table, and Igusa's dim M_k(Gamma(2)) = C(n+4, 4) - C(n, 4)
        for k = 2n and dim M_{k-5}(Gamma(2)) for k odd: 589, 295, 791 for k = 18, 19, 20
        """
        self.need_spaces("2.S.3.20.0.a")
        self.check("?search_type=SpaceDimensions&degree=2&family=S&level=3&weight=20", [
            "The dimensions shown are for spaces of modular forms",
            "Level 3 Weight (20, 0) 74",
        ])
        self.need_spaces("2.P.2.20.0.a")
        self.check("?search_type=SpaceDimensions&degree=2&family=P&level=2&weight=18-20", [
            "Level 2 Weight (18, 0) 589 (19, 0) 295 (20, 0) 791",
        ])

    def test_gamma0_2_dimensions(self):
        """
        The old Gamma0_2 dimension table M_{k,2}(Gamma_0(2)): the new
        smf_newspaces dimensions agree with the classical generating
        function exactly (e.g. dim S_{14,2}(Gamma_0(2)) = 16).  These are
        12 new forms and 4 old ones: the one-dimensional S_{14,2}(Sp_4(Z))
        contributes 4, the index of the Siegel parabolic in the Weyl group.
        """
        self.need_spaces("2.S.2.14.2.a")
        self.check("2/S/2/14.2/a/", [
            "M_{14,2}(\\Gamma_0(2))",
            "Cusp forms 12 4 16",
        ])

    def test_weight2_yoshida_scaling(self):
        """
        The Yoshida lifts of weight k = 2 store p T_{p^2,0} and p T_{p^2,1},
        and the eigenvalue table labels those rows accordingly; other forms
        are unchanged
        """
        self.need_forms("2.P.2.2.12.a.a")
        self.check("2/P/2/2.12/a/a/", [
            "p T_{ p^2, 0 }",
            "p T_{ p^2, 1 }",
            "T_{ p^2, 2 }",
            "Hecke eigenvalues",
        ])
        self.need_forms("2.P.2.3.6.a.a")
        data = self.check("2/P/2/3.6/a/a/", "T_{ p^2, 0 }")
        assert "p T_{" not in data

    def test_coefficient_ring(self):
        """
        The coefficient ring is shown as Z[lambda_1, ..., lambda_n], n the
        hecke_ring_generator_nbound of the form
        """
        self.need_forms("2.K.992.3.0.a.t")
        self.check("2/K/992/3.0/a/t/", r"\Z[\lambda_1, \ldots, \lambda_{9}]")
        data = self.check("2/K/992/3.0/a/t/", "Coefficient ring")
        assert r"\Z[a_1" not in data

    def test_multiplicity_and_conjectural_dims(self):
        """
        A form of multiplicity > 1 gets a Mult column, and a conjectural
        dimension a starred knowl; NULL means multiplicity 1 and proved
        """
        from lmfdb.siegel_modular_forms.web_space import display_dim
        from lmfdb.siegel_modular_forms.siegel_modular_form import show_mult_col
        assert display_dim(24) == r'\(24\)'
        assert display_dim(24, None) == r'\(24\)'
        with self.app.test_request_context():
            starred = display_dim(24, False)
        assert starred.startswith(r'\(24\)') and r'\(^*\)' in starred
        assert not show_mult_col({'results': [{'multiplicity': None}, {'multiplicity': 1}, {}]})
        assert show_mult_col({'results': [{'multiplicity': 1}, {'multiplicity': 5}]})
    def test_unknown_dims(self):
        """
        A NULL dimension (the Eisenstein part of some spaces of weight (2, j) on
        Gamma[2] is not known) is '?' in the dimension grid, as a missing one, and
        stays '?' in sums; the space page then shows only the cusp forms
        """
        from lmfdb.siegel_modular_forms.web_space import DimGrid
        data = {'total_dim': None, 'new_total_dim': None, 'old_total_dim': 0,
                'cusp_dim': 6, 'new_cusp_dim': 6, 'old_cusp_dim': 0,
                'eis_dim': None, 'new_eis_dim': None, 'old_eis_dim': 0}
        d = DimGrid.from_db(data)
        assert d['M']['all'] == '?' and d['E']['new'] == '?' and d['S']['new'] == 6
        assert not d.has_eis_dim() and d.disp_keys() == ['S']
        assert (d + d)['M']['all'] == '?' and (d + d)['S']['all'] == 12 and (2 * d)['E']['all'] == '?'
    def test_space_decomposition(self):
        """
        The Decomp. column of the space search: the stored orbits of cusp
        forms, d x m for a form of multiplicity m, and what is not computed
        """
        from lmfdb.siegel_modular_forms.siegel_modular_form import display_decomp
        with self.app.test_request_context():
            assert display_decomp(2, [10, 12], 'a', [], 0) == ''
            assert display_decomp(2, [10, 12], 'a', [], 27) == r'\(27\) not computed'
            full = display_decomp(924, [3, 0], 'a', [(1, 1), (1, 1), (2, 1)], 4)
            assert 'not computed' not in full and r'\(1\)+\(1\)' in full and r'\(2\)' in full
            part = display_decomp(2, [10, 12], 'a', [(1, 1), (1, 5), (1, 5)], 27)
            assert r'\(1\times5\)+\(1\times5\)' in part and r'\(16\) not computed' in part
        # on the site: a level-2 space with lifts of multiplicity 5
        self.check("?search_type=Spaces&degree=2&family=P&level=2&weight=%283%2C10%29",
                   ["2.P.2.3.10.a", r"\times5\)"])
        # a level-2 space whose cusp forms are not stored, only its Eisenstein series (num_forms
        # is NULL); it is shown by default, since some of its forms are stored
        for extra in ["&all_spaces=yes", ""]:
            self.check("?search_type=Spaces&degree=2&family=P&level=2&weight=%2810%2C12%29" + extra,
                       ["2.P.2.10.12.a", "not computed"])

    def test_decomposition_links(self):
        """
        Each term of the Decomp. column leads to the forms it counts: a single
        orbit to its page, several orbits of the same dimension and
        multiplicity to a search returning exactly those forms
        """
        from collections import defaultdict
        from lmfdb.siegel_modular_forms.siegel_modular_form import decomp_postprocess, display_decomp, url_for_label
        label = "2.P.2.11.0.a"
        self.need_spaces(label)
        space = db.smf_newspaces.lookup(label, ["label", "level", "weight", "char_orbit_label", "new_cusp_dim"])
        decomp_postprocess([space], {}, {})
        groups = defaultdict(set)
        for dim, mult, form in space["hecke_orbit_dims"]:
            groups[dim, mult].add(form)
        if not groups:
            self.skipTest("no forms of %s on devmirror" % label)
        with self.app.test_request_context():
            html = display_decomp(space["level"], space["weight"], space["char_orbit_label"],
                                  space["hecke_orbit_dims"], space["new_cusp_dim"], space["label"])
            singles = {url_for_label(next(iter(forms))) for forms in groups.values() if len(forms) == 1}
        links = re.findall(r"href='([^']*)'", html)
        assert len(links) == len(groups), html
        searches = [link for link in links if link not in singles]
        assert len(searches) == len([forms for forms in groups.values() if len(forms) > 1])
        for link in searches:
            # outside the blueprint url_for('.index') is "/", so keep only the query
            page = self.tc.get("/ModularForm/GSp/Q/?" + link.split("?", 1)[1],
                               follow_redirects=True).get_data(as_text=True)
            found = set(re.findall(re.escape(label) + r"\.[a-z]+\b", page))
            assert found in groups.values(), (link, found)

    @staticmethod
    def form_submission(page):
        """
        The query string the search form on page submits: its inputs with a
        value, and the selected option of each select
        """
        from html.parser import HTMLParser
        from urllib.parse import urlencode

        class FormFields(HTMLParser):
            def __init__(self):
                super().__init__()
                self.fields, self.select, self.first = [], None, None

            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                if tag == "input" and a.get("name") and a.get("type") not in ("submit", "button", "checkbox", "radio"):
                    self.fields.append((a["name"], a.get("value") or ""))
                elif tag == "select":
                    self.select, self.first = a.get("name"), None
                elif tag == "option" and self.select:
                    if self.first is None:
                        self.first = a.get("value", "")
                    if "selected" in a:
                        self.fields.append((self.select, a.get("value", "")))
                        self.select = None

            def handle_endtag(self, tag):
                if tag == "select" and self.select:
                    # no option selected: the browser submits the first
                    self.fields.append((self.select, self.first or ""))
                    self.select = None

        parser = FormFields()
        parser.feed(page)
        return urlencode([(k, v) for k, v in parser.fields if v and k not in ("start", "count")])

    def test_decomposition_links_resubmit(self):
        """
        Submitting the search form of a decomposition link's results, unchanged,
        returns the same forms; so does an older link by space_label
        """
        from lmfdb.siegel_modular_forms.siegel_modular_form import decomp_postprocess, display_decomp
        label = "2.P.2.11.0.a"
        self.need_spaces(label)
        space = db.smf_newspaces.lookup(label, ["label", "level", "weight", "char_orbit_label", "new_cusp_dim"])
        decomp_postprocess([space], {}, {})
        if not space["hecke_orbit_dims"]:
            self.skipTest("no forms of %s on devmirror" % label)
        with self.app.test_request_context():
            html = display_decomp(space["level"], space["weight"], space["char_orbit_label"],
                                  space["hecke_orbit_dims"], space["new_cusp_dim"], space["label"])
        queries = [link.split("?", 1)[1] for link in re.findall(r"href='([^']*)'", html) if "?" in link]
        if not queries:
            self.skipTest("no grouped decomposition term in %s" % label)
        mult = next((m for d, m, f in space["hecke_orbit_dims"] if m > 1), 1)
        queries.append("space_label=%s&dim=1&is_cuspidal=yes&multiplicity=%s" % (label, mult))
        forms_of = lambda page: set(re.findall(re.escape(label) + r"\.[a-z]+\b", page))
        for query in queries:
            page = self.tc.get("/ModularForm/GSp/Q/?" + query, follow_redirects=True).get_data(as_text=True)
            found = forms_of(page)
            assert found, (query, "no forms")
            again = self.form_submission(page)
            page2 = self.tc.get("/ModularForm/GSp/Q/?" + again, follow_redirects=True).get_data(as_text=True)
            assert forms_of(page2) == found, (query, again)
            assert "family=principal" in again, again

    def test_dimension_table_type_toggle(self):
        """
        The dimension table counts the newforms of type G by default, and has a second table, shown
        by a switch as on the classical dimension pages, with the newforms of every type
        """
        self.need_forms()
        page = self.tc.get("/ModularForm/GSp/Q/?search_type=Dimensions&degree=2&family=K&level=61&weight=3").get_data(as_text=True)
        assert "table_Snew" in page and "table_Anew" in page, page[:200]
        assert "Newforms of type (G)" in page and "All newforms" in page
        assert "aut_rep_type=any" in page
        # all the types asked for: one table, no switch
        page = self.tc.get("/ModularForm/GSp/Q/?search_type=Dimensions&degree=2&family=K&level=61&weight=3&aut_rep_type=any").get_data(as_text=True)
        assert "table_Snew" in page and "table_Anew" not in page and "All newforms" not in page

    def test_count_box_last(self):
        """
        The number of results to display is the last box of the search form, as on the classical pages
        """
        page = self.tc.get("/ModularForm/GSp/Q/").get_data(as_text=True)
        assert "Results to display" in page
        for label in ["Sato-Tate group", "Analytic rank", "Automorphic type"]:
            if label in page:
                assert page.index(label) < page.index("Results to display"), label

    def test_default_automorphic_type(self):
        """
        The newform searches show the forms of general type (G) unless asked otherwise, and the
        search form shows (G) selected; aut_rep_type=any lists every type.  The links listing the
        forms of a space (decomposition, space URL, older links by space_label) ask for every type
        """
        from lmfdb.siegel_modular_forms.siegel_modular_form import (
            default_aut_type, parse_aut_type, AUT_TYPE_ANY)
        info, query = {'degree': 2}, {}
        parse_aut_type(info, query)
        assert info['aut_rep_type'] == 'G' and query['aut_rep_type'] == 'G'
        info, query = {'aut_rep_type': AUT_TYPE_ANY}, {}
        parse_aut_type(info, query)
        assert 'aut_rep_type' not in query
        info, query = {'aut_rep_type': 'P'}, {}
        parse_aut_type(info, query)
        assert query['aut_rep_type'] == 'P'
        assert default_aut_type({'space_label': '2.K.61.3.0.a'}) == AUT_TYPE_ANY
        assert default_aut_type({'degree': '3-4'}) == AUT_TYPE_ANY
        assert default_aut_type({'degree': '2-4'}) == 'G'
        # the browse page: (G) preselected, with an empty example cell so that the Sato-Tate box
        # stays in its column
        page = self.tc.get("/ModularForm/GSp/Q/").get_data(as_text=True)
        assert '<option value="G" selected>(G)</option>' in page
        assert re.search(r'name="aut_rep_type"[^>]*>.*?</select></td>\s*<td></td>\s*<td[^>]*><a[^>]*knowl="mf.siegel.sato_tate_group"', page, re.S), "Sato-Tate box misaligned"
        self.need_forms("2.K.13.3.0.a.a")      # a Saito-Kurokawa lift
        self.need_forms("2.K.61.3.0.a.a")      # general type
        data = self.check("?level=13&weight=(3,0)", ['<option value="G" selected>(G)</option>'])
        assert "2.K.13.3.0.a.a" not in data
        self.check("?level=13&weight=(3,0)&aut_rep_type=any", ["2.K.13.3.0.a.a", '<option value="any" selected>any type</option>'])
        self.check("?level=13&weight=(3,0)&aut_rep_type=P", ["2.K.13.3.0.a.a"])
        self.check("?level=61&weight=(3,0)", ["2.K.61.3.0.a.a"])
        # the dimension table of newforms counts type G by default, and says so
        self.check("?search_type=Dimensions&degree=2&family=K&weight=3&level=1-24", ["Newforms of type (G)"])
        # the URL of a space (all character orbits) lists every type
        self.check("2/K/13/3.0/", ["2.K.13.3.0.a.a"])
        # an empty page restricted to (G) by default says so, with a link to the other types
        if not db.smf_newforms.exists({'level': 13, 'weight': [3, 0], 'aut_rep_type': 'G'}):
            self.check("?level=13&weight=(3,0)", ["shown by default", "aut_rep_type=any"])
        # the decomposition of a space links to all its forms
        space = db.smf_newspaces.lookup("2.K.13.3.0.a", ["label", "level", "weight", "char_orbit_label", "new_cusp_dim"])
        if space:
            from lmfdb.siegel_modular_forms.siegel_modular_form import display_decomp
            with self.app.test_request_context():
                html = display_decomp(space["level"], space["weight"], space["char_orbit_label"],
                                      [(1, 1, None), (1, 1, None)], 2, space["label"])
            assert "aut_rep_type=any" in html, html

    def test_search_qexp_column(self):
        """
        The q-expansion column of the search results shows smf_newforms.qexp_display, the first
        terms of the full expansion (filled by smf_lmfdb.db_tables.fill_qexp_display for the forms
        of weight (k, 0) with stored coefficients)
        """
        self.need_forms("2.K.61.3.0.a.a")
        disp = db.smf_newforms.lookup("2.K.61.3.0.a.a", "qexp_display")
        if not disp:
            self.skipTest("smf_newforms.qexp_display of 2.K.61.3.0.a.a is not filled on this database")
        assert disp.endswith(r"\cdots") and "q_1q_2^{61}" in disp, disp
        self.check("?level=61&weight=(3,0)", ["q_1q_2^{61}"])
        # vector-valued forms have no display
        assert all(w[1] == 0 for w in db.smf_newforms.search({"qexp_display": {"$exists": True}}, "weight"))

    def test_multiplicity_column(self):
        """
        An ordinary newform search shows the Mult column when a result has
        multiplicity > 1, and a NULL multiplicity is displayed as 1
        """
        from lmfdb.siegel_modular_forms.siegel_modular_form import newform_columns
        self.need_forms()
        if not db.smf_newforms.count({"space_label": "2.P.2.11.0.a", "multiplicity": 5}):
            self.skipTest("no forms of multiplicity 5 on devmirror")
        self.check("?search_type=List&degree=2&family=P&space_label=2.P.2.11.0.a", ["Results (", "Mult", "multiplicity"])
        col = [c for c in newform_columns.columns if c.name == "multiplicity"][0]
        assert col.display({"multiplicity": None}) == col.display({"multiplicity": 1}) != col.display({"multiplicity": 5})
        assert "1" in col.display({"multiplicity": None}) and "5" in col.display({"multiplicity": 5})

    def test_saito_kurokawa_lfunction(self):
        r"""
        A Saito-Kurokawa lift F of weight k of a classical newform f (of
        weight 2k-2) has no L-function row of its own; its page states
        L(F,s) = L(f,s) zeta(s-k+2) zeta(s-k+1) and links to L(f,s) and zeta.
        2.K.13.3.0.a.a lifts 13.4.a.a, and 2.S.1.18.0.a.c lifts 1.34.a.a.
        """
        self.need_forms("2.K.13.3.0.a.a")
        self.check("2/K/13/3.0/a/a/", [
            "Saito-Kurokawa lift",
            '<a href="/ModularForm/GL2/Q/holomorphic/13/4/a/a/">13.4.a.a</a>',
            r"L(F,s) = L(f,s)\,\zeta(s-1)\,\zeta(s-2)",
            '<a href="/L/Riemann/">',
        ])
        if db.lfunc_instances.exists({'url': 'ModularForm/GL2/Q/holomorphic/13/4/a/a'}):
            self.check("2/K/13/3.0/a/a/", '<a href="/L/ModularForm/GL2/Q/holomorphic/13/4/a/a/">')
        self.need_forms("2.S.1.18.0.a.c")
        self.check("2/S/1/18.0/a/c/", [
            '<a href="/ModularForm/GL2/Q/holomorphic/1/34/a/a/">1.34.a.a</a>',
            r"L(F,s) = L(f,s)\,\zeta(s-16)\,\zeta(s-17)",
        ])
        # a form of general type gets no such factorization
        self.need_forms("2.K.277.3.0.a.a")
        data = self.check("2/K/277/3.0/a/a/", "General type (G)")
        assert "spinor \\(L\\)-function factors" not in data

    def test_lfunction_link(self):
        """
        A newform with a row in lfunc_instances links to its L-function,
        and the L-function page names the Siegel modular form as its origin.
        Skipped until the SMF L-functions are loaded.
        """
        inst = db.lfunc_instances.lucky({'type': 'SMF'}, ['url', 'label'])
        if inst is None:
            self.skipTest("no SMF rows in lfunc_instances")
        url, label = inst['url'], inst['label']
        smf_label = '.'.join(url.split('/')[3:])
        # the friend shows the label of the L-function (degree-conductor-...), not that of the form;
        # with an L-function page, the page shows no Dirichlet series of its own
        data = self.check(url[len('ModularForm/GSp/Q/'):] + '/', [
            'L-function %s' % label,
            'href="/L/%s/"' % url,
        ])
        assert 'L-function %s<' % smf_label not in data
        assert 'id="lfunc-anchor"' not in data and "spinor \\(L\\)-function factors" not in data
        page = self.tc.get('/L/%s/' % url, follow_redirects=True).get_data(as_text=True)
        assert label in page
        assert 'Siegel modular form ' + smf_label in page

    def test_newform_section_order(self):
        """
        The sections of a newform page in the order of the classical newform pages: the expansion,
        then the Hecke eigenvalues (and the L-function sections), the embeddings, the
        Atkin-Lehner signs, the inner twists and twists, the Hecke kernels and characteristic
        polynomials; each heading is a knowl, and the explanations are in the knowls
        """
        self.need_forms("2.K.61.3.0.a.a")
        data = self.tc.get("/ModularForm/GSp/Q/2/K/61/3.0/a/a/").get_data(as_text=True)
        # the headings, without their knowl links (a knowl not yet in the database is plain text)
        heads = [re.sub(r"<[^>]*>|\s+", " ", h).strip() for h in re.findall(r"<h2[^>]*>(.*?)</h2>", data, re.S)]
        order = ["Fourier expansion", "Hecke eigenvalues", "Embeddings", "Atkin-Lehner signs",
                 "Inner twists", "Twists", "Hecke kernels", "Hecke characteristic polynomials"]
        found = [h for h in heads if h in order]
        assert len(found) >= 4 and found == sorted(found, key=order.index), heads
        # the explanations moved to the knowls
        for prose in ["a theorem of Weissauer", "Grouping by powers of", "so that its eigenvalue",
                      "Below is a table of coefficients", "comes from the 5-dimensional"]:
            assert prose not in data, prose
        # no standard L-function section while the LMFDB has none
        if not db.lfunc_instances.exists({'url': 'ModularForm/GSp/Q/2/K/61/3.0/a/a/std'}):
            assert "Standard L-function" not in data

    def test_no_lfunction_page_shows_dirichlet_series(self):
        """A form without an L-function page shows its spin Dirichlet series, under its knowl"""
        self.need_forms("2.K.13.3.0.a.a")
        if db.lfunc_instances.exists({'url': 'ModularForm/GSp/Q/2/K/13/3.0/a/a'}):
            self.skipTest("2.K.13.3.0.a.a has an L-function page")
        data = self.check("2/K/13/3.0/a/a/", ["Dirichlet series", "Saito-Kurokawa lift"])
        assert "L-function 2.K.13.3.0.a.a" not in data

    def test_qexp_view_and_terms(self):
        """
        The expansion of a newform page: the view (Fourier-Jacobi or full) switches in the page,
        the number M of levels (phi_1, ..., phi_M; max(n, m) <= M) by the argument qexp_levels,
        between 1 and the stored bound; qexp_view=full shows the full expansion first
        """
        self.need_forms("2.K.61.3.0.a.a")
        code = db.smf_newforms.lookup("2.K.61.3.0.a.a", "hecke_orbit_code")
        if not db.smf_qexp_short.exists({"hecke_orbit_code": code}):
            self.skipTest("no short Fourier coefficients of 2.K.61.3.0.a.a on this database")
        B = db.smf_qexp_short.max("trace", {"hecke_orbit_code": code}) // 62
        phis = lambda page: len(re.findall(r"\\phi_\{ (\d+) \}\(\\tau, z\)", page))
        get = lambda q: self.tc.get("/ModularForm/GSp/Q/2/K/61/3.0/a/a/" + q).get_data(as_text=True)
        page = get("")
        assert phis(page) == min(3, B) and "<b>%d</b>" % min(3, B) in page
        assert 'class="qexp-table qexp-full nodisplay"' in page
        assert 'show_qexp_view' in page and 'qexp_levels=1#qexp-anchor' in page
        if B >= 5:
            page = get("?qexp_levels=5")
            assert phis(page) == 5 and "<b>5</b>" in page
            assert "O(q_1^{4}, q_2^{244})" not in page      # more than the default 3 levels
        page = get("?qexp_levels=%d&qexp_view=full" % (B + 10))
        assert phis(page) == B and 'class="qexp-table qexp-full nodisplay"' not in page
        assert 'qexp_view=full#qexp-anchor' in page            # the links keep the view
        page = get("?qexp_levels=abc&qexp_view=bogus")
        assert phis(page) == min(3, B) and 'class="qexp-table qexp-full nodisplay"' in page

    # ------------------------------------------------------------------
    # Consistency of the stored data.  These read the tables directly,
    # with small projections, so that they stay fast on devmirror.
    # ------------------------------------------------------------------

    def test_hecke_ring_basis_starts_with_one(self):
        """
        The first element of every stored basis of a Hecke ring is 1:
        the pages print the first coordinate of an eigenvalue as its
        constant term
        """
        if not db.smf_hecke_nf.count():
            self.skipTest("smf_hecke_nf not yet loaded on devmirror")
        bad = []
        for r in db.smf_hecke_nf.search(
                {"hecke_ring_numerators": {"$exists": True}},
                ["label", "field_poly", "hecke_ring_numerators", "hecke_ring_denominators"]):
            d = len(r["field_poly"]) - 1
            if (list(r["hecke_ring_numerators"][0]) != [1] + [0] * (d - 1)
                    or r["hecke_ring_denominators"][0] != 1):
                bad.append(r["label"])
        assert not bad, "Hecke ring basis does not start with 1: %s" % bad[:10]

    def test_eisenstein_traces(self):
        """
        The Siegel Eisenstein series of weight k (type F) has spin
        coefficient 1 + p^{k-2} + p^{k-1} + p^{2k-3} at every prime p not
        dividing the level; at level 1 and weight 4 the page shows the
        coefficients of the stored traces (the level-2 series are the level-1
        eigensystems, so level 2 stores none of them)
        """
        self.need_forms()
        bad = []
        n = 0
        for r in db.smf_newforms.search({"aut_rep_type": "F"}, ["label", "level", "weight", "traces"]):
            k = r["weight"][0]
            for p in [3, 5, 7, 11, 13, 17, 19, 23, 29, 31]:
                if r["level"] % p == 0:
                    continue
                n += 1
                if r["traces"][p - 1] != 1 + p**(k - 2) + p**(k - 1) + p**(2 * k - 3):
                    bad.append((r["label"], p))
        assert n > 0 and not bad, "wrong Eisenstein traces: %s" % bad[:10]
        self.need_forms("2.P.1.4.0.a.a")
        self.check("2/P/1/4.0/a/a/", [
            "Siegel-Eisenstein (F)",
            # 1 + 3^2 + 3^3 + 3^5 = 280, 1 + 5^2 + 5^3 + 5^5 = 3276
            "1 + 45 * 2^{-s} + 280 * 3^{-s}",
            "3276 * 5^{-s}",
        ])

    def test_traces_match_eigenvalues(self):
        """
        At a prime p not dividing the level, the trace of the spin
        coefficient a_p is the trace of lambda_p
        """
        self.need_forms()
        bad = []
        n = 0
        primes = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47]
        for r in db.smf_newforms.search(
                {"level": {"$lte": 40}, "trace_lambda_p": {"$exists": True}},
                ["label", "level", "traces", "trace_lambda_p"]):
            tr, tl = r.get("traces"), r["trace_lambda_p"]
            if not tr:
                continue
            for i, p in enumerate(primes):
                # at p | N, a_p and lambda_p differ (a_p = lambda_p + eps p^a, Roberts-Schmidt)
                if r["level"] % p == 0:
                    continue
                if i >= len(tl) or p > len(tr) or tl[i] is None or tr[p - 1] is None:
                    continue
                n += 1
                if tr[p - 1] != tl[i]:
                    bad.append((r["label"], p))
        assert n > 0 and not bad, "traces differ from trace_lambda_p: %s" % bad[:10]

    def test_ap_column(self):
        """
        The a_p columns of the newform search results show the spin coefficient a_p (traces), not
        the trace of lambda_p, which differs from it at p | N; the trace of lambda_p is used only at
        p not dividing N, where the two agree, and nothing is shown at p | N in the principal family
        """
        from lmfdb.siegel_modular_forms.siegel_modular_form import _ap_value
        traces = [1, -4, -5, 6, -2, 20, 2, 0, 10, -12, -12]
        tlam = [-4, -6, -2, 2, -12]
        # level 3, i = 1 (p = 3): a_3 = -5 from traces, not lambda_3 = -6
        assert _ap_value(1, tlam, traces, 3, 'K') == -5
        assert _ap_value(0, tlam, traces, 3, 'K') == -4
        # traces too short: lambda_p at p not dividing N, nothing at p | N
        assert _ap_value(4, tlam, traces[:5], 3, 'K') == -12
        assert _ap_value(1, tlam, traces[:2], 3, 'K') is None
        assert _ap_value(1, tlam, None, 3, 'K') is None
        assert _ap_value(1, tlam, traces, 3, 'P') is None
        assert _ap_value(1, '', None, 1, 'K') is None

    def test_search_downloads(self):
        """
        The download buttons of the search results: traces of newforms and of spaces, and the
        list of spaces, in several languages
        """
        self.need_forms("2.K.61.3.0.a.a")
        from urllib.parse import quote
        q = quote(str({'level': 61, 'weight': [3, 0]}))
        for st, lang, want in [("Traces", "sage", ["labels = [", "traces = [", '"2.K.61.3.0.a.a"', "returned 2 forms"]),
                               ("Traces", "magma", ["labels := [", '"2.K.61.3.0.a.b"']),
                               ("SpaceTraces", "gp", ['"2.K.61.3.0.a"', "spaces.", "labels = {["]),
                               ("Spaces", "text", ['["2.K.61.3.0.a", ', "spaces.", "data = "])]:
            data = self.tc.get("/ModularForm/GSp/Q/?search_type=%s&download=1&Submit=%s&query=%s" % (st, lang, q)).get_data(as_text=True)
            for w in want:
                assert w in data, (st, lang, w, data[:300])
            assert "Error" not in data and "<html" not in data, (st, lang, data[:300])
        # every search download is a well-formed program in each language
        for st in ["Traces", "SpaceTraces", "Spaces"]:
            for lang in ["sage", "magma", "gp"]:
                data = self.tc.get("/ModularForm/GSp/Q/?search_type=%s&download=1&Submit=%s&query=%s" % (st, lang, q)).get_data(as_text=True)
                _check_download_syntax(lang, data)
            data = self.tc.get("/ModularForm/GSp/Q/?search_type=%s&download=1&Submit=magma&query=%s" % (st, q)).get_data(as_text=True)
            if st == "Spaces":
                # a row mixes strings and numbers: a Magma list, not a sequence
                assert "[*" in data, data[:500]
        # more than 1000 forms: refused with a message
        self.check("?search_type=Traces&download=1&query=" + quote(str({'weight': [3, 0]})),
                   "We limit downloads of traces to 1000 forms")

    def test_search_download_serialization(self):
        """
        The rows of the search downloads are written by the language serializers: None, mixed
        rows and empty rows, in Sage, Magma and gp, without the database
        """
        from lmfdb.siegel_modular_forms.download import SMF_download
        langs = SMF_download.languages
        traces = [[1, None, -4, 2], [2, 3, 0, None], []]
        data = [["2.K.61.3.0.a", 3.25, 1, 2, None], ["2.K.67.3.0.a", 3.5, 1, 0, 0]]
        for lang in ["sage", "magma", "gp"]:
            for name, rows in [("labels", ["2.K.61.3.0.a.a", 'a"b']), ("traces", traces),
                               ("data", data), ("traces", [[], []]), ("labels", [])]:
                _check_download_syntax(lang, SMF_download._assign_rows(langs[lang], name, rows))
        assert ast.literal_eval(SMF_download._assign_rows(langs["sage"], "traces", traces).split(" = ", 1)[1]) == traces
        magma = SMF_download._assign_rows(langs["magma"], "traces", traces)
        # None is the empty sequence, so a row containing it is a list, as is the whole
        assert magma == "traces := [*\n[*1, [], -4, 2*],\n[*2, 3, 0, []*],\n[]\n*];\n", magma
        assert SMF_download._assign_rows(langs["magma"], "traces", [[1, 2], [3]]) == "traces := [\n[1, 2],\n[3]\n];\n"
        assert SMF_download._assign_rows(langs["gp"], "traces", [[1, None]]) == "traces = {[\n[1, null]\n]};\n"
        for lang in ["text", "csv"]:
            assert SMF_download._assign_rows(langs[lang], "data", data).startswith('data = [\n["2.K.61.3.0.a", 3.25, 1, 2, NULL],')

    def test_data_pages(self):
        """
        The underlying data pages of a newform, an embedded newform and a space, and the errors
        for labels that are not in the database or not labels at all
        """
        self.need_forms("2.K.61.3.0.a.a")
        self.check("data/2.K.61.3.0.a.a", ["Newform data - 2.K.61.3.0.a.a", "smf_newforms", "smf_hecke_nf", "smf_newspaces"])
        self.check("data/2.K.61.3.0.a", ["Newspace data - 2.K.61.3.0.a", "smf_newspaces"])
        if 'smf_hecke_cc' in db.tablenames:
            self.check("data/2.K.61.3.0.a.a.1.1", ["Embedded newform data", "smf_hecke_cc", "smf_newforms"])
        for label, msg in [("2.K.61.3.0.a.zz", "not in database"), ("2.K.61.3.0", "not in database"), ("xyz", "Invalid label")]:
            r = self.tc.get("/ModularForm/GSp/Q/data/" + label)
            assert r.status_code == 404 and msg in r.get_data(as_text=True), (label, r.status_code)

    def test_fourier_disc_range(self):
        """
        The newform page lists the stored Fourier coefficients at the classes with |discriminant| in
        a range: a table, an empty range, a bad range and a range past the 500-row limit
        """
        self.need_forms("2.K.101.3.0.a.b")
        if 'smf_qexp_coeffs' not in db.tablenames:
            self.skipTest("smf_qexp_coeffs not on this database")
        u = "2/K/101/3.0/a/b/"
        self.check(u + "?disc=0-200", [r"\( -4 \) \( [1, -20, 101] \)"])
        self.check(u + "?disc=abc", "Enter a range of |discriminant|, such as 100-200.")
        self.check(u + "?disc=1-2", "No stored class has |discriminant| in this range.")
        self.check(u + "?disc=0-100000", "Only the first 500 of the")

    def test_embedding_table_input_errors(self):
        """
        The n, m and precision inputs of the embedding and Satake tables of a newform page: each bad
        input gives its message and the page still renders
        """
        self.need_forms("2.K.61.3.0.a.a")
        u = "2/K/61/3.0/a/a/"
        for args, msg in [("n=abc", "must be an integer, range of integers or comma separated list of integers"),
                          ("n=0-5", r"We only show \(a_n\) with n at least 1"),
                          ("n=2-100000", r"Only \(a_n\) up to 1000 are available"),
                          ("n=1000-1001", r"limiting to \(n \le 1000\)"),
                          ("format=satake&n=61", "No good primes within n range; resetting to default"),
                          ("m=99", "Only 1 embeddings exist"),
                          ("m=0", "Embeddings are labeled by positive integers"),
                          ("m=x", "must consist of integers or embedding codes"),
                          ("m=9.9", "Invalid embedding label"),
                          ("prec=40", "must be a positive integer, at most 15")]:
            self.check(u + "?" + args, [msg, "2.K.61.3.0.a.a"])

    def test_dimension_table_options(self):
        """
        Dimension tables: vector weight ranges, every mode of the primes box (and the old names
        still used in URLs), and the errors for tables that are too large or inconsistent
        """
        self.need_spaces()
        self.check("?search_type=SpaceDimensions&level=1-10&weight=(3,2)-(5,2)", ["Dimension search results", "(3,2)", "(5,2)"])
        base = "?search_type=SpaceDimensions&level=1-30&weight=3&level_primes=2"
        for mode in ["", "&prime_quantifier=exclude", "&prime_quantifier=subset", "&prime_quantifier=exactly",
                     "&prime_quantifier=supset", "&prime_quantifier=complement", "&prime_quantifier=append"]:
            data = self.check(base + mode, "Dimension search results")
            assert "programming error" not in data and "is not a valid input" not in data, mode
        self.check("?search_type=SpaceDimensions&level=1-20000&weight=3", "Table too large: at most 1000 options for level")
        self.check("?search_type=SpaceDimensions&level=1-10&weight=3-300", "Table too large: at most 200 options for weight")
        self.check("?search_type=SpaceDimensions&level=1-10&weight=3&weight_parity=odd&char_parity=even",
                   "Inconsistent parity for character and weight")

    def test_trace_search_an_constraints(self):
        """
        The trace search with constraints on a_n, with and without a modulus, and its errors
        """
        self.need_forms("2.K.61.3.0.a.a")
        self.check("?search_type=Traces&level=61&weight=3&an_constraints=a2=-7", "Results (unique match)")
        self.check("?search_type=Traces&level=61&weight=3&an_constraints=a2=1&an_modulo=2&aut_rep_type=any", "Results (displaying both matches)")
        self.check("?search_type=Traces&level=61&weight=3&an_constraints=a2=1&an_modulo=-3", "Modulo must be a positive integer")
        self.check("?search_type=Traces&level=61&weight=3&view_modp=reductions", "Must set Modulo input in order to view reductions")

    def test_jump_and_character_inputs(self):
        """
        The jump box (a query, an unknown hash, a bad label) and the errors of the character inputs
        """
        self.need_forms("2.K.61.3.0.a.b")
        self.check("?jump=yes&level=61&weight=3", "Newform orbit 2.K.61.3.0.a")
        self.check("?jump=%23123", "hash #123 not found")
        self.check("?jump=junk", "junk is not a valid newform or space label")
        self.check("?char_label=abc", "It must be of the form N.i")
        self.check("?level=10&char_label=61.a", "Inconsistent level")

    def test_level_url(self):
        """
        /degree/family/level/ lists the newforms of that level; a level argument in the query
        string is sent to the search, and an unknown family is a 404
        """
        self.need_forms("2.K.61.3.0.a.a")
        self.check("2/K/61/", ["Results", "2.K.61.3.0.a.a"])
        r = self.tc.get("/ModularForm/GSp/Q/2/K/61/?level=62")
        assert r.status_code == 307 and r.headers["Location"].endswith("/ModularForm/GSp/Q/?level=62"), r.headers.get("Location")
        r = self.tc.get("/ModularForm/GSp/Q/2/X/61/")
        assert r.status_code == 404 and "Invalid family label" in r.get_data(as_text=True)

    def test_saito_kurokawa_atkin_lehner(self):
        """
        A paramodular Saito-Kurokawa lift has the Atkin-Lehner signs of the
        elliptic newform it lifts, as stored in mf_newforms
        """
        self.need_forms()
        lifts = {}
        for r in db.smf_newforms.search(
                {"family": "K", "aut_rep_type": "P", "level": {"$lte": 100}},
                ["label", "atkin_lehner_eigenvals", "related_objects"]):
            cmf = [x for x in (r.get("related_objects") or []) if x.startswith("ModularForm/GL2/Q/holomorphic/")]
            if len(cmf) == 1 and r.get("atkin_lehner_eigenvals"):
                lifts[".".join(cmf[0].strip("/").split("/")[-4:])] = r
        if not lifts:
            self.skipTest("no paramodular Saito-Kurokawa lifts on devmirror")
        sources = {f["label"]: dict(f["atkin_lehner_eigenvals"])
                   for f in db.mf_newforms.search({"label": {"$in": list(lifts)}},
                                                  ["label", "atkin_lehner_eigenvals"])
                   if f.get("atkin_lehner_eigenvals")}
        bad = []
        for lab, r in lifts.items():
            if lab not in sources:
                continue
            for p, e in r["atkin_lehner_eigenvals"]:
                if sources[lab].get(p) != e:
                    bad.append((r["label"], lab, p))
        assert sources and not bad, "Atkin-Lehner signs differ from the lifted form: %s" % bad[:10]

    def test_level2_paramodular_saito_kurokawa(self):
        """
        The Saito-Kurokawa lift 2.K.2.8.0.a.a of the newform in
        S_{14}(Gamma_0(2)): its spin coefficient at 3 is
        a_3(f) + 3^6 + 3^7 = -1836 + 729 + 2187 = 1080, and the coefficients
        at the bad prime 2 are not known
        """
        self.need_spaces("2.K.2.8.0.a")
        self.check("2/K/2/8.0/a/", [
            "S_{8,0}^{\\mathrm{new}}(K(2))",
            "Saito-Kurokawa lifts (P) 1 0 1",
            "2.K.2.8.0.a.a",
        ])
        self.need_forms("2.K.2.8.0.a.a")
        self.check("2/K/2/8.0/a/a/", [
            "Saito-Kurokawa Lift (P)",
            "1 + ? * 2^{-s} + 1080 * 3^{-s}",
            "97740 * 5^{-s}",
        ])

    def test_atkin_lehner_columns_mixed_rows(self):
        """
        The A-L sign columns of the newform search results do not depend on the first
        result, and rows without an Atkin-Lehner sign at p (the forms of general type
        on Gamma[2], stored with atkin_lehner_eigenvals []) show an empty cell instead
        of raising IndexError
        """
        from lmfdb.siegel_modular_forms.siegel_modular_form import _AL_cols
        rows = [{"label": "2.P.2.12.0.a.k", "level": 2, "char_order": 1, "atkin_lehner_eigenvals": []},
                {"label": "2.P.2.12.0.a.d", "level": 2, "char_order": 1, "atkin_lehner_eigenvals": [[2, 1]]},
                {"label": "2.P.2.12.0.a.f", "level": 2, "char_order": 1, "atkin_lehner_eigenvals": [[2, -1]]},
                {"label": "x", "level": 2, "char_order": 1}]
        cols = _AL_cols({"results": rows})
        assert [c.title for c in cols] == ["2"]
        assert [cols[0].display(r) for r in rows] == ["", "$+$", "$-$", ""]
        assert _AL_cols({"results": [rows[0], rows[3]]}) == ""

    def test_gamma2_general_type_pages(self):
        """
        A form of general type on Gamma[2] has no Hecke operator at 2: the level-2
        search and the newform page render, with the values at 2 left blank or '?'
        """
        self.need_forms("2.P.2.12.0.a.k")
        self.check("?level=2&family=P&weight=%2812%2C0%29&aut_rep_type=any", ["2.P.2.12.0.a.k", "2.P.2.12.0.a.d"])
        self.check("2/P/2/12.0/a/k/", ["General type (G)", "1 + ? * 2^{-s}"])

    def test_gamma2_lift_no_hecke_at_2(self):
        """
        A lift on Gamma[2] stores a value at p = 2 (the level-1 formula at the classical
        a_2), but Gamma[2] has no T(2): its page shows no F_2(T) and no iota(lambda_2),
        while the Dirichlet series keeps its Euler factor at 2.  A paramodular form keeps
        F_p and iota(lambda_p) at p | N, where T(p) acts on K(N)
        """
        self.need_forms("2.P.2.12.0.a.d")
        self.need_forms("2.K.14.4.2.a.a")
        data = self.check("2/P/2/12.0/a/d/", ["Hecke characteristic polynomials", "Embeddings",
                                              "2048 \\cdot {{2}}^{{-s}}"])
        assert r"<tr><td>\(3\)</td>" in data
        assert r"<tr><td>\(2\)</td>" not in data
        assert r"\iota(\lambda_{3})" in data
        assert r"\iota(\lambda_{2})" not in data
        data = self.check("2/K/14/4.2/a/a/", ["Hecke characteristic polynomials", "Embeddings"])
        for p in [2, 7]:
            assert r"<tr><td>\(%d\)</td>" % p in data
            assert r"\iota(\lambda_{%d})" % p in data

    def need_cc(self, label):
        self.need_forms(label)
        if 'smf_hecke_cc' not in db.tablenames:
            self.skipTest("smf_hecke_cc not on this database")
        if not db.smf_hecke_cc.exists({'label': label + '.1.1'}):
            self.skipTest("%s has no rows in smf_hecke_cc" % label)

    def test_embedded_newform_dimension_one(self):
        """
        The embedded newform of a form of general type with coefficient field Q, from
        smf_hecke_cc: normalized eigenvalues (lambda_2 = -7, so -7/2^(3/2)), Satake
        parameters and angles; the n.i url redirects, url_for_label finds it
        """
        self.need_cc("2.K.61.3.0.a.a")
        data = self.check("2/K/61/3.0/a/a/1/1/", [
            "Embedded newform 2.K.61.3.0.a.a.1.1", "Embedding invariants", "Normalized",
            "-2.47487", "Satake parameters", r"\theta_{p,1}"])
        assert "Dirichlet series" not in data and "Hecke characteristic polynomials" not in data
        self.check("2/K/61/3.0/a/a/1.1/", ["Embedded newform 2.K.61.3.0.a.a.1.1"])
        from lmfdb.siegel_modular_forms.siegel_modular_form import url_for_label
        with self.app.test_request_context():
            assert url_for_label("2.K.61.3.0.a.a.1.1") == "/ModularForm/GSp/Q/2/K/61/3.0/a/a/1/1/"
        data = self.tc.get("/ModularForm/GSp/Q/download_embedded_newform/2.K.61.3.0.a.a.1.1").get_data(as_text=True)
        assert "lambda_p_normalized" in data and "lambda_p_square_normalized" in data

    def test_old_page_redirects(self):
        """
        The URLs of the old Siegel modular forms pages (samples, families, spaces of Sp(4,Z) and the
        L-functions of the samples) redirect to the newform, space and search pages
        """
        from lmfdb.app import app
        from lmfdb.siegel_modular_forms import legacy

        def url_of(key):
            with app.test_request_context():
                return legacy.label_url(legacy.resolve_sample(key))

        def final(url):
            for _ in range(5):
                r = self.tc.get(url)
                if r.status_code not in (301, 302, 308):
                    return url, r.status_code
                url = r.headers['Location'].replace('http://localhost', '')
            return url, r.status_code

        B = "/ModularForm/GSp/Q/"
        self.need_forms("2.K.1.20.0.a.d")
        target = url_of('Sp4Z.20_Ups')
        assert target == B + "2/K/1/20.0/a/d/", target
        for old in ["Sp4Z.20_Ups", "Sp4Z.20_Ups/", "Sp4Z/20/Ups"]:
            assert final(B + old) == (target, 200), old
        assert final("/L/ModularForm/GSp/Q/Sp4Z/20/Ups/1/")[0] == target
        # by type: the stored eigenvalues of the Klingen series of weight 24 are wrong
        assert final(B + "Sp4Z.24_Klingen")[0] == url_of('Sp4Z.24_Klingen')
        # out of the database: the space or the search, with a notice
        url, code = final(B + "Sp4Z.54_Ups")
        assert code == 200 and "level=1" in url and "54" in url, url
        # degree 4: the Ikeda lift if it is in the database, else the search of degree 4 (weight 16 is not)
        url, code = final(B + "Sp8Z.10_Ikeda")
        assert code == 200 and (url.startswith(B + "4/K/1/10.0/a/") or "degree=4" in url), url
        url, code = final(B + "Sp8Z.16_Ikeda")
        assert code == 200 and url.rstrip('/') == B.rstrip('/'), url
        url, code = final(B + "Sp8Z")
        assert code == 200 and "degree=4" in url, url
        # families and spaces
        url, code = final(B + "Sp4Z_2")
        assert code == 200 and "level=1" in url and "family=K" in url, url
        assert final(B + "Sp4Z_j/20/0")[0] == B + "2/K/1/20.0/a/"
        assert final(B + "Sp4Z/20")[0] == B + "2/K/1/20.0/a/"
        assert final(B + "nonsense")[1] == 404
        # every old scalar sample of level 1 in the box (k <= 48) resolves
        for key, v in legacy.SAMPLES.items():
            if v and len(v) == 6 and v[0] == 1 and v[2] == 0 and v[1] <= 48:
                assert legacy.resolve_sample(key), key

    def test_inner_twist_property(self):
        """
        The properties box shows the inner twist count when it is known (a positive count), as
        for classical newforms, and nothing when it is NULL or negative (not known)
        """
        r = db.smf_newforms.lucky({'inner_twist_count': {'$gte': 1}}, ['label', 'inner_twist_count']) \
            if 'inner_twist_count' in db.smf_newforms.search_cols else None
        if r is None:
            self.skipTest("no inner twist counts on this database")
        g, F, N, k, j, c, x = r['label'].split('.')
        data = self.tc.get("/ModularForm/GSp/Q/%s/%s/%s/%s.%s/%s/%s/" % (g, F, N, k, j, c, x)).get_data(as_text=True)
        assert '<td class="label">Inner twists</td>' in data, r['label']
        u = db.smf_newforms.lucky({'inner_twist_count': {'$lt': 1}}, ['label'])
        if u is not None:
            g, F, N, k, j, c, x = u['label'].split('.')
            data = self.tc.get("/ModularForm/GSp/Q/%s/%s/%s/%s.%s/%s/%s/" % (g, F, N, k, j, c, x)).get_data(as_text=True)
            assert '<td class="label">Inner twists</td>' not in data, u['label']

    def test_analytic_conductor_and_rank(self):
        """
        Analytic conductor N (exp(psi(1/2 + nu))/(2 pi))^2 over nu = (j+1)/2, w/2: at level 61,
        weight (3,0), 61 (exp(psi(1))/(2 pi))^2 (exp(psi(2))/(2 pi))^2 = 0.0287...; shown on the
        newform and space pages, searchable, and offered as a column.  The analytic rank of a form
        with an L-function: 2.K.61.3.0.a.a has rank 0
        """
        self.need_forms("2.K.61.3.0.a.a")
        if db.smf_newforms.lookup("2.K.61.3.0.a.a", "analytic_conductor") is None:
            self.skipTest("analytic_conductor not filled on this database")
        self.check("2/K/61/3.0/a/a/", ["Analytic conductor", "0.029"])
        self.check("2/K/61/3.0/a/", ["Analytic conductor", "0.029"])
        data = self.check("?search_type=List&level=61&weight=%283%2C0%29&analytic_conductor=0.02-0.03&showcol=analytic_conductor",
                          ["2.K.61.3.0.a.a", "0.029"])
        assert "No matches" not in data
        self.check("?search_type=List&level=61&weight=%283%2C0%29&analytic_conductor=1-", "No matches")
        if db.smf_newforms.lookup("2.K.61.3.0.a.a", "analytic_rank") == 0:
            self.check("2/K/61/3.0/a/a/", ["Analytic rank"])
            self.check("?search_type=List&level=61&weight=%283%2C0%29&analytic_rank=0&showcol=analytic_rank", ["2.K.61.3.0.a.a"])

    def test_orbit_embedding_downloads(self):
        """
        The newform page of an orbit with embeddings offers all of them and their Satake
        parameters as downloads, one entry per embedding: at level 61, weight (3,0), lambda_2 = -7,
        so the first normalized value is -7/2^(3/2); the Satake parameters at 2 lie on the
        unit circle. A form of degree 21 (no exact eigenvalues) gets them from the doubles
        """
        self.need_cc("2.K.61.3.0.a.a")
        self.check("2/K/61/3.0/a/a/", ["Embeddings to text", "Satake parameters to text"])
        data = self.tc.get("/ModularForm/GSp/Q/download_embeddings/2.K.61.3.0.a.a").get_data(as_text=True)
        assert "2.K.61.3.0.a.a.1.1" in data and "-2.47487" in data
        assert "iota(lambda_p)/p^(3/2)" in data and "iota(lambda_{p^2})/p^3 " in data
        data = self.tc.get("/ModularForm/GSp/Q/download_satake/2.K.61.3.0.a.a").get_data(as_text=True)
        assert "2.K.61.3.0.a.a.1.1" in data and "satake_parameters" in data
        import json
        import re
        body = json.loads(re.search(r"(\{.*\})", data, re.S).group(1))
        alphas = body["embeddings"][0]["satake_parameters"]["3"]
        assert len(alphas) == 4 and all(abs(abs(complex(*z)) - 1) < 1e-9 for z in alphas)
        self.need_cc("2.K.964.3.0.a.g")
        data = self.tc.get("/ModularForm/GSp/Q/download_satake/2.K.964.3.0.a.g").get_data(as_text=True)
        assert "2.K.964.3.0.a.g.1.21" in data
        assert self.tc.get("/ModularForm/GSp/Q/download_embeddings/2.K.61.3.0.a.zz").status_code == 404

    def test_embedded_newform_large_degree(self):
        """
        A form with Hecke field of degree 21 has no smf_hecke_nf row: its embeddings come
        from smf_hecke_cc only (certified balls), on the embedded page and in the
        Embeddings section of the orbit page; p = 2 divides the level and is not shown
        """
        self.need_cc("2.K.964.3.0.a.g")
        code = db.smf_newforms.lookup("2.K.964.3.0.a.g", "hecke_orbit_code")
        assert not db.smf_hecke_nf.exists({"hecke_orbit_code": code})
        data = self.check("2/K/964/3.0/a/g/1/3/", [
            "Embedded newform 2.K.964.3.0.a.g.1.3", "midpoints of certified balls",
            "of defining polynomial", "Satake parameters"])
        assert r"<tr><td>\(2\)</td>" not in data
        assert r"<tr><td>\(3\)</td>" in data
        data = self.check("2/K/964/3.0/a/g/", ["Embeddings", "to double precision"])
        assert "/ModularForm/GSp/Q/2/K/964/3.0/a/g/1/21/" in data
        assert r"\iota(\lambda_{3})/3^{3/2}" in data

    def test_embedded_newform_lifts(self):
        """
        A Saito-Kurokawa lift of level 1 and a lift on Gamma[2]: the Satake parameters are
        not on the unit circle (p^(1/2) and p^(-1/2) for the lift), no Satake angles;
        Gamma[2] has no T(2), so p = 2 is not shown
        """
        self.need_cc("2.K.1.10.0.a.b")
        data = self.check("2/K/1/10.0/a/b/1/1/", [
            "Embedded newform 2.K.1.10.0.a.b.1.1", "Saito-Kurokawa", "Satake parameters",
            "1.41421", "0.707107"])
        assert r"\theta_{p,1}" not in data
        self.need_cc("2.P.2.12.0.a.d")
        data = self.check("2/P/2/12.0/a/d/1/1/", ["Embedded newform 2.P.2.12.0.a.d.1.1", "Satake parameters"])
        assert r"<tr><td>\(2\)</td>" not in data
        assert r"<tr><td>\(3\)</td>" in data
        # the orbit page links its embeddings
        self.check("2/P/2/12.0/a/d/", ["/ModularForm/GSp/Q/2/P/2/12.0/a/d/1/1/"])

    def test_satake_parameters(self):
        """
        The Satake parameters of a form of general type: on the unit circle, product 1,
        sum a_p = lambda_p/p^(w/2), second elementary symmetric function a_p^2 - b_p - 1/p;
        the stored normalized lambda_p agree with the exact eigenvalues
        """
        self.need_cc("2.K.61.3.0.a.a")
        from lmfdb.siegel_modular_forms.web_newform import WebNewform
        f = WebNewform.by_label("2.K.61.3.0.a.a", embedding_label="1.1")
        f.setup_cc_data({"CC_m": [1]})
        assert f.has_complex_qexp
        exact = f._own_lambda_p
        w = 3
        checked = 0
        for p in [2, 3, 5, 7]:
            a, b = f.cc_data[p]
            assert abs(a * p**(w / 2) - float(exact[p])) < 1e-9
            al = f.satake_parameters(p)
            assert len(al) == 4
            prod = al[0] * al[1] * al[2] * al[3]
            e2 = sum(al[i] * al[j] for i in range(4) for j in range(i + 1, 4))
            assert abs(prod - 1) < 1e-9
            assert abs(sum(al) - a) < 1e-9
            assert abs(e2 - (a * a - b - 1 / p)) < 1e-9
            assert all(abs(abs(z) - 1) < 1e-9 for z in al)
            checked += 1
        assert checked == 4
        assert f.satake_parameters(61) is None    # p | N
        assert f.satake_parameters(11) is None    # no T(p^2) stored

    def _satake_form(self, label):
        self.need_cc(label)
        from lmfdb.siegel_modular_forms.web_newform import WebNewform
        f = WebNewform.by_label(label, embedding_label="1.1")
        f.setup_cc_data({"CC_m": [1]})
        assert f.has_complex_qexp
        return f

    @staticmethod
    def _same_parameters(computed, expected, tol=1e-12):
        from lmfdb.siegel_modular_forms.web_newform import WebNewform
        expected = WebNewform._satake_sort([complex(z) for z in expected])
        assert len(computed) == 4
        for a, b in zip(computed, expected):
            assert abs(a - b) <= tol * max(1.0, abs(b)), (computed, expected)
        prod = computed[0] * computed[1] * computed[2] * computed[3]
        assert abs(prod - 1) < tol, prod

    def test_satake_siegel_eisenstein(self):
        """
        Siegel Eisenstein series of level 1 and weight k: L_spin = zeta(s) zeta(s-k+1)
        zeta(s-k+2) zeta(s-2k+3), so the normalized Satake parameters are p^(+-(k-3/2)) and
        p^(+-1/2).  They have size up to 7^24.5 for k = 26, far beyond what the doubles of
        smf_hecke_cc resolve, so they come from the exact eigenvalues
        """
        f = self._satake_form("2.K.1.26.0.a.a")
        assert f.aut_rep_type == "F"
        k = 26
        for p in [2, 3, 5, 7]:
            self._same_parameters(f.satake_parameters(p), [p**(k - 1.5), p**(1.5 - k), p**0.5, p**-0.5])
        # without exact eigenvalues the doubles are refused, not printed
        f._satake_exact = {}
        f._std_data = None
        assert f.satake_parameters(5) is None
        data = self.check("2/K/1/26.0/a/a/1/1/", ["Satake parameters"])
        assert r"\theta_{p,1}" not in data

    def test_satake_klingen_eisenstein(self):
        """
        Klingen Eisenstein series of level 1 and weight (k, j) attached to an elliptic cusp
        form g of weight k + j: L_spin(s) = L(g, s) L(g, s-k+2), so with a_g(p) =
        lambda_p/(1 + p^(k-2)) and m = k + j - 1,
            Q_p(T) = (1 - a_g T + p^m T^2) (1 - p^(k-2) a_g T + p^(2k-4+m) T^2),
        checked exactly on the stored eigenvalues; the Satake parameters are the inverse roots
        divided by p^(w/2), w = 2k + j - 3
        """
        import cmath
        from sage.all import PolynomialRing, QQ
        R = PolynomialRing(QQ, "T")
        T = R.gen()
        for label in ["2.K.1.20.0.a.b", "2.K.1.20.6.a.a"]:
            f = self._satake_form(label)
            assert f.aut_rep_type == "Q"
            k, j = f.weight
            w, m = 2 * k + j - 3, k + j - 1
            for p in [2, 3, 5, 7]:
                ap, ap2 = f._std_data[2][p]
                Q = 1 - ap * T + (ap**2 - ap2) * T**2 - p**w * ap * T**3 + p**(2 * w) * T**4
                ag = QQ(ap) / (1 + p**(k - 2))
                assert Q == (1 - ag * T + p**m * T**2) * (1 - p**(k - 2) * ag * T + p**(2 * k - 4 + m) * T**2)
                d = cmath.sqrt(float(ag)**2 - 4 * float(p)**m)
                betas = [(float(ag) + d) / 2, (float(ag) - d) / 2]
                expected = [b / p**(w / 2) for b in betas] + [b * p**(k - 2) / p**(w / 2) for b in betas]
                self._same_parameters(f.satake_parameters(p), expected)

    def test_satake_saito_kurokawa(self):
        """
        Saito-Kurokawa lift of level 1 and weight k of g of weight 2k - 2:
        L_spin(s) = L(g, s) zeta(s-k+1) zeta(s-k+2), so a_g(p) = lambda_p - p^(k-1) - p^(k-2),
        Q_p(T) = (1 - a_g T + p^(2k-3) T^2)(1 - p^(k-1) T)(1 - p^(k-2) T) exactly, and the
        normalized Satake parameters are those of g (on the unit circle) and p^(+-1/2)
        """
        import cmath
        from sage.all import PolynomialRing, QQ
        R = PolynomialRing(QQ, "T")
        T = R.gen()
        f = self._satake_form("2.K.1.10.0.a.b")
        assert f.aut_rep_type == "P"
        k = 10
        w = 2 * k - 3
        for p in [2, 3, 5, 7]:
            ap, ap2 = f._std_data[2][p]
            Q = 1 - ap * T + (ap**2 - ap2) * T**2 - p**w * ap * T**3 + p**(2 * w) * T**4
            ag = QQ(ap) - p**(k - 1) - p**(k - 2)
            assert Q == (1 - ag * T + p**w * T**2) * (1 - p**(k - 1) * T) * (1 - p**(k - 2) * T)
            d = cmath.sqrt(float(ag)**2 - 4 * float(p)**w)
            expected = [(float(ag) + d) / 2 / p**(w / 2), (float(ag) - d) / 2 / p**(w / 2), p**0.5, p**-0.5]
            self._same_parameters(f.satake_parameters(p), expected)

    def test_satake_weight_two_general_type(self):
        """
        In weight k = 2 the Ramanujan conjecture is not known for the forms of general type:
        the pages say it is expected, not proved; angles only if numerically unitary
        """
        f = self._satake_form("2.K.249.2.0.a.a")
        assert f.aut_rep_type == "G" and not f.ramanujan_proved
        # the explanation is in the knowl; the angles are shown only if numerically unitary
        data = self.check("2/K/249/2.0/a/a/1/1/", ["Satake parameters"])
        assert (r"\theta_{p,1}" in data) == bool(f.show_satake_angles)
        self.check("2/K/61/3.0/a/a/1/1/", [r"\theta_{p,1}"])
        data = self.check("2/K/249/2.0/a/a/", ["Embeddings"])
        assert "this is not proved in general" not in data

    def test_satake_yoshida(self):
        """
        Yoshida lift of weight (k, j) of classical newforms g of weight 2k + j - 2 and h of
        weight j + 2 (related_objects): L_spin(s) = L(g, s) L(h, s - k + 2), so
            Q_p(T) = (1 - a_g(p) T + p^w T^2)(1 - p^(k-2) a_h(p) T + p^(2k-4+j+1) T^2),
        checked exactly with the coefficients of g and h in mf_newforms; the normalized
        Satake parameters are those of g and h, on the unit circle, and angles are shown
        """
        import cmath
        from sage.all import PolynomialRing, QQ
        R = PolynomialRing(QQ, "T")
        T = R.gen()
        for label in ["2.P.2.5.8.a.b", "2.P.2.2.12.a.a"]:
            f = self._satake_form(label)
            assert f.aut_rep_type == "Y" and f.ramanujan_proved and f.show_satake_angles
            k, j = f.weight
            w = 2 * k + j - 3
            cmf = ['.'.join(url.split('/')[4:]) for url in f.related_objects if url.startswith('ModularForm/GL2/Q/holomorphic/')]
            assert len(cmf) == 2
            cmf.sort(key=lambda lab: -int(lab.split('.')[1]))
            g, h = [db.mf_newforms.lookup(lab, ['weight', 'dim', 'traces']) for lab in cmf]
            assert g['weight'] == 2 * k + j - 2 and h['weight'] == j + 2 and g['dim'] == h['dim'] == 1
            for p in [3, 5, 7]:
                ap, ap2 = f._std_data[2][p]
                Q = 1 - ap * T + (ap**2 - ap2) * T**2 - p**w * ap * T**3 + p**(2 * w) * T**4
                ag, ah = g['traces'][p - 1], h['traces'][p - 1]
                assert Q == (1 - ag * T + p**w * T**2) * (1 - p**(k - 2) * ah * T + p**(2 * k - 4 + j + 1) * T**2)
                expected = []
                for x, m in [(ag, w), (p**(k - 2) * ah, w)]:
                    d = cmath.sqrt(float(x)**2 - 4 * float(p)**m)
                    expected += [(x + d) / 2 / p**(w / 2), (x - d) / 2 / p**(w / 2)]
                al = f.satake_parameters(p)
                self._same_parameters(al, expected)
                assert all(abs(abs(z) - 1) < 1e-12 for z in al)
        data = self.check("2/P/2/5.8/a/b/1/1/", ["Satake parameters", r"\theta_{p,1}"])
        assert "need not lie on the unit circle" not in data

    def test_satake_double_precision_conditioning(self):
        """
        Without exact eigenvalues the parameters come from the doubles of smf_hecke_cc, with
        their error propagated: refused near a double root (angle 1e-6) when b is only known
        to 1e-8, accepted when well conditioned; the degree-21 rows of 2.K.964.3.0.a.g, with
        error bound about 2e-16, keep their parameters
        """
        import cmath
        from lmfdb.siegel_modular_forms.web_newform import WebNewform
        p = 5

        def ab(t1, t2):
            al = [cmath.exp(s * 2j * cmath.pi * t) for t in (t1, t2) for s in (1, -1)]
            a = sum(al)
            e2 = sum(al[i] * al[j] for i in range(4) for j in range(i + 1, 4))
            return al, a, a * a - e2 - 1.0 / p
        al, a, b = ab(1e-6, 0.3)
        assert WebNewform._satake_from_doubles(a, b + 1e-8, p, 1e-8, 0.5e-6) is None
        al, a, b = ab(0.1, 0.3)
        roots = WebNewform._satake_from_doubles(a, b, p, 1e-12, 0.5e-6)
        assert roots is not None
        assert all(min(abs(z - x) for x in al) < 1e-9 for z in roots)
        f = self._satake_form("2.K.964.3.0.a.g")
        assert not f._satake_exact
        for p in [3, 5, 7]:
            al = f.satake_parameters(p)
            assert al is not None and all(abs(abs(z) - 1) < 1e-6 for z in al)

    def test_embedded_newform_bad_labels(self):
        """
        Embedding labels that do not exist give 404
        """
        self.need_cc("2.K.61.3.0.a.a")
        for url in ["2/K/61/3.0/a/a/1/2/", "2/K/61/3.0/a/a/2/1/", "2/K/61/3.0/a/a/0/1/",
                    "2/K/61/3.0/a/a/1.x/", "2/K/61/3.0/a/zz/1/1/"]:
            r = self.tc.get("/ModularForm/GSp/Q/" + url, follow_redirects=True)
            assert r.status_code == 404, url

    def need_sato_tate(self):
        if 'sato_tate_group' not in db.smf_newforms.search_cols:
            self.skipTest("smf_newforms.sato_tate_group not on this database yet")

    def test_sato_tate_groups(self):
        """
        Sato-Tate groups: newform pages (properties and invariants), NULL values, search and column
        """
        self.need_sato_tate()
        self.need_forms("2.K.275.3.0.a.d")
        # self-twist by chi_5, induced from a Hilbert newform over Q(sqrt 5)
        data = self.check("2/K/275/3.0/a/d/", ["Sato-Tate group", "3.4.B.2.1a"])
        assert r"N(\mathrm{SU}(2)\times\mathrm{SU}(2))" in data
        # generic, and a Yoshida lift
        self.check("2/S/1/20.0/a/d/", ["Sato-Tate group", "37.4.A.1.1a"])
        self.check("2/P/2/2.12/a/a/", ["Sato-Tate group", "13.4.B.1.1a"])
        # NULL: a candidate self-twist by chi_-4 that cannot be tested (no eigenvalues stored)
        self.check("2/K/976/3.0/a/y/", ["Sato-Tate group", "not computed"])
        # search by name (any weight) and by label; the column
        self.check("?search_type=List&sato_tate_group=N(SU(2)xSU(2))&showcol=sato_tate_group",
                   ["8 matches", "2.K.578.3.0.a.i", "3.4.B.2.1a"])
        self.check("?search_type=List&level=2&weight=%282%2C12%29&sato_tate_group=13.4.B.1.1a&aut_rep_type=any",
                   ["unique match", "2.P.2.2.12.a.a"])
        self.check("?search_type=List&sato_tate_group=banana", ["is not the label or name of a Sato-Tate group"])

    def test_paramodular_vector_weight_pages(self):
        """
        Newform, space and search pages of the paramodular weights (3,2) and
        (4,2).  At a prime p || N the spin coefficient is a_p = c =
        lambda_p + eps p^a and lambda_{p^2} = -eps p^a c - p^(2a+1), with
        a = k - 3 + j/2 (Roberts-Schmidt): for 2.K.11.4.2.a.a (a = 2,
        eps = +1), lambda_11 = 4488, a_11 = 4609, lambda_{11^2} = -718740;
        for 2.K.19.3.2.a.a (a = 1, eps = -1), lambda_19 = -950,
        lambda_{19^2} = -25270
        """
        self.need_forms("2.K.11.4.2.a.a")
        self.check("2/K/11/4.2/a/a/", [
            "Newform orbit 2.K.11.4.2.a.a",
            "General type (G)",
            "4609 * 11^{-s}",
            "- 92180 * 22^{-s}",  # a_22 = a_2 a_11 = -20 * 4609
            "4488",
            "-718740",
        ])
        self.need_forms("2.K.19.3.2.a.a")
        self.check("2/K/19/3.2/a/a/", ["Newform orbit 2.K.19.3.2.a.a", "-950", "-25270"])
        self.need_forms("2.K.87.4.2.a.c")
        self.check("2/K/87/4.2/a/c/", [
            "x^{20} - 60 x^{19} - 559 x^{18}",
            r"\Z[\lambda_1, \ldots, \lambda_{5}]",
        ])
        self.need_spaces("2.K.87.4.2.a")
        self.check("2/K/87/4.2/a/", [
            "Space of Siegel modular forms of level 87 and weight (4, 2)",
            "2.K.87.4.2.a.c",
        ])
        self.check("?search_type=List&degree=2&family=K&weight=%284%2C2%29&level=11-13",
                   ["both matches", "2.K.11.4.2.a.a", "2.K.13.4.2.a.a"])
        self.check("?search_type=Spaces&degree=2&family=K&weight=%284%2C2%29&level=87",
                   ["2.K.87.4.2.a", r"\(10\) + \(13\) + \(20\) + \(31\)"])
        self.check("?search_type=Traces&degree=2&family=K&weight=%284%2C2%29&level=11",
                   ["2.K.11.4.2.a.a", "4609", "-558175"])

    def test_paramodular_spaces_complete(self):
        """
        A paramodular space with num_forms set holds that many stored forms,
        and the dimensions of its stored cusp forms add up to new_cusp_dim:
        a space is empty or complete, never partly populated
        """
        self.need_spaces()
        bad = []
        n = 0
        for w in [[3, 0], [4, 0], [3, 2], [4, 2]]:
            forms = {}
            for f in db.smf_newforms.search({"family": "K", "weight": w},
                                            ["space_label", "dim", "aut_rep_type", "multiplicity"]):
                forms.setdefault(f["space_label"], []).append(f)
            for s in db.smf_newspaces.search({"family": "K", "weight": w, "num_forms": {"$exists": True}},
                                             ["label", "num_forms", "new_cusp_dim"]):
                n += 1
                fs = forms.get(s["label"], [])
                cusp = sum(f["dim"] * (f.get("multiplicity") or 1) for f in fs if f["aut_rep_type"] in "GPY")
                if len(fs) != s["num_forms"] or cusp != s["new_cusp_dim"]:
                    bad.append(s["label"])
        assert n > 0 and not bad, "partly populated spaces: %s" % bad[:10]

    def test_paramodular_bad_primes(self):
        """
        At p || N a form of general type of weight (k,j) has, in traces over
        its orbit of dimension d, a_p = lambda_p + eps d p^a and
        lambda_{p^2} = -eps p^a a_p - d p^(2a+1), with a = k - 3 + j/2 and
        eps its Atkin-Lehner sign at p (Roberts-Schmidt)
        """
        self.need_forms()
        primes = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97]
        bad = []
        n = 0
        for w in [[3, 0], [4, 0], [3, 2], [4, 2]]:
            a = w[0] - 3 + w[1] // 2
            for f in db.smf_newforms.search(
                    {"family": "K", "weight": w, "aut_rep_type": "G", "level": {"$lte": 97}},
                    ["label", "level", "dim", "traces", "trace_lambda_p", "trace_lambda_p_square",
                     "atkin_lehner_eigenvals"]):
                eps = dict(f.get("atkin_lehner_eigenvals") or [])
                tl = f.get("trace_lambda_p") or []
                tq = f.get("trace_lambda_p_square") or []
                tr = f.get("traces") or []
                N, d = f["level"], f["dim"]
                for i, p in enumerate(primes[:len(tl)]):
                    if N % p or N % (p * p) == 0 or p not in eps or tl[i] is None:
                        continue
                    if p > len(tr) or tr[p - 1] is None:
                        continue
                    n += 1
                    if tr[p - 1] != tl[i] + eps[p] * d * p**a:
                        bad.append((f["label"], p, "a_p"))
                    if i < len(tq) and tq[i] is not None and tq[i] != -eps[p] * p**a * tr[p - 1] - d * p**(2 * a + 1):
                        bad.append((f["label"], p, "lambda_p^2"))
        assert n > 0 and not bad, "bad-prime values off the Roberts-Schmidt relations: %s" % bad[:10]

    def test_space_without_dimensions(self):
        """
        A space whose dimensions are not known (cusp_dim NULL, as the
        paramodular spaces of weight (3,0) at the non-squarefree levels
        1000-2499) shows '?' for its dimension
        """
        self.need_spaces()
        label = db.smf_newspaces.lucky({"cusp_dim": None}, "label")
        if label is None:
            self.skipTest("no space without dimensions")
        level, wt = label.split(".")[2], ".".join(label.split(".")[3:5])
        self.check("2/%s/%s/%s/a/" % (label.split(".")[1], level, wt), ["Space of Siegel modular forms", label])

    def test_vector_weight_input(self):
        """
        A weight (k,j), a list of them or a range (k1,j)-(k2,j) in the
        dimension table and the newform search; input that is not of this
        form is reported as an input error, with the input escaped
        """
        self.need_spaces("2.K.87.4.2.a")
        # 2.K.87.4.2.a decomposes as 20 + 13 + 10 + 31 = 74
        self.check("?search_type=Dimensions&degree=2&family=K&weight=%283%2C2%29%2C%284%2C2%29&level=85-87",
                   ["Level 85 86 87", "(3, 2) 16 15 20", "(4, 2) 66 60 74"])
        self.check("?search_type=Dimensions&degree=2&family=K&weight=%283%2C2%29-%284%2C2%29&level=87",
                   ["(3, 2) 20", "(4, 2) 74"])
        self.check("?search_type=List&degree=2&family=K&weight=%283%2C2%29%2C%284%2C2%29&level=87",
                   ["2.K.87.3.2.a.a", "2.K.87.4.2.a.a"])
        for bad, msg in [("%28k%2Cj%29", "is not a valid input for"),
                         ("%28%3Cb%3E4%3C%2Fb%3E%2C2%29", "&lt;b&gt;4&lt;/b&gt;"),
                         ("%283%2C2%29%2C%284%2C2%29x", "is not a valid input for")]:
            for st in ["Dimensions", "List", "Spaces"]:
                data = self.check("?search_type=%s&degree=2&family=K&weight=%s&level=1" % (st, bad), msg)
                assert "<b>4</b>" not in data
        self.check("?search_type=Dimensions&degree=2&family=K&weight=%283%2C2%29-%285%2C4%29&level=11",
                   "must keep j fixed")

    def test_unknown_trace_coefficients(self):
        """
        A NULL entry of the traces (a_n not stored, e.g. at n = 2 for the forms
        on Gamma_0(2) taken from Gamma[2]) is shown as '?' in the trace
        L-series of the newform and of the space, not dropped, and the space
        page loads
        """
        self.need_forms()
        form = None
        for r in db.smf_newforms.search({}, ["label", "traces"], limit=None):
            t = r.get("traces")
            if t and len(t) > 2 and t[1] is None and t[2] is not None:
                form = r
                break
        if form is None:
            self.skipTest("no newform with an unknown a_2")
        p = form["label"].split(".")
        self.check("/".join(p[:3] + [p[3] + "." + p[4]] + p[5:]) + "/", "? * 2^{-s}")
        space = None
        for r in db.smf_newspaces.search({"num_forms": {"$gt": 0}}, ["label", "traces"], limit=None):
            t = r.get("traces")
            if t and None in t[:9]:
                space = r["label"]
                break
        if space is None:
            self.skipTest("no space with an unknown trace")
        p = space.split(".")
        self.check("/".join(p[:3] + [p[3] + "." + p[4]] + p[5:]) + "/", ["Space of Siegel modular forms", "?"])

    def test_empty_search_parity_note(self):
        """
        A search that asks for j odd with even character (or j even with odd
        character) finds nothing, and the page says why; a search that finds
        nothing for other reasons gets no such note
        """
        note = "acts on such a space by"
        for st in ["List", "Spaces", "Traces", "SpaceTraces"]:
            self.check("?search_type=%s&degree=2&family=K&weight=%%283%%2C1%%29" % st,
                       ["No matches", note, "with \\(j\\) odd and even character"])
            self.check("?search_type=%s&degree=2&family=K&weight_parity=odd&char_parity=even" % st,
                       ["No matches", note])
            self.check("?search_type=%s&degree=2&family=K&weight_parity=even&char_parity=odd" % st,
                       ["No matches", note, "with \\(j\\) even and odd character"])
            self.not_check_args("/ModularForm/GSp/Q/?search_type=%s&degree=2&family=K&weight=%%283%%2C2%%29&level=1" % st, note)

    def test_scalar_weight_lists(self):
        """
        Integers in the weight box are the scalar weights (k, 0), in lists and ranges
        as on the other LMFDB pages: '3,0' and '2, 4-8' used to raise an input error
        """
        from lmfdb.siegel_modular_forms.siegel_modular_form import scalar_weight_options
        assert scalar_weight_options("2, 4-6") == [(2, 0), (4, 0), (5, 0), (6, 0)]
        assert scalar_weight_options("3,0") == [(0, 0), (3, 0)]
        assert scalar_weight_options("-2") == [(0, 0), (1, 0), (2, 0)]
        for bad in ["x", "", "-", "1-500"]:
            try:
                scalar_weight_options(bad)
            except ValueError:
                pass
            else:
                raise AssertionError(bad)
        n = db.smf_newforms.count({"weight": [20, 0]})
        for st in ["List", "Spaces"]:
            self.not_check_args("/ModularForm/GSp/Q/?search_type=%s&weight=3%%2C0" % st, "Search Input Error")
            self.not_check_args("/ModularForm/GSp/Q/?search_type=%s&weight=2%%2C+4-8" % st, "Search Input Error")
        self.check("?search_type=List&weight=20&aut_rep_type=any", ["(%d matches)" % n])
        self.check("?search_type=List&weight=x", ["is not a valid input for Weight"])

    def test_weight2_eisenstein_scaling(self):
        """
        The Eisenstein forms of weight k = 2 store their T_i(p^2) scaled, and the
        page says by what: F (j = 0) p T_0, p^2 T_1, p^2 T_2; Q (j > 0) p T_0, p T_1
        """
        self.need_forms()
        for typ, j, want in [("F", 0, ["p T_{ p^2, 0 }", "p^2 T_{ p^2, 1 }", "p^2 T_{ p^2, 2 }"]),
                             ("Q", 4, ["p T_{ p^2, 0 }", "p T_{ p^2, 1 }"])]:
            f = db.smf_newforms.lucky({"weight": [2, j], "aut_rep_type": typ}, "label")
            if f is None:
                continue
            p = f.split(".")
            data = self.check("/".join(p[:3] + [p[3] + "." + p[4]] + p[5:]) + "/", want + ["Hecke eigenvalues"])
            if typ == "Q":
                assert "p^2 T_{" not in data

    def test_weight_range_search(self):
        """
        A range (k1,j)-(k2,j) in the newform search is the weights (k,j) with
        k1 <= k <= k2, the rows of the dimension table, not an interval in the
        lexicographic order of the arrays, which took in (4,0) and (3,4)
        """
        self.need_forms("2.K.87.4.2.a.a")
        self.need_forms("2.K.87.4.0.a.a")
        data = self.check("?search_type=List&degree=2&family=K&weight=%283%2C2%29-%284%2C2%29&level=87",
                          ["2.K.87.3.2.a.a", "2.K.87.4.2.a.a"])
        assert "2.K.87.4.0." not in data
        assert "2.K.87.3.4." not in data
        self.check("?search_type=List&degree=2&family=K&weight=%283%2C2%29-%285%2C4%29&level=87",
                   "must keep j fixed")

    def test_url_search_pages(self):
        """
        The pages /degree/family/ and /degree/family/level/k.j/ list the forms
        of that family, and of that level and weight
        """
        self.need_forms("2.K.87.4.2.a.a")
        data = self.check("2/K/87/4.2/", "2.K.87.4.2.a.a")
        assert "2.K.87.3.2." not in data
        assert "2.K.87.4.0." not in data
        self.need_forms("2.P.2.2.12.a.a")
        data = self.check("2/P/", "2.P.")
        assert not re.search(r"2\.[KS]\.\d+\.\d+\.\d+\.[a-z]+\.[a-z]+", data)

    def test_breadcrumbs(self):
        """
        Space, newform and embedded newform pages have the breadcrumbs
        degree, family, level, weight, character orbit, newform orbit and embedding
        """
        self.need_forms("2.K.87.4.2.a.a")
        crumbs = ['href="/ModularForm/GSp/Q/2/"', 'href="/ModularForm/GSp/Q/2/K/"',
                  'href="/ModularForm/GSp/Q/2/K/87/"', 'href="/ModularForm/GSp/Q/2/K/87/4.2/"',
                  'href="/ModularForm/GSp/Q/2/K/87/4.2/a/"',
                  "Degree 2", "Family K", "Level 87", "Weight (4,2)", "Character orbit a"]
        self.check("2/K/87/4.2/a/", crumbs)
        form = crumbs + ['href="/ModularForm/GSp/Q/2/K/87/4.2/a/a/"', "Newform orbit a"]
        self.check("2/K/87/4.2/a/a/", form)
        self.check("2/K/87/4.2/a/a/1/1/", form + ["Embedding 1.1"])

    def test_browse_weight_links(self):
        """
        Every weight link on the browse page returns results: the last vector
        range (17,2)-(k,2) keeps j fixed, whatever the largest stored weight is
        """
        self.need_forms()
        data = self.check("", "Browse newforms")
        links = set(re.findall(r'href="\?weight=([^"]+)"', data))
        assert "(17,2)-(%d,2)" % max([17] + [w[0] for w in db.smf_newforms.search({}, "weight") if len(w) == 2 and w[1] == 2]) in links
        for w in links:
            page = self.check("?weight=" + w.replace("(", "%28").replace(")", "%29").replace(",", "%2C"), [])
            assert "is not a valid input" not in page, w
            assert "No matches" not in page, w

    def test_twist_columns_null(self):
        """
        A form without twist data (inner_twist_count and is_twist_minimal NULL, as for forms
        loaded after the twist computation) shows empty twist cells instead of breaking the
        results page
        """
        from lmfdb.siegel_modular_forms.siegel_modular_form import newform_columns
        cols = {c.name: c for c in newform_columns.columns if c.name in ("inner_twist_count", "is_twist_minimal")}
        if not cols:
            self.skipTest("no twist columns")
        for c in cols.values():
            assert c.display({}) == ""
        if "inner_twist_count" in cols:
            assert cols["inner_twist_count"].display({"inner_twist_count": -1}) == "?"
            assert cols["inner_twist_count"].display({"inner_twist_count": 2}) == "2"
        if "is_twist_minimal" in cols:
            assert cols["is_twist_minimal"].display({"is_twist_minimal": False}) == "no"

    def test_jump_family_label(self):
        """
        A label degree.family in the jump box goes to the family page
        """
        self.need_forms("2.K.87.4.2.a.a")
        self.check("?jump=2.K", "2.K.")

    def test_twists(self):
        """
        The newform page lists the twists from smf_twists_nf, linked to Siegel pages
        (the code copied from the classical pages linked to those), the inner twists
        and twist minimality, and the minimal twist among the friends; the search
        finds the self-twists and the forms that are not twist minimal
        """
        if 'smf_twists_nf' not in db.tablenames:
            self.skipTest("smf_twists_nf not on this database")

        def url(label):
            p = label.split(".")
            return "/".join(p[:3] + [p[3] + "." + p[4]] + p[5:]) + "/"
        r = db.smf_twists_nf.lucky({"self_twist_disc": 0, "target_is_minimal": True, "source_is_minimal": False},
                                   ["source_label", "target_label", "twisting_char_label"])
        if r is not None:
            data = self.check(url(r["source_label"]), ["/ModularForm/GSp/Q/" + url(r["target_label"]), r["twisting_char_label"],
                                                       "Twist minimal", "Minimal twist", "Inner twists"])
            assert "/ModularForm/GL2/Q/holomorphic/" + r["target_label"].replace(".", "/") not in data
            m = db.smf_newforms.lookup(r["source_label"], "minimal_twist")
            if m:
                self.check(url(r["source_label"]), ["minimal twist has level %s" % m.split(".")[2]])
        f = db.smf_newforms.lucky({"is_self_twist": True, "inner_twist_count": {"$gt": 1}}, ["label", "self_twist_discs"])
        if f is not None:
            self.check(url(f["label"]), ["Self-twists", "self-twist by"])
        for args, query in [("cm=yes", {"is_cm": True}), ("is_twist_minimal=no", {"is_twist_minimal": False})]:
            n = db.smf_newforms.count(query)
            if 0 < n < 50:
                self.check("?search_type=List&" + args, [db.smf_newforms.lucky(query, "label")]
                           + (["%d matches" % n] if n > 1 else []))
        # the twist columns, shown from the column menu
        f = db.smf_newforms.lucky({"is_self_twist": True}, ["label", "self_twist_discs", "inner_twist_count"])
        if f is not None:
            data = self.check("?search_type=List&label=%s&showcol=self_twist.inner_twist_count.is_twist_minimal" % f["label"],
                              ["Self-twists", "Inner twists", "Twist minimal", f["label"]])
            assert str(abs(f["self_twist_discs"][0])) in data

    def test_oldspace_decomposition(self):
        """
        The old subspace of S_{5,0}(K(123)), 123 = 3 * 41: each newform of level
        41 of general type occurs floor((1+2)^2/4) = 2 times (paramodular vectors
        of level 3 in an unramified generic representation), each Saito-Kurokawa
        lift once; 5*2 + 10*1 = 20 = dim S_{5,0}^old(K(123)).  At 1012 = 4*253 the
        old dimensions are not all computed, so the decomposition is not shown
        """
        self.need_spaces("2.K.123.5.0.a")
        self.check("2/K/123/5.0/a/", [
            "into lower level spaces",
            "S_{5,0}^{\\mathrm{new}}(K(41))_{\\mathrm{G}}\\) \\(^{\\oplus 2}",   # tags stripped
            "S_{5,0}^{\\mathrm{new}}(K(41))_{\\mathrm{P}}\\) \\(^{\\oplus 1}",
        ])
        self.need_spaces("2.K.1012.3.0.a")
        self.check("2/K/1012/3.0/a/", ["The decomposition is not available"])


class SmfHigherDegreeTest(LmfdbTest):
    """
    Forms of degree 3 and 4 (level 1, scalar weight: Ikeda and Miyawaki lifts).  The first tests
    need no rows of degree > 2; the others skip when there are none.
    """
    check = SmfTest.check
    need_forms = SmfTest.need_forms

    # the Arthur parameters of the forms of degree 3 and 4 (smf_newforms.arthur_parameter)
    PARAMS = {
        (3, 12, 'M'): [["1.20.a.a", 2], ["sym2:1.12.a.a", 1]],
        (3, 14, 'M'): [["1.26.a.a", 2], ["sym2:1.12.a.a", 1]],
        (4, 8, 'I'): [["1.12.a.a", 4], ["1", 1]],
        (4, 12, 'I'): [["1.20.a.a", 4], ["1", 1]],
        (4, 12, 'M'): [["1.22.a.a", 2], ["1.18.a.a", 2], ["1", 1]],
    }

    def test_weight_and_motivic_weight(self):
        from lmfdb.siegel_modular_forms.arthur import degree_of_label, weight_display, motivic_weight
        assert degree_of_label("3.K.1.12.0.a.a") == 3 and degree_of_label("2.K.1.12.0.a") == 2
        assert weight_display([12, 0], 3) == "12" and weight_display([12, 0], 2) == "(12, 0)"
        assert weight_display([10, 2], None) == "(10, 2)"
        assert motivic_weight(2, [12, 0]) == 21 and motivic_weight(2, [10, 2]) == 19
        assert motivic_weight(3, [12, 0]) == 3 * 12 - 6 and motivic_weight(4, [12, 0]) == 4 * 12 - 10

    def test_arthur_parameter_validation(self):
        from lmfdb.siegel_modular_forms.arthur import parse_arthur_parameter, classical_labels
        for (n, k, T), p in self.PARAMS.items():
            parse_arthur_parameter(p, n)
        assert classical_labels(self.PARAMS[4, 12, 'M']) == ["1.22.a.a", "1.18.a.a"]
        for bad, n in [([["1.20.a.a", 3], ["1", 1]], 3),          # f[3] is not orthogonal
                       ([["1.20.a.a", 4], ["1", 1]], 3),          # dimension 9, not 7
                       ([["1", 2], ["1.20.a.a", 2], ["1", 1]], 4),  # 1[2] is not orthogonal
                       ([["20.a.a", 4], ["1", 1]], 4)]:           # not a label
            try:
                parse_arthur_parameter(bad, n)
            except ValueError:
                continue
            assert False, bad

    def test_l_function_factorizations(self):
        """
        The spin and standard L-functions read off from the Arthur parameter: degrees 2^n and
        2n+1, the Saito-Kurokawa case of degree 2 as on the degree 2 pages, Ikeda's formula for the
        standard L-function, and the eigenvalue lambda_2 = -47808 of Miyawaki's form F_12 of degree 3
        """
        from lmfdb.siegel_modular_forms.arthur import l_factors, l_degree, l_product_tex, l_coefficient_p
        for (n, k, T), p in self.PARAMS.items():
            assert sum(l_degree(sym) for sym, _ in l_factors(p, n, [k, 0], 'spin')) == 2**n
            assert sum(l_degree(sym) for sym, _ in l_factors(p, n, [k, 0], 'std')) == 2 * n + 1
        # Saito-Kurokawa lift of weight 12 of f = 1.22.a.a: L(F, s) = zeta(s-10) zeta(s-11) L(f, s)
        sk = [["1.22.a.a", 2], ["1", 1]]
        assert l_factors(sk, 2, [12, 0]) == [((), -10), ((), -11), ((("1.22.a.a", 1),), 0)]
        assert l_coefficient_p(sk, 2, [12, 0], 2, {"1.22.a.a": -288}) == -288 + 2**10 + 2**11
        # the standard L-function of degree 2 as on its pages (motivic weight 2w = 42):
        # L(F, s, std) = zeta(s - 21) L(f, s - 10) L(f, s - 11)
        assert l_factors(sk, 2, [12, 0], 'std') == [((), -21), ((("1.22.a.a", 1),), -10), ((("1.22.a.a", 1),), -11)]
        assert l_product_tex(sk, 2, [12, 0], 'spin', {"1.22.a.a": "f"}, 'analytic') == \
            r"\zeta(s + \tfrac{1}{2})\,\zeta(s - \tfrac{1}{2})\,L(f, s)"
        # Ikeda: L^an(F, s, std) = zeta(s) prod_{i=1}^{4} L(f, s + 10 + 2 - i), f of weight 20, in the
        # arithmetic normalization of motivic weight 2w = 76 at s - 38
        assert l_product_tex(self.PARAMS[4, 12, 'I'], 4, [12, 0], 'std', {"1.20.a.a": "f"}) == \
            r"\zeta(s - 38)\,L(f, s - 27)\,L(f, s - 28)\,L(f, s - 29)\,L(f, s - 30)"
        assert l_product_tex(self.PARAMS[4, 12, 'I'], 4, [12, 0], 'std', {"1.20.a.a": "f"}, 'analytic') == \
            r"\zeta(s)\,L(f, s + \tfrac{3}{2})\,L(f, s + \tfrac{1}{2})\,L(f, s - \tfrac{1}{2})\,L(f, s - \tfrac{3}{2})"
        assert l_product_tex(self.PARAMS[4, 12, 'I'], 4, [12, 0], 'spin', {"1.20.a.a": "f"}) == (
            r"\zeta(s - 17)\,\zeta(s - 18)\,\zeta(s - 19)\,\zeta(s - 20)\,\zeta(s - 21)\,"
            r"L(f, s - 8)\,L(f, s - 9)\,L(f, s - 10)\,L(f, s - 11)\,L(\mathrm{Sym}^{2} f, s)")
        # Miyawaki: L(F, s, spin) = L(f x g, s) L(g, s - 9) L(g, s - 10), f = 1.20.a.a, g = Delta
        names = {"1.20.a.a": "f", "1.12.a.a": "g"}
        assert l_product_tex(self.PARAMS[3, 12, 'M'], 3, [12, 0], 'spin', names) == \
            r"L(g, s - 9)\,L(g, s - 10)\,L(f \otimes g, s)"
        assert l_product_tex(self.PARAMS[3, 12, 'M'], 3, [12, 0], 'std', names) == \
            r"L(\mathrm{Sym}^{2} g, s - 19)\,L(f, s - 20)\,L(f, s - 21)"
        assert l_coefficient_p(self.PARAMS[3, 12, 'M'], 3, [12, 0], 2, {"1.20.a.a": 456, "1.12.a.a": -24}) == -47808

    def test_embedding_download_normalization(self):
        """
        The embeddings download of a form of degree n > 2 states the normalization of its stored
        values by p^(w/2), w = nk - n(n+1)/2 the motivic weight (p^15 for degree 3, weight 12), as
        the embedded newform page does
        """
        if 'smf_hecke_cc' not in db.tablenames:
            self.skipTest("smf_hecke_cc not in the database")
        f = db.smf_newforms.lucky({'degree': {'$gt': 2}}, ['label', 'degree', 'weight', 'hecke_orbit_code'])
        if f is None or not db.smf_hecke_cc.exists({'hecke_orbit_code': f['hecke_orbit_code']}):
            self.skipTest("no embeddings of a form of degree > 2 in the database")
        n, k = f['degree'], f['weight'][0]
        w = n * k - n * (n + 1) // 2
        data = self.tc.get("/ModularForm/GSp/Q/download_embeddings/%s" % f['label']).get_data(as_text=True)
        assert "iota(lambda_p)/p^(%d/2)" % w in data, data[:500]

    def test_hecke_kernel_space(self):
        """
        The space on which the Hecke operators cutting out a newform act: S_{k,j}^new(K(N)) in
        degree 2, the space of scalar weight k on Sp(2n, Z) in degree n > 2
        """
        from types import SimpleNamespace
        from lmfdb.siegel_modular_forms.web_newform import WebNewform
        for degree, family, level, weight, space in [
                (3, 'K', 1, [12, 0], r"S_{12}^{\mathrm{new}}(\mathrm{Sp}(6, \mathbb{Z}))"),
                (4, 'K', 1, [16, 0], r"S_{16}^{\mathrm{new}}(\mathrm{Sp}(8, \mathbb{Z}))"),
                (2, 'K', 1, [12, 0], r"S_{12,0}^{\mathrm{new}}(K(1))"),
                (2, 'P', 11, [3, 2], r"S_{3,2}^{\mathrm{new}}(\Gamma(11))")]:
            form = SimpleNamespace(family=family, level=level, weight=weight, degree=degree,
                                   higher_degree=degree > 2, hecke_cutters=[[2, [-47808, 1]]])
            assert WebNewform.display_newspace(form) == r"\(%s\)" % space, (degree, WebNewform.display_newspace(form))
            form.display_newspace = lambda f=form: WebNewform.display_newspace(f)
            assert "acting on " + r"\(%s\)" % space in WebNewform.display_hecke_cutters(form)

    def test_higher_degree_types(self):
        from lmfdb.siegel_modular_forms.web_space import higher_degree_types
        assert higher_degree_types(2) == () and higher_degree_types(None) == ()
        assert higher_degree_types(3) == ('M',) and higher_degree_types(4) == ('I', 'M')

    def test_degree_filters(self):
        """
        A search without a degree is one of degree 2 (the labels 2.K.1.12.0.a and 3.K.1.12.0.a
        share level and weight); the labels of degree 3 have their urls
        """
        from lmfdb.siegel_modular_forms.siegel_modular_form import common_parse, url_for_label
        query = {}
        info = {'level': '1', 'weight': '12'}
        with self.app.test_request_context():
            common_parse(info, query)
            assert query['degree'] == 2 and info['degree'] == 2
            query = {}
            common_parse({'degree': '3', 'weight': '12'}, query)
            assert query['degree'] == 3
            assert url_for_label("3.K.1.12.0.a.a") == "/ModularForm/GSp/Q/3/K/1/12.0/a/a/"
            assert url_for_label("4.K.1.12.0.a") == "/ModularForm/GSp/Q/4/K/1/12.0/a/"
        self.need_forms()
        data = self.tc.get("/ModularForm/GSp/Q/?level=1&weight=12&search_type=List").get_data(as_text=True)
        assert "3.K.1.12" not in data and "4.K.1.12" not in data
        data = self.tc.get("/ModularForm/GSp/Q/?level=1&weight=12&search_type=Spaces").get_data(as_text=True)
        assert "3.K.1.12" not in data and "4.K.1.12" not in data

    def test_dimension_formulas(self):
        """
        The dimension formulas of degree 3 and 4 against the forms of the database: Miyawaki lifts
        of type I and II in degree 3 (weights 12, 14, 18), Ikeda and Miyawaki lifts in degree 4
        """
        from lmfdb.siegel_modular_forms import dimensions
        sp6 = dimensions._dimension_Sp6Z([12, 14, 18])[1]
        assert [(sp6[k]['Miyawaki lifts I'], sp6[k]['Miyawaki lifts II (conjectured)'], sp6[k]['Other']) for k in [12, 14, 18]] \
            == [(1, 0, 0), (0, 1, 0), (2, 2, 0)]
        assert [dimensions._dimension_Sp8Z(k)[:3] for k in [8, 10, 12, 14]] == [(1, 1, 0), (1, 1, 0), (2, 1, 1), (3, 2, 1)]
        if not db.smf_newspaces.exists({'degree': {'$gt': 2}}):
            self.skipTest("no spaces of degree > 2 in the database")
        for r in db.smf_newspaces.search({'degree': {'$gt': 2}}, ['degree', 'weight', 'cusp_dim']):
            k = r['weight'][0]
            if r['degree'] == 3:
                d = dimensions._dimension_Sp6Z([k])[1][k]
                assert r['cusp_dim'] == d['Miyawaki lifts I'] + d['Miyawaki lifts II (conjectured)'] + d['Other'], r
            elif r['degree'] == 4 and k <= 16:
                assert r['cusp_dim'] == dimensions._dimension_Sp8Z(k)[0], r

    def need_higher_degree(self):
        if not db.smf_newforms.exists({'degree': {'$gt': 2}}):
            self.skipTest("no forms of degree > 2 in the database")

    def test_family_name_and_fricke_column(self):
        """
        Paramodular groups exist in degree 2 only, so a form of degree 3 or 4 at level 1 names its
        group Sp(2n, Z); and the Fricke column is hidden when every result has level 1, where the
        involution is trivial
        """
        from lmfdb.siegel_modular_forms.web_space import family_char_to_str
        from lmfdb.siegel_modular_forms.siegel_modular_form import display_Fricke
        assert family_char_to_str('K') == family_char_to_str('K', 2, 1) == 'paramodular'
        assert family_char_to_str('K', 2, 61) == 'paramodular'
        assert family_char_to_str('K', 3, 1) == r'full level, \(\mathrm{Sp}(6, \mathbb{Z})\)'
        assert family_char_to_str('K', 4, 1) == r'full level, \(\mathrm{Sp}(8, \mathbb{Z})\)'
        level1 = {'char_order': 1, 'level': 1}
        assert not display_Fricke({'results': [level1, level1]})
        assert display_Fricke({'results': [level1, {'char_order': 1, 'level': 61}]})
        assert not display_Fricke({'results': [{'char_order': 2, 'level': 61}]})
        # the Fricke column of a level-1 search, and of a search including level 61
        assert "Fricke sign" not in self.tc.get("/ModularForm/GSp/Q/?level=1&weight=12").get_data(as_text=True)
        assert "Fricke sign" in self.tc.get("/ModularForm/GSp/Q/?level=61&weight=3").get_data(as_text=True)

    def test_higher_degree_newform_pages(self):
        """
        The page of a form of degree 3 or 4: degree, scalar weight, the Arthur parameter with links
        to the classical newforms, the L-functions as products; no Sato-Tate group, Satake
        parameters, standard Euler factors or Fourier coefficients
        """
        self.need_higher_degree()
        for f in db.smf_newforms.search({'degree': {'$gt': 2}}, ['label', 'degree', 'weight', 'aut_rep_type', 'arthur_parameter']):
            n, k = f['degree'], f['weight'][0]
            url = "%d/K/1/%d.0/a/%s/" % (n, k, f['label'].split('.')[-1])
            data = self.check(url, ["Newform orbit %s" % f['label'], "Degree", "Hecke eigenvalues",
                                    {'I': "Ikeda lift", 'M': "Miyawaki lift"}[f['aut_rep_type']]])
            for absent in ["Sato-Tate group", "Satake parameters", "Fourier coefficients", "Standard L-function"]:
                assert absent not in data, (f['label'], absent)
            if f.get('arthur_parameter'):
                assert "Arthur parameter" in data and r"\mathrm{spin}" in data and r"\mathrm{std}" in data
                for name, d in f['arthur_parameter']:
                    if name != "1":
                        assert "/ModularForm/GL2/Q/holomorphic/%s/" % name.replace("sym2:", "").replace(".", "/") in data

    def test_higher_degree_space_and_browse(self):
        """The space pages, the search of degree n and the browse entries of degree 3 and 4"""
        self.need_higher_degree()
        for n in [3, 4]:
            f = db.smf_newforms.lucky({'degree': n}, ['label', 'weight', 'space_label'])
            if f is None:
                continue
            k = f['weight'][0]
            data = self.check("%d/K/1/%d.0/a/" % (n, k), [
                "Space of Siegel modular forms of degree %d, level 1 and weight %d" % (n, k),
                r"\mathrm{Sp}(%d, \mathbb{Z})" % (2 * n), "Miyawaki lifts (M)", f['label']])
            # no Ikeda lifts in odd degree
            assert ("Ikeda lifts (I)" in data) == (n % 2 == 0)
            self.check("?degree=%d" % n, [f['label']])
            self.check("", ["degree %d" % n])
        for old, label in [("Sp6Z.12_Miyawaki", "3.K.1.12.0.a.a"), ("Sp8Z.8_Ikeda", "4.K.1.8.0.a.a")]:
            if db.smf_newforms.label_exists(label):
                self.check(old, ["Newform orbit %s" % label])
