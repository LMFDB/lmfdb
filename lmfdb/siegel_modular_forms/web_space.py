# -*- coding: utf-8 -*-
# See genus2_curves/web_g2c.py
# See templates/space.html for how functions are called

from lmfdb import db
from sage.all import ZZ
from sage.databases.cremona import cremona_letter_code
from lmfdb.number_fields.web_number_field import nf_display_knowl, cyclolookup, rcyclolookup
from lmfdb.utils import (
    display_knowl,
    web_latex_factored_integer, prop_int_pretty)
from flask import url_for
from lmfdb.siegel_modular_forms.arthur import is_scalar_degree, weight_display

import re

# Two columns not yet in the database (see the description of the PR adding them):
# smf_newforms.multiplicity, the multiplicity of the form in its space, and
# smf_newspaces.dims_proved, False when the dimensions of the space are only
# conjectural.  Until they exist every form has multiplicity 1 and every
# dimension is proved, and the pages are as before.
HAS_MULTIPLICITY = 'multiplicity' in db.smf_newforms.search_cols
HAS_DIMS_PROVED = 'dims_proved' in db.smf_newspaces.search_cols


def conjectural_mark():
    return display_knowl('mf.siegel.conjectural_dimension', title=r'\(^*\)')


def display_dim(dim, dims_proved=True):
    """A dimension, marked when it is conjectural (NULL counts as proved)."""
    if dim is None:
        return ''
    return r'\(%s\)' % dim + ('' if dims_proved is not False else conjectural_mark())

NEWLABEL_RE = re.compile(r"^[0-9]+\.[A-Z]+\.[0-9]+(\.[0-9]+)+\.[a-z]+$")
OLDLABEL_RE = re.compile(r"^([0-9]+)\.([0-9]+)\.([0-9]+)$")
GAMMA1_RE = re.compile(r"^([0-9]+)\.([0-9]+)$")
def valid_label(label):
    return NEWLABEL_RE.match(label) or OLDLABEL_RE.match(label)
def valid_gamma1(label):
    return GAMMA1_RE.match(label)

FAMILY_DICT = {
    'paramodular' : 'K',
    'Siegel'      : 'S',
    'principal'   : 'P'
}
FAMILY_DICT_STR = {
    'K' : 'paramodular',
    'S' : 'Siegel',
    'P' : 'principal'
}

def aut_rep_type_sort_key(rep_type):
    if rep_type == 'I':
        return -6
    elif rep_type == 'M':
        return -5
    elif rep_type == 'G':
        return -4
    elif rep_type == 'Y':
        return -3
    elif rep_type == 'P':
        return -2
    elif rep_type == 'K':
        return -1
    elif rep_type == 'F':
        return 0
    else:
        # return int(rep_type[1:])
        return 1

def family_str_to_char(str):
    return FAMILY_DICT.get(str)

def family_char_to_str(c, degree=2, level=None):
    """The family's name; for degree above 2 at level 1 the group itself, Sp(2n, Z),
    since paramodular groups are defined in degree 2 only."""
    if degree > 2 and level == 1:
        return r'full level, \(\mathrm{Sp}(%d, \mathbb{Z})\)' % (2 * degree)
    return FAMILY_DICT_STR.get(c)

def get_bread(**kwds):
    # Called with other=..., or with an initial segment of the keys below.
    # The weight is a list [k, j] (shown as (k,j), and k.j in the url) or a string k.j.
    links = [('degree', 'Degree %s', 'smf.by_url_degree'),
             ('family', 'Family %s', 'smf.by_url_family_label'),
             ('level', 'Level %s', 'smf.by_url_level'),
             ('weight', 'Weight %s', 'smf.by_url_full_space_label'),
             ('char_orbit_label', 'Character orbit %s', 'smf.by_url_space_label'),
             ('hecke_orbit', 'Newform orbit %s', 'smf.by_url_newform_label'),
             ('embedding_label', 'Embedding %s', 'smf.by_url_newform_conrey5')]
    bread = [('Modular forms', url_for('modular_forms')),
             ('Siegel', url_for("smf.index"))]
    if 'other' in kwds:
        if isinstance(kwds['other'], str):
            return bread + [(kwds['other'], ' ')]
        else:
            return bread + kwds['other']
    url_kwds = {}
    for key, display, link in links:
        if kwds.get(key) is None:
            return bread
        value = kwds[key]
        if key == 'weight':
            ws = value.split('.') if isinstance(value, str) else [str(w) for w in value]
            url_kwds[key] = '.'.join(ws)
            # degree > 2: scalar weights k, stored as [k, 0]
            value = ws[0] if is_scalar_degree(kwds.get('degree')) else '(%s)' % ','.join(ws)
        else:
            url_kwds[key] = value
        bread.append((display % value, url_for(link, **url_kwds)))
    return bread
def get_search_bread():
    return get_bread(other='Search results')
def get_dim_bread():
    return get_bread(other='Dimension table')

def newform_search_link(text, title=None, **kwd):
    query = '&'.join('%s=%s'%(key, val) for key, val in kwd.items())
    link = "%s?%s"%(url_for('.index'), query)
    return "<a href='%s'%s>%s</a>"%(link, "" if title is None else " title='%s'"%title, text)

def cyc_display(m, d, real_sub):
    r"""
    Used to display cyclotomic fields and their real subfields.

    INPUT:

    - ``m`` -- the order of the root of unity generating the field.
    - ``d`` -- the degree of the cyclotomic field over Q
    - ``real_sub`` -- whether to display the real subfield instead.

    OUTPUT:

    A string or knowl showing the cyclotomic field Q(\zeta_m) or Q(\zeta_m)^+.
    """
    if d == 1:
        name = r'\(\Q\)'
    elif m == 4:
        name = r'\(\Q(i)\)'
    elif real_sub:
        name = r'\(\Q(\zeta_{%s})^+\)' % m
    else:
        name = r'\(\Q(\zeta_{%s})\)' % m
    if d < 24:
        if real_sub:
            label = rcyclolookup[m]
        else:
            label = cyclolookup[m]
        return nf_display_knowl(label, name=name)
    else:
        return name

def ALdim_table(al_dims, al_dims_G, level, weight):
    def sign_char(x): return "-" if x else "+"
    def url_sign_char(x): return "-" if x else "%2B"
    primes = ZZ(level).prime_divisors()
    num_primes = len(primes)
    header = [r'<th>\(%s\)</th>'%p for p in primes]
    if num_primes > 1:
        header.append(r"<th class='right'>%s</th>"%(display_knowl('mf.siegel.fricke', title='Fricke').replace('"',"'")))
    header.append('<th>Dim</th>')
    header.append('<th>' + r"$\mathbf{(G)}$" + '</th>')
    rows = []
    fricke = [0,0]
    fricke_G = [0,0]
    for i, dim in enumerate(al_dims):
        if dim == 0:
            continue
        b = list(reversed(ZZ(i).bits()))
        b = [0 for j in range(num_primes-len(b))] + b
        row = list(map(lambda x:r'<td>\(%s\)</td>'%sign_char(x),b))
        sign = sum(b) % 2
        if num_primes > 1:
            row.append(r"<td class='right'>$%s$</td>"%sign_char(sign))
        # all the types (the newform searches default to type G)
        query = {'level':level, 'weight':weight, 'char_order':1, 'atkin_lehner_string':"".join(map(url_sign_char,b)), 'aut_rep_type': 'any'}
        link = newform_search_link(r'\(%s\)'%dim, **query)
        row.append(r'<td>%s</td>'%(link))
        query_G = {'level':level, 'weight':weight, 'char_order':1, 'atkin_lehner_string':"".join(map(url_sign_char,b)), 'aut_rep_type' : 'G'}
        link_G = newform_search_link(r'\(%s\)'%al_dims_G[i], **query_G)
        row.append(r'<td>%s</td>'%(link_G))
        fricke[sign] += dim
        fricke_G[sign] += al_dims_G[i]
        if i == len(al_dims) - 1 and num_primes > 1:
            tr = "<tr class='endsection'>"
        else:
            tr = "<tr>"
        rows.append(tr + ''.join(row) + '</tr>')
    if num_primes > 1:
        plus_knowl = display_knowl('mf.siegel.plus_space',title='Plus space').replace('"',"'")
        plus_link = newform_search_link(r'\(%s\)'%fricke[0], level=level, weight=weight, char_order=1, fricke_eigenval=1, aut_rep_type='any')
        plus_link_G = newform_search_link(r'\(%s\)'%fricke_G[0], level=level, weight=weight, char_order=1, fricke_eigenval=1, aut_rep_type='G')
        minus_knowl = display_knowl('mf.siegel.minus_space',title='Minus space').replace('"',"'")
        minus_link = newform_search_link(r'\(%s\)'%fricke[1], level=level, weight=weight, char_order=1, fricke_eigenval=-1, aut_rep_type='any')
        minus_link_G = newform_search_link(r'\(%s\)'%fricke_G[1], level=level, weight=weight, char_order=1, fricke_eigenval=-1, aut_rep_type='G')
        rows.append(r"<tr><td colspan='%s'>%s</td><td class='right'>\(+\)</td><td>%s</td><td>%s</td></tr>"%(num_primes, plus_knowl, plus_link, plus_link_G))
        rows.append(r"<tr><td colspan='%s'>%s</td><td class='right'>\(-\)</td><td>%s</td><td>%s</td></tr>"%(num_primes, minus_knowl, minus_link, minus_link_G))
    return ("<table class='ntdata'><thead><tr>%s</tr></thead><tbody>%s</tbody></table>" %
            (''.join(header), ''.join(rows)))

def common_latex(family, level, weight, conrey=None, S="S", t=0, typ="", symbolic_chi=False, degree=2):
    FAMILY_DISP = {
        'K' : r"K",
        'P' : r"\Gamma",
        'S' : r"\Gamma_{t}"
        }
    family_disp = FAMILY_DISP[family]
    if is_scalar_degree(degree) and level == 1:
        # level 1 in degree n: Sp(2n, Z)
        return r"{S}_{{{k}}}{typ}(\mathrm{{Sp}}({m}, \mathbb{{Z}}))".format(
            S=S, k=weight, typ=r"^{\mathrm{%s}}" % typ if typ else "", m=2 * int(degree))
    # symbolic_chi is currently ignored: we always use a symbolic chi
    if conrey is None:
        char = ""
    #elif symbolic_chi is True:
    #    char = r", \chi"
    #elif symbolic_chi:
    #    char = ", " + symbolic_chi
    elif conrey == 1:
        char = ""
    else:
        #char = r", [\chi_{{{level}}}({conrey}, \cdot)]".format(level=level, conrey=conrey)
        char = r", [\chi]"
    if typ:
        typ = r"^{\mathrm{%s}}"%(typ)
    if char:
        ans = r"{S}_{{{k}}}{typ}({N}{char})"
    else:
        ans = r"{S}_{{{k}}}{typ}(" + family_disp + r"({N}){char})"
    return ans.format(S=S, k=weight, typ=typ, t=t, N=level, char=char)

def convert_spacelabel_from_conrey(spacelabel_conrey):
    """
    Returns the label for the space using the orbit index
    eg::

        N.k.c --> N.k.i
    """
    N, k, chi = map(int, spacelabel_conrey.split('.'))
    return db.smf_newspaces.lucky({'degree': 2, 'conrey_indexes': {'$contains': chi}, 'level': N, 'weight': k}, projection='label')


def trace_expansion_generic(space, prec_max=10):
    """The trace form of the space as a Dirichlet series sum Tr(a_n) n^(-s) (smf_newspaces.traces:
    the traces of the coefficients of the spin L-functions of its newforms), as on newform pages."""
    from lmfdb.siegel_modular_forms.web_newform import raw_typeset_lfunc   # web_newform imports this module
    return raw_typeset_lfunc([[0]] + ['NULL' if x is None else [int(x)] for x in space.traces[:prec_max - 1]])   # index n: a_n (a_0 = 0); None: unknown


class DimGrid():
    def __init__(self, grid=None):
        if grid is None:
            self._grid = {'M':{'all':0,'new':0,'old':0},
                          'S':{'all':0,'new':0,'old':0},
                          'E':{'all':0,'new':0,'old':0}}
        else:
            self._grid = grid

    def __getitem__(self, X):
        return self._grid[X]

    def __add__(self, other):
        if isinstance(other,int) and other == 0: # So that we can do sum(grids)
            return self
        elif isinstance(other,DimGrid):
            grid = {}
            for X in ['M','S','E']:
                grid[X] = {}
                for typ in ['all','new','old']:
                    a, b = self._grid[X][typ], other._grid[X][typ]
                    grid[X][typ] = '?' if '?' in (a, b) else a + b
            return DimGrid(grid)
        else:
            raise TypeError

    def __mul__(self, other):
        if isinstance(other, int):
            grid = {}
            for X in ['M','S','E']:
                grid[X] = {}
                for typ in ['all','new','old']:
                    a = self._grid[X][typ]
                    grid[X][typ] = '?' if a == '?' else other * a
            return DimGrid(grid)
        else:
            raise TypeError

    def __radd__(self, other):
        return self.__add__(other)

    def __rmul__(self, other):
        return self.__mul__(other)

    def has_eis_dim(self):
        if any([self._grid['E'][typ] == '?' for typ in ['all', 'new', 'old']]):
            return False
        return True

    def disp_keys(self):
        if self.has_eis_dim():
            return ['M', 'S', 'E']
        return ['S']

    @staticmethod
    def from_db(data):
        prefix = {'all' : '',
                  'new' : 'new_',
                  'old' : 'old_'}
        
        col = {'M' : 'total',
               'S' : 'cusp',
               'E' : 'eis',
               'Q' : 'eis_Q',
               'F' : 'eis_F',
               'Y' : 'cusp_Y',
               'P' : 'cusp_P',
               'G' : 'cusp_G'
               }
        
        # '?' for a dimension that is not known (NULL), as for one that is not stored
        def dim(c):
            d = data.get(c)
            return '?' if d is None else d
        grid = { subsp : { sub : dim(prefix[sub] + col[subsp] + '_dim')
                           for sub in prefix.keys()} for subsp in col.keys()}
       
        return DimGrid(grid)

OLD_TYPES = ('G', 'P', 'Y')
# the automorphic types of the forms of degree > 2 (Ikeda and Miyawaki lifts)
HIGHER_DEGREE_TYPES = ('I', 'M')
HIGHER_DEGREE_TYPE_NAMES = {'I': 'Ikeda lifts (I)', 'M': 'Miyawaki lifts (M)'}


def higher_degree_types(degree):
    """The automorphic types of the cusp forms of level 1 and degree n > 2 in the database: the
    Ikeda lifts have even degree, so only Miyawaki lifts occur in odd degree; () in degree 2"""
    if not is_scalar_degree(degree):
        return ()
    return HIGHER_DEGREE_TYPES if int(degree) % 2 == 0 else ('M',)


def old_multiplicity(T, M, N):
    """The number of copies of a newform of level M and automorphic type T in S_{k,j}(K(N)), M | N:
    a product over the primes p | N/M with c = v_p(M), n = v_p(N).  General type (G, generic
    local components): floor((n-c+2)^2/4), the dimension of the paramodular vectors of level p^n
    in a generic representation of conductor p^c (Roberts-Schmidt).  Saito-Kurokawa lifts (P):
    floor((n-c)/2)+1, the number of d with d^2 | N/M (the index-raising operators U_d on Jacobi
    forms, Skoruppa-Zagier).  Yoshida lifts (Y) are not paramodular."""
    m = 1
    for p, n in ZZ(N).factor():
        c = ZZ(M).valuation(p)
        if n == c:
            continue
        if T == 'G':
            m *= (n - c + 2)**2 // 4
        elif T == 'P':
            m *= (n - c) // 2 + 1
        else:
            return 0
    return m


def oldspace_terms(data):
    """([(M, T, dim, mult)], status) for the old cuspidal subspace of a paramodular space with
    trivial character: the newforms of type T of S_{k,j}(K(M)), M a proper divisor of N, of total
    dimension dim, each occurring mult times.  status: 'ok'; 'none' (no old forms or not a
    paramodular space); 'missing' (a space of lower level is not in the database, or the old
    dimensions of this one are not all computed);
    'mismatch' (the terms do not add up to the stored old dimensions)."""
    N = data.get('level')
    if data.get('family') != 'K' or data.get('char_orbit_index', 1) != 1:
        return [], 'none'
    if not data.get('old_cusp_dim') and not any(data.get('old_cusp_%s_dim' % T) for T in OLD_TYPES):
        return [], 'none'
    if data.get('old_cusp_dim') is None or any(data.get('old_cusp_%s_dim' % T) is None for T in OLD_TYPES):
        return [], 'missing'      # the old dimensions are not all computed (567 spaces of non-squarefree level)
    divs = [M for M in ZZ(N).divisors() if M != N]
    cols = ['level'] + ['new_cusp_%s_dim' % T for T in OLD_TYPES]
    rows = {r['level']: r for r in db.smf_newspaces.search(
        {'degree': data.get('degree', 2), 'family': 'K', 'weight': data['weight'], 'char_orbit_index': 1, 'level': {'$in': divs}}, cols)}
    if any(M not in rows or any(rows[M].get('new_cusp_%s_dim' % T) is None for T in OLD_TYPES) for M in divs):
        return [], 'missing'
    terms = []
    for M in divs:
        for T in OLD_TYPES:
            dim = rows[M]['new_cusp_%s_dim' % T]
            if dim:
                terms.append((M, T, dim, old_multiplicity(T, M, N)))
    for T in OLD_TYPES:
        if sum(d * m for M, TT, d, m in terms if TT == T) != (data.get('old_cusp_%s_dim' % T) or 0):
            return [], 'mismatch'
    return terms, 'ok'


class WebNewformSpace():
    def __init__(self, data):
        # Need to set mf_dim, eis_dim, cusp_dim, new_dim, old_dim
        self.__dict__.update(data)

        self.factored_level = web_latex_factored_integer(self.level, equals=True)
#        self.has_projective_image_types = all(typ+'_dim' in data for typ in ('dihedral','a4','s4','a5'))
        # The following can be removed once we change the behavior of lucky to include Nones
        self.num_forms = data.get('num_forms')
        # NULL for the spaces whose dimensions are not known (lucky leaves out the Nones)
        self.cusp_dim = data.get('cusp_dim')
        self.new_cusp_dim = data.get('new_cusp_dim')
        self.dims_proved = data.get('dims_proved') is not False
#        self.trace_bound = data.get('trace_bound')
        self.has_trace_form = (data.get('traces') is not None)
#        self.char_conrey = self.conrey_indexes[0]
#        self.char_conrey_str = r'\chi_{%s}(%s,\cdot)' % (self.level, self.char_conrey)
        self.newforms = list(db.smf_newforms.search({'space_label':self.label}, projection=2))
        # in label order: the labels already follow the order of the types, then (dim, traces)
        self.newforms = sorted(self.newforms, key=lambda f : f['hecke_orbit'])
        self.dim_grid = DimGrid.from_db(data)
        # the types of the cusp forms of degree > 2: Ikeda lifts only in even degree
        self.higher_degree_types = higher_degree_types(self.degree)
        if is_scalar_degree(self.degree):
            # no columns for the dimensions of the types of degree > 2 (level 1: no old forms):
            # the sums over the stored forms, if they fill the space
            for T in self.higher_degree_types:
                d = '?'
                if self.num_forms is not None:
                    d = sum(f['dim'] * (f.get('multiplicity') or 1) for f in self.newforms if f.get('aut_rep_type') == T)
                self.dim_grid._grid['S_' + T] = {'new': d, 'old': 0 if self.level == 1 else '?', 'all': d if self.level == 1 else '?'}
#        self.plot =  db.mf_newspace_portraits.lookup(self.label, projection = "portrait")
        self.is_display_decomp = ((self.cusp_dim or 0) > 0) or ((data.get('total_dim') or 0) > 0)
        self.oldspace_terms, self.oldspace_status = oldspace_terms(data)

        # Properties
        self.properties = [('Label',self.label)]
#        if self.plot is not None and self.dim > 0:
#            self.properties += [(None, '<img src="{0}" width="200" height="200"/>'.format(self.plot))]
        self.family_str = family_char_to_str(self.family, self.degree, self.level)
        self.weight_str = weight_display(self.weight, self.degree)
        self.weight_parity = -1 if (self.weight[1] % 2) == 1 else 1

        ###  NOOO!  Ultimately look this up, so delete once done
        self.char_parity = 1

        if is_scalar_degree(self.degree):
            self.properties.append(('Degree', prop_int_pretty(self.degree)))
        self.properties +=[
            ('Level', prop_int_pretty(self.level)),
            ('Family', self.family_str),
            ('Weight', self.weight_str),
            ('Character orbit', '%s.%s' % (self.level, self.char_orbit_label)),
#            ('Rep. character', '$%s$' % self.char_conrey_str),
            ('Character field',r'$\Q%s$' % ('' if self.char_degree==1 else r'(\zeta_{%s})' % self.char_order)),
            ('Dimension', ('?' if self.cusp_dim is None else prop_int_pretty(self.cusp_dim)) + ('' if self.dims_proved else conjectural_mark())),
        ]
        if data.get('analytic_conductor') is not None:
            self.properties.append(('Analytic conductor', '$%.3f$' % data['analytic_conductor']))
        if self.num_forms is not None:
            self.properties.append(('Newform subspaces', prop_int_pretty(self.num_forms)))
#        self.properties.append(('Sturm bound', prop_int_pretty(self.sturm_bound)))
#        if data.get('trace_bound') is not None:
#            self.properties.append(('Trace bound', prop_int_pretty(self.trace_bound)))
        # Work around search results not including None
        if data.get('num_forms') is None:
            self.num_forms = None

        # Breadcrumbs
        self.bread = get_bread(degree=self.degree, family=self.family, level=self.level, weight=self.weight,
                               char_orbit_label=self.char_orbit_label)

        # Downloads
        self.downloads = [
            ('Trace form to text', url_for('smf.download_traces', label=self.label)),
            ('All stored data to text', url_for('.download_newspace', label=self.label)),
            ('Underlying data', url_for('.mf_data', label=self.label)),
        ]

        self.trivial_character = True
#        if self.conrey_indexes[0] == 1:
#            self.trivial_character = True
#            character_str = "trivial character"
#            if self.dim == 0:
#                self.dim_str = r"\(%s\)"%(self.dim)
#            else:
#                self.minus_dim = self.dim - self.plus_dim
#                self.dim_str = r"\(%s + %s\)"%(self.plus_dim, self.minus_dim)
#        else:
#            self.trivial_character = False
#            character_str = r"Character {level}.{orbit_label}".format(level=self.level, orbit_label=self.char_orbit_label)
            # character_str = r"Character \(\chi_{{{level}}}({conrey}, \cdot)\)".format(level=self.level, conrey=self.conrey_indexes[0])
#            self.dim_str = r"\(%s\)"%(self.dim)
        if is_scalar_degree(self.degree):
            self.title = r"Space of Siegel modular forms of degree %s, level %s and weight %s" % (self.degree, self.level, self.weight[0])
        else:
            self.title = r"Space of Siegel modular forms of level %s and weight %s"%(self.level, tuple(self.weight))
        # For now, we do not yet have spaces with character
#        gamma1_link = '/ModularForm/GL2/Q/holomorphic/%d/%d.%d' % (self.level, self.weight[0], self.weight[1])
#        self.friends = [('Newspace %d.%d.%d' % (self.level, self.weight[0], self.weight[1]), gamma1_link)]
        self.friends = []

    @staticmethod
    def by_label(label):
        """
        Searches for a specific modular forms space by its label.
        Constructs the WebNewformSpace object if the space is found, raises an error otherwise
        """
        if not valid_label(label):
            raise ValueError("Invalid modular forms space label %s." % label)
        data = db.smf_newspaces.lookup(label)
        if data is None:
            raise ValueError("Space %s not found" % label)
        return WebNewformSpace(data)

    @property
    def char_orbit_link(self):
        label = '%s.%s' % (self.level, self.char_orbit_label)
        return display_knowl('character.dirichlet.orbit_data', title=label, kwargs={'label':label})

    def display_character(self):
        if self.char_order == 1:
            ord_deg = " (trivial)"
        else:
            ord_knowl = display_knowl('character.dirichlet.order', title='order')
            deg_knowl = display_knowl('character.dirichlet.degree', title='degree')
            ord_deg = r" (of %s \(%d\) and %s \(%d\))" % (ord_knowl, self.char_order, deg_knowl, self.char_degree)
        return self.char_orbit_link + ord_deg

    def _vec(self):
        # return [self.level, self.weight, self.conrey_indexes[0]]
        if is_scalar_degree(self.degree):
            return [self.family, self.level, str(self.weight[0]), None]
        return [self.family, self.level, ",".join([str(w) for w in self.weight]), None]

    def _common_latex(self, *args, **kwds):
        return common_latex(*args, degree=self.degree, **kwds)

    def mf_latex(self):
        return self._common_latex(*(self._vec() + ["M"]))

    def eis_latex(self):
        return self._common_latex(*(self._vec() + ["E"]))

    def eis_new_latex(self):
        return self._common_latex(*(self._vec() + ["E",0,"new"]))

    def eis_old_latex(self):
        return self._common_latex(*(self._vec() + ["E",0,"old"]))

    def cusp_latex(self):
        return self._common_latex(*(self._vec() + ["S"]))

    def cusp_new_latex(self):
        return self._common_latex(*(self._vec() + ["S",0,"new"]))

    def cusp_latex_symbolic(self):
        return self._common_latex(*(self._vec() + ["S"]), symbolic_chi=True)

    def cusp_old_latex(self):
        return self._common_latex(*(self._vec() + ["S",0,"old"]))

    def cusp_old_latex_symbolic(self):
        return self._common_latex(*(self._vec() + ["S",0,"old"]), symbolic_chi=True)

    def new_latex(self):
        return self._common_latex(*(self._vec() + ["M",0,"new"]))

    def old_latex(self):
        return self._common_latex(*(self._vec() + ["M",0,"old"]))

    def old_latex_symbolic(self):
        return self._common_latex(*(self._vec() + ["M",0,"old"]), symbolic_chi=True)

    def subspace_latex(self, new=False):
        return common_latex(self.family, "M", self.weight, self.conrey_indexes[0], "S", 0, "new" if new else "", symbolic_chi=True)

    def oldspace_decomposition(self):
        """The decomposition of the old cuspidal subspace as a latex/html string, or None (see
        oldspace_terms)."""
        terms = self.oldspace_terms
        if not terms:
            return None
        template = r"<a href={url}>\({old}\)</a>\(^{{\oplus {mult}}}\)"
        return r"\(\oplus\)".join(
            template.format(old=common_latex(self.family, M, ",".join(str(w) for w in self.weight), typ="new") + r"_{\mathrm{%s}}" % T,
                            url=url_for(".by_url_space_label", degree=self.degree, family=self.family, level=M,
                                        weight=".".join(str(w) for w in self.weight), char_orbit_label="a"),
                            mult=mult)
            for M, T, dim, mult in terms)

    def ALdim_table(self):
        return ALdim_table(self.ALdims, self.ALdims_G, self.level, self.weight)

    def trace_expansion(self, prec_max=10):
        return trace_expansion_generic(self, prec_max)

    def hecke_cutter_display(self):
        return ", ".join(r"\(%d\)" % p for p in self.hecke_cutter_primes)

    def display_character_field(self):
        return cyc_display(self.char_order, self.char_degree, False)

class WebGamma1Space():
    def __init__(self, level, weight):
        data = db.mf_gamma1.lucky({'level':level,'weight':weight})
        if data is None:
            raise ValueError("Space not in database")
        self.__dict__.update(data)

        self.weight_parity = -1 if (self.weight % 2) == 1 else 1
        self.factored_level = web_latex_factored_integer(self.level, equals=True)
        self.has_projective_image_types = all(typ+'_dim' in data for typ in ('dihedral','a4','s4','a5'))
        # The following can be removed once we change the behavior of lucky to include Nones
        self.num_forms = data.get('num_forms')
        self.num_spaces = data.get('num_spaces')
        self.trace_bound = data.get('trace_bound')
        self.has_trace_form = (data.get('traces') is not None)
        # by default we sort on char_orbit_index
        newspaces = list(db.smf_newspaces.search({'degree': 2, 'level':level, 'weight':weight, 'char_parity': self.weight_parity}))
        oldspaces = db.mf_gamma1_subspaces.search({'level':level, 'sub_level':{'$ne':level}, 'weight':weight}, ['sub_level','sub_mult'])
        self.oldspaces = [(old['sub_level'],old['sub_mult']) for old in oldspaces]
        self.dim_grid = sum(DimGrid.from_db(space) for space in newspaces) if newspaces else DimGrid()
        #self.mf_dim = sum(space['mf_dim'] for space in newspaces)
        #self.eis_dim = sum(space['eis_dim'] for space in newspaces)
        #self.eis_new_dim = sum(space['eis_new_dim'] for space in newspaces)
        #self.eis_old_dim = self.eis_dim - self.eis_new_dim
        #self.cusp_dim = sum(space['cusp_dim'] for space in newspaces)
        self.new_dim = sum(space['dim'] for space in newspaces)
        self.old_dim = sum((space['cusp_dim']-space['dim']) for space in newspaces)
        self.decomp = []
        newforms = list(db.smf_newforms.search({'degree': 2, 'level':level, 'weight':weight}, ['label', 'space_label', 'dim', 'level', 'char_orbit_label', 'hecke_orbit', 'char_degree']))
        self.has_uncomputed_char = False
        for space in newspaces:
            if space.get('num_forms') is None:
                self.decomp.append((space, None))
                self.has_uncomputed_char = True
            else:
                self.decomp.append((space, [form for form in newforms if form['space_label'] == space['label']]))
        self.plot =  db.mf_gamma1_portraits.lookup(self.label, projection = "portrait")
        self.properties = [('Label',self.label),]
        if self.plot is not None and self.new_dim > 0:
            self.properties += [(None, '<a href="{0}"><img src="{0}" width="200" height="200"/></a>'.format(self.plot))]
        self.properties +=[
            ('Level',str(self.level)),
            ('Weight',str(self.weight)),
            ('Dimension',str(self.new_dim))
        ]
        if self.num_spaces is not None:
            self.properties.append(('Nonzero newspaces',str(self.num_spaces)))
        if self.num_forms is not None:
            self.properties.append(('Newform subspaces',str(self.num_forms)))
        self.properties.append(('Sturm bound',str(self.sturm_bound)))
        if self.trace_bound is not None:
            self.properties.append(('Trace bound',str(self.trace_bound)))
        self.bread = get_bread(level=self.level, weight=self.weight)
        # Downloads
        self.downloads = [
            ('Trace form to text', url_for('smf.download_traces', label=self.label)),
            ('All stored data to text', url_for('smf.download_full_space', label=self.label)),
            ('Underlying data', url_for('.mf_data', label=self.label)),
        ]
        self.title = r"Space of modular forms of level %s and weight %s"%(self.level, self.weight)
        self.friends = []

    @staticmethod
    def by_label(label):
        match = valid_gamma1(label)
        if not match:
            raise ValueError("Invalid modular forms space label %s." % label)
        level, weight = map(int, match.groups())
        return WebGamma1Space(level, weight)

    def _vec(self):
        return [self.family, self.level, self.weight, None]

    def mf_latex(self):
        return common_latex(*(self._vec() + ["M",1]))

    def eis_latex(self):
        return common_latex(*(self._vec() + ["E",1]))

    def eis_new_latex(self):
        return common_latex(*(self._vec() + ["E",1,"new"]))

    def eis_old_latex(self):
        return common_latex(*(self._vec() + ["E",1,"old"]))

    def cusp_latex(self):
        return common_latex(*(self._vec() + ["S",1]))

    def new_latex(self):
        return common_latex(*(self._vec() + ["S",1,"new"]))

    def subspace_latex(self, new=False):
        return common_latex(self.family, "M", self.weight, None, "S", 1, "new" if new else "")

    def summand_latex(self,symbolic_chi=True):
        return common_latex(self.family, self.level, self.weight, 1, "S", 0, "new", symbolic_chi=symbolic_chi)

    def old_latex(self):
        return common_latex(*(self._vec() + ["S",1,"old"]))

    def header_latex(self):
        return r'\(' + common_latex(*(self._vec() + ["S",0,"new",True])) + r'\)'

    def _link(self, N, i=None, form=None, typ="new", label=True):
        if form is not None:
            form = cremona_letter_code(form - 1)
        if label:
            if i is None:
                name = "{N}.{k}".format(N=N, k=self.weight)
            elif form is None:
                name = "{N}.{k}.{i}".format(N=N, k=self.weight, i=i)
            else:
                name = "{N}.{k}.{i}.{f}".format(N=N, k=self.weight, i=i, f=form)
        else:
            t = 1 if i is None else 0
            name = r"\(%s\)" % common_latex(self.family, N, self.weight, i, t=t, typ=typ)
        if i is None:
            url = url_for(".by_url_full_gammma1_space_label",
                          level=N, weight=self.weight)
        elif form is None:
            url = url_for(".by_url_space_label",
                          level=N, weight=self.weight, char_orbit_label=i)
        else:
            url = url_for(".by_url_newform_label",
                          level=N, weight=self.weight, char_orbit_label=i, hecke_orbit=form)
        return r"<a href={url}>{name}</a>".format(url=url, name=name)

    def oldspace_decomposition(self):
        template = r"{link}\(^{{\oplus {mult}}}\)"
        return r"\(\oplus\)".join(template.format(link=self._link(N, label=False),
                                                  mult=mult)
                                  for N, mult in self.oldspaces)

    def decomposition(self):
        # returns a list of 6-tuples chi_rep, num_chi, space, firstform, firstdim, forms
        ans = []
        for i, (space, forms) in enumerate(self.decomp):
            rowtype = "oddrow" if i%2 else "evenrow"
            chi_str = r"\chi_{%s}(%s, \cdot)" % (space['level'], space['conrey_indexes'][0])
            chi_rep = '<a href="' + url_for('characters.render_Dirichletwebpage',
                                             modulus=space['level'],
                                             number=space['conrey_indexes'][0])
            chi_rep += r'">\({}\)</a>'.format(chi_str)

            num_chi = space['char_degree']
            link = self._link(space['level'], space['char_orbit_label'])
            if forms is None:
                ans.append((rowtype, chi_rep, num_chi, link, "n/a", space['dim'], []))
            elif not forms:
                ans.append((rowtype, chi_rep, num_chi, link, "None", space['dim'], []))
            else:
                dims = [form['dim'] for form in forms]
                forms = [self._link(form['level'], form['char_orbit_label'], form['hecke_orbit']) for form in forms]
                ans.append((rowtype, chi_rep, num_chi, link, forms[0], dims[0], list(zip(forms[1:], dims[1:]))))
        return ans

    def trace_expansion(self, prec_max=10):
        return trace_expansion_generic(self, prec_max)
