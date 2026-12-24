# -*- coding: utf-8 -*-
# See templates/newform.html for how functions are called
from collections import defaultdict
from ast import literal_eval
import bisect
import re

from flask import request, url_for
from functools import reduce
from lmfdb.characters.TinyConrey import ConreyCharacter
from sage.all import (prime_range, latex, QQ, PolynomialRing, prime_pi, gcd,
                      CDF, ZZ, CBF, cached_method, vector, lcm, RR, lazy_attribute, Matrix, NumberField, pari)
from sage.databases.cremona import cremona_letter_code, class_to_int

from lmfdb import db
from lmfdb.utils import (
    coeff_to_power_series,
    display_float, display_complex, round_CBF_to_half_int, polyquo_knowl,
    display_knowl, factor_base_factorization_latex,
    integer_options, names_and_urls, web_latex_factored_integer, prop_int_pretty,
    integer_squarefree_part,
    raw_typeset_poly, raw_typeset_poly_factor, raw_typeset
)
from lmfdb.utils.web_display import compress_polynomial, compress_multipolynomial, compress_int
from lmfdb.number_fields.web_number_field import nf_display_knowl
from lmfdb.number_fields.number_field import field_pretty
from lmfdb.groups.abstract.main import abstract_group_display_knowl
from lmfdb.sato_tate_groups.main import st_display_knowl
from .web_space import convert_spacelabel_from_conrey, get_bread, cyc_display, family_char_to_str, common_latex

HAS_TWISTS = 'smf_twists_nf' in db.tablenames


def smf_newform_url(label):
    # 2.K.160.4.0.a.i -> /ModularForm/GSp/Q/2/K/160/4.0/a/i/
    parts = label.split('.')
    return '/ModularForm/GSp/Q/' + '/'.join(parts[:3] + ['.'.join(parts[3:5])] + parts[5:]) + '/'

LABEL_RE = re.compile(r"^[0-9]+\.[A-Z]+\.[0-9]+(\.[0-9]+)+\.[a-z]+\.[a-z]+$")
EMB_LABEL_RE = re.compile(r"^[0-9]+\.[A-Z]+\.[0-9]+(\.[0-9]+)+\.[a-z]+\.[a-z]+\.[0-9]+\.[0-9]+$")
INTEGER_RANGE_RE = re.compile(r"^([0-9]+)-([0-9]+)$")

AUTOMORPHIC_TYPE = {'F' : 'Siegel-Eisenstein',
                    'Q' : 'Klingen-Eisenstein',
                    'Y' : 'Yoshida Lift',
                    'P' : 'Saito-Kurokawa Lift',
                    'G' : 'General type'
                    }

def raw_typeset_ev(coeffs,
                   compress_threshold=100,
                   coeff_compress_threshold=30,
                   var=r"\beta",
                   final_rawvar='b',
                   superscript=False,
                   **kwargs):

    rawvar = var.lstrip("\\")
    R = PolynomialRing(ZZ, rawvar)

    if (coeffs == r"NULL"):
        raw = "?"
        tset = "?"
    else:
        poly = R(coeffs)
        raw = str(poly)      
        tset = compress_polynomial(
            poly,
            coeff_compress_threshold,
            decreasing=True)
        
    if not superscript:
        raw = raw.replace('^', '').replace(rawvar + " ", rawvar + "1 ")
        tset = tset.replace('^', '_').replace(var + " ", var + "_1 ")
        # in case the last replace doesn't trigger because is at the end
        if raw.endswith(rawvar):
            raw += "1"
            if tset.endswith(var):
                tset += "_1"

    raw = raw.lstrip(" ")
    # use final_rawvar
    raw = raw.replace(rawvar, final_rawvar)

    return raw_typeset(raw, rf'\( {tset} \)', compressed=r'\cdots' in tset, **kwargs)

def raw_typeset_lfunc(coeffs_list,
                      compress_threshold=100,
                      coeff_compress_threshold=30,
                      var=r"\beta",
                      final_rawvar='b',
                      superscript=False,
                      **kwargs):
    plus = r" + "
    minus = r" - "

    rawvar = var.lstrip("\\")
    R = PolynomialRing(ZZ, rawvar)

    def rawtset_coeff(i, coeffs):
        rawq = " * " + str(i) + "^{-s}" if i > 1 else " "
        tsetq = " \\cdot {{"  + str(i) +  "}}^{{-s}}" if i > 1 else " "
        # an unknown coefficient: 'NULL' (smf_hecke_nf.an) or None (a NULL entry of smf_newforms.traces,
        # which the trace form passes as [None]); R([None]) would be 0 and drop the term
        if coeffs == 'NULL' or coeffs is None or (isinstance(coeffs, (list, tuple)) and None in coeffs):
            raw = " ? " + rawq
            tset = " ? " + tsetq
            if i > 1:
                return plus + raw, plus + tset
            else:
                return rawq, tsetq
        poly = R(coeffs)
        if poly == 0:
            return "", ""
        raw = str(poly)
        if poly in [1, -1]:
            rawq = "{" + str(i) + "}^{-s}" if i > 1 else "1"
            tsetq = "{{" + str(i) + "}}^{{-s}}" if i > 1 else "1"
            if poly == -1:
                return minus + rawq, minus + tsetq
            elif i > 1:
                return plus + rawq, plus + tsetq
            else:
                return rawq, tsetq
        else:
            tset = compress_polynomial(
                poly,
                coeff_compress_threshold,
                decreasing=True)
        if not superscript:
            raw = raw.replace('^', '').replace(rawvar + " ", rawvar + "1 ")
            tset = tset.replace('^', '_').replace(var + " ", var + "_1 ")
            # in case the last replace doesn't trigger because is at the end
            if raw.endswith(rawvar):
                raw += "1"
            if tset.endswith(var):
                tset += "_1"
        if poly.number_of_terms() == 1:
            if i > 1:
                if raw.startswith('-'):
                    raw = minus + raw[1:]
                else:
                    raw = plus + raw
                    tset = plus + tset
        else:
            tset = f"({tset})"
            raw = f"({raw})"
            if i > 1:
                raw = plus + raw
                tset = plus + tset
        raw += rawq
        tset += tsetq
        return raw, tset

    tset = ''
    raw = ''
    add_to_tset = True
    lastt = None
    for i, coeffs in enumerate(coeffs_list):
        r, t = rawtset_coeff(i, coeffs)
        if t:
            lastt = t
        raw += r
        if add_to_tset:
            tset += t
        if add_to_tset and "cdots" in tset:
            add_to_tset = False
            lastt = None
        else:
            if lastt and not add_to_tset:
                tset += r"+ \cdots "
                tset += lastt

    tset += rf'+O({{{len(coeffs_list)}}}^' + '{-s})'
    raw = raw.lstrip(" ")
    # use final_rawvar
    raw = raw.replace(rawvar, final_rawvar)

    return raw_typeset(raw, rf'\( {tset} \)', compressed=r'\cdots' in tset, **kwargs)

def raw_typeset_qexp(coeffs_dict,
                     compress_threshold=100,
                     coeff_compress_threshold=30,
                     var=r"\beta",
                     final_rawvar='b',
                     superscript=False,
                     **kwargs):

    plus = r" + "
    minus = r" - "

    rawvar = var.lstrip("\\")
    R = PolynomialRing(ZZ, rawvar)


    def rawtset_coeff(exps, coeffs, first):
        poly = R(coeffs)
        if poly == 0:
            return "", ""
        if (exps[2] not in [0,1]):
            rawq = f" * q_{{12}}^{exps[2]}"
            tsetq = f" q_{{{{12}}}}^{{{exps[2]}}}"
        elif (exps[2] == 1):
            rawq = " * q_{12}"
            tsetq = " q_{{12}}"
        else:
            rawq = " * "
            tsetq = " "

        if (exps[0] > 1):
            rawq += f"q_{1}^{exps[0]}"
            tsetq += f"q_{{{1}}}^{{{exps[0]}}}"
        elif (exps[0] == 1):
            rawq += f"q_{1}"
            tsetq += f"q_{{{1}}}"

        if (exps[1] > 1):
            rawq += f"q_{2}^{exps[1]}"
            tsetq += f"q_{{{2}}}^{{{exps[1]}}}"
        elif (exps[1] == 1):
            rawq += f"q_{2}"
            tsetq += f"q_{{{2}}}"
            
        raw = str(poly)
        if poly in [1, -1]:
            rawq = rawq[3:]
            if (rawq == ""):
                rawq = "1"
                tsetq = "1"
            if poly == -1:
                return minus + rawq, minus + tsetq
            elif (not first):
                return plus + rawq, plus + tsetq
            else:
                return rawq, tsetq
        else:
            tset = compress_polynomial(
                poly,
                coeff_compress_threshold,
                decreasing=True)
        if not superscript:
            raw = raw.replace('^', '').replace(rawvar + " ", rawvar + "1 ")
            tset = tset.replace('^', '_').replace(var + " ", var + "_1 ")
            # in case the last replace doesn't trigger because is at the end
            if raw.endswith(rawvar):
                raw += "1"
            if tset.endswith(var):
                tset += "_1"
        if poly.number_of_terms() == 1:
            if (not first):
                if raw.startswith('-'):
                    raw = minus + raw[1:]
                else:
                    raw = plus + raw
                    tset = plus + tset
        else:
            tset = f"({tset})"
            raw = f"({raw})"
            if (not first):
                raw = plus + raw
                tset = plus + tset
        raw += rawq
        tset += tsetq
        return raw, tset

    tset = ''
    raw = ''
    add_to_tset = True
    lastt = None
    exps = coeffs_dict.keys()
    max_deg = max([exp[0] + exp[1] for exp in exps])
    exps_by_deg = [sorted([k for k in exps if k[0]+k[1] == deg]) for deg in range(max_deg)]
    exps = reduce(lambda x,y : x+y, exps_by_deg)
    for i,exp in enumerate(exps):
        coeffs = [coeffs_dict[exp]]
        r, t = rawtset_coeff(exp, coeffs, (i == 0))
        if t:
            lastt = t
        raw += r
        if add_to_tset:
            tset += t
        if add_to_tset and "cdots" in tset:
            add_to_tset = False
            lastt = None
    else:
        if lastt and not add_to_tset:
            tset += r"+ \cdots "
            tset += lastt

    tset += rf'+O(q^{{{max_deg+1}}})'
    raw = raw.lstrip(" ")
    # use final_rawvar
    raw = raw.replace(rawvar, final_rawvar)
    
    return raw_typeset(raw, rf'\( {tset} \)', compressed=r'\cdots' in tset, **kwargs)

# we may store alpha_p with p <= 3000
primes_for_angles = prime_range(3000)


def valid_label(label):
    return bool(LABEL_RE.match(label))


def valid_emb_label(label):
    return bool(EMB_LABEL_RE.match(label))


def decode_hecke_orbit(code):
    degree = str(code % 2**8)
    family = chr((code >> 8) % 2**8)
    level = str((code >> 16) % 2**16)
    weight_k = str((code >> 32) % 2**8)
    weight_j = str((code >> 40) % 2**8)
    char_orbit_label = cremona_letter_code((code >> 48) % 2**8)
    hecke_orbit_label = cremona_letter_code(code >> 56)
    return '.'.join([degree, family, level, weight_k, weight_j, char_orbit_label, hecke_orbit_label])

def encode_hecke_orbit(label):
    degree, family, level, weight_k, weight_j, char_orbit_label, hecke_orbit_label = label.split('.')
    degree = int(degree)
    level = int(level)
    weight_k = int(weight_k)
    weight_j = int(weight_j)
    char_orbit = class_to_int(char_orbit_label)
    hecke_orbit = class_to_int(hecke_orbit_label)
    return degree + (ord(family)<<8) + (level<<16) + (weight_k<<32) + (weight_j<<40) + (char_orbit<<48) + (hecke_orbit<<56)

def convert_newformlabel_from_conrey(newformlabel_conrey):
    """
    Returns the label for the newform using the orbit index

    eg::

        N.k.c.x --> N.k.i.x

    return ``None`` if ``N.k.i`` is not on the db
    """
    N, k, chi, x = newformlabel_conrey.split('.')
    newspace_label = convert_spacelabel_from_conrey('.'.join([N, k, chi]))
    if newspace_label is not None:
        return newspace_label + '.' + x
    else:
        return None


def newform_conrey_exists(newformlabel_conrey):
    return db.mf_newforms.label_exists(convert_newformlabel_from_conrey(newformlabel_conrey))


def quad_field_knowl(disc):
    r = 2 if disc > 0 else 0
    field_label = "2.%d.%d.1" % (r, abs(disc))
    field_name = field_pretty(field_label)
    return nf_display_knowl(field_label, field_name)


def field_display_gen(label, poly, disc=None, self_dual=None, truncate=0):
    """
    This function is used to display a number field knowl.  When the field
    is not in the LMFDB, it uses a dynamic knowl displaying the polynomial
    and discriminant.  Otherwise, it uses the standard LMFDB number field knowl.

    INPUT:

    - ``label`` -- the LMFDB label for the field (``None`` if not in the LMFDB)
    - ``poly`` -- the defining polynomial for the field as a list
    - ``disc`` -- the discriminant of the field, as a list of (p, e) pairs
    - ``truncate`` -- an integer, the maximum length of the field label before truncation.
        If 0, no truncation will occur.
    """
    if label is None:
        if poly:
            if self_dual:
                unit = ZZ(1)
            else:
                unit = ZZ(-1)**((len(poly) - 1) // 2)
            return polyquo_knowl(poly, disc, unit, 12)
        else:
            return ''
    else:
        name = field_pretty(label)
        if truncate and name == label and len(name) > truncate:
            parts = label.split('.')
            parts[2] = r'\(\cdots\)'
            name = '.'.join(parts)
        return nf_display_knowl(label, name)


def th_wrap(kwl, title):
    return '    <th>%s</th>' % display_knowl(kwl, title=title)


def td_wrapl(val):
    return '    <td align="left">%s</td>' % val


def td_wrapc(val):
    return '    <td align="center">%s</td>' % val


def td_wrapr(val):
    return '    <td align="right">%s</td>' % val


def parity_text(val):
    return 'odd' if val == -1 else 'even'


class WebNewform():
    def __init__(self, data, space=None, all_m=False, all_n=False, embedding_label=None):
        # TODO validate data
        # Need to set level, weight, character, num_characters, degree, has_exact_qexp, has_complex_qexp, hecke_ring_index, is_twist_minimal

        # Make up for db_backend currently deleting Nones
        for elt in db.smf_newforms.col_type:
            if elt not in data:
                data[elt] = None
        self.__dict__.update(data)
        self.sato_tate_group = data.get('sato_tate_group')  # the column may not exist yet
        for col in ['inner_twist_count', 'self_twist_discs', 'is_self_twist', 'is_twist_minimal', 'minimal_twist']:
            setattr(self, col, data.get(col))  # nor the twist columns
        self._data = data
        self.embedding_label = embedding_label
        self.embedded_minimal_twist = None  # no twists of embedded newforms yet

        self.hecke_orbit_label = cremona_letter_code(self.hecke_orbit - 1)

        self.factored_level = web_latex_factored_integer(self.level, equals=True)
        if 'field_disc_factorization' not in data:  # Until we have search results include nulls
            self.field_disc_factorization = None
        elif self.field_disc_factorization:
            self.field_disc_factorization = [(ZZ(p), ZZ(e)) for p, e in self.field_disc_factorization]
        self.rel_dim = self.dim // self.char_degree

        self.has_analytic_rank = data.get('analytic_rank') is not None

        self.texp = [0]
        if self.traces:
            self.texp += self.traces
        self.texp_prec = len(self.texp)

        self.character_label = r"\(" + str(self.level) + r"\)." + self.char_orbit_label

        self.hecke_ring_character_values = None
        self.hecke_ring_power_basis = None
        self.qexp_converted = False  # set to True if the q-expansion is rewritten in terms of a root of unity
        self.single_generator = None
        self.has_exact_lfunc = False
        self.has_exact_qexp = False
 
        # With the normalization of mf.siegel.hecke_operator, T_0(p^2) and T_1(p^2)
        # are not integral in weight k = 2, nor is T_2(p^2) = p^(2k+j-6) when j = 0.
        # The lifts of weight k = 2 store them scaled, and the table says so:
        #   Yoshida (Y):            p T_0(p^2), p T_1(p^2), and p^2 T_2(p^2) when j = 0;
        #   Eisenstein (F, Q):      p T_0(p^2), and when j = 0 p^2 T_1(p^2) and p^2 T_2(p^2),
        #                           else p T_1(p^2) and T_2(p^2).
        self.hecke_scale = {}
        if self.weight[0] == 2 and self.aut_rep_type == 'Y':
            self.hecke_scale = {'lambda_p_square_0': 'p', 'lambda_p_square_1': 'p'}
            if self.weight[1] == 0:
                self.hecke_scale['lambda_p_square_2'] = 'p^2'
        elif self.weight[0] == 2 and self.aut_rep_type in ['F', 'Q']:
            if self.weight[1] == 0:
                self.hecke_scale = {'lambda_p_square_0': 'p', 'lambda_p_square_1': 'p^2', 'lambda_p_square_2': 'p^2'}
            else:
                self.hecke_scale = {'lambda_p_square_0': 'p', 'lambda_p_square_1': 'p'}

        if self.embedding_label is None:
            hecke_cols = ['hecke_ring_numerators', 'hecke_ring_denominators', 'hecke_ring_inverse_numerators', 'hecke_ring_inverse_denominators', 'hecke_ring_cyclotomic_generator', 'hecke_ring_character_values', 'hecke_ring_power_basis', 'maxp', 'maxp_square']
            self.hecke_types = ['lambda_p', 'lambda_p_square', 'lambda_p_square_0', 'lambda_p_square_1', 'lambda_p_square_2']
            self.hecke_disp = {'lambda_p' : 'p',
                               'lambda_p_square' : 'p^2',
                               'lambda_p_square_0' : 'p^2, 0',
                               'lambda_p_square_1' : 'p^2, 1',
                               'lambda_p_square_2' : 'p^2, 2'
                               }
            hecke_cols += self.hecke_types
            qexp_cols = ['qexp', 'qexp_prec', 'qexp_order_index', 'qexp_order_numerators', 'qexp_order_denominators', 'qexp_ideal_index']
            if 'qexp_normalization' in db.smf_hecke_nf.search_cols:     # 'unconditional', 'GRH' or 'rational'
                qexp_cols.append('qexp_normalization')
            eigenvals = db.smf_hecke_nf.lucky({'hecke_orbit_code': self.hecke_orbit_code}, ['an'] + hecke_cols + qexp_cols)
            # !! TODO : change it to a field containing the entire fourier expansion !!
 
            if eigenvals:
                # the normalization of the stored Fourier coefficients (smf_qexp_coeffs)
                self.fourier_prec = eigenvals.get('qexp_prec')
                self.fourier_order_index = eigenvals.get('qexp_order_index')
                self.fourier_order = list(zip(eigenvals.get('qexp_order_numerators') or [], eigenvals.get('qexp_order_denominators') or []))
                self.fourier_ideal_index = eigenvals.get('qexp_ideal_index')
                self.fourier_normalization_kind = eigenvals.get('qexp_normalization')
                if (not eigenvals.get('lambda_p_square_0')):
                    # We don't want to display empty rows in the table
                    self.hecke_types = ['lambda_p', 'lambda_p_square']
                if eigenvals.get('qexp'):
                    self.has_exact_qexp = True
                    self.qexp = {literal_eval(k) : eigenvals['qexp'][k] for k in eigenvals['qexp'].keys()}
                    self.qexp_prec = max([k[0]+k[1] for k in self.qexp.keys()])
                for attr in hecke_cols:
                    setattr(self, attr, eigenvals.get(attr))
                if eigenvals.get('an'):
                    self.has_exact_lfunc = True
                    # every prime with a stored T(p); T(p^2) is stored for fewer primes (maxp_square)
                    self.primes = prime_range((self.maxp or self.maxp_square) + 1)
                    self.primes = self.primes[:len(self.lambda_p or [])] or prime_range(self.maxp_square + 1)
                    # no column for the p | N without a Hecke operator
                    self.range_evs = [i for i, p in enumerate(self.primes) if not self.no_hecke_at(p)]
                m = self.hecke_ring_cyclotomic_generator
                if m is None or m == 0:
                    m = 0
                    zero = [0] * self.dim
                else:
                    zero = []
                if eigenvals.get('an'):
                    self.lfunc = [zero] + eigenvals['an']
                    self.lfunc_prec = len(self.lfunc)
                self.single_generator = self.hecke_ring_power_basis or (self.dim == 2)
                # This is not enough, for some reason
                # if (m != 0) and (not self.single_generator):
                # This is the only thing I could make work:
                if (m != 0) and self.field_poly_is_cyclotomic and (self.hecke_ring_numerators is not None):
                    attribs = self.hecke_types
                    if eigenvals.get('qexp'):
                        attribs += ['qexp']
                    if eigenvals.get('an'):
                        attribs += ['lfunc']
                    for attr in attribs:
                        self.convert_to_cyclotomic(m, attr)
                    self.show_hecke_ring_basis = False
                else:
                    self.show_hecke_ring_basis = self.dim > 2 and m == 0 and not self.hecke_ring_power_basis
        else:
            hecke_cols = ['hecke_ring_cyclotomic_generator', 'hecke_ring_power_basis']
            hecke_data = db.smf_hecke_nf.lucky({'hecke_orbit_code': self.hecke_orbit_code}, hecke_cols)
            if hecke_data:
                for attr in hecke_cols:
                    setattr(self, attr, hecke_data.get(attr))
                self.single_generator = self.hecke_ring_power_basis or (self.dim == 2)
            # get data from char_dir_values
            self.char_conrey = self.embedding_label.split('.')[0]
            char_values = db.char_dir_values.lucky({'label': '%s.%s' % (self.level, self.char_conrey)}, ['order', 'values_gens'])
            if char_values is None:
                raise ValueError("Invalid Conrey label")
            self.hecke_ring_character_values = char_values['values_gens']  # [[i,[[1, m]]] for i, m in char_values['values_gens']]
            self.hecke_ring_cyclotomic_generator = m = char_values['order']
            self.show_hecke_ring_basis = self.dim > 2 and m == 0 and not self.hecke_ring_power_basis
        # sort by the generators
        if self.hecke_ring_character_values:
            self.hecke_ring_character_values.sort(key=lambda elt: elt[0])

        # CC_DATA
        self.has_complex_qexp = False  # stub, overwritten by setup_cc_data.

        # lookup twists (of newform orbits or embedded newforms as appropriate)
        # (there is no table of twists of embedded Siegel newforms)
        self.embedded_twists = None
        if self.embedding_label is None and HAS_TWISTS:
            self.twists = list(db.smf_twists_nf.search({'source_label': self.label}))
        else:
            self.twists = None

#        self.plot =  db.mf_newform_portraits.lookup(self.label, projection = "portrait")

        # properties box
        if embedding_label is None:
            self.properties = [('Label', self.label)]
        else:
            self.properties = [('Label', '%s.%s' % (self.label, self.embedding_label))]
        self.family_str = family_char_to_str(self.family)
        self.weight_str = '(' + str(self.weight)[1:-1]  + ')'
        self.weight_parity = -1 if (self.weight[1] % 2) == 1 else 1
        self.aut_type_str = AUTOMORPHIC_TYPE[self.aut_rep_type]
        self.properties +=[
            ('Level', prop_int_pretty(self.level)),
            ('Family', self.family_str),
            ('Weight', self.weight_str)
	]
        
        if self.embedding_label is None:
            self.properties.append(('Character orbit', '%s.%s' % (self.level, self.char_orbit_label)))
        else:
            self.properties.append(('Character', '%s.%s' % (self.level, self.char_conrey)))

#        if self.is_self_dual != 0:
#            self.properties += [('Self dual', 'yes' if self.is_self_dual == 1 else 'no')]
#        self.properties += [('Analytic conductor', '$%.3f$' % self.analytic_conductor)]

        if self.analytic_rank is not None:
            self.properties += [('Analytic rank', prop_int_pretty(self.analytic_rank))]

        self.properties += [('Dimension', prop_int_pretty(self.dim))]
        if (getattr(self, 'multiplicity', None) or 1) > 1:
            self.properties += [('Multiplicity', prop_int_pretty(self.multiplicity))]
        if self.sato_tate_group:
            self.properties += [('Sato-Tate group', self.sato_tate_display())]

#        if self.projective_image:
#            self.properties += [('Projective image', '$%s$' % self.projective_image_latex)]
        # Artin data would make the property box scroll
        #if self.artin_degree: # artin_degree > 0
        #    self.properties += [('Artin image size', str(self.artin_degree))]
        #if self.artin_image:
        #    self.properties += [('Artin image', r'\(%s\)' %  self.artin_image_display)]

#        if self.is_cm and self.is_rm:
#            disc = ', '.join(str(d) for d in self.self_twist_discs)
#            self.properties += [('CM/RM discs', disc)]
#        elif self.is_cm:
#            disc = ' and '.join(str(d) for d in self.self_twist_discs if d < 0)
#            self.properties += [('CM discriminant', disc)]
#        elif self.is_rm:
#            disc = ' and '.join(str(d) for d in self.self_twist_discs if d > 0)
#            self.properties += [('RM discriminant', disc)]
#        elif self.weight == 1:
#            self.properties += [('CM/RM', 'no')]
#        else:
#            self.properties += [('CM', 'no')]
#        if self.inner_twist_count >= 1:
#            self.properties += [('Inner twists', prop_int_pretty(self.inner_twist_count))]
        self.title = "Newform orbit %s"%(self.label)

    # Breadcrumbs
    @property
    def bread(self):
        kwds = dict(level=self.level, weight=self.weight, char_orbit_label=self.char_orbit_label,
                    hecke_orbit=cremona_letter_code(self.hecke_orbit - 1))
        if self.embedding_label is not None:
            kwds['embedding_label'] = self.embedding_label
        return get_bread(**kwds)

    def convert_to_cyclotomic(self, m, attrib):
        from sage.all import CyclotomicField
        F = CyclotomicField(m)
        zeta = F.gens()[0]
        ret = []
        l = len(self.hecke_ring_numerators)
        betas = [F(self.hecke_ring_numerators[i]) /
                 self.hecke_ring_denominators[i] for i in range(l)]
        write_in_powers = zeta.coordinates_in_terms_of_powers()
        for coeffs in getattr(self,attrib):
            elt = sum([coeffs[i] * betas[i] for i in range(l)])
            ret.append(write_in_powers(elt))
        self.single_generator = True
        setattr(self, attrib, ret)
        setattr(self, attrib + '_converted', True)
        return ret

    @lazy_attribute
    def embedding_labels(self):
        base_label = self.label.split('.')

        def make_label(character, j):
            label = base_label + [str(character), str(j + 1)]
            return '.'.join(label)
        if self.embedding_label is None:
            return [make_label(character, j)
                    for character in self.conrey_indexes
                    for j in range(self.dim//self.char_degree)]
        else:
            character, j = map(int, self.embedding_label.split('.'))
            return [make_label(character, j-1)]

    @property
    def friends(self):
        # first newspaces
        res = []
        base_label = [str(s) for s in [self.degree, self.family, self.level]]
        weight_label = [str(s) for s in self.weight]
        smf_base = '/ModularForm/GSp/Q/'
        # Right now, we still don't have the analogues of Gamma1 spaces
        # ns1_label = '.'.join(base_label + weight_label)
        # ns1_url = smf_base + '/'.join(base_label) + '.'.join(weight_label)
        # res.append(('Newspace ' + ns1_label, ns1_url))
        char_letter = self.char_orbit_label
        ns_label = '.'.join(base_label + weight_label + [char_letter])
        ns_url = smf_base + '/'.join(base_label + ['.'.join(weight_label), char_letter])
        res.append(('Newspace ' + ns_label, ns_url))
        nf_url = ns_url + '/' + self.hecke_orbit_label
        if self.embedding_label is not None:
            res.append(('Newform orbit ' + self.label, nf_url))
            if (self.dual_label is not None and
                    self.dual_label != self.embedding_label):
                dlabel = self.label + '.' + self.dual_label
                d_url = nf_url + '/' + self.dual_label.replace('.','/') + '/'
                res.append(('Dual form ' + dlabel, d_url))
            if self.embedded_minimal_twist is not None and self.embedded_minimal_twist != self.label + '.' + self.embedding_label:
                minimal_twist_url = smf_base + self.embedded_minimal_twist.replace('.','/') + '/'
                res.append(('Minimal twist ' + self.embedded_minimal_twist, minimal_twist_url))
            if self.dim == 1:
                # use the Galois orbits friends for the unique embedding
                related_objects = self.related_objects
            else:
                m = self.embedding_from_embedding_label(self.embedding_label)
                try:
                    if self.embedded_related_objects:
                        related_objects = self.embedded_related_objects[int(m) - 1]
                    else:
                        related_objects = []
                except TypeError:
                    related_objects = self.related_objects
        else:
            if self.minimal_twist is not None and self.minimal_twist != self.label:
                res.append(('Minimal twist ' + self.minimal_twist, smf_newform_url(self.minimal_twist)))
            related_objects = self.related_objects
        res += names_and_urls(related_objects)

        # finally L-functions
        if self.weight[0] <= 200:
            if (self.dim==1 or not self.embedding_label) and db.lfunc_instances.exists({'url': nf_url[1:]}):
                res.append(('L-function ' + self.label, '/L' + nf_url + '/'))
#            if self.embedding_label is None and len(self.conrey_indexes)*self.rel_dim > 50:
#                res = [list(map(str, elt)) for elt in res]
                # properties_lfun(initialFriends, label, nf_url, conrey_indexes, rel_dim)
#                return '<script id="properties_script">$( document ).ready(function() {properties_lfun(%r, %r, %r, %r, %r)}); </script>' %  (res, str(self.label), str(nf_url), self.conrey_indexes, self.rel_dim)
            if self.dim > 1:
                for lfun_label in self.embedding_labels:
                    # Right now we don't have the associated L-functions (or maybe we do but they are labeled differently...)
                    # lfun_url = '/L' + smf_base + lfun_label.replace('.','/')
                    # res.append(('L-function ' + lfun_label, lfun_url))
                    pass

        return res


    @lazy_attribute
    def saito_kurokawa_factorization(self):
        """
        For a Saito-Kurokawa lift F of a classical newform f, return HTML
        stating L(F, s) = L(f, s) zeta(s - k + 2) zeta(s - k + 1) (arithmetic
        normalization), with links to f and to the L-functions; otherwise None.
        """
        if self.aut_rep_type != 'P' or self.degree != 2 or list(self.weight)[1:] != [0]:
            return None
        k = self.weight[0]
        cmf_base = 'ModularForm/GL2/Q/holomorphic/'
        # the classical newform has weight 2k-2: ModularForm/GL2/Q/holomorphic/N/2k-2/a/x
        lifted = [url for url in (self.related_objects or [])
                  if url.startswith(cmf_base) and len(url.split('/')) == 8
                  and url.split('/')[5] == str(2*k - 2)]
        if len(lifted) != 1:
            return None
        f_url = lifted[0]
        f_label = '.'.join(f_url.split('/')[4:])
        f_link = '<a href="/%s/">%s</a>' % (f_url, f_label)
        Lf = r'\(L(f,s)\)'
        if db.lfunc_instances.exists({'url': f_url}):
            Lf = '<a href="/L/%s/">%s</a>' % (f_url, Lf)
        zeta = r'<a href="%s">\(\zeta(s)\)</a>' % url_for('l_functions.l_function_riemann_page')

        def shift(a):
            return 's' if a == 0 else 's-%s' % a
        formula = r'L(F,s) = L(f,s)\,\zeta(%s)\,\zeta(%s)' % (shift(k - 2), shift(k - 1))
        return (r'<p>This form \(F\) is the %s of the classical newform \(f\) = %s, '
                r'so its spinor \(L\)-function factors (in the arithmetic normalization) as '
                r'\[%s,\] where %s is the \(L\)-function of \(f\) and %s is the Riemann zeta function.</p>'
                % (display_knowl('mf.siegel.lift.saito_kurokawa', 'Saito-Kurokawa lift'), f_link,
                   formula, Lf, zeta))

    # ------------------------------------------------------------------ the standard L-function
    # Its Euler factor at a good prime p (arithmetic normalization, motivic weight 2w, w = 2k+j-3,
    # W = p^w) is Lambda^2 of the spin factor without the factor 1 - W T of the similitude:
    #   1 - (a_p^2 - a_{p^2} - W) T + W a_{p^2} T^2 - W^2 a_{p^2} T^3 + W^3 (a_p^2 - a_{p^2} - W) T^4 - W^5 T^5,
    # with a_p, a_{p^2} the coefficients of the spin Dirichlet series.  (Checked: its roots have
    # absolute value W for the forms of general type, and for the Saito-Kurokawa lifts it equals
    # (1 - W T) Q_g(p^(k-1) T) Q_g(p^(k-2) T), Q_g the Euler factor of the lifted form g, on 1952
    # local factors.)
    @lazy_attribute
    def _std_data(self):
        """(K, basis of the coefficient ring as elements of K, {p: (a_p, a_{p^2})}) at the good primes
        where both are known, or None"""
        h = db.smf_hecke_nf.lucky({'hecke_orbit_code': self.hecke_orbit_code},
                                  ['field_poly', 'hecke_ring_numerators', 'hecke_ring_denominators',
                                   'lambda_p', 'lambda_p_square', 'an'])
        if not h or not h.get('lambda_p'):
            return None
        poly = PolynomialRing(QQ, 'x')([QQ(c) for c in h['field_poly']])
        if poly.degree() == 1:
            K, nu = QQ, -poly[0] / poly[1]
        else:
            K = NumberField(poly, 'nu')
            nu = K.gen()
        if h.get('hecke_ring_numerators'):
            basis = [K(sum(QQ(c) * nu**i for i, c in enumerate(num)) / den)
                     for num, den in zip(h['hecke_ring_numerators'], h['hecke_ring_denominators'])]
        else:
            basis = [K(nu**i) for i in range(poly.degree())]
        el = lambda v: None if v in (None, 'NULL') else K(sum(QQ(c) * b for c, b in zip(v, basis)))
        w = 2 * self.weight[0] + self.weight[1] - 3
        an = h.get('an') or []
        lsq = h.get('lambda_p_square') or []
        out = {}
        for i, (p, v) in enumerate(zip(prime_range(1000), h['lambda_p'])):
            if self.level % p == 0:
                continue
            ap = el(v)
            if ap is None:
                continue
            if p * p <= len(an) and an[p * p - 1] not in (None, 'NULL'):
                ap2 = el(an[p * p - 1])
            elif i < len(lsq) and lsq[i] not in (None, 'NULL'):
                ap2 = el(lsq[i]) + p**(w - 1)       # a_{p^2} = T(p^2) + p^(w-1)
            else:
                continue
            out[p] = (ap, ap2)
        return (K, basis, out) if out else None

    @lazy_attribute
    def _std_basis_inverse(self):
        """The inverse of the matrix of the basis of the coefficient ring, rows in the power basis of K"""
        _, basis, _ = self._std_data
        return Matrix(QQ, [list(b) for b in basis]).inverse()

    def _std_coeff_tex(self, x):
        """TeX of an element x of the coefficient ring, in the basis shown on the page, compressed"""
        K, basis, _ = self._std_data
        if K is QQ or self.dim == 1:
            return compress_int(ZZ(x))[0] if x >= 0 else '-' + compress_int(-ZZ(x))[0]
        coords = vector(QQ, list(K(x))) * self._std_basis_inverse
        y = self._elt(list(coords))
        if y in QQ:
            return compress_int(abs(ZZ(y)))[0] if y >= 0 else '-' + compress_int(abs(ZZ(y)))[0]
        return r'\left(%s\right)' % compress_multipolynomial(y.change_ring(ZZ), 30)

    def standard_euler_factors(self):
        """[(p, TeX of the Euler factor of the standard L-function at p)] at the good primes p with
        a_p and a_{p^2} known"""
        if self._std_data is None:
            return []
        w = 2 * self.weight[0] + self.weight[1] - 3
        rows = []
        for p, (ap, ap2) in sorted(self._std_data[2].items()):
            W = p**w
            c = [1, -(ap**2 - ap2 - W), W * ap2, -W**2 * ap2, W**3 * (ap**2 - ap2 - W), -W**5]
            terms = []
            for d, cd in enumerate(c):
                if cd == 0:
                    continue
                t = self._std_coeff_tex(cd)
                mono = '' if d == 0 else ('T' if d == 1 else 'T^{%d}' % d)
                if t.startswith('-'):
                    sign, t = '-', t[1:]
                else:
                    sign = '+'
                if t == '1' and mono:
                    t = ''
                terms.append((sign, t + mono))
            tex = ''
            for sign, t in terms:
                tex += (' %s %s' % (sign, t)) if tex else (('-' if sign == '-' else '') + t)
            rows.append((p, tex))
        return rows

    @lazy_attribute
    def standard_lfunction_description(self):
        """HTML: the standard L-function, and for a Saito-Kurokawa or Yoshida lift its factorization"""
        k, j = self.weight
        w = 2 * k + j - 3
        zeta = r'<a href="%s">\(\zeta(s)\)</a>' % url_for('l_functions.l_function_riemann_page')
        intro = (r'<p>The standard \(L\)-function \(L(f, s, \mathrm{std})\) of degree 5 comes from the 5-dimensional '
                 r'representation of the dual group \(\mathrm{Sp}(4)\) (\(\Lambda^2\) of the spin representation, '
                 r'without its trivial summand). In the arithmetic normalization its motivic weight is \(%d\), and its '
                 r'Euler factor at a prime \(p\) not dividing the level, with \(W = p^{%d}\), is'
                 r'\[1 - (a_p^2 - a_{p^2} - W) T + W a_{p^2} T^2 - W^2 a_{p^2} T^3 + W^3 (a_p^2 - a_{p^2} - W) T^4 - W^5 T^5,\]'
                 r'where \(a_n\) are the coefficients of the spin Dirichlet series.</p>' % (2 * w, w))
        f_url = None
        if self.aut_rep_type == 'P' and j == 0:
            cmf_base = 'ModularForm/GL2/Q/holomorphic/'
            lifted = [url for url in (self.related_objects or [])
                      if url.startswith(cmf_base) and len(url.split('/')) == 8 and url.split('/')[5] == str(2*k - 2)]
            if len(lifted) == 1:
                f_url = lifted[0]
        if f_url:
            g_label = '.'.join(f_url.split('/')[4:])
            Lg = r'L(g,\cdot)'
            if db.lfunc_instances.exists({'url': f_url}):
                Lg = r'<a href="/L/%s/">\(L(g, \cdot)\)</a>' % f_url
            else:
                Lg = r'\(L(g, \cdot)\)'
            sh = lambda a: 's' if a == 0 else 's - %d' % a
            return intro + (r'<p>As \(f\) is the Saito&ndash;Kurokawa lift of \(g\) = <a href="/%s/">%s</a>, '
                            r'\[L(f, s, \mathrm{std}) = \zeta(%s)\, L(g, %s)\, L(g, %s),\] '
                            r'where %s is the \(L\)-function of \(g\) and %s the Riemann zeta function.</p>'
                            % (f_url, g_label, sh(w), sh(k - 1), sh(k - 2), Lg, zeta))
        if self.aut_rep_type == 'Y':
            return intro + (r'<p>For a Yoshida lift of a pair of classical newforms \((g, h)\), '
                            r'\(L(f, s, \mathrm{std}) = \zeta(s - %d)\, L(g \otimes h, s)\), with the Rankin&ndash;Selberg '
                            r'\(L\)-function of \(g\) and \(h\).</p>' % w)
        if self.aut_rep_type == 'G':
            return intro + (r'<p>The LMFDB does not have this \(L\)-function: it needs the eigenvalues of \(T(p^2)\) at every '
                            r'prime up to several thousand, which have not been computed.</p>')
        return intro

    @property
    def downloads(self):
        downloads = []
        if self.embedding_label is None:
            label = self.label
#            if self.hecke_cutters or self.has_exact_qexp:
#                downloads.append(('Modular form to Magma', url_for('.download_newform_to_magma', label=label)))
            if self.has_fourier_coefficients:
                downloads.append(('Fourier coefficients to Sage', url_for('.download_qexp', label=label)))
            downloads.append(('Trace form to text', url_for('.download_traces', label=label)))
            #if self.has_complex_qexp:
            #    downloads.append(('Embeddings to text', url_for('.download_cc_data', label=label)))
            #    downloads.append(('Satake angles to text', url_for('.download_satake_angles', label=label)))
            downloads.append(('All stored data to text', url_for('.download_newform', label=label)))
        else:
            label = '%s.%s'%(self.label, self.embedding_label)
            downloads.append(('Coefficient data to text', url_for('.download_embedded_newform', label=label)))
        downloads.append(('Underlying data', url_for('.mf_data', label=label)))
        return downloads

    @lazy_attribute
    def an_cc_bound(self):
        if self.level <= 1000:
            return 1000
        elif self.level <= 4000:
            return 2000
        else:
            return 3000

    @lazy_attribute
    def primes_cc_bound(self):
        return prime_pi(self.an_cc_bound)

    @lazy_attribute
    def one_column_display(self):
        if self.embedding_m:
            an = self.cc_data[self.embedding_m]['an_normalized'].values()
            return all(x == 0 or y == 0 for x, y in an)

    def setup_cc_data(self, info):
        """
        INPUT:

        - ``info`` -- a dictionary with keys
          - ``m`` -- a string describing the embedding indexes desired
          - ``n`` -- a string describing the a_n desired
          - ``CC_m`` -- a list of embedding indexes
          - ``CC_n`` -- a list of desired a_n
          - ``format`` -- one of 'embed', 'analytic_embed', 'satake', or 'satake_angle'
        """
        an_formats = ['embed','analytic_embed', None]
        angles_formats = ['satake','satake_angle', None]
        analytic_shift_formats = ['embed', None]
        cc_proj = ['conrey_index','embedding_index','embedding_m','embedding_root_real','embedding_root_imag']
        format = info.get('format')
        query = {'hecke_orbit_code':self.hecke_orbit_code}


        # deal with m
        if self.embedding_label is None:
            m = info.get('m','1-%s'%(min(self.dim,20)))
            if '.' in m:
                m = re.sub(r'\d+\.\d+', self.embedding_from_embedding_label, m)
            CC_m = info['CC_m'] if 'CC_m' in info else integer_options(m)
            CC_m = sorted(set(CC_m))
            # if it is a range
            if len(CC_m) - 1 == CC_m[-1] - CC_m[0]:
                query['embedding_m'] = {'$gte':CC_m[0], '$lte':CC_m[-1]}
            else:
                query['embedding_m'] = {'$in': CC_m}
            self.embedding_m = None
        else:
            self.embedding_m = int(info['CC_m'][0])
            cc_proj.extend(['dual_conrey_index', 'dual_embedding_index'])
            query = {'label': self.label + '.' + self.embedding_label}

        if format is None and 'CC_n' not in info:
            # for download
            CC_n = (1, self.an_cc_bound)
        else:
            n = info.get('n','1-10')
            CC_n = info['CC_n'] if 'CC_n' in info else integer_options(n)
            # convert CC_n to an interval in [1,an_bound]
            CC_n = ( max(1, min(CC_n)), min(self.an_cc_bound, max(CC_n)) )
        an_keys = (CC_n[0]-1, CC_n[1])
        # extra 5 primes in case we hit too many bad primes
        angles_keys = (
                bisect.bisect_left(primes_for_angles, CC_n[0]),
                min(bisect.bisect_right(primes_for_angles, CC_n[1]) + 5,
                    self.primes_cc_bound)
                )
        an_projection = 'an_normalized[%d:%d]' % an_keys
        angles_projection = 'angles[%d:%d]' % angles_keys
        if format in an_formats:
            cc_proj.append(an_projection)
        if format in angles_formats:
            cc_proj.append(angles_projection)

        cc_data= list(db.mf_hecke_cc.search(query, projection = cc_proj))
        if not cc_data:
            self.has_complex_qexp = False
        else:
            self.has_complex_qexp = True
            self.cc_data = {}
            for embedded_mf in cc_data:
                if format in an_formats:
                    an_normalized = embedded_mf.pop(an_projection)
                    # we don't store a_0, thus the +1
                    embedded_mf['an_normalized'] = {i: [float(x), float(y)] for i, (x, y) in enumerate(an_normalized, an_keys[0] + 1)}
                if format in angles_formats:
                    embedded_mf['angles'] = {primes_for_angles[i]: theta for i, theta in enumerate(embedded_mf.pop(angles_projection), angles_keys[0])}
                self.cc_data[embedded_mf.pop('embedding_m')] = embedded_mf
            if format in analytic_shift_formats:
                self.analytic_shift = {i: RR(i)**((ZZ(self.weight)-1)/2) for i in list(self.cc_data.values())[0]['an_normalized']}
            if format in angles_formats:
                self.character_values = defaultdict(list)
                chars = [ConreyCharacter(self.level, char) for char in self.conrey_indexes]
                for p in list(self.cc_data.values())[0]['angles']:
                    if p.divides(self.level):
                        self.character_values[p] = None
                        continue
                    for chi in chars:
                        c = chi.conreyangle(p) * self.char_order
                        angle = float(c / self.char_order)
                        value = CDF(0,2*CDF.pi()*angle).exp()
                        self.character_values[p].append((angle, value))

        if self.embedding_m is not None:
            m = self.embedding_m
            dci = self.cc_data[m].get('dual_conrey_index')
            dei = self.cc_data[m].get('dual_embedding_index')
            self.dual_label = "%s.%s" % (dci, dei)
            x = self.cc_data[m].get('embedding_root_real')
            y = self.cc_data[m].get('embedding_root_imag')
            if x is None or y is None:
                self.embedding_root = None
            else:
                self.embedding_root = display_complex(x, y, 6, method='round', try_halfinteger=False)

    @staticmethod
    def by_label(label, embedding_label = None):
        # until we update the validity check, we skip it
        if not valid_label(label):
            raise ValueError("Invalid newform label %s." % label)

        data = db.smf_newforms.lookup(label)
        if data is None:
            raise ValueError("Newform %s not found" % label)
        return WebNewform(data, embedding_label = embedding_label)


    @property
    def projective_image_latex(self):
        if self.projective_image:
            return '%s_{%s}' % (self.projective_image[:1], self.projective_image[1:])

    def projective_image_knowl(self):
        if self.projective_image:
            gp_name = "C2^2" if self.projective_image == "D2" else ( "S3" if self.projective_image == "D3" else self.projective_image )
            gp_label = db.gps_groups.lucky({'name':gp_name}, 'label')
            gp_display = fr'\({self.projective_image_latex}\)'
            return gp_display if gp_label is None else abstract_group_display_knowl(gp_label, gp_display)

    def field_display(self):
        """
        This function is used to display the coefficient field.

        When the relative dimension is 1 (and dimension larger than 2),
        it displays the coefficient field as a cyclotomic field.  Otherwise,
        if the field is in the lmfdb it displays it using the standard number
        field knowl; if not it uses a dynamic knowl showing the coefficient field.
        """
        # display the coefficient field
        m = self.field_poly_root_of_unity
        d = self.dim
        if m and (d != 2 or self.hecke_ring_cyclotomic_generator):
            return cyc_display(m, d, self.field_poly_is_real_cyclotomic)
        else:
            return field_display_gen(self.nf_label, self.field_poly, self.field_disc_factorization)

    @property
    def field_poly_display(self):
        """
        This function is used to display the polynomial defining the coefficient field.
        """
        return raw_typeset_poly(self.field_poly)

    @property
    def artin_field_display(self):
        """
        For weight 1 forms, displays the Artin field.
        """
        label, poly = self.artin_field_label, self.artin_field
        return field_display_gen(label, poly)

    @property
    def projective_field_display(self):
        """
        For weight 1 forms, displays the kernel of the projective Galois rep.
        """
        label, poly = self.projective_field_label, self.projective_field
        return field_display_gen(label, poly)

    @property
    def artin_image_display(self):
        if self.artin_image:
            pretty = db.gps_groups.lookup(self.artin_image, 'tex_name')
            return pretty if pretty else self.artin_image

    def artin_image_knowl(self):
        return abstract_group_display_knowl(self.artin_image)

    def rm_and_cm_field_knowl(self, sign=1):
        if self.self_twist_discs:
            disc = [ d for d in self.self_twist_discs if sign*d > 0 ]
            return ' and '.join( map(quad_field_knowl, disc) )
        else:
            return ''

    def cyc_display(self, m=None, real_sub=False):
        r"""
        Used to display cyclotomic fields and their real subfields.

        INPUT:

        - ``m`` -- if ``None``, m is set to the order of the character
          (or the order of the field generator when the defining polynomial
          is cyclotomic and the relative dimension is 1).
        - ``real_sub`` -- If ``True``, will display the real subfield instead.

        OUTPUT:

        A string or knowl showing the cyclotomic field Q(\zeta_m) or Q(\zeta_m)^+.
        """
        if m is None:
            m = self.char_order
            d = self.char_degree
            if self.dim == self.char_degree and self.field_poly_root_of_unity:
                # the relative dimension is 1 and the coefficient field is cyclotomic
                # We want to display it using the appropriate root of unity
                m = self.field_poly_root_of_unity
        else:
            d = self.dim
        return cyc_display(m, d, real_sub)

    def ring_display(self):
        if self.dim == 1:
            return r'\(\Z\)'
        # hecke_ring_generator_nbound is the smallest n such that the eigenvalues
        # lambda_j, j <= n, generate the ring (see the knowl mf.siegel.hecke_ring_generators)
        nbound = self.hecke_ring_generator_nbound
        if nbound <= 3:
            return r'\(\Z[%s]\)' % ', '.join(r'\lambda_{%d}' % j for j in range(1, nbound + 1))
        return r'\(\Z[\lambda_1, \ldots, \lambda_{%s}]\)' % nbound

    @property
    def hecke_ring_index_factored(self):
        if self.hecke_ring_index_factorization is not None:
            return r"\( %s \)" % factor_base_factorization_latex(self.hecke_ring_index_factorization)
        return None

    def ring_index_display(self):
        fac = self.hecke_ring_index_factored
        # Eventually we should modify the data, since if the index is 1, it is proved...
        if (self.hecke_ring_index_proved) or (self.hecke_ring_index_factorization == []):
            return fac
        else:
            return r'multiple of %s' % fac

    def self_twist_display(self):
        return ' and '.join(quad_field_knowl(d) for d in (self.self_twist_discs or []))

    def twist_minimal_display(self):
        if self.is_twist_minimal is None:
            return 'unknown'
        if self.is_twist_minimal:
            return r'yes'
        else:
            # labels are degree.family.level.k.j.char.orbit
            return r'no (minimal twist has level %s)' % (self.minimal_twist.split('.')[2]) if self.minimal_twist else r'no'

    def display_newspace(self):
        # as on the space page: S_{k,j}^new(K(N)) etc. (common_latex)
        return r'\(%s\)' % common_latex(self.family, self.level, ",".join(str(w) for w in self.weight), None, "S", 0, "new")

    def display_hecke_cutters(self):
        acting_on = f"acting on {self.display_newspace()}"
        extra = (acting_on + ".") if len(self.hecke_cutters) == 1 else ""
        polynomials = [raw_typeset_poly(F, var=f'T{p}', extra=extra) for p, F in self.hecke_cutters]
        title = 'linear operator'
        if len(polynomials) > 1:
            title += 's'
        knowl = display_knowl('mf.siegel.hecke_cutter', title=title)
        desc = f"<p>This {display_knowl('mf.siegel.newform_subspace','newform subspace')} can be constructed as the "
        if len(polynomials) > 1:
            desc += f"intersection of the kernels of the following {knowl} {acting_on}:</p>\n<table>"
            desc += "\n".join("<tr><td>%s</td></tr>" % F for F in polynomials) + "\n</table>"
        elif len(polynomials) == 1:
            desc += f"kernel of the {knowl} {polynomials[0]}"
        else:
            desc = r"<p>This %s is the entire %s %s.</p> "%(display_knowl('mf.siegel.newform_subspace','newform subspace'),
                                                          display_knowl('mf.siegel.newspace','newspace'),self.display_newspace())
        return desc

    def defining_polynomial(self, separator=''):
        if self.field_poly:
            return raw_typeset_poly(self.field_poly, superscript=True, extra=separator)
        return None

    def Qnu(self):
        if self.field_poly_root_of_unity != 0 or self.single_generator:
            return ""
        else:
            return r"\(\Q(\nu)\)"

    def Qeq(self):
        if self.field_poly_root_of_unity != 0 or self.single_generator:
            return ""
        else:
            return r"\(=\)"

    @property
    def _nu_latex(self):
        if self.field_poly_is_cyclotomic:
            if self.field_poly_root_of_unity == 4:
                return 'i'
            else:
                return r"\zeta_{%s}" % self.field_poly_root_of_unity
        else:
            return r"\nu"

    @property
    def _nu_var(self):
        if self.field_poly_is_cyclotomic:
            if self.field_poly_root_of_unity == 4:
                return 'i'
            else:
                return r"zeta%s" % self.field_poly_root_of_unity
        else:
            return r"nu"

    @property
    def _zeta_print(self):
        # This will often be the same as _nu_var, since self.hecke_ring_cyclotomic_generator
        # is often the same as field_poly_root_of_unity
        m = self.hecke_ring_cyclotomic_generator
        if m == 4:
            return 'i'
        elif m is None or m == 0:
            raise ValueError
        else:
            return r"zeta%s" % m

    def _make_table(self, basis):
        s = '<table class="coeff_ring_basis">\n'
        for LHS, RHS in basis:
            s += r'<tr><td class="LHS">%s</td><td class="eq">\(=\)</td><td class="RHS">%s</td></tr>'%(LHS, RHS) + '\n'
        return s + "</table>"

    def _order_basis_forward(self):
        basis = []
        for i, (num, den) in enumerate(zip(self.hecke_ring_numerators, self.hecke_ring_denominators)):
            if i == 0:
                continue
            basis.append(
                (rf'\(\beta_{{{i}}}\)',
                 raw_typeset_poly(num, denominator=den, var=self._nu_var, superscript=True, final_rawvar='v'))
            )
        return self._make_table(basis)

    def _order_basis_inverse(self):
        basis = []
        for i, (num, den) in enumerate(zip(self.hecke_ring_inverse_numerators[1:], self.hecke_ring_inverse_denominators[1:])):
            if i == 0:
                nupow = r'\(%s\)' % self._nu_latex
            else:
                nupow = r'\(%s^{%s}\)' % (self._nu_latex, i+1)
            basis.append(
                (nupow,
                 raw_typeset_poly(num, denominator=den, var='beta', superscript=False, final_rawvar='b'))
            )
        return self._make_table(basis)

    def order_basis(self):
        # display the Hecke order, defining the variables used in the exact q-expansion display
        html = r"""
<script>
function switch_basis(btype) {
    $('.forward-basis').hide();
    $('.inverse-basis').hide();
    $('.'+btype).show();
}
</script>
<div class="forward-basis%s">
%s
<div class="toggle">
  <p><a onclick="switch_basis('inverse-basis'); return false" href='#'>Display \(%s^j\) in terms of \(\beta_i\)</a></p>
</div>
</div>
<div class="inverse-basis%s">
%s
<div class="toggle">
  <p><a onclick="switch_basis('forward-basis'); return false" href='#'>Display \(\beta_i\) in terms of \(%s^j\)</a></p>
</div>
</div>"""
        forward_size = inverse_size = 0
        for num, den in zip(self.hecke_ring_numerators, self.hecke_ring_denominators):
            forward_size += sum(len(str(c)) for c in num if c) + len(str(den))
        for num, den in zip(self.hecke_ring_inverse_numerators, self.hecke_ring_inverse_denominators):
            inverse_size += sum(len(str(c)) for c in num if c) + len(str(den))
        if len(self.hecke_ring_numerators) > 3 and forward_size > 240 and 2*inverse_size < forward_size:
            return html % (" nodisplay", self._order_basis_forward(), self._nu_latex, "", self._order_basis_inverse(), self._nu_latex)
        else:
            return html % ("", self._order_basis_forward(), self._nu_latex, " nodisplay", self._order_basis_inverse(), self._nu_latex)

    def order_gen(self):
        if self.field_poly_root_of_unity == 4:
            return r'\(i = \sqrt{-1}\)'
        elif (self.hecke_ring_power_basis or self.qexp_converted) and self.field_poly_is_cyclotomic:
            return r'a primitive root of unity \(\zeta_{%s}\)' % self.field_poly_root_of_unity
        elif self.dim == 2:
            c, b, a = map(ZZ, self.field_poly)
            D = b**2 - 4*a*c
            d = integer_squarefree_part(D)
            s = (D//d).isqrt()
            if self.hecke_ring_power_basis:
                k, l = ZZ(0), ZZ(1)
            else:
                k, l = map(ZZ, self.hecke_ring_numerators[1])
                k = k / self.hecke_ring_denominators[1]
                l = l / self.hecke_ring_denominators[1]
            beta = vector((k - (b*l)/(2*a), ((s*l)/(2*a)).abs()))
            den = lcm(beta[0].denom(), beta[1].denom())
            beta *= den
            if d == -1:
                Sqrt = 'i'
            else:
                Sqrt = r'\sqrt{%s}' % d
            if beta[1] != 1:
                Sqrt = r'%s%s' % (beta[1], Sqrt)
            if beta[0] == 0:
                Num = Sqrt
            else:
                Num = r'%s + %s' % (beta[0], Sqrt)
            if den == 1:
                Frac = Num
            else:
                Frac = r'\frac{1}{%s}(%s)' % (den, Num)
            return r'\(\beta = %s\)' % Frac
        elif self.hecke_ring_power_basis:
            return r'a root \(\beta\) of the polynomial %s' % (self.defining_polynomial())
        else:
            if self.dim <= 5:
                betas = ",".join(r"\beta_%s" % (i) for i in range(1, self.dim))
            else:
                betas = r"\beta_1,\ldots,\beta_{%s}" % (self.dim - 1)
            return r'a basis \(1,%s\) for the coefficient ring described below' % (betas)

    def order_gen_below(self):
        m = self.field_poly_root_of_unity
        if m == 0:
            return r" in terms of a root \(\nu\) of %s" % self.defining_polynomial(separator=":")
        elif self.field_poly_is_real_cyclotomic:
            return r" in terms of \(\nu = \zeta_{%s} + \zeta_{%s}^{-1}\):" % (m, m)
        else:
            return ""

    @property
    def _PrintRing(self):
        # the order='negdeglex' assures constant terms come first
        # univariate polynomial rings don't support order,
        # we work around it by introducing a dummy variable
        m = self.hecke_ring_cyclotomic_generator
        if m is not None and m != 0:
            return PolynomialRing(QQ, [self._zeta_print, 'dummy'], order = 'negdeglex')
        elif self.single_generator:
            if (self.hecke_ring_power_basis or self.qexp_converted) and self.field_poly_is_cyclotomic:
                return PolynomialRing(QQ, [self._nu_var, 'dummy'], order = 'negdeglex')
            else:
                return PolynomialRing(QQ, ['beta', 'dummy'], order = 'negdeglex')
        else:
            return PolynomialRing(QQ, ['beta%s' % i for i in range(1, self.dim)], order = 'negdeglex')

    @property
    def _Rgens(self):
        R = self._PrintRing
        if self.single_generator:
            beta = R.gen(0)
            return [beta**i for i in range(self.dim)]
        else:
            return [1] + list(R.gens())

    def _elt(self, data):
        """
        Returns an element of a polynomial ring whose print representation
        agrees with the specified data
        """
        m = self.hecke_ring_cyclotomic_generator
        if m is None or m == 0:
            # normal representation: as a list of coefficients
            return sum(c * gen for c, gen in zip(data, self._Rgens))
        else:
            # sum of powers of zeta_m
            zeta = self._PrintRing.gen(0)
            return sum(c * zeta**e for c,e in data)

    @property
    def dual_link(self):
        dlabel = self.label + '.' + self.dual_label
        d_url = '/ModularForm/GL2/Q/holomorphic/' + dlabel.replace('.','/') + '/'
        return '<a href="%s">%s</a>'%(d_url, dlabel)

    @property
    def char_orbit_link(self):
        label = '%s.%s' % (self.level, self.char_orbit_label)
        return display_knowl('character.dirichlet.orbit_data', title=label, kwargs={'label':label})

    @property
    def char_conrey_link(self):
        if self.embedding_label is None:
            raise ValueError
        label = '%s.%s' % (self.level, self.embedding_label.split('.')[0])
        return display_knowl('character.dirichlet.data', title=label, kwargs={'label':label})

    def display_character(self):
        if self.char_order == 1:
            ord_deg_min = " (trivial)"
        else:
            ord_knowl = display_knowl('character.dirichlet.order', title='order')
            deg_knowl = display_knowl('character.dirichlet.degree', title='degree')
            min_knowl = ('not ' if not self.char_is_minimal else '') + display_knowl('character.dirichlet.minimal', title='minimal')
            ord_deg_min = r" (of %s \(%d\), %s \(%d\), %s)" % (ord_knowl, self.char_order, deg_knowl, self.char_degree, min_knowl)
        return self.char_orbit_link + ord_deg_min

    def display_character_values(self):
        gens = [r'      <td class="dark border-right border-bottom">\(n\)</td>']
        vals = [r'      <td class="dark border-right">\(\chi(n)\)</td>']
        for j, (g, chi_g) in enumerate(self.hecke_ring_character_values):
            if self.embedding_label is None:
                term = self._elt(chi_g)
                latexterm = latex(term)
            else:
                order = self.hecke_ring_cyclotomic_generator
                d = gcd(order, chi_g)
                order = order // d
                chi_g = chi_g // d
                if order == 1:
                    latexterm = '1'
                elif order == 2:
                    latexterm = '-1'
                else:
                    latexterm = r'e\left(\frac{%s}{%s}\right)'%(chi_g, order)
            color = "dark" if j%2 else "light"
            gens.append(r'      <td class="%s border-bottom">\(%s\)</td>'%(color, g))
            vals.append(r'      <td class="%s">\(%s\)</td>'%(color, latexterm))
        return '    <tr>\n%s    </tr>\n    <tr>\n%s    </tr>'%('\n'.join(gens), '\n'.join(vals))

    def display_inner_twists(self):
        twists = ['<table class="ntdata">', '<thead>', '  <tr>',
                  th_wrap('character.dirichlet.galois_orbit_label', 'Char'),
                  th_wrap('character.dirichlet.parity', 'Parity'),
                  th_wrap('character.dirichlet.order', 'Ord'),
                  th_wrap('mf.siegel.inner_twist_multiplicity', 'Mult'),
                  th_wrap('mf.siegel.self_twist_field', 'Type'),
                  '  </tr>', '</thead>', '<tbody>']
        self_twists = sorted([r for r in self.twists if r['self_twist_disc']], key = lambda r: r['conductor'])
        other_inner_twists = sorted([r for r in self.twists if r['target_label'] == self.label and not r['self_twist_disc']], key = lambda r: r['conductor'])
        inner_twists = self_twists + other_inner_twists
        for r in inner_twists:
            char_link = display_knowl('character.dirichlet.orbit_data', title=r['twisting_char_label'], kwargs={'label':r['twisting_char_label']})
            d = r['self_twist_disc']
            stdisc = 'inner' if not d else ('trivial' if d == 1 else 'self-twist by ' + quad_field_knowl(d))
            twists.append('  <tr>')
            twists.extend([td_wrapl(char_link), td_wrapl(parity_text(r['parity'])), td_wrapr(r['order']), td_wrapr(r['multiplicity']), td_wrapl(stdisc)])
            twists.append('  </tr>')
        twists.extend(['</tbody>', '</table>'])
        return '\n'.join(twists)

    # ------------------------------------------------------------------ Hecke polynomials and kernels
    # Computed from the eigenvalues of T(p) stored in smf_hecke_nf (orbits of degree <= 20); there is
    # no stored table of characteristic polynomials or Hecke cutters for Siegel forms.
    @staticmethod
    def _lambda_p_elements(h):
        """{p: lambda_p as an element of the coefficient field} for an smf_hecke_nf row h"""
        poly = PolynomialRing(QQ, 'x')([QQ(c) for c in h['field_poly']])
        if poly.degree() == 1:
            nu = -poly[0] / poly[1]
            K = QQ
        else:
            K = NumberField(poly, 'nu')
            nu = K.gen()
        if h.get('hecke_ring_numerators'):
            basis = [sum(QQ(c) * nu**i for i, c in enumerate(num)) / den
                     for num, den in zip(h['hecke_ring_numerators'], h['hecke_ring_denominators'])]
        else:
            basis = [nu**i for i in range(poly.degree())]
        out = {}
        for p, v in zip(prime_range(1000), h.get('lambda_p') or []):
            if v is None or v == 'NULL':
                continue
            out[p] = K(sum(QQ(c) * b for c, b in zip(v, basis)))
        return out

    @lazy_attribute
    def _space_lambda_p(self):
        """{hecke_orbit_code: {p: lambda_p}} for the orbits of the newspace, or None if one of them
        has no stored eigenvalues (or the newspace is not complete)"""
        forms = list(db.smf_newforms.search({'space_label': self.space_label}, ['hecke_orbit_code']))
        num = db.smf_newspaces.lucky({'label': self.space_label}, 'num_forms')
        if not forms or (num is not None and len(forms) != num):
            return None
        rows = list(db.smf_hecke_nf.search({'hecke_orbit_code': {'$in': [f['hecke_orbit_code'] for f in forms]}},
                                           ['hecke_orbit_code', 'field_poly', 'hecke_ring_numerators',
                                            'hecke_ring_denominators', 'lambda_p']))
        if len(rows) != len(forms):
            return None
        return {h['hecke_orbit_code']: self._lambda_p_elements(h) for h in rows}

    @lazy_attribute
    def _own_lambda_p(self):
        if self._space_lambda_p is not None and self.hecke_orbit_code in self._space_lambda_p:
            return self._space_lambda_p[self.hecke_orbit_code]
        h = db.smf_hecke_nf.lucky({'hecke_orbit_code': self.hecke_orbit_code},
                                  ['field_poly', 'hecke_ring_numerators', 'hecke_ring_denominators', 'lambda_p'])
        return self._lambda_p_elements(h) if h else None

    # PARI: faster than Sage's own charpoly of a number field element, which in Sage 10.3 can also be
    # wrong in degree above 25
    @staticmethod
    def _minpoly(x):
        R = PolynomialRing(QQ, 'T')
        return R.gen() - x if x in QQ else R([QQ(c) for c in pari(x).minpoly().Vecrev()])

    @staticmethod
    def _charpoly(x):
        R = PolynomialRing(QQ, 'T')
        return R.gen() - x if x in QQ else R([QQ(c) for c in pari(x).charpoly().Vecrev()])

    @lazy_attribute
    def hecke_cutters(self):
        """[(p, coefficients of the minimal polynomial of lambda_p)] for the fewest primes p not
        dividing the level, taken in increasing order, whose kernels cut this orbit out of the
        newspace; [] if it is the only orbit; None if it cannot be computed"""
        lam = self._space_lambda_p
        if lam is None:
            return None
        own = lam[self.hecke_orbit_code]
        others = [code for code in lam if code != self.hecke_orbit_code]
        cutters = []
        for p in sorted(own):
            if not others:
                break
            if self.level % p == 0:
                continue
            P = self._minpoly(own[p])
            still = [code for code in others if p in lam[code] and self._minpoly(lam[code][p]) == P]
            if len(still) < len(others):
                cutters.append((p, [int(c) for c in P.change_ring(ZZ).list()]))
                others = still
        return cutters if not others else None

    def display_siegel_hecke_charpolys(self, num_disp=5):
        """A table of the characteristic polynomials F_p(T) of T(p) on the newform subspace, for the
        primes p with a stored eigenvalue and a Hecke operator T(p) (not the p | N of the principal
        family, see no_hecke_at); the first num_disp shown, the others behind a link"""
        lam = self._own_lambda_p
        if not lam:
            return None
        primes = [p for p in sorted(lam) if not self.no_hecke_at(p)]
        if not primes:
            return None
        # above degree 12 the hidden rows take seconds each: compute them only on request
        lazy = self.dim > 12 and request.args.get('charpolys') != 'all'
        rows = []
        for i, p in enumerate(primes):
            if lazy and i >= num_disp:
                break
            F = self._charpoly(lam[p]).change_ring(ZZ)
            factors = [(g, e) for g, e in F.factor()]
            factors.sort(key=lambda t: (t[0].degree(), t[1]))
            cls = '' if i < num_disp else ' class="cpmore nodisplay"'
            rows.append('<tr%s><td>\\(%s\\)</td><td>%s</td></tr>' % (cls, p, raw_typeset_poly_factor(factors, decreasing=True)))
        out = ['<table class="ntdata">', '<thead><tr><th>\\(p\\)</th><th>\\(F_p(T)\\)</th></tr></thead>', '<tbody>']
        out += rows + ['</tbody>', '</table>']
        if lazy and len(primes) > num_disp:
            out.append('<p><a href="?charpolys=all#heckecharpolys">show all %d primes</a> (slow at this degree)</p>' % len(primes))
        elif len(rows) > num_disp:
            out.append('<p><a class="cpless" href="#" onclick="$(\'.cpmore\').show(); $(\'.cpless\').hide(); return false;">show all %d primes</a>'
                       '<a class="cpmore nodisplay" href="#" onclick="$(\'.cpmore\').hide(); $(\'.cpless\').show(); return false;">show fewer</a></p>' % len(rows))
        return '\n'.join(out)

    # ------------------------------------------------------------------ complex embeddings
    @lazy_attribute
    def _embeddings(self):
        """[(label, root, {p: iota(lambda_p)})] for the complex embeddings iota of the coefficient
        field, ordered by the vector of the iota(lambda_p) (real part, then imaginary part), from the
        eigenvalues stored in smf_hecke_nf; None if there are none"""
        from sage.all import ComplexField
        h = db.smf_hecke_nf.lucky({'hecke_orbit_code': self.hecke_orbit_code},
                                  ['field_poly', 'hecke_ring_numerators', 'hecke_ring_denominators', 'lambda_p'])
        if not h or not h.get('lambda_p'):
            return None
        lam = self._own_lambda_p      # the same elements as the Hecke tables, computed once
        if not lam:
            return None
        CC = ComplexField(100)
        poly = PolynomialRing(QQ, 'x')([QQ(c) for c in h['field_poly']])
        if poly.degree() == 1:
            embs = [(CC(-poly[0] / poly[1]), {p: CC(x) for p, x in lam.items()})]
        else:
            K = next(iter(lam.values())).parent()
            embs = []
            for sigma in K.embeddings(CC):
                embs.append((sigma(K.gen()), {p: sigma(x) for p, x in lam.items()}))
        key = lambda e: [(float(e[1][p].real()), float(e[1][p].imag())) for p in sorted(e[1])]
        embs.sort(key=key)
        return [('%s.1.%d' % (self.label, i + 1), root, vals) for i, (root, vals) in enumerate(embs)]

    @staticmethod
    def _display_cc(z, digits=6):
        re, im = z.real(), z.imag()
        def f(x):
            s = ('%.' + str(digits) + 'f') % float(x)
            return s if not s.startswith('-0.' + '0' * digits) else s[1:]
        if abs(im) < 10**(-digits):
            return f(re)
        return '%s %s %si' % (f(re), '-' if im < 0 else '+', f(abs(im)))

    def display_embeddings(self, num_cols=6):
        """Tables of the complex embeddings iota: label, root of the defining polynomial, and the
        images of lambda_p, as values or normalized by p^(w/2), w = 2k + j - 3 (|.| <= 4 at the good
        primes, by Ramanujan); num_cols primes shown, the others behind a link"""
        embs = self._embeddings
        if not embs:
            return None
        k, j = self.weight
        w = 2 * k + j - 3
        # no column for the p | N of the principal family, which have no Hecke operator (see
        # no_hecke_at); the order of the embeddings, and so their labels, is left as it is
        primes = [p for p in sorted(embs[0][2]) if not self.no_hecke_at(p)]
        more = lambda i: ' class="emmore nodisplay"' if i >= num_cols else ''
        tables = []
        for norm in (False, True):
            t = ['<div class="table-scroll-wrapper %s">' % ('emnorm nodisplay' if norm else 'emval'),
                 '<table class="ntdata">', '<thead><tr>',
                 '<th>%s</th>' % display_knowl('mf.siegel.embedding_label', title='Label')]
            if self.dim > 1:
                t.append('<th>%s</th>' % display_knowl('mf.siegel.root', title='Root'))
            t += ['<th%s>\\(%s\\)</th>' % (more(i), (r'\iota(\lambda_{%s})/%s^{%s/2}' % (p, p, w)) if norm else (r'\iota(\lambda_{%s})' % p))
                  for i, p in enumerate(primes)]
            t += ['</tr></thead>', '<tbody>']
            for label, root, vals in embs:
                row = '<tr><td>%s</td>' % label
                if self.dim > 1:
                    row += '<td>\\(%s\\)</td>' % self._display_cc(root)
                for i, p in enumerate(primes):
                    z = vals[p] / (vals[p].parent()(p) ** (QQ(w) / 2)) if norm else vals[p]
                    row += '<td align="right"%s>\\(%s\\)</td>' % (more(i), self._display_cc(z))
                t.append(row + '</tr>')
            t += ['</tbody>', '</table>', '</div>']
            tables += t
        links = ['<p>',
                 '<span class="emval"><b>values</b> &middot; <a href="#" onclick="$(\'.emval\').hide(); $(\'.emnorm\').show(); return false;">normalized by \\(p^{%d/2}\\)</a></span>' % w,
                 '<span class="emnorm nodisplay"><a href="#" onclick="$(\'.emnorm\').hide(); $(\'.emval\').show(); return false;">values</a> &middot; <b>normalized by \\(p^{%d/2}\\)</b></span>' % w]
        if len(primes) > num_cols:
            links += [' &middot; <a class="emless" href="#" onclick="$(\'.emmore\').show(); $(\'.emless\').hide(); return false;">all %d primes</a>' % len(primes),
                      '<a class="emmore nodisplay" href="#" onclick="$(\'.emmore\').hide(); $(\'.emless\').show(); return false;">first %d primes</a>' % num_cols]
        links.append('</p>')
        return '\n'.join(tables + links)

    @cached_method
    def display_hecke_char_polys(self, num_disp = 5):
        """
        Display a table of the characteristic polynomials of the Hecke operators
        for small primes. The number of primes presented by default is 5, although
        there is a "show more" / "show less" button to display all primes up to 97.
        The code for the table wrapping, scrolling etc. is common with many others
        and should be eventually replaced by a call to a single class/function with
        some parameters.

        INPUT:

        - ``num_disp`` - an integer, the number of characteristic polynomials to display by default.
        """

        hecke_polys_orbits = defaultdict(list)
        R = PolynomialRing(ZZ, 'T')
        for poly_item in db.mf_hecke_charpolys.search({'hecke_orbit_code': self.hecke_orbit_code}):
            hecke_polys_orbits[poly_item['p']] += [(R(f), e) for f, e in poly_item['charpoly_factorization']]
        if not hecke_polys_orbits:
            return None
        polys = ['<div style="max-width: 100%; overflow-x: auto;">',
                 '<table class="ntdata">', '<thead>', '  <tr>',
                 th_wrap('p', '$p$'),
                 th_wrap('charpoly', '$F_p(T)$'),
                 '  </tr>', '</thead>', '<tbody>']
        loop_count = 0
        for p, factorisation in hecke_polys_orbits.items():
            factorisation.sort(key=lambda elt: (elt[0].degree(), elt[1]))
            charpoly = raw_typeset_poly_factor(factorisation, decreasing=True)
            if loop_count < num_disp:
                polys.append('  <tr>')
            else:
                polys.append('  <tr class="more nodisplay">')
            polys.extend([td_wrapl('${}$'.format(p)), '<td>' + charpoly + '</td>'])
            polys.append('  </tr>')
            loop_count += 1
        if loop_count > num_disp:
            polys.append('''
                <tr class="less toggle">
                    <td colspan="{{colspan}}">
                      <a onclick="show_moreless(&quot;more&quot;); return true" href="#moreep">show more</a>
                    </td>
                </tr>
                <tr class="more toggle nodisplay">
                    <td colspan="{{colspan}}">
                      <a onclick="show_moreless(&quot;less&quot;); return true" href="#eptable">show less</a>
                    </td>
                </tr>
                ''')
            polys.extend(['</tbody>', '</table>', '</div>'])
        return '\n'.join(polys)

    def display_twists(self):
        if not self.twists:
            return '<p>Twists of this newform have not been computed.</p>'

        def twist_type(r):
            d = r['self_twist_disc']
            return '' if r['target_label'] != self.label else ('inner' if not d else ('trivial' if d == 1 else 'self'))

        twists1 = ['<table class="ntdata" style="float: left">', '<thead>',
                   '<tr><th colspan=8>&emsp;&emsp;&emsp;&emsp;&emsp;&emsp;&emsp;By %s</th></tr>'% display_knowl('mf.siegel.twist','twisting character orbit'), '<tr>',
                  th_wrap('character.dirichlet.galois_orbit_label', 'Char'),
                  th_wrap('character.dirichlet.parity', 'Parity'),
                  th_wrap('character.dirichlet.order', 'Ord'),
                  th_wrap('mf.siegel.twist_multiplicity', 'Mult'),
                  th_wrap('mf.siegel.self_twist_field', 'Type'),
                  th_wrap('mf.siegel.twist', 'Twist'),
                  th_wrap('mf.siegel.twist_minimal', 'Min'),
                  th_wrap('mf.siegel.dimension', 'Dim'),
                  '</tr>', '</thead>', '<tbody>']

        for r in sorted(self.twists, key=lambda x: [x['conductor'], x['twisting_char_orbit'], x['target_level'], x['target_char_orbit'], x['target_hecke_orbit']]):
            minimality = '&check;' if r['target_label'] == self.minimal_twist else 'yes' if r['target_is_minimal'] else ''
            char_link = display_knowl('character.dirichlet.orbit_data', title=r['twisting_char_label'], kwargs={'label':r['twisting_char_label']})
            target_link = '<a href="%s">%s</a>' % (smf_newform_url(r['target_label']), r['target_label'])
            twists1.append('<tr>')
            twists1.extend([td_wrapl(char_link), td_wrapl(parity_text(r['parity'])), td_wrapr(r['order']), td_wrapr(r['multiplicity']), td_wrapl(twist_type(r)),
                            td_wrapl(target_link), td_wrapc(minimality), td_wrapr(r['target_dim'])])
            twists1.append('</tr>')
        twists1.extend(['</tbody>', '</table>'])

        twists2 = ['<table class="ntdata" style="float: left">', '<thead>',
                   '<tr><th colspan=8>&emsp;&emsp;&emsp;&emsp;&emsp;&emsp;&emsp;&emsp;By %s</th></tr>'% display_knowl('mf.siegel.twist','twisted newform orbit'), '<tr>',
                  th_wrap('mf.siegel.twist', 'Twist'),
                  th_wrap('mf.siegel.twist_minimal', 'Min'),
                  th_wrap('mf.siegel.dimension', 'Dim'),
                  th_wrap('character.dirichlet.galois_orbit_label', 'Char'),
                  th_wrap('character.dirichlet.parity', 'Parity'),
                  th_wrap('character.dirichlet.order', 'Ord'),
                  th_wrap('mf.siegel.twist_multiplicity', 'Mult'),
                  th_wrap('mf.siegel.self_twist_field', 'Type'),
                  '</tr>', '</thead>', '<tbody>']
        for r in sorted(self.twists, key = lambda x: [x['target_level'],x['target_char_orbit'],x['target_hecke_orbit'],x['conductor'],x['twisting_char_orbit']]):
            minimality = '&check;' if r['target_label'] == self.minimal_twist else 'yes' if r['target_is_minimal'] else ''
            char_link = display_knowl('character.dirichlet.orbit_data', title=r['twisting_char_label'], kwargs={'label':r['twisting_char_label']})
            target_link = '<a href="%s">%s</a>' % (smf_newform_url(r['target_label']), r['target_label'])
            twists2.append('<tr>')
            twists2.extend([td_wrapl(target_link), td_wrapc(minimality), td_wrapr(r['target_dim']),
                            td_wrapl(char_link), td_wrapl(parity_text(r['parity'])), td_wrapr(r['order']), td_wrapr(r['multiplicity']), td_wrapl(twist_type(r))])
            twists2.append('</tr>')
        twists2.extend(['</tbody>', '</table>'])

        return '\n'.join(twists1) + '\n<div style="float: left">&emsp;&emsp;&emsp;&emsp;</div>\n' + '\n'.join(twists2) + '\n<br clear="all" />\n'

    def display_embedded_twists(self):
        if not self.embedded_twists:
            return '<p>Twists of this newform have not been computed.</p>'
        if not self.embedding_label:
            return '' # we should only be called when embedding_label is set

        def twist_type(r):
            if r['target_hecke_orbit_code'] != self.hecke_orbit_code:
                return ''
            if r['twisting_char_label'] == '1.1':
                return 'trivial'
            if r['target_label'] != self.label + '.' + self.embedding_label:
                return 'inner'
            else:
                return 'CM' if r['parity'] < 0 else 'RM'

        def revcode(x):    # reverse encoding of newform orbit N.k.o.i for sorting (so N is in the high 24 bits not the low 24 bits)
            return ((x&((1<<24)-1))<<40) | (((x>>24)&((1<<12)-1))<<28) | (((x>>36)&((1<<16)-1))<<12) | (x>>52)

        twists1 = ['<table class="ntdata" style="float: left">', '<thead>',
                   '<tr><th colspan=8>&emsp;&emsp;&emsp;&emsp;&emsp;&emsp;&emsp;By %s</th></tr>'% display_knowl('mf.siegel.twist','twisting character'), '<tr>',
                  th_wrap('character.dirichlet.conrey', 'Char'),
                  th_wrap('character.dirichlet.parity', 'Parity'),
                  th_wrap('character.dirichlet.order', 'Ord'),
                  th_wrap('mf.siegel.self_twist_field', 'Type'),
                  th_wrap('mf.siegel.twist', 'Twist'),
                  th_wrap('mf.siegel.twist_minimal', 'Min'),
                  th_wrap('mf.siegel.dimension', 'Dim'),
                  '</tr>', '</thead>', '<tbody>']

        for r in sorted(self.embedded_twists, key = lambda x: [x['conductor'],x['twisting_conrey_index'],revcode(x['target_hecke_orbit_code']),x['target_conrey_index'],x['target_embedding_index']]):
            minimality = '&check;' if r['target_label'] == self.embedded_minimal_twist else 'yes' if r['target_is_minimal'] else ''
            char_link = display_knowl('character.dirichlet.data', title=r['twisting_char_label'], kwargs={'label':r['twisting_char_label']})
            target_link = '<a href="%s">%s</a>' % (smf_newform_url(r['target_label']), r['target_label'])
            twists1.append('<tr>')
            twists1.extend([td_wrapl(char_link), td_wrapl(parity_text(r['parity'])), td_wrapr(r['order']), td_wrapl(twist_type(r)),
                            td_wrapl(target_link), td_wrapc(minimality), td_wrapr(r['target_dim'])])
            twists1.append('</tr>')
        twists1.extend(['</tbody>', '</table>'])

        twists2 = ['<table class="ntdata" style="float: left">', '<thead>',
                   '<tr><th colspan=8>&emsp;&emsp;&emsp;&emsp;&emsp;&emsp;&emsp;&emsp;By %s</th></tr>'% display_knowl('mf.siegel.twist','twisted newform'), '<tr>',
                  th_wrap('mf.siegel.twist', 'Twist'),
                  th_wrap('mf.siegel.twist_minimal', 'Min'),
                  th_wrap('mf.siegel.dimension', 'Dim'),
                  th_wrap('character.dirichlet.conrey', 'Char'),
                  th_wrap('character.dirichlet.parity', 'Parity'),
                  th_wrap('character.dirichlet.order', 'Ord'),
                  th_wrap('mf.siegel.self_twist_field', 'Type'),
                  '</tr>', '</thead>', '<tbody>']

        for r in sorted(self.embedded_twists, key = lambda x: [revcode(x['target_hecke_orbit_code']),x['target_conrey_index'],x['target_embedding_index'],x['conductor'],x['twisting_conrey_index']]):
            minimality = '&check;' if r['target_label'] == self.embedded_minimal_twist else 'yes' if r['target_is_minimal'] else ''
            char_link = display_knowl('character.dirichlet.orbit_data', title=r['twisting_char_label'], kwargs={'label':r['twisting_char_label']})
            target_link = '<a href="%s">%s</a>' % (smf_newform_url(r['target_label']), r['target_label'])
            twists2.append('<tr>')
            twists2.extend([td_wrapl(target_link), td_wrapc(minimality), td_wrapr(r['target_dim']),
                            td_wrapl(char_link), td_wrapl(parity_text(r['parity'])), td_wrapr(r['order']), td_wrapl(twist_type(r))])
            twists2.append('</tr>')
        twists2.extend(['</tbody>', '</table>'])

        return '\n'.join(twists1) + '\n<div style="float: left">&emsp;&emsp;&emsp;&emsp;</div>\n' + '\n'.join(twists2) + '\n<br clear="all" />\n'

    def sato_tate_display(self):
        # sato_tate_group is NULL where the group is not known (and absent before the column exists)
        return st_display_knowl(self.sato_tate_group) if self.sato_tate_group else 'not computed'

    def q_expansion_cc(self, prec_max):
        eigseq = self.cc_data[self.embedding_m]['an_normalized']
        prec = min(max(eigseq.keys()) + 1, prec_max)
        if prec == 0:
            return r'\(O(1)\)'
        s = r'\(q'
        for j in range(2, prec):
            term = eigseq[j]
            latexterm = display_complex(term[0]*self.analytic_shift[j], term[1]*self.analytic_shift[j], 6, method = "round", parenthesis = True, try_halfinteger=False)
            if latexterm != '0':
                if latexterm == '1':
                    latexterm = ''
                elif latexterm == '-1':
                    latexterm = '-'
                latexterm += ' q^{%d}' % j
                if s != '' and latexterm[0] != '-':
                    latexterm = '+' + latexterm
                s += '' + latexterm + ' '
        # Work around bug in Sage's latex
        s = s.replace('betaq', 'beta q')
        return s + r'+O(q^{%d})\)' % prec

    def no_hecke_at(self, p):
        """In the principal family there is no Hecke operator T(p) at p | N (the values stored at
        p | N for the lifts are the level-1 formulas, not eigenvalues of the Hecke operators of
        Gamma(N)): the tables of eigenvalues, of characteristic polynomials F_p and of embeddings
        omit p.  The paramodular forms keep their p | N (genuine eigenvalues of T(p) on K(N))."""
        return self.family == 'P' and self.level > 1 and self.level % p == 0

    def hecke_eigenvalue(self, hecke_type, n):
        # Display the hecke eigenvalue of this hecke_type at place n. Will be inside \( \).
        m = self.hecke_ring_cyclotomic_generator
        evs = getattr(self, hecke_type)
        # T(p^2) and T(p^2, i) are stored for fewer primes than T(p), and not at every p | N
        if evs is None or n >= len(evs) or evs[n] in (None, 'NULL'):
            return ''
        ev = evs[n]
        if m is not None and m != 0:
            # sum of powers of zeta_m
            # convert into a normal representation
            def to_list(data):
                if not data:
                    return []
                out = [0]*(max(e for _, e in data) + 1)
                for c, e in data:
                    out[e] = c
                    return out
            coeffs = to_list(ev)
            return raw_typeset_ev(coeffs, superscript=True, var=self._zeta_print, final_rawvar='z')
        elif self.single_generator:
            var = str(self._PrintRing.gen(0))
            return raw_typeset_ev(ev, superscript=True, var=var, final_rawvar=var[0])
        else:
            # in this case str(self._PrintRing.gen(0)) = beta1
            # and thus the extra case
            return raw_typeset_ev(ev)

    def L_function(self, prec_max=10):
        # Display the L-function, truncating to precision prec_max. Will be inside \( \).
        prec = min(self.lfunc_prec, prec_max)
        m = self.hecke_ring_cyclotomic_generator
        if m is not None and m != 0:
            # sum of powers of zeta_m
            # convert into a normal representation
            def to_list(data):
                if not data:
                    return []
                out = [0]*(max(e for _, e in data) + 1)
                for c, e in data:
                    out[e] = c
                    return out
            coeffs = [to_list(data) for data in self.lfunc[:prec]]
            return raw_typeset_lfunc(coeffs, superscript=True, var=self._zeta_print, final_rawvar='z')
        elif self.single_generator:
            var = str(self._PrintRing.gen(0))
            return raw_typeset_lfunc(self.lfunc[:prec], superscript=True, var=var, final_rawvar=var[0])
        else:
            # in this case str(self._PrintRing.gen(0)) = beta1
            # and thus the extra case
            return raw_typeset_lfunc(self.lfunc[:prec])

    def trace_lfunction(self, prec_max=10):
        prec = min(self.texp_prec, prec_max)
        return raw_typeset_lfunc([[elt] for elt in self.texp[:prec]])

    def q_expansion(self, prec_max=10):
        # Display the q-expansion, truncating to precision prec_max.  Will be inside \( \).
        if self.embedding_label:
            return self.q_expansion_cc(prec_max)
        elif self.has_exact_qexp:
            def truncate(series, prec):
                return {k : series[k] for k in series.keys() if k[0] + k[1] < prec}
            prec = min(self.qexp_prec, prec_max)
            m = self.hecke_ring_cyclotomic_generator
            if m is not None and m != 0:
                # sum of powers of zeta_m
                # convert into a normal representation
                def to_list(data):
                    if not data:
                        return []
                    out = [0]*(max(e for _, e in data) + 1)
                    for c, e in data:
                        out[e] = c
                    return out
                coeffs = [to_list(data) for data in truncate(self.qexp, prec)]
                return raw_typeset_qexp(coeffs, superscript=True, var=self._zeta_print, final_rawvar='z')
            elif self.single_generator:
                var = str(self._PrintRing.gen(0))
                return raw_typeset_qexp(truncate(self.qexp, prec), superscript=True, var=var, final_rawvar=var[0])
            else:
                # in this case str(self._PrintRing.gen(0)) = beta1
                # and thus the extra case
                return raw_typeset_qexp(truncate(self.qexp,prec))

        else:
            return coeff_to_power_series([0,1], prec=2)._latex_()

    def fourier_normalization(self):
        """A sentence on how the stored Fourier coefficients are normalized (see smf_hecke_nf.qexp_*)."""
        P = getattr(self, 'fourier_prec', None)
        if P is None:
            return ""
        idx = getattr(self, 'fourier_order_index', None) or 1
        rational_only = getattr(self, 'fourier_ideal_index', None) is None    # no maximal order of the field
        jdx = getattr(self, 'fourier_ideal_index', None) or 1
        ring = display_knowl('mf.siegel.coefficient_ring', title='coefficient ring')
        s = r"The coefficients \(a(T)\) with \(T = [a, b, c]\), \(a + c/N \lt %s\), are stored. " % P
        if idx == 1:
            o = r"the %s \(\mathcal{O}\)" % ring
            O = r"\mathcal{O}"
        else:
            s += (r"They generate a module \(I\) over the %s \(\mathcal{O}\), whose order \(\mathcal{O}' = \{x : x I \subseteq I\}\) "
                  r"contains \(\mathcal{O}\) with index \(%s\); they are written in the basis \(1, %s\) of \(\mathcal{O}'\) below. ") % (ring, idx, self._fourier_gamma_names())
            o = r"\(\mathcal{O}'\)"
            O = r"\mathcal{O}'"
        if self.weight[1]:
            s += r"Here the coefficients are the components of all the \(a(T)\). "
        if rational_only:
            return s + (r"They are scaled by a rational number so that their coordinates in the basis of the %s are coprime integers, "
                        r"the first nonzero coordinate at the index of least discriminant being positive: this determines the form up to sign. "
                        r"The finer normalization by an element of the coefficient field needs the ring of integers, the class group and the units of the field, "
                        r"which were not computed (the class group and units are computed under GRH, within 24 hours).") % ring
        if jdx == 1:
            return s + r"They are normalized to generate %s: this determines the form up to a unit of \(%s\)." % (o, O)
        return s + (r"No multiple of the form has coefficients generating %s, as \(I\) is not a principal ideal of \(%s\). "
                    r"They are normalized to generate an integral ideal \(J\) of \(%s\) of least index \([%s : J] = %s\) among the multiples \(cI\) "
                    r"(the least in Hermite normal form if there are several; \(J\) is in the download): this determines the form up to a unit of \(%s\).") % (o, O, O, O, jdx, O)

    def fourier_normalization_condition(self):
        """One line on what the normalization of the stored Fourier coefficients rests on
        (smf_hecke_nf.qexp_normalization): GRH, or only the rational scaling; empty otherwise."""
        kind = getattr(self, 'fourier_normalization_kind', None)
        norm = display_knowl('mf.siegel.fourier_coefficients.normalization', title='normalization')
        if kind == 'GRH':
            return "The %s assumes GRH: the class group and units of the coefficient field were computed without certification." % norm
        if kind == 'rational':
            return "The %s is only a rational scaling, as the class group and units of the coefficient field are not available." % norm
        return ""

    def _fourier_gamma_names(self):
        d = len(self.fourier_order)
        if d == 2:
            return r"\gamma"
        if d <= 4:
            return ", ".join(r"\gamma_{%s}" % i for i in range(1, d))
        return r"\gamma_1, \ldots, \gamma_{%s}" % (d - 1)

    @lazy_attribute
    def _fourier_ring(self):
        """(polynomial ring for printing, its generators 1, gamma_1, ...) for the basis of the
        stored Fourier coefficients: that of the coefficient ring unless O' is larger."""
        if (getattr(self, 'fourier_order_index', None) or 1) == 1:
            return None
        d = len(self.fourier_order)
        R = PolynomialRing(QQ, ['gamma', 'dummy'] if d == 2 else ['gamma%s' % i for i in range(1, d)], order='negdeglex')
        return R, [1] + list(R.gens()[:d - 1])

    def _fourier_elt(self, coeff):
        if self._fourier_ring is None:
            return self._elt(coeff)
        return sum(c * g for c, g in zip(coeff, self._fourier_ring[1]))

    def _coeff_tex(self, coeff):
        """TeX of a stored coefficient: an element of the coefficient field, or for weight
        det^k Sym^j (j > 0) the column of its j + 1 components (the coefficients of x^j, x^(j-1) y,
        ..., y^j of the polynomial P(x, y))."""
        if self.weight[1] == 0:
            return latex(self._fourier_elt(coeff))
        return r"\begin{pmatrix} %s \end{pmatrix}" % r" \\ ".join(latex(self._fourier_elt(c)) for c in coeff)

    @lazy_attribute
    def fourier_vector_note(self):
        """For weight det^k Sym^j, j > 0: how a coefficient is written (empty for scalar weight)."""
        k, j = self.weight
        if j == 0:
            return ""
        mons = [("x^{%d}" % (j - i) if j - i > 1 else ("x" if j - i == 1 else "")) + ("y^{%d}" % i if i > 1 else ("y" if i == 1 else "")) for i in range(j + 1)]
        return (r"The weight is \(\det^{%d} \mathrm{Sym}^{%d}\), realized on the polynomials \(P(x, y)\) of degree %d with "
                r"\(\rho(g) P(x, y) = \det(g)^{%d} P((x, y)\, g)\); a coefficient \(a(T)\) is shown as the column of the "
                r"coefficients of \(%s\) in \(P\)%s.  For \(U \in \mathrm{GL}_2(\mathbb{Z})\) with \(N \mid U_{12}\), "
                r"\(a(U^t T U) = \rho(U^t)\, a(T)\).") % (
                    k, j, j, k, ", ".join(mons),
                    r" (for \(j = 2\), \(P = (x, y)\, M (x, y)^t\) for the symmetric matrix \(M = a(T)\), "
                    r"so the column is \(M_{11}, 2M_{12}, M_{22}\))" if j == 2 else "")

    def fourier_order_basis(self):
        """A table giving the basis 1, gamma_1, ... of O' in terms of the basis of the coefficient ring."""
        if self._fourier_ring is None:
            return ""
        F = self.hecke_ring_numerators and len(self.hecke_ring_numerators) > 1
        R = PolynomialRing(QQ, 'x')
        K = NumberField(R(self.field_poly), 'nu')
        to_K = lambda num, den: sum(QQ(c) * K.gen()**i for i, c in enumerate(num)) / den
        B = Matrix(QQ, [list(to_K(n, d)) for n, d in zip(self.hecke_ring_numerators, self.hecke_ring_denominators)]) if F else None
        rows = []
        names = [g for g in self._fourier_ring[1][1:]]
        for g, (num, den) in zip(names, self.fourier_order[1:]):
            y = to_K(num, den)
            c = vector(QQ, list(y)) * B.inverse() if B is not None else vector(QQ, list(y))
            rows.append((r"\(%s\)" % latex(g), r"\(%s\)" % latex(self._elt(list(c)))))
        return self._make_table(rows)

    # ------------------------------------------------------------------ the short expansions
    # smf_qexp_short holds a(T) at every T = [n, r, N m] with n, m <= B (fill_qexp_short.py).  The
    # page shows F = sum a(n, r, m) q_1^n q_12^r q_2^(N m), q_1 = e(tau), q_12 = e(z), q_2 = e(omega),
    # in two views: the Fourier-Jacobi coefficients phi_m (F = sum_m phi_m(tau, z) q_2^(N m)) and the
    # full expansion.  Each is cut at the last complete level within QEXP_BUDGET characters of
    # TeX; coefficients and the Laurent polynomials in q_12 are compressed as on the classical pages.
    QEXP_BUDGET = 2000
    QEXP_ZTHRESH = 150
    QEXP_MMAX = 3      # the views show phi_1, ..., phi_3 and the full expansion up to n, m <= 3

    @lazy_attribute
    def has_short_qexp(self):
        return self.weight[1] == 0 and db.smf_qexp_short.exists({'hecke_orbit_code': self.hecke_orbit_code})

    @lazy_attribute
    def _short_qexp(self):
        # only the rows with m <= QEXP_MMAX are displayed: trace = n + N m <= 7 + N QEXP_MMAX
        N = self.level
        query = {'hecke_orbit_code': self.hecke_orbit_code, 'trace': {'$lte': 7 + N * self.QEXP_MMAX}}
        return {(r['qf'][0], r['qf'][1], r['qf'][2] // N): r['coeff']
                for r in db.smf_qexp_short.search(query, ['qf', 'coeff'])}

    @lazy_attribute
    def short_qexp_bound(self):
        """the largest B such that every a(n, r, m) with n <= B and m <= QEXP_MMAX is stored"""
        return max((n for n, _, m in self._short_qexp if m == 1), default=0)

    def _qexp_coeff_tex(self, coeff):
        """(sign, TeX of |a|, single term) for the coefficient a, compressed"""
        x = self._fourier_elt(coeff)
        if x in QQ:
            c = ZZ(x)
            return ('-' if c < 0 else '+'), compress_int(abs(c))[0], True
        p = x.change_ring(ZZ)
        lead = p.monomial_coefficient(p.monomials()[0]) if p.number_of_terms() == 1 else None
        if lead is not None:
            q = p / lead
            body = latex(q) if abs(lead) == 1 else compress_int(abs(lead))[0] + " " + latex(q)
            return ('-' if lead < 0 else '+'), body, True
        return '+', compress_multipolynomial(p, 30), False

    def _qexp_term(self, coeff, mono):
        sign, body, single = self._qexp_coeff_tex(coeff)
        if not single:
            return '+', r'\left(%s\right)%s' % (body, mono)
        if body == '1' and mono:
            body = ''
        return sign, body + mono

    @staticmethod
    def _qexp_join(terms):
        out = ''
        for sign, body in terms:
            if out:
                out += ' %s %s' % (sign, body)
            else:
                out = ('-' if sign == '-' else '') + body
        return out

    def _qexp_pair(self, r):
        if r == 0:
            return ''
        op = '-' if self.weight[0] % 2 else '+'
        e = '' if r == 1 else '^{%d}' % r
        return r'(q_{12}%s %s q_{12}^{-%d})' % (e, op, r)

    @cached_method
    def _qexp_zpoly(self, n, m):
        """the coefficient of q_1^n q_2^(N m): a Laurent polynomial in q_12, written with the pairs
        +-r (a(n, -r, m) = (-1)^k a(n, r, m)), compressed after QEXP_ZTHRESH characters"""
        N, A = self.level, self._short_qexp
        terms = []
        r = 0
        while 4 * N * n * m - r * r > 0:
            v = A.get((n, r, m))
            if v is not None and any(v):
                terms.append(self._qexp_term(v, self._qexp_pair(r)))
            r += 1
        if not terms:
            return None
        if len(terms) > 2:
            tail = ' %s %s' % terms[-1]
            head = []
            for t in terms[:-1]:
                if head and len(self._qexp_join(head + [t])) + len(tail) > self.QEXP_ZTHRESH:
                    return r'\left(%s + \cdots%s\right)' % (self._qexp_join(head), tail)
                head.append(t)
        return r'\left(%s\right)' % self._qexp_join(terms)

    @staticmethod
    def _qexp_pow(v, e):
        return '' if e == 0 else (v if e == 1 else '%s^{%d}' % (v, e))

    def _qexp_fit(self, render, bmax):
        """render(b) for the largest b <= bmax within QEXP_BUDGET (at least b = 1)"""
        best = None
        for b in range(1, bmax + 1):
            s = render(b)
            if best is not None and len(s) > self.QEXP_BUDGET:
                break
            best = s
        return best or ''

    def fourier_jacobi_display(self, m):
        """TeX of phi_m, the coefficient of q_2^(N m)"""
        def render(nmax):
            terms = []
            for n in range(1, nmax + 1):
                z = self._qexp_zpoly(n, m)
                if z:
                    terms.append(('+', z + self._qexp_pow('q_1', n)))
            return (self._qexp_join(terms) or '0') + r' + O(q_1^{%d})' % (nmax + 1)
        return self._qexp_fit(render, self.short_qexp_bound)

    def full_qexp_display(self):
        """TeX of F, by levels max(n, m) <= b, b <= QEXP_MMAX"""
        N = self.level
        def render(b):
            terms = []
            for n, m in sorted([(n, m) for n in range(1, b + 1) for m in range(1, b + 1)],
                               key=lambda t: (max(t), t[0] + t[1], t[1], t[0])):
                z = self._qexp_zpoly(n, m)
                if z:
                    terms.append(('+', z + self._qexp_pow('q_1', n) + self._qexp_pow('q_2', N * m)))
            return (self._qexp_join(terms) or '0') + r' + O(q_1^{%d}, q_2^{%d})' % (b + 1, N * (b + 1))
        return self._qexp_fit(render, min(self.short_qexp_bound, self.QEXP_MMAX))

    # ------------------------------------------------------------------ coefficient lookup
    def _class_value(self, key, sign, t=None):
        """a(T) for T = t = (a, b, m) in the class key = (qf_legendre, qf_tag) with sign s
        (reduce_signed), as a coordinate list (for weight det^k Sym^j, j > 0, the list of its j + 1
        components), and the stored representative; (None, None) if the class is not stored"""
        from .qexp_reduction import reduce_signed, class_transform, act
        N, (k, j) = self.level, self.weight
        legendre, tag = [int(x) for x in key[0]], [int(x) for x in key[1]]
        rep = db.smf_qexp_reduction.lucky({'level': N, 'family': self.family, 'qf_legendre': legendre, 'qf_tag': tag},
                                          ['qf_orbit_rep', 'index'])
        c = db.smf_qexp_coeffs.lucky({'hecke_orbit_code': self.hecke_orbit_code, 'qf_legendre': legendre, 'qf_tag': tag}, 'coeff')
        if rep is None or c is None:
            return None, None
        r = rep['qf_orbit_rep']
        if j > 0:
            U = class_transform(t, (r[0], r[1], r[2] // N), N)
            if U is None:
                return None, None
            return act(c, U, k, j), r
        _, _, sr = reduce_signed((r[0], r[1], r[2] // N), N)
        sr = sr or 1
        if sign == 0:
            return ([0] * len(c) if k % 2 else [sr**k * x for x in c]), r
        return [(sign * sr)**k * x for x in c], r

    def fourier_lookup(self, text):
        """The coefficient a(T) at T = [a, b, c] given as text 'a,b,c': a dict with the form,
        its discriminant, the TeX of a(T) and its class representative, or an error message."""
        from .qexp_reduction import reduce_signed
        N = self.level
        try:
            a, b, c = [int(x) for x in text.replace('[', '').replace(']', '').replace('(', '').replace(')', '').replace(' ', '').split(',')]
        except ValueError:
            return {'error': "Enter the form as three integers a,b,c, for the matrix [[a, b/2], [b/2, c]]."}
        out = {'T': [a, b, c], 'disc': b * b - 4 * a * c}
        if c % N:
            out['error'] = "The coefficient c must be divisible by the level %d." % N
        elif a <= 0 or 4 * a * c - b * b <= 0:
            out['error'] = "The form is not positive definite, so a(T) = 0 for a cusp form."
        else:
            qf, tag, sign = reduce_signed((a, b, c // N), N)
            v, rep = self._class_value((qf, tag), sign, (a, b, c // N))
            if v is None:
                out['error'] = "This coefficient is not stored: its class has no representative with a + c/N < %s." % (self.fourier_prec or 16)
            else:
                out['value'] = self._coeff_tex(v)
                out['rep'] = rep
        return out

    def fourier_disc_range(self, text, limit=500):
        """[(discriminant, form, TeX of a(form))] for the stored classes with |discriminant| in the
        range given as 'lo-hi', ordered as the table; (rows, error)."""
        try:
            lo, hi = [int(x) for x in text.replace(' ', '').split('-')] if '-' in text.strip('-') else [int(text)] * 2
        except ValueError:
            return [], "Enter a range of |discriminant|, such as 100-200."
        reps = [r for r in db.smf_qexp_reduction.search({'level': self.level, 'family': self.family, 'is_minimal': True},
                                                         ['qf_orbit_rep', 'qf_legendre', 'qf_tag', 'index'], sort=['index'])
                if lo <= 4 * r['qf_orbit_rep'][0] * r['qf_orbit_rep'][2] - r['qf_orbit_rep'][1]**2 <= hi]
        err = None
        if len(reps) > limit:
            err = "Only the first %d of the %d classes in this range are shown." % (limit, len(reps))
            reps = reps[:limit]
        if not reps:
            return [], "No stored class has |discriminant| in this range."
        coeffs = {}
        for c in db.smf_qexp_coeffs.search({'hecke_orbit_code': self.hecke_orbit_code,
                                            '$or': [{'qf_legendre': q['qf_legendre'], 'qf_tag': q['qf_tag']} for q in reps]},
                                           ['qf_legendre', 'qf_tag', 'coeff']):
            coeffs[(tuple(c['qf_legendre']), tuple(c['qf_tag']))] = c['coeff']
        rows = []
        for q in reps:
            v = coeffs.get((tuple(q['qf_legendre']), tuple(q['qf_tag'])))
            if v is not None:
                a, b, c = q['qf_orbit_rep']
                rows.append((b * b - 4 * a * c, q['qf_orbit_rep'], self._coeff_tex(v)))
        return rows, err

    @lazy_attribute
    def has_fourier_coefficients(self):
        return db.smf_qexp_coeffs.exists({'hecke_orbit_code': self.hecke_orbit_code})

    def q_exp_coefficients(self, num_disp=10):
        """
        returns a list of q-expansion coefficients indexed by entries [a,b,c]
        defining half-integral symmetric positive definite matrices.
        INPUT:
        - ``num_disp`` - an integer, the number of q-expansion coefficients to display.
        """
        fourier_coefficient = []
        qfs = list(db.smf_qexp_reduction.search({'index':{'$lt':num_disp}, 'is_minimal':True, 'level':self.level, 'family':self.family},
                                                ['qf_orbit_rep', 'qf_legendre', 'qf_tag'], sort=['index']))
        if not qfs:
            return fourier_coefficient
        # one query for all the coefficients (one per form was a round trip each)
        coeffs = {}
        for c in db.smf_qexp_coeffs.search({'hecke_orbit_code': self.hecke_orbit_code,
                                            '$or': [{'qf_legendre': q['qf_legendre'], 'qf_tag': q['qf_tag']} for q in qfs]},
                                           ['qf_legendre', 'qf_tag', 'coeff']):
            coeffs.setdefault((tuple(c['qf_legendre']), tuple(c['qf_tag'])), c['coeff'])
        for q in qfs:
            coeff = coeffs.get((tuple(q['qf_legendre']), tuple(q['qf_tag'])))
            if coeff is None:
                continue
            fourier_coefficient.append([q['qf_orbit_rep'], self._coeff_tex(coeff)])
        return fourier_coefficient


    # for now only displaying Lfunction of the trace form. Does that make sense?
    def trace_expansion(self, prec_max=10):
        prec = min(self.texp_prec, prec_max)
        return raw_typeset_lfunc([[elt] for elt in self.texp[:prec]])

    def hecke_ev_header(self, n):
        # the columns of the Hecke eigenvalue table are the primes p (the rows are T(p), T(p^2), ...)
        return '%s' % n
    
    def embed_header(self, n, format='embed'):
        if format == 'embed':
            return 'a_{%s}'%n
        elif format == 'analytic_embed':
            if self.weight == 1:
                return 'a_{%s}' % n
            elif self.weight == 3:
                return 'a_{%s}/%s' % (n, n)
            else:
                return r'\frac{a_{%s}}{%s^{%s}}'%(n, n, (ZZ(self.weight)-1)/2)
        elif format == 'satake':
            return r'\alpha_{%s}' % n
        else:
            return r'\theta_{%s}' % n

    def conrey_from_embedding(self, m):
        # Given an embedding number, return the Conrey label for the restriction of that embedding to the cyclotomic field
        return "{c}.{e}".format(c=self.cc_data[m]['conrey_index'], e=((m-1)%self.rel_dim)+1)
    def embedded_mf_link(self, m):
        # Given an embedding number, return the Conrey label for the restriction of that embedding to the cyclotomic field
        return '/ModularForm/GL2/Q/holomorphic/' + self.label.replace('.','/') + "/{c}/{e}/".format(c=self.cc_data[m]['conrey_index'], e=((m-1)%self.rel_dim)+1)

    def embedding_from_embedding_label(self, elabel):
        if not isinstance(elabel, str):  # match object
            elabel = elabel.group(0)
        c, e = map(int, elabel.split('.'))
        if e <= 0 or e > self.rel_dim:
            raise ValueError("Invalid embedding")
        return str(self.rel_dim * self.conrey_indexes.index(c) + e)

    def embedded_title(self, m):
        return "Embedded newform %s.%s"%(self.label, self.conrey_from_embedding(m))

    def _display_re(self, x, prec, method='round', extra_truncation_digits=3):
        res = display_float(x, prec,
                method=method,
                extra_truncation_digits=extra_truncation_digits,
                try_halfinteger=False)
        if res == "0":
            return ""
        else:
            return res.replace('-','&minus;')

    def _display_im(self, y, prec, method='round', extra_truncation_digits=3):
        res = display_float(y, prec,
                method=method,
                extra_truncation_digits=extra_truncation_digits,
                try_halfinteger=False)
        if res == "0":
            return ""
        elif res == "1":
            res = ""
        return r"%s<em>i</em>"%(res)

    def _display_op(self, x, y, prec, extra_truncation_digits=3):
        xiszero = abs(x) < 10**(-prec + extra_truncation_digits)
        yiszero = abs(y) < 10**(-prec + extra_truncation_digits)
        if xiszero and yiszero:
            return r"0"
        elif yiszero or (xiszero and y > 0):
            return ""
        elif y > 0:
            return r"+"
        elif y < 0:
            return r"&minus;"

    #    Return the value of the ``m``th embedding on a specified input.
    #    Should only be used when all of the entries in this column are either real
    #    or imaginary.

    #    INPUT:

    #    - ``m`` -- an integer, specifying which embedding to use.
    #    - ``n`` -- a positive integer, specifying which a_n.  If None, returns the image of
    #        the generator of the field (i.e. the root corresponding to this embedding).
    #    - ``prec`` -- the precision to display floating point values
    #    - ``format`` -- either ``embed`` or ``analytic_embed``.  In the second case, divide by n^((k-1)/2).

    def embedding_re(self, m, n=None, prec=6, format='embed'):
        if n is None:
            x = self.cc_data[m].get('embedding_root_real', None)
            if x is None:
                return '' # we should never see this if we have an exact qexp
        else:
            x, y = self.cc_data[m]['an_normalized'][n]
            if format == 'embed':
                x *= self.analytic_shift[n]
        return self._display_re(x, prec, method='round')

    def embedding_im(self, m, n=None, prec=6, format='embed'):
        if n is None:
            y = self.cc_data[m].get('embedding_root_imag', None)
            if y is None:
                return '' # we should never see this if we have an exact qexp
        else:
            x, y = self.cc_data[m]['an_normalized'][n]
            if format == 'embed':
                y *= self.analytic_shift[n]
        return self._display_im(abs(y), prec, method='round') # sign is handled in embedding_op

    def embedding_op(self, m, n=None, prec=6, format='embed'):
        if n is None:
            x = self.cc_data[m].get('embedding_root_real', None)
            y = self.cc_data[m].get('embedding_root_imag', None)
            if x is None or y is None:
                return '?' # we should never see this if we have an exact qexp
        else:
            x, y = self.cc_data[m]['an_normalized'][n]
            # we might decide to not display an operator if normalized value is too small
            if format == 'embed':
                x *= self.analytic_shift[n]
                y *= self.analytic_shift[n]
        return self._display_op(x, y, prec)

    def embedding(self,  m, n=None, prec=6, format='embed'):
        return " ".join(elt(m, n, prec, format)
            for elt in [self.embedding_re, self.embedding_op, self.embedding_im]
            )

    def satake(self, m, p, i, prec=6, format='satake'):
        """
        Return a Satake parameter.

        INPUT:

        - ``m`` -- an integer, specifying which embedding to use.
        - ``p`` -- a prime, specifying which a_p.
        - ``i`` -- either 0 or 1, indicating which root of the quadratic.
        - ``prec`` -- the precision to display floating point values
        - ``format`` -- either ``satake`` or ``satake_angle``.  In the second case, give the argument of the Satake parameter
        """
        if format == 'satake':
            return " ".join(elt(m, p, i, prec)
                for elt in [self.satake_re, self.satake_op, self.satake_im]
                )
        return self.satake_angle(m, p, i, prec)

    @cached_method
    def satake_angle(self, m, p, i, prec=6):
        if not self.character_values[p]:
            # bad prime
            return ''
        theta = self._get_theta(m, p, i)
        s = display_float(2*theta, prec, method='round')
        if s == "1":
            s =  r'\pi'
        elif s== "-1":
            s =  r'-\pi'
        elif s != "0":
            s += r'\pi'
        return r'\(%s\)'%s

    @cached_method
    def _get_alpha(self, m, p, i):
        theta = CBF(self.cc_data[m]['angles'][p])
        unit = (2 * theta).exppii()
        if i == 0:
            res =  unit
        else:
            # it is very likely that the real or imag part are a half integer
            # as it returns a CDF, we need to convert it to CBF again
            chival = CBF(round_CBF_to_half_int(CBF(self.character_values[p][(m-1) // self.rel_dim][1])))
            res =  chival / unit
        return round_CBF_to_half_int(res)

    @cached_method
    def _get_theta(self, m, p, i):
        theta = self.cc_data[m]['angles'][p]
        chiang, chival = self.character_values[p][(m-1) // self.rel_dim]
        if i == 1:
            theta = chiang - theta
            if theta > 0.5:
                theta -= 1
            elif theta <= -0.5:
                theta += 1
        return theta

    def satake_re(self, m, p, i, prec=6):
        if not self.character_values[p]:
            # bad prime
            return ''
        return self._display_re(self._get_alpha(m, p, i).real(), prec)

    def satake_im(self, m, p, i, prec=6):
        if not self.character_values[p]:
            # bad prime
            return ''
        return self._display_im(abs(self._get_alpha(m, p, i).imag()), prec)

    def satake_op(self, m, p, i, prec=6):
        if not self.character_values[p]:
            # bad prime
            return ''
        alpha = self._get_alpha(m, p, i)
        return self._display_op(alpha.real(), alpha.imag(), prec)
