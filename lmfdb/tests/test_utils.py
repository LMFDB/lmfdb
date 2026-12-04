# LMFDB - L-function and Modular Forms Database web-site - www.lmfdb.org
# Copyright (C) 2017 by the LMFDB authors
#
# This library is free software; you can redistribute it and/or
# modify it under the terms of the GNU Library General Public
# License as published by the Free Software Foundation; either
# version 2 of the License, or (at your option) any later version.

import unittest
from unittest import mock

from sage.all import var, QQ

from lmfdb.utils import (
    an_list,
    coeff_to_poly,
    display_multiset,
    pair2complex,
    round_to_half_int,
    splitcoeff,
    to_dict,
    comma,
    format_percentage,
    signtocolour,
    rgbtohex,
    web_latex,
    web_latex_split_on,
    web_latex_split_on_pm,
    web_latex_split_on_re,
    web_latex_ideal_fact,
    list_to_latex_matrix,
)

from lmfdb.utils.search_boxes import TextBox, HiddenBox, SearchArray

from lmfdb.utils.completeness import (
    results_complete,
    Congruence,
    CongruenceSet,
    lookup,
    IntegerSet,
    NumberSet,
    Smooth,
    PrimeBound,
    MaassBound,
    CMFFiller,
    to_rset,
    top,
    bottom,
    infinity,
)

from lmfdb.utils.downloader import OscarLanguage, SageLanguage

class UtilsTest(unittest.TestCase):
    """
    An example of unit tests that are not based on the website itself.
    """

    def test_an_list(self):
        r"""
        Checking utility: an_list
        """
        # (1 - 2^{-s})^{-1} (1 - 3^{-s})^{-1}
        def euler1(p): return [1, -1] if p <= 3 else [1,0]
        t1 = an_list(euler1, upperbound=20)
        expect1 = [1, 1, 1, 1, 0, 1, 0, 1, 1, 0, 0, 1, 0, 0, 0, 1, 0, 1, 0, 0]
        self.assertEqual(t1, expect1)

        # (1 + 2^{-s})^{-1} (1 + 3^{-s})^{-1}
        def euler2(p): return [1, 1] if p <= 3 else [1,0]
        t2 = an_list(euler2, upperbound=20)
        expect2 = [1, -1, -1, 1, 0, 1, 0, -1, 1, 0, 0, -1, 0, 0, 0, 1, 0, -1, 0, 0]
        self.assertEqual(t2, expect2)

    def test_coeff_to_poly(self):
        r"""
        Checking utility: coeff_to_poly
        """
        x = var('x')
        self.assertEqual(coeff_to_poly("1 - 3x + x^2"), x**2 - 3*x + 1)

    def test_display_multiset(self):
        r"""
        Checking utility: display_multiset
        """
        self.assertEqual(display_multiset([["a", 3], [12, 2]]), 'a x3, 12 x2')
        self.assertEqual(display_multiset([[1, 4], [0, 0], ["cat", 2]]),
                                          '1 x4, 0, cat x2')

    def test_pair2complex(self):
        r"""
        Checking utility: pair2complex
        """
        self.assertEqual(pair2complex("1 2"), [1.0, 2.0])
        self.assertEqual(pair2complex("1.5"), [1.5, 0])
        self.assertEqual(pair2complex("  -1.3    4.1   "), [-1.3, 4.1])

    def test_round_to_half_int(self):
        r"""
        Checking utility: round_to_half_int
        """
        self.assertEqual(round_to_half_int(1.1), 1.0)
        self.assertEqual(round_to_half_int(-0.9), -1.0)

    def test_to_dict(self):
        r"""
        Checking utility: to_dict
        """
        self.assertEqual(to_dict({"not_list": 1, "is_list":[2,3,4]}),
                         {'is_list': 4, 'not_list': 1})

    def test_search_box_values_escaped(self):
        r"""
        Checking that request values are HTML-escaped when search boxes render them
        """
        bad = """a"><i>b</i>'"""
        esc = "a&#34;&gt;&lt;i&gt;b&lt;/i&gt;&#39;"
        info = {"t": bad, "h": bad, "start": bad, "count": 50, "search_type": bad, "jump": bad}

        class EscapeTestArray(SearchArray):
            refine_array = browse_array = [[TextBox(name="t", label="T")]]
            jump_example = "1.1"

        rendered = [
            TextBox(name="t", label="T")._input(info),
            HiddenBox(name="h", label="")._input(info),
            EscapeTestArray().hidden_inputs(info),
        ]
        # jump_box looks up the title of its knowl; avoid the database here
        with mock.patch("lmfdb.utils.search_boxes.display_knowl", return_value="Label"):
            rendered.append(EscapeTestArray().jump_box(info))
        for html in rendered:
            self.assertNotIn("<i>", html)
            self.assertIn(esc, html)
        self.assertIn('name="count" value="50"', rendered[2])
        # Ordinary values are unchanged
        for val in ["11.a2,389.a1", "x^3 + 10*x + 17, x", "[2,2]", "1-100", "C2^2"]:
            self.assertIn('value="%s"' % val, TextBox(name="t", label="T")._input({"t": val}))

    def test_splitcoeff(self):
        r"""
        Checking utility: splitcoeff
        """
        self.assertEqual(splitcoeff("1 2"), [[1.0, 2.0]])
        self.assertEqual(splitcoeff("  0  -1.2  \n  3.14  1 "),
                         [[0.0, -1.2], [3.14, 1.0]])

    def test_rational_to_lang(self):
        r"""
        Checking utility: DownloadLanguage.rational_to_lang
        """
        # In Julia, -3/2 is floating point division, so Oscar needs -3//2
        self.assertEqual(SageLanguage().to_lang(QQ(-3) / 2), "-3/2")
        self.assertEqual(OscarLanguage().to_lang(QQ(-3) / 2), "-3//2")
        self.assertEqual(OscarLanguage().to_lang(QQ(3)), "3")

    ################################################################################
    #  display and formatting utilities
    ################################################################################

    def test_comma(self):
        r"""
        Checking utility: comma
        """
        self.assertEqual(comma(123), "$123$")
        self.assertEqual(comma(123456789), "$123{,}456{,}789$")
        self.assertEqual(comma(123, mathmode=False), "123")
        self.assertEqual(comma(123456789, mathmode=False), "123,456,789")

    def test_format_percentage(self):
        r"""
        Checking utility: format_percentage
        """
        self.assertEqual(format_percentage(12,31), '     38.71')
        self.assertEqual(format_percentage(12,37), '     32.43')

    def test_signtocolour(self):
        r"""
        Checking utility: signtocolour
        """
        self.assertEqual(signtocolour(0), 'rgb(63,63,255)')
        self.assertEqual(signtocolour("1+2*I"), 'rgb(197,0,184)')

    def test_rgbtohex(self):
        r"""
        Checking utility: rgbtohex
        """
        self.assertEqual(rgbtohex('rgb(63,255,100)'), '#3fff64')
        self.assertEqual(rgbtohex('rbg(63,63,255)'), '#3f3fff')

    ################################################################################
    #  latex/math rendering utilities
    ################################################################################

    def test_web_latex(self):
        r"""
        Checking utility: web_latex
        """
        x = var('x')
        self.assertEqual(web_latex("test string"), "test string")
        self.assertEqual(web_latex(x**23 + 2*x + 1),
                         '\\( x^{23} + 2 \\, x + 1 \\)')
        self.assertEqual(web_latex(x**23 + 2*x + 1, enclose=False),
                         ' x^{23} + 2 \\, x + 1 ')

    def test_web_latex_ideal_fact(self):
        r"""
        Checking utility: web_latex_ideal_fact
        """
        from sage.all import NumberField
        x = var('x')
        K = NumberField(x**2 - 5, 'a')
        a = K.gen()
        I = K.ideal(2/(5+a)).factor()
        self.assertEqual(web_latex_ideal_fact(I),
                         '\\( \\left(-a\\right)^{-1} \\)')
        self.assertEqual(web_latex_ideal_fact(I, enclose=False),
                         ' \\left(-a\\right)^{-1} ')

    def test_web_latex_split_on(self):
        r"""
        Checking utility: web_latex_split_on
        """
        x = var('x')
        self.assertEqual(web_latex_split_on("test string"), "test string")
        self.assertEqual(web_latex_split_on(x**2 + 1),
                         '\\( x^{2} \\) + \\(  1 \\)')

    def test_web_latex_split_on_pm(self):
        r"""
        Checking utility: web_latex_split_on_pm
        """
        x = var('x')
        f = x**2 + 1
        expected = '\\(x^{2} \\) \\(\\mathstrut +\\mathstrut  1 \\)'
        self.assertEqual(web_latex_split_on_pm(f), expected)

    def test_web_latex_split_on_re(self):
        r"""
        Checking utility: web_latex_split_on_re
        """
        x = var('x')
        f = x**2 + 1
        expected = '\\(x^{2} \\) \\(\\mathstrut+  1 \\)'
        self.assertEqual(web_latex_split_on_re(f), expected)

    def test_list_to_latex_matrix(self):
        r"""
        Checking utility: list_to_latex_matrix
        """
        identity_list = [[1,0], [0,1]]
        identity_rep = '\\left(\\begin{array}{rr}1 & 0\\\\0 & 1\\end{array}\\right)'
        self.assertEqual(list_to_latex_matrix(identity_list), identity_rep)

        # malformed matrices should work
        malformed = [[1,0], [0]]
        malform_rep = '\\left(\\begin{array}{rr}1 & 0\\\\0\\end{array}\\right)'
        self.assertEqual(list_to_latex_matrix(malformed), malform_rep)

    def test_integer_set(self):
        A = IntegerSet([2, 4])
        B = IntegerSet([6, 9])
        C = IntegerSet([-11, 5])
        self.assertEqual(str(A + A), "[4, 8]")
        self.assertEqual(str(A - A), "[-2, 2]")
        self.assertEqual(str(A * A), "[4, 16]")
        self.assertEqual(str(A / A), "[1, 2]")
        self.assertEqual(str(-A), "[-4, -2]")
        self.assertEqual(str(~A), "[1/4, 1/2]")
        self.assertEqual(str(A + B), "[8, 13]")
        self.assertEqual(str(A - B), "[-7, -2]")
        self.assertEqual(str(A * B), "[12, 36]")
        self.assertEqual(str(A / B), "{}")
        self.assertEqual(str(A + C), "[-9, 9]")
        self.assertEqual(str(A - C), "[-3, 15]")
        self.assertEqual(str(A * C), "[-44, 20]")
        self.assertEqual(str(A / C), "[-4, -1] ∪ [1, 4]")
        self.assertEqual(str(B + A), "[8, 13]")
        self.assertEqual(str(B - A), "[2, 7]")
        self.assertEqual(str(B * A), "[12, 36]")
        self.assertEqual(str(B / A), "[2, 4]")
        self.assertEqual(str(B + B), "[12, 18]")
        self.assertEqual(str(B - B), "[-3, 3]")
        self.assertEqual(str(B * B), "[36, 81]")
        self.assertEqual(str(B / B), "{1}")
        self.assertEqual(str(-B), "[-9, -6]")
        self.assertEqual(str(~B), "[1/9, 1/6]")
        self.assertEqual(str(B + C), "[-5, 14]")
        self.assertEqual(str(B - C), "[1, 20]")
        self.assertEqual(str(B * C), "[-99, 45]")
        self.assertEqual(str(B / C), "[-9, -1] ∪ [2, 9]")
        self.assertEqual(str(C + A), "[-9, 9]")
        self.assertEqual(str(C - A), "[-15, 3]")
        self.assertEqual(str(C * A), "[-44, 20]")
        self.assertEqual(str(C / A), "[-5, 2]")
        self.assertEqual(str(C + B), "[-5, 14]")
        self.assertEqual(str(C - B), "[-20, -1]")
        self.assertEqual(str(C * B), "[-99, 45]")
        self.assertEqual(str(C / B), "[-1, 0]")
        self.assertEqual(str(C + C), "[-22, 10]")
        self.assertEqual(str(C - C), "[-16, 16]")
        self.assertEqual(str(C * C), "[-55, 121]")
        self.assertEqual(str(C / C), "[-11, 11]")
        self.assertEqual(str(-C), "[-5, 11]")
        self.assertEqual(str(~C), "(-oo, -1/11] ∪ [1/5, +oo)")
        self.assertEqual(str(abs(C)), "[0, 11]")

        self.assertEqual(str(B.pow_cap(A, 1.5)), "[6, 8]")
        self.assertEqual(str(A.union(B, C)), "[-11, 9]")
        self.assertEqual(str(C.intersection(A * A)), "[4, 5]")
        self.assertEqual(str(C.difference(-A,A)), "[-11, -5] ∪ [-1, 1] ∪ {5}")
        self.assertEqual(A.is_subset(C), True)
        self.assertEqual(B.is_subset(A + A), False)
        self.assertEqual(A <= B, True)
        self.assertEqual(A <= A + A, True)
        self.assertEqual(C <= A + A, False)
        self.assertEqual(A < B, True)
        self.assertEqual(A < A + A, False)
        self.assertEqual(A.bounded(5), True)
        self.assertEqual(A.bounded(4), True)
        self.assertEqual(A.bounded(3), False)
        self.assertEqual(A.bounded(2,4), True)
        self.assertEqual(A.restricted(), True)
        self.assertEqual(IntegerSet(None).restricted(), False)
        self.assertEqual(A.min(), 2)
        self.assertEqual(A.max(), 4)
        self.assertEqual(top(4).min(), -infinity)
        self.assertEqual(top(4).max(), 4)

        self.assertEqual(list(IntegerSet([5, 40]).stickelberger(2, [0])), [(5,), (2,), (2, 3), (13,), (17,), (3, 7), (2, 3), (2, 7), (29,), (3, 11), (37,), (2, 5)])
        self.assertEqual(list(IntegerSet([3, 40]).stickelberger(2, [1])), [(3,), (2,), (7,), (2,), (11,), (3, 5), (19,), (2, 5), (23,), (2, 3), (31,), (5, 7), (3, 13), (2, 5)])
        self.assertEqual(list(IntegerSet([200, 220]).stickelberger(3, [0])), [(2, 5), (3, 67), (2, 3, 17), (5, 41), (2, 13), (11, 19), (2, 53), (3, 71), (2, 3), (7, 31), (2, 5, 11)])

        self.assertEqual(A.is_finite(), True)
        self.assertEqual(IntegerSet(None).is_finite(), False)
        self.assertEqual(top(4).is_finite(), False)
        self.assertEqual(bottom(4).is_finite(), False)

        X = [
            (3, 150000), # 3
            (4, 100000), # 4
            ([5,14], 50000), # 7,8,11
            (15, 1000), # 15
            ([16,19], 15000), # 19
            (20, 1000), # 20
            ([21,23], 3000), # 23
            (24, 1000), # 24
            ([25,34], 5000), # 31
            ([35,40], 1000), # 35,39,40
            ([41,46], 15000), # 43
            ([47, 59], 1000), # 47,51,52,55,56,59
            ([60, 67], 10000), # 67
            ([68, 120], 1000),
            ([121, 159], 100),
            ([160, 163], 5000), # 163
            ([164, 702], 100), # 703 is the first missing
        ]
        self.assertEqual(A.bound_under(X), None)
        self.assertEqual((A + A).bound_under(X), 50000)
        self.assertEqual((A * B).bound_under(X), 1000)

    def test_congruence_set(self):
        # "Multiple of N" searches produce {"$mod": [r, m]} constraints, which used to
        # raise an error in the completeness checker; see
        # https://github.com/LMFDB/lmfdb/issues/6822
        C = Congruence(7, [0])
        self.assertEqual(14 in C, True)
        self.assertEqual(15 in C, False)
        self.assertEqual(-7 in C, True)
        self.assertEqual(Congruence(6, [0, 2, 4]), Congruence(2, [0]))
        self.assertEqual(Congruence(5, [0, 1, 2, 3, 4]).is_trivial(), True)
        self.assertEqual(Congruence(4, [1]).intersection(Congruence(6, [3])), (Congruence(12, [9]), True))
        self.assertEqual(Congruence(4, [0]).intersection(Congruence(4, [2]))[0].is_empty(), True)
        self.assertEqual(Congruence(14, [0]).refines(C), True)
        self.assertEqual(C.refines(Congruence(14, [0])), False)
        self.assertEqual(Congruence(2, [0]).complement(), Congruence(2, [1]))

        # to_rset ignores congruence conditions rather than raising an error
        self.assertEqual(str(to_rset({"$mod": [0, 7]})), "(-oo, +oo)")

        M7 = IntegerSet({"$mod": [0, 7]})
        # An interval is not contained in the multiples of 7...
        self.assertEqual(IntegerSet([1, 500000]).is_subset(M7), False)
        self.assertEqual(IntegerSet([7, 700]).is_subset(M7), False)
        # ...but multiples of 14 are, as are specific multiples of 7
        self.assertEqual(IntegerSet({"$mod": [0, 14], "$lte": 100}).is_subset(M7), True)
        self.assertEqual(IntegerSet({"$in": [7, 14, 21]}).is_subset(M7), True)
        # The set of all multiples of 7 is unbounded
        self.assertEqual(M7.is_subset(top(500000)), False)
        self.assertEqual(M7.is_finite(), False)
        self.assertEqual(7 in M7, True)
        self.assertEqual(8 in M7, False)

        # Interval endpoints are sharpened to satisfy the congruence
        B = IntegerSet({"$mod": [0, 7], "$gte": 1, "$lte": 100})
        self.assertEqual(str(B), "[7, 98] ∩ {n ≡ 0 (mod 7)}")
        self.assertEqual(B.min(), 7)
        self.assertEqual(B.max(), 98)
        self.assertEqual(B.bounded(98), True)
        self.assertEqual(B.is_subset(top(500000)), True)
        self.assertEqual(list(B.intersection(IntegerSet([1, 30]))), [7, 14, 21, 28])
        self.assertEqual(list(IntegerSet({"$mod": [3, 5], "$gte": 0, "$lte": 20})), [3, 8, 13, 18])
        self.assertEqual(list(-IntegerSet({"$mod": [3, 5], "$gte": 0, "$lte": 20})), [-18, -13, -8, -3])

        # Congruences combine via the CRT, and can be complemented
        self.assertEqual(list(IntegerSet({"$and": [{"$mod": [0, 4]}, {"$mod": [0, 6]}], "$gte": 1, "$lte": 100})), [12, 24, 36, 48, 60, 72, 84, 96])
        self.assertEqual(bool(IntegerSet({"$and": [{"$mod": [0, 4]}, {"$mod": [2, 4]}]})), False)
        self.assertEqual(list(IntegerSet({"$not": {"$mod": [0, 2]}, "$gte": 0, "$lte": 10})), [1, 3, 5, 7, 9])

        # Unions keep the congruence when possible
        U = IntegerSet({"$mod": [0, 7], "$gte": 0, "$lte": 20}).union(IntegerSet({"$mod": [0, 7], "$gte": 30, "$lte": 50}))
        self.assertEqual(str(U), "([0, 14] ∪ [35, 49]) ∩ {n ≡ 0 (mod 7)}")
        self.assertEqual(U.exact, True)
        self.assertEqual(B.difference(IntegerSet([0, 50])).min(), 56)
        self.assertEqual(B.difference(IntegerSet([0, 50])).exact, True)

        # A union of branches with different ranges and congruences need not be
        # representable by a single range and congruence.  When the branches have few
        # enough elements they are listed, which makes the union exact; the true set
        # here is {0, 2, 11}, and 1 (which lies in neither branch) is not in it
        mixed = IntegerSet({"$or": [{"$mod": [0, 2], "$gte": 0, "$lte": 2},
                                    {"$mod": [1, 2], "$gte": 10, "$lte": 12}]})
        self.assertEqual(mixed.exact, True)
        self.assertEqual(sorted(mixed), [0, 2, 11])
        self.assertEqual(1 in mixed, False)
        self.assertEqual(IntegerSet(1).is_subset(mixed), False)
        self.assertEqual(IntegerSet(2).is_subset(mixed), True)
        self.assertEqual(1 in IntegerSet([0, 20]).difference(mixed), True)
        self.assertEqual(2 in IntegerSet([0, 20]).difference(mixed), False)

        # Beyond that size the union is a proper superset of the set it describes; the
        # over-approximation is recorded as inexact and must never be treated as exact
        big = IntegerSet({"$or": [{"$mod": [0, 2], "$gte": 0, "$lte": 4000},
                                  {"$mod": [1, 2], "$gte": 10000, "$lte": 14000}]})
        # The true set is the even numbers in [0,4000] together with the odd numbers in
        # [10000,14000], over-approximated by all of [0,4000] ∪ [10000,14000]
        self.assertEqual(big.exact, False)
        self.assertEqual(1 in big, True)
        # 1 lies in neither branch, so containment must not be certified...
        self.assertEqual(IntegerSet(1).is_subset(big), False)
        # ...and even actual members are not certified, since big is not known exactly
        self.assertEqual(IntegerSet(2).is_subset(big), False)
        # Subtracting an inexact set could remove too much, so it is refused:
        # 1 belongs to [0,20000] minus either branch and must survive the difference
        self.assertEqual(1 in IntegerSet([0, 20000]).difference(big), True)
        self.assertEqual(IntegerSet([0, 20000]).difference(big).exact, False)
        # An inexact set may still be used on the left of is_subset, since certifying
        # an over-approximation also certifies the set it contains
        self.assertEqual(big.is_subset(IntegerSet([0, 20000])), True)
        self.assertEqual(big.is_subset(IntegerSet([0, 11])), False)

        # Unions that are exactly representable keep exactness: same range with
        # congruences that combine exactly
        both = IntegerSet({"$or": [{"$mod": [0, 3], "$gte": 0, "$lte": 3000},
                                   {"$mod": [1, 3], "$gte": 0, "$lte": 3000}]})
        self.assertEqual(both.exact, True)
        self.assertEqual(isinstance(both, CongruenceSet), True)
        self.assertEqual(IntegerSet(6).is_subset(both), True)
        self.assertEqual(IntegerSet(2).is_subset(both), False)

        # Operations propagate exactness conservatively; arithmetic drops congruences
        self.assertEqual(M7.exact, True)
        self.assertEqual(IntegerSet([0, 20]).intersection(big).exact, False)
        # An empty over-approximation is exact: the set it describes must be empty
        self.assertEqual(IntegerSet([5000, 9000]).intersection(big).exact, True)
        self.assertEqual(bool(IntegerSet([5000, 9000]).intersection(big)), False)
        self.assertEqual(B.difference(big).exact, False)
        self.assertEqual(1 in NumberSet({"$mod": [0, 2]}), True)
        self.assertEqual(NumberSet({"$mod": [0, 2]}).exact, False)
        self.assertEqual((-B).exact, True)
        self.assertEqual((B + B).exact, False)
        self.assertEqual((IntegerSet([2, 4]) + IntegerSet([1, 2])).exact, True)
        self.assertEqual((IntegerSet([2, 4]) * IntegerSet([2, 4])).exact, False)
        self.assertEqual((IntegerSet(9) * IntegerSet(2)).exact, True)

    def test_congruence_comparison(self):
        # __eq__ follows the rich comparison protocol, returning NotImplemented for
        # unrelated types so that Python can fall back on the reflected operation
        C = Congruence(7, [0])
        self.assertEqual(C.__eq__("not a congruence"), NotImplemented)
        self.assertEqual(C == "not a congruence", False)
        self.assertEqual("not a congruence" == C, False)
        self.assertEqual(C != "not a congruence", True)
        self.assertEqual("not a congruence" != C, True)
        self.assertEqual(C == Congruence(7, [0]), True)
        self.assertEqual(C != Congruence(7, [1]), True)
        self.assertEqual(len({C, Congruence(7, [7])}), 1)

        # Strict and non-strict ordering of sets with a congruence set on either side.
        # Python tries the reflected method of a subclass operand first, so these
        # exercise __gt__/__ge__ delegating to the right operand's __lt__/__le__.
        one = IntegerSet(1)
        evens = IntegerSet({"$mod": [0, 2], "$gte": 2, "$lte": 4})
        self.assertIsInstance(evens, CongruenceSet)
        self.assertEqual(one < evens, True)
        self.assertEqual(evens > one, True)
        self.assertEqual(evens < one, False)
        self.assertEqual(one > evens, False)
        self.assertEqual(one <= evens, True)
        self.assertEqual(evens >= one, True)
        self.assertEqual(IntegerSet(4) < evens, False)
        self.assertEqual(IntegerSet(4) <= evens, False)
        self.assertEqual(IntegerSet(5) > evens, True)
        self.assertEqual(IntegerSet([5, 6]) > IntegerSet([1, 4]), True)
        self.assertEqual(IntegerSet([4, 6]) > IntegerSet([1, 4]), False)

    def test_cmf_filler_keeps_nk2(self):
        # The filler derives Nk2 from the level and weight, but must not discard a
        # constraint on Nk2 given in the query
        from lmfdb import db
        query = {"level": {"$mod": [0, 7]}, "weight": 2, "Nk2": {"$lte": 4000}}
        CMFFiller()(query)
        self.assertEqual(query["Nk2"].is_subset(top(4000)), True)
        self.assertEqual(results_complete("mf_newforms", {"level": {"$mod": [0, 7]}, "weight": 2, "Nk2": {"$lte": 4000}}, db),
                         (True, "newforms with $Nk^2$ at most 4000", None))
        query = {"level": 7, "weight": 2}
        CMFFiller()(query)
        self.assertEqual(str(query["Nk2"]), "{28}")

    def test_null_predicates_not_certified(self):
        # In psycodict queries None is SQL null: {"$ne": None} means IS NOT NULL, which
        # allows any value, so it must not be parsed as the (exact) empty set
        from lmfdb import db
        for value in [{"$ne": None}, {"$not": None}, {"$or": [{"$ne": None}, {"$lte": 5}]},
                      {"$gte": 10**6, "$ne": None}]:
            with self.subTest(value=value):
                S = IntegerSet(value)
                self.assertEqual(S.exact, False)
                self.assertEqual(10**7 in S, True)
                self.assertEqual(10**7 in NumberSet(value), True)
                self.assertEqual(results_complete("ec_curvedata", {"conductor": value}, db)[0], False)
                self.assertEqual(results_complete("mf_newforms", {"Nk2": value}, db)[0], False)
        # The CMF filler must not intersect the derived Nk2 with a null predicate
        for level in [{"$gte": 10**6}, 10**6]:
            for nk2 in [{"$ne": None}, {"$or": [{"$ne": None}, {"$lte": 5}]}]:
                with self.subTest(level=level, nk2=nk2):
                    query = {"level": level, "weight": 2, "Nk2": nk2}
                    CMFFiller()(query)
                    self.assertEqual(bool(query["Nk2"]), True)
                    self.assertEqual(query["Nk2"].is_subset(top(4000)), False)
                    self.assertEqual(results_complete("mf_newforms", {"level": level, "weight": 2, "Nk2": nk2}, db)[0], False)

    def test_real_valued_sets(self):
        # On a real-valued column {"$mod": [0, 1]} selects the integers, so the whole
        # line is only an over-approximation of it, and its negation (the nonintegral
        # values) must not become an exact empty set
        mod1 = NumberSet({"$mod": [0, 1]})
        self.assertEqual(mod1.exact, False)
        predicate = {"$gt": 1000, "$not": {"$mod": [0, 1]}}
        S = NumberSet(predicate)
        self.assertEqual(bool(S), True)
        self.assertEqual(S.exact, False)
        self.assertEqual(1000.5 in S, True)
        ok, _, _ = MaassBound()(None, {"level": 1, "spectral_parameter": predicate})
        self.assertFalse(ok)
        # For integer sets modulus 1 is no condition at all
        self.assertEqual(IntegerSet({"$mod": [0, 1]}).exact, True)
        self.assertEqual(bool(IntegerSet({"$gt": 1000, "$not": {"$mod": [0, 1]}})), False)

        # pow_cap caps a set of reals at a real bound, not at its floor
        rd = NumberSet({"$gte": 3.5})
        self.assertEqual(bool(rd.pow_cap(IntegerSet({"$lte": 15}), 1/2)), True)
        self.assertEqual(bool(rd.pow_cap(IntegerSet({"$lte": 12}), 1/2)), False)
        self.assertEqual(str(NumberSet({"$gte": 34.2}).pow_cap(NumberSet({"$lte": 34.5}), 1)),
                         str(NumberSet([34.2, 34.5])))
        # while an integer set is still capped at the floor
        self.assertEqual(str(IntegerSet({"$gte": 10}).pow_cap(NumberSet({"$lte": 3.5}), 2)), "[10, 12]")
        # so the precheck does not call rd in (34.2, 34.5], grd <= 34.5 incompatible
        # (rd <= grd always, with equality for Galois fields)
        self.assertIsNone(lookup["nf_fields"].precheck(
            {"degree": 5, "rd": {"$gte": 34.2}, "grd": {"$lte": 34.5}}))
        self.assertIsNotNone(lookup["nf_fields"].precheck(
            {"degree": 5, "rd": {"$gte": 34.6}, "grd": {"$lte": 34.5}}))

    def test_congruence_mod_semantics(self):
        # psycodict's query language is {"$mod": [r, m]} with m positive, and it reduces
        # the residue to r % m (nonnegative), so negative values match by their residue
        M7 = IntegerSet({"$mod": [0, 7]})
        self.assertEqual(-7 in M7, True)
        self.assertEqual(-8 in M7, False)
        self.assertEqual(str(IntegerSet({"$mod": [-4, 7]})), str(IntegerSet({"$mod": [3, 7]})))
        self.assertEqual(list(IntegerSet({"$mod": [3, 5], "$gte": -20, "$lte": 0})), [-17, -12, -7, -2])
        self.assertEqual(list(IntegerSet({"$mod": [-2, 5], "$gte": -20, "$lte": 0})), [-17, -12, -7, -2])
        # Moduli outside psycodict's query language are rejected rather than being given
        # a meaning that the database query would not share
        for bad in [[0, 0], [1, -7], [3]]:
            with self.assertRaises(ValueError):
                IntegerSet({"$mod": bad})

    def test_congruence_iteration(self):
        # Iteration steps from each element to the next rather than walking every
        # integer of the ambient interval: with a user-supplied modulus, filtering
        # would make a completeness check run for effectively unbounded time
        C = Congruence(10**12, [0])
        self.assertEqual(list(C.iter_up(1, 3 * 10**12)), [10**12, 2 * 10**12, 3 * 10**12])
        self.assertEqual(list(C.iter_down(-1, -3 * 10**12)), [-10**12, -2 * 10**12, -3 * 10**12])

        S = IntegerSet({"$mod": [0, 10**12], "$gte": 0, "$lte": 10**12})
        it = iter(S)
        self.assertEqual(next(it), 0)
        self.assertEqual(next(it), 10**12)
        with self.assertRaises(StopIteration):
            next(it)
        self.assertEqual(S.cardinality(), 2)

        # A nonzero residue, and a negative bounded interval
        self.assertEqual(list(IntegerSet({"$mod": [5, 10**12], "$gte": 0, "$lte": 3 * 10**12})),
                         [5, 10**12 + 5, 2 * 10**12 + 5])
        self.assertEqual(list(IntegerSet({"$mod": [5, 10**12], "$gte": -2 * 10**12, "$lte": 0})),
                         [-2 * 10**12 + 5, -10**12 + 5])

        # Several residues: sorted order, no duplicates
        many = IntegerSet({"$or": [{"$mod": [1, 10**12]}, {"$mod": [7, 10**12]}, {"$mod": [1, 3 * 10**12]}],
                           "$gte": 0, "$lte": 2 * 10**12})
        vals = list(many)
        self.assertEqual(vals, sorted(vals))
        self.assertEqual(len(vals), len(set(vals)))
        self.assertEqual(vals, [1, 7, 10**12 + 1, 10**12 + 7])

        # One-sided unbounded iteration, increasing when bounded below and decreasing
        # when bounded above, and a fair enumeration when unbounded in both directions
        up = IntegerSet({"$mod": [5, 10**12], "$gte": 0})
        self.assertEqual([n for _, n in zip(range(3), up)], [5, 10**12 + 5, 2 * 10**12 + 5])
        down = IntegerSet({"$mod": [5, 10**12], "$lte": 0})
        self.assertEqual([n for _, n in zip(range(3), down)], [-10**12 + 5, -2 * 10**12 + 5, -3 * 10**12 + 5])
        whole = IntegerSet({"$mod": [5, 10**12]})
        self.assertEqual([n for _, n in zip(range(4), whole)],
                         [5, -10**12 + 5, 10**12 + 5, -2 * 10**12 + 5])

        # Structural check that no filtering happens: producing an element never tests
        # an ambient integer for membership in the congruence
        tested = []
        original = Congruence.__contains__

        def counting_contains(self, n):
            tested.append(n)
            return original(self, n)
        Congruence.__contains__ = counting_contains
        try:
            self.assertEqual(list(IntegerSet({"$mod": [0, 10**9], "$gte": 0, "$lte": 10**10})),
                             [i * 10**9 for i in range(11)])
        finally:
            Congruence.__contains__ = original
        self.assertEqual(tested, [])

    def test_congruence_checker_guards(self):
        # A completeness checker may always decline to certify, but must never tie up a
        # request enumerating a set that the query made huge
        self.assertEqual(Smooth(10)(None, [{"$in": [8, 9]}]), True)
        self.assertEqual(Smooth(10)(None, [{"$in": [8, 11]}]), False)
        # Unbounded, so smoothness cannot be checked element by element
        self.assertEqual(Smooth(10)(None, [{"$mod": [0, 2**40]}]), False)
        self.assertEqual(Smooth(10)(None, [{"$mod": [0, 2**40], "$gte": 0}]), False)
        # Finite but enormous
        self.assertEqual(Smooth(10)(None, [[1, 10**12]]), False)
        # Sparse and finite: only two elements, however wide the interval
        self.assertEqual(PrimeBound(10**13)(None, [{"$mod": [3, 10**12], "$gte": 0, "$lte": 10**12}]), True)
        self.assertEqual(PrimeBound(10**13)(None, [{"$mod": [4, 10**12], "$gte": 0, "$lte": 10**12}]), False)
        self.assertEqual(PrimeBound(10**13)(None, [[1, 10**12]]), False)

    def test_congruence_small_domain(self):
        # Compare the represented set with a naive evaluation of the query on a small
        # domain: the representation must always contain the true set, with equality
        # whenever it claims to be exact, and no operation may certify a false claim
        domain = list(range(-20, 21))

        def naive(query):
            """The set of integers in the domain satisfying the query"""
            def matches(n, q):
                if q is None:
                    return True
                if isinstance(q, dict):
                    for k, v in q.items():
                        if k == "$or":
                            ok = any(matches(n, D) for D in v)
                        elif k == "$and":
                            ok = all(matches(n, D) for D in v)
                        elif k in ["$not", "$ne"]:
                            ok = not matches(n, v)
                        elif k == "$lte":
                            ok = n <= v
                        elif k == "$lt":
                            ok = n < v
                        elif k == "$gte":
                            ok = n >= v
                        elif k == "$gt":
                            ok = n > v
                        elif k == "$in":
                            ok = n in v
                        elif k == "$nin":
                            ok = n not in v
                        elif k == "$mod":
                            ok = n % v[1] == v[0] % v[1]
                        else:
                            raise ValueError(k)
                        if not ok:
                            return False
                    return True
                if isinstance(q, list) and len(q) == 2:
                    return q[0] <= n <= q[1]
                if isinstance(q, set):
                    return n in q
                return n == q
            return {n for n in domain if matches(n, query)}

        def members(S):
            return {n for n in domain if n in S}

        queries = [{"$mod": [r, m]} for m in [2, 3, 4] for r in range(m)]
        queries += [{"$mod": [0, 6], "$gte": -12, "$lte": 12},
                    {"$gte": -7, "$lte": 9},
                    {"$gt": 0, "$lt": 5},
                    {"$in": [-6, 0, 5, 12]},
                    {"$nin": [0, 1, 2]},
                    {"$mod": [1, 2], "$in": [-3, 0, 4, 7]},
                    {"$not": {"$mod": [2, 5]}},
                    {"$lte": 3}]
        for q in queries:
            S = IntegerSet(q)
            self.assertTrue(naive(q) <= members(S), q)
            if S.exact:
                self.assertEqual(naive(q), members(S), q)
        for q1 in queries:
            A, N1 = IntegerSet(q1), naive(q1)
            for q2 in queries:
                B, N2 = IntegerSet(q2), naive(q2)
                for op, expected in [("union", N1 | N2),
                                     ("intersection", N1 & N2),
                                     ("difference", N1 - N2)]:
                    C = getattr(A, op)(B)
                    self.assertTrue(expected <= members(C), (op, q1, q2))
                    if C.exact:
                        self.assertEqual(expected, members(C), (op, q1, q2))
                # A certified containment must actually hold
                if A.is_subset(B):
                    self.assertTrue(N1 <= N2, (q1, q2))
            # $or and $not are parsed with the same operations
            for D, expected in [(IntegerSet({"$or": [q1, q1]}), N1),
                                (IntegerSet({"$not": q1}), set(domain) - N1)]:
                self.assertTrue(expected <= members(D), q1)
                if D.exact:
                    self.assertEqual(expected, members(D), q1)
            self.assertTrue(N1 <= members(A.complement().complement()))

    def test_complete(self):
        from lmfdb import db
        for tup in [
                ("lfunc_search", {"rational": True, "degree": 1, "conductor": {"$lte": 100}}, 'L-functions with degree 1 and conductor at most 2800'),
                ("maass_rigor", {"level": 3, "spectral_parameter": {"$lte": 21}}, 'Maass forms with level 3 and spectral parameter at most 24.9526'),
                ("mf_newforms", {'level': {'$gte': 4, '$lte': 12}, 'weight': {'$gte': 3, '$lte': 6}}, "newforms with $Nk^2$ at most 4000"),
                ("mf_newforms", {'level': {'$gte': 24, '$lte': 100}, 'weight': {'$gte': 10, '$lte': 16}, 'char_orbit_index': 1}, "newforms with trivial character and $Nk^2$ at most 40000"),
                ("mf_newforms", {'level': {'$gte': 12, '$lte': 20}, 'weight': {'$gte': 20, '$lte': 40}}, "newforms with level $N$ at most 24 and $Nk^2$ at most 40000"),
                ("mf_newforms", {'level': {'$gte': 4, '$lte': 8}, 'weight': {'$gte': 60, '$lte': 100}}, "newforms with level $N$ at most 10 and $Nk^2$ at most 100000"),
                ("mf_newforms", {'level': {'$gte': 96, '$lte': 100}, 'weight': {'$gte': 8, '$lte': 12}}, "newforms with level at most 100 and weight at most 12"),
                ("mf_newforms", {'level': {'$gte': 37000, '$lte': 49000}, 'weight': 2, 'prim_orbit_index': 1}, "newforms with trivial character, weight 2, and level at most 50000"),
                ("mf_newforms", {'level': 900001, 'weight': 2, 'char_order': 1}, "newforms with trivial character, weight 2 and prime level at most a million"),
                ("hmf_forms", {'deg': 4, 'disc': {'$gte': 1, '$lte': 1200}, 'level_norm': {'$gte': 1, '$lte': 40}}, "Hilbert modular forms over 4.4.725.1, 4.4.1125.1 of level norm at most 991"),
                ("hmf_forms", {'field_label': '3.3.1929.1', 'level_norm': {'$gte': 1, '$lte': 50}}, "Hilbert modular forms over 3.3.1929.1 of level norm at most 53"),
                ("bmf_forms", {'field_disc': {'$gte': -12, '$lte': -3}, 'level_norm': {'$gte': 1, '$lte': 40000}}, "Bianchi modular forms with level norm at most 50000 over imaginary quadratic fields with absolute discriminant in [3, 12]"),
                ("ec_nfcurves", {'field_label': '3.3.1929.1', 'conductor_norm': {'$gte': 1, '$lte': 50}}, "elliptic curves with conductor norm at most 2059 over totally real cubic fields with discriminant 1957"),
                ("nf_fields", {'disc_abs': {'$gte': 1, '$lte': 10000}}, "number fields with absolute discriminant at most 1656109"),
                ("nf_fields", {'degree': 3, 'r2': 0, 'disc_abs': {'$gte': 1, '$lte': 2000000}}, "number fields with degree 3, signature [3,0], absolute discriminant at most 3375000"),
                ("nf_fields", {'degree': 1}, "number fields with degree 1"),
                ("nf_fields", {'degree': 14, 'r2': 1, 'disc_sign': 1}, "number fields with incompatible conditions: signature and discriminant"),
                ("nf_fields", {'degree': 2, 'r2': 1, 'class_number': 17}, "number fields with signature [0,1], class number at most 100 (except 98)"),
                ("nf_fields", {'degree': 2, 'r2': 1, 'class_group': [2, 2, 2, 2, 2, 2, 2]}, "number fields with signature [0,1], class group of exponent 2", "depends on GRH"),
                ("nf_fields", {'degree': 5, 'rd': {'$gte': 40, '$lte': 60}, 'grd': {'$gte': 20, '$lte': 30}}, "number fields with incompatible conditions: root discriminant and Galois root discriminant"),
                ("nf_fields", {'degree': 2, 'rd': {'$gte': 30, '$lte': 40}, 'disc_abs': {'$gte': 10000, '$lte': 20000}}, "number fields with absolute discriminant at most 1656109"),
                ("nf_fields", {'degree': 6, 'r2': 0, 'galois_label': '6T11', 'disc_abs': {'$gte': 1200000000, '$lte': 1800000000}}, "number fields with degree 6, signature [6,0], Galois group 6T11, absolute discriminant at most 1838265625"),
                ("nf_fields", {'degree': 9, 'r2': 0, 'gal_is_abelian': True, 'disc_abs': {'$gte': 1, '$lte': 1900000000000000}}, "number fields with degree 9, signature [9,0], Galois group 9T(1,2,6,7,17), absolute discriminant at most 1953125000000000"),
                ("nf_fields", {'degree': 6, 'disc_abs': 489631389843456}, "number fields with degree 6, unramified outside {2,3,7}"),
                ("nf_fields", {'degree': 5, 'disc_abs': 4130513738895632747}, "number fields with degree 5, unramified outside {107,131}"),
                ("nf_fields", {'degree': 5, 'disc_abs': 38602932139211521}, "number fields with degree 5, unramified outside {107,131}"),
                ("nf_fields", {'degree': 7, 'galois_label': '7T1', 'disc_abs': 446132784330195495457232}, "number fields with degree 7, Galois group 7T1, unramified outside {2,7,11,17,37,41}"),
                ("nf_fields", {'degree': 5, 'galois_label': '5T4', 'disc_abs': 920627786839041}, "number fields with degree 5, Galois group 5T(1,2,4), unramified outside {3,1201}"),
                ("nf_fields", {'degree': 5, 'galois_label': '5T4', 'gal_is_abelian': True, 'disc_abs': 920627786839041}, "number fields with incompatible conditions: Galois group"),
                ("nf_fields", {'degree': 5, 'galois_label': '5T4', 'disc_rad': 1254}, "number fields with degree 5, Galois group 5T(1,2,4), unramified outside {2,3,11,19}"),
                ("nf_fields", {'degree': 5, 'num_ram': 1, 'ramps': {'$containedin': [2, 3, 5, 7, 11, 13]}}, "number fields with degree 5, unramified outside {2,3,5,7,11,13}, at most 1 ramified prime"),
                ("nf_fields", {'degree': 5, 'num_ram': 1, 'maxp': {'$gte': 5, '$lte': 23}}, "number fields with degree 5, unramified outside {2,3,5,7,11,13,17,19,23}, at most 1 ramified prime"),
                ("nf_fields", {'degree': 8, 'galois_label': '8T25', 'num_ram': 1, 'ramps': {'$containedin': [2, 3, 5, 7, 11, 13]}}, "number fields with degree 8, Galois group 8T25, unramified outside {2,3,5,7,11,13}, at most 1 ramified prime"),
                # Temporarily disabled: re-enable once the degree 8 Galois root discriminant bounds in NFBound._grd are restored.
                #("nf_fields", {'degree': 8, 'galois_label': '8T25', 'rd': {'$gte': 1, '$lte': 100}}, "number fields with degree 8, Galois group 8T(25,36), Galois root discriminant at most 200"),
                ("nf_fields", {'degree': 2, 'r2': 0, 'regulator': {'$gte': 0, '$lte': 7}}, "number fields with degree 2, signature [2,0], regulator less than 7.25"),
                ("nf_fields", {'degree': 2, 'r2': 1, 'regulator': {'$gte': 0, '$lte': 0.999}}, "number fields with degree 2, signature [0,1], regulator less than 1.00"),
                # Temporarily disabled: we should re-enable once the regulator completeness check correctly converts the regulator R into a discriminant bound.
                #("nf_fields", {'degree': 4, 'r2': 1, 'regulator': {'$gte': 0, '$lte': 0.5}}, "number fields with degree 4, signature [2,1], regulator less than 0.51"),
                #("nf_fields", {'degree': 7, 'r2': 1, 'regulator': {'$gte': 0, '$lte': 6}}, "number fields with degree 7, signature [5,1], regulator less than 6.10"),
                ("artin_reps", {'GaloisLabel': '6T6', 'Conductor': {'$gte': 1, '$lte': 20000}}, "Artin representations with group 6T6, and conductor at most 22497"),
                ("gps_groups", {'order': {'$gte': 300, '$lte': 500}}, "groups of order at most 2000 except orders larger than 500 that are multiples of 128"),
                ("gps_groups", {'perfect': True, 'order': {'$gte': 20000, '$lte': 40000}}, "perfect groups of order at most 50000"),
                ("gps_groups", {'simple': True, 'abelian': False, 'order': {'$gte': 1, '$lte': 10000000}}, "nonabelian simple groups of order less than 10162031880"),
                ("gps_groups", {'transitive_degree': {'$gte': 16, '$lte': 24}}, "groups with minimal transitive degree at most 47 (except 32)"),
                ("gps_groups", {'transitive_degree': 32, 'order': {'$gte': 40000000000, '$lte': 100000000000}}, "groups with minimal transitive degree 32 and order at least 40 billion"),
                ("gps_groups", {'permutation_degree': {'$gte': 10, '$lte': 14}}, "groups with minimal permutation degree at most 15"),
                ("gps_groups", {'linQ_dim': 5}, r"groups with linear $\Q$-degree at most 6"),
                ("ec_curvedata", {'conductor': {'$gte': 300, '$lte': 3000}}, "elliptic curves with conductor at most 500000"),
                ("ec_curvedata", {'conductor': {'$mod': [0, 7], '$lte': 400000}}, "elliptic curves with conductor at most 500000"),
                # Branches with different ranges and congruences over-approximate (the
                # union is inexact), which is still safe on the left of a bound check
                ("ec_curvedata", {'conductor': {'$or': [{'$mod': [0, 7], '$lte': 100000}, {'$mod': [0, 11], '$gte': 200000, '$lte': 300000}]}}, "elliptic curves with conductor at most 500000"),
                ("mf_newforms", {'level': {'$mod': [0, 4], '$lte': 20}, 'weight': {'$gte': 2, '$lte': 10}}, "newforms with $Nk^2$ at most 4000"),
                ("nf_fields", {'degree': 2, 'disc_abs': {'$mod': [0, 7], '$gte': 1, '$lte': 1000000}}, "number fields with absolute discriminant at most 1656109"),
                ("ec_curvedata", {'conductor': 1000003}, "elliptic curves with prime conductor at most 300 million"),
                ("ec_curvedata", {'conductor': 76204800}, "elliptic curves with 7-smooth conductor"),
                ("ec_curvedata", {'absD': {'$gte': 50000, '$lte': 100000}}, "elliptic curves with minimal discriminant at most 500000"),
                ("ec_curvedata", {'bad_primes': {'$containedin': [2, 3, 5, 7]}}, "elliptic curves with good reduction away from {2,3,5,7}"),
                ("ec_curvedata", {'bad_primes': {'$containedin': [23, 29]}}, "elliptic curves whose maximum possible conductor (determined by bad primes) is at most 500000"),
                ("g2c_curves", {'cond': {'$gte': 1, '$lte': 120}}, "genus 2 curves with conductor at most 120 (as there are none)", "depends on the paramodular conjecture"),
                ("hgcwa_passports", {'genus': 3}, "groups acting as automorphisms of curves of genus 2, 3 or 4"),
                ("hgcwa_passports", {'genus': 11, 'g0': 0}, "groups G acting as automorphisms of curves X with the genus of X at most 15 and the genus of X/G equal to 0"),
                ("av_fq_isog", {'g': 1, 'q': 729}, "isogeny classes of elliptic curves over fields of cardinality less than 500 or 512, 625, 729, 1024"),
                ("av_fq_isog", {'g': {'$gte': 2, '$lte': 4}, 'q': {'$gte': 2, '$lte': 4}}, "isogeny classes of abelian varieties of dimension at most 4 over fields of cardinality at most 5"),
                ("av_fq_isog", {'q': 3, 'p_rank': 2, 'p_rank_deficit': 2}, "isogeny classes of abelian varieties of dimension at most 4 over fields of cardinality at most 5"),
                ("belyi_galmaps", {'deg': {'$gte': 2, '$lte': 4}}, "Belyi maps of degree at most 6"),
                ("lf_fields", {'p': 2, 'n': 16}, "p-adic fields of degree at most 23 and residue characteristic at most 199"),
                ("lf_fields", {'p': 3, 'e': 9, 'f': 2}, "p-adic fields of degree at most 23 and residue characteristic at most 199"),
                ("lf_families", {'p': 2, 'e': 4, 'f0': {'$gte': 1, '$lte': 2}, 'e0': 2, 'f': 2}, "families of p-adic extensions with absolute degree at most 47, base degree at most 15 and residue characteristic at most 199"),
                ("char_dirichlet", {'modulus': {'$gte': 40, '$lte': 100}}, "Dirichlet characters with modulus at most a million"),
                ("hgm_families", {'degree': {'$gte': 4, '$lte': 6}}, "hypergeometric families with degree at most 7"),
                ("gps_transitive", {'n': 18, 'solv': 1}, "transitive groups of degree at most 47 (except 32)"),
                ("gps_transitive", {'n': 32, 'order': 384}, "transitive groups of degree 32 and order at most 511"),
                ("gps_transitive", {'n': 32, 'order': {'$gte': 40000000000, '$lte': 100000000000}}, "transitive groups of degree at most 47 and order at least 40 billion"),
                ("gps_st", {'rational': True, 'weight': 1, 'degree': {'$gte': 3, '$lte': 5}}, "rational Sato-Tate groups of weight at most 1 and degree at most 6"),
                ("gps_st", {'rational': True, 'weight': 0, 'degree': 1}, "rational Sato-Tate groups of weight 0 and degree 1"),
                ("gps_st", {'weight': 0, 'degree': 1, 'components': {'$gte': 40, '$lte': 50}}, "Sato-Tate groups of weight 0, degree 1 and at most 10000 components"),
        ]:
            if len(tup) == 3:
                tbl, query, reason = tup
                caveat = None
            else:
                tbl, query, reason, caveat = tup
            self.assertEqual(results_complete(tbl, query, db), (True, reason, caveat))

        # The search maxp=2,5-23 parses to a top-level $or, giving a reason built from
        # several clauses; since these are collected in a set we only check for inclusion.
        complete, reason, caveat = results_complete(
            "nf_fields",
            {'degree': 5, 'num_ram': 1, '$or': [{'maxp': 2}, {'maxp': {'$gte': 5, '$lte': 23}}]},
            db)
        self.assertTrue(complete)
        self.assertIn("at most 1 ramified prime", reason)
        self.assertIsNone(caveat)

        for tbl, query in [
                ("maass_rigor", {"level": {"$gte":2, "$lte": 5}, "spectral_parameter": {"$lte": 21}}),
                ("mf_newforms", {'level': {'$gte': 100, '$lte': 200}, 'weight': {'$gte': 20, '$lte': 30}}),
                ("hmf_forms", {'deg': 7, 'disc': {'$gte': 1, '$lte': 1200}, 'level_norm': {'$gte': 1, '$lte': 40}}),
                ("bmf_forms", {'field_disc': {'$gte': -120, '$lte': -3}, 'level_norm': {'$gte': 1, '$lte': 4000}}),
                ("ec_nfcurves", {'field_label': '7.7.20134393.1', 'conductor_norm': {'$gte': 1, '$lte': 50}}),
                ("nf_fields", {'degree': 6, 'disc_abs': {'$gte': 1, '$lte': 20000000}}),
                ("nf_fields", {'degree': 5, 'ramps': {'$containedin': [2, 3, 5, 7, 11, 13]}}),
                ("nf_fields", {'degree': 8, 'galois_label': '8T25', 'ramps': {'$containedin': [2, 3, 5, 7, 11, 13]}}),
                ("nf_fields", {'degree': 2, 'r2': 1, 'regulator': 1}),
                ("nf_fields", {'degree': 4, 'r2': 2, 'regulator': {'$gte': 0.962, '$lte': 0.963}}),   # Infinitely many degree 4 CM fields with regulator 0.962423650119
                ("nf_fields", {'degree': 6, 'r2': 3, 'regulator': {'$gte': 2.101, '$lte': 2.102}}),   # Infinitely many degree 6 CM fields with regulator 2.10181872849
                ("artin_reps", {'GaloisLabel': '8T34', 'Conductor': {'$gte': 1, '$lte': 200}}),
                ("gps_groups", {'order': {'$gte': 300, '$lte': 600}}),
                ("ec_curvedata", {'rank': 6}),
                ("ec_curvedata", {'conductor': 1000000007}),   # prime, but past the 300 million prime conductor bound
                ("ec_curvedata", {'conductor': {'$in': [1000003, 1000000007]}}),   # all prime, but not all within the bound
                # "Multiple of" searches used to raise an error rather than returning False (issue #6822)
                ("ec_curvedata", {'conductor': {'$mod': [0, 7]}}),
                ("mf_newforms", {'level': {'$mod': [0, 23]}, 'weight': 1}),
                # Mixed-congruence branches with one branch outside the bound
                ("ec_curvedata", {'conductor': {'$or': [{'$mod': [0, 7], '$lte': 100000}, {'$mod': [0, 11], '$gte': 200000}]}}),
                # Enumerating the discriminants of an unbounded congruence set would not
                # terminate: every multiple of 10**6 is skipped by Stickelberger's
                # condition at 4, so no candidate ever reaches clear_S to end the loop
                ("nf_fields", {'degree': 2, 'disc_abs': {'$mod': [0, 1000000], '$gte': 1}}),
                ("hgcwa_passports", {'genus': 6}),
                ("av_fq_isog", {'g': 6, 'q': 3}),
                ("belyi_galmaps", {'deg': 8}),
                ("lf_fields", {'p': 2, 'n': 24}),
                ("lf_families", {'p': 2, 'e': 4, 'f0': {'$gte': 1, '$lte': 4}, 'e0': 2, 'f': 2}),
                ("char_dirichlet", {'modulus': {'$gte': 400000, '$lte': 3000000}}),
                ("hgm_families", {'degree': 8}),
                ("gps_transitive", {'n': 32, 'solv': 1}),
                ("gps_st", {'rational': True, 'weight': 1, 'degree': 8}),
        ]:
            self.assertEqual(results_complete(tbl, query, db)[0], False)

    def test_complete_intrinsic_contradiction_avoids_db(self):
        # An intrinsically impossible query (the root discriminant of a number field
        # never exceeds its Galois root discriminant) must be decided by the precheck,
        # before the completeness machinery issues any database query; under CI's
        # statement timeout the preliminary null-data probe for this query was
        # canceled before the mathematical contradiction check ran.  The fake db
        # raises on any table access; results_complete downgrades such a failure to
        # "completeness unknown", so the equality assertion detects a regression and
        # the accessed flag makes the intent explicit.
        class NoDatabaseAccess:
            accessed = False

            def __getitem__(self, table):
                self.accessed = True
                raise AssertionError(
                    f"precheck unexpectedly accessed database table {table}"
                )

        fake_db = NoDatabaseAccess()
        query = {
            "degree": 5,
            "rd": {"$gte": 40, "$lte": 60},
            "grd": {"$gte": 20, "$lte": 30},
        }
        expected = (
            True,
            "number fields with incompatible conditions: "
            "root discriminant and Galois root discriminant",
            None,
        )

        self.assertEqual(results_complete("nf_fields", query, fake_db), expected)
        self.assertFalse(fake_db.accessed)

    def test_complete_precheck_does_not_claim_compatible_rd_grd(self):
        # Compatible rd/grd ranges are not decided by the precheck: they must
        # continue through the normal null-data and completeness machinery.
        query = {
            "degree": 5,
            "rd": {"$gte": 20, "$lte": 30},
            "grd": {"$gte": 40, "$lte": 60},
        }
        self.assertIsNone(lookup["nf_fields"].precheck(query))
        # Same for a query with no grd constraint at all.
        self.assertIsNone(lookup["nf_fields"].precheck({"degree": 5, "rd": {"$gte": 40, "$lte": 60}}))

    def test_complete_precheck_declines_null_predicates(self):
        # In psycodict queries None carries SQL-null semantics ({"$ne": None} means
        # IS NOT NULL), which the numeric model misreads as an empty range; the
        # precheck must decline such constraints rather than report a nonempty
        # search as intrinsically impossible.
        for query in [
                {"grd": {"$ne": None}},
                {"grd": {"$not": None}},
                {"rd": {"$gte": 40}, "grd": {"$or": [{"$ne": None}, {"$lte": 30}]}},
                {"rd": None, "grd": {"$lte": 30}},
        ]:
            with self.subTest(query=query):
                self.assertIsNone(lookup["nf_fields"].precheck(query))
