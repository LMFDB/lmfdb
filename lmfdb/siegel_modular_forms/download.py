# -*- coding: utf-8 -*-
from ast import literal_eval
from flask import url_for, redirect, abort
from lmfdb import db
from psycodict.encoding import Json
from lmfdb.utils import Downloader, flash_error
from lmfdb.siegel_modular_forms.arthur import motivic_weight
from lmfdb.siegel_modular_forms.web_newform import WebNewform
from lmfdb.siegel_modular_forms.web_space import WebNewformSpace, WebGamma1Space


class SMF_download(Downloader):
    table = db.smf_newforms
    title = 'Siegel modular forms'
    data_format = ['N=level', 'k=weight', 'dim', 'analytic conductor', 'defining polynomial', 'number field label', 'CM discriminants', 'RM discriminants', 'first few traces - a2,a3,a5,a7']
    columns = ['level', 'weight', 'dim', 'analytic_conductor', 'field_poly', 'nf_label', 'cm_discs', 'rm_discs', 'trace_display']

    def _get_hecke_nf(self, label):
        proj = ['ap', 'hecke_ring_rank', 'hecke_ring_power_basis','hecke_ring_numerators', 'hecke_ring_denominators', 'field_poly','hecke_ring_cyclotomic_generator', 'hecke_ring_character_values', 'maxp']
        data = db.smf_hecke_nf.lucky({'label':label}, proj)
        if not data:
            return None
        # Make up for db_backend currently deleting Nones
        for elt in proj:
            if elt not in data:
                data[elt] = None

        return data

    def _get_traces(self, label):
        if label.count('.') == 4:
            traces = db.smf_gamma1.lookup(label, projection=['traces'])
        elif label.count('.') == 5:
            traces = db.smf_newspaces.lookup(label, projection=['traces'])
        elif label.count('.') == 6:
            traces = db.smf_newforms.lookup(label, projection=['traces'])
        else:
            return abort(404, "Invalid label: %s"%label)
        if traces is None:
            return abort(404, "Label not found: %s"%label)
        elif traces.get('traces') is None:
            return abort(404, "We have not computed traces for: %s"%label)
        else:
            return [0] + traces['traces']

    # Sage functions to generate everything
    discrete_log_sage = [
            'def discrete_log(elts, gens, mod):',
            '    # algorithm 2.2, page 16 of https://arxiv.org/abs/0903.2785',
            '    def table_gens(gens, mod):',
            '        T = [1]',
            '        n = len(gens)',
            '        r = [None]*n',
            '        s = [None]*n',
            '        for i in range(n):',
            '            beta = gens[i]',
            '            r[i] = 1',
            '            N = len(T)',
            '            while beta not in T:',
            '                for Tj in T[:N]:',
            '                    T.append((beta*Tj) % mod)',
            '                beta = (beta*gens[i]) % mod',
            '                r[i] += 1',
            '            s[i] = T.index(beta)',
            '        return T, r, s',
            '    T, r, s = table_gens(gens, mod)',
            '    n = len(gens)',
            '    N = [ prod(r[:j]) for j in range(n) ]',
            '    Z = lambda s: [ (floor(s/N[j]) % r[j]) for j in range(n)]',
            '    return [Z(T.index(elt % mod)) for elt in elts]']

    extend_multiplicatively_sage = [
            'def extend_multiplicatively(an):',
            '    for pp in prime_powers(len(an)-1):',
            '        for k in range(1, (len(an) - 1)//pp + 1):',
            '            if gcd(k, pp) == 1:',
            '                an[pp*k] = an[pp]*an[k]']

    field_and_convert_sage_powbasis = [
            'from sage.all import PolynomialRing, NumberField',
            'R = PolynomialRing(QQ, "x")',
            'f = R(poly_data)',
            'K = NumberField(f, "a")',
            'betas = [K.gens()[0]**i for i in range(len(poly_data))]',
            'convert_elt_to_field = lambda elt: sum(c*beta for c, beta in zip(elt, betas))']

    field_and_convert_sage_generic = [
            'from sage.all import PolynomialRing, NumberField, ZZ',
            'R = PolynomialRing(QQ, "x")',
            'f = R(poly_data)',
            'K = NumberField(f, "a")',
            'betas = [K([c/ZZ(den) for c in num]) for num, den in basis_data]',
            'convert_elt_to_field = lambda elt: sum(c*beta for c, beta in zip(elt, betas))']

    field_and_convert_sage_sparse_cyclotomic = [
            'from sage.all import CyclotomicField',
            'K = CyclotomicField(poly_data, "z")',
            'convert_elt_to_field = lambda elt: sum(c * K.gens()[0]**e for c,e in elt)']

    convert_aps = ['# convert aps to K elements',
            'primes = primes_first_n(len(aps_data))',
            'good_primes = [p for p in primes if not p.divides(level)]',
            'aps = map(convert_elt_to_field, aps_data)'
            ]

    char_values_sage_generic = [
            'if not hecke_ring_character_values:',
            '    # trivial character',
            '    char_values = dict(zip(good_primes, [1]*len(good_primes)))',
            'else:',
            '    gens = [elt[0] for elt in hecke_ring_character_values]',
            '    gens_values = [convert_elt_to_field(elt[1]) for elt in hecke_ring_character_values]',
            '    char_values = dict([(',
            '        p,prod(g**k for g, k in zip(gens_values, elt)))',
            '        for p, elt in zip(good_primes, discrete_log(good_primes, gens, level))',
            '        ])']

    an_code_sage = [
            'an_list_bound = next_prime(primes[-1])',
            'an = [0]*an_list_bound',
            'an[1] = 1',
            '',
            'from sage.all import PowerSeriesRing',
            'PS = PowerSeriesRing(K, "q")',
            'for p, ap in zip(primes, aps):',
            '    if p.divides(level):',
            '        euler_factor = [1, -ap]',
            '    else:',
            '        euler_factor = [1, -ap, p**(weight - 1) * char_values[p]]',
            '    k = RR(an_list_bound).log(p).floor() + 1',
            '    foo = (1/PS(euler_factor)).padded_list(k)',
            '    for i in range(1, k):',
            '        an[p**i] = foo[i]',
            'extend_multiplicatively(an)',
            'return PS(an)']

    header = ["from sage.all import prod, floor, prime_powers, gcd, QQ, primes_first_n, next_prime, RR\n"]
    qexp_function_body_generic = {'sage': header + discrete_log_sage + extend_multiplicatively_sage +  field_and_convert_sage_generic + convert_aps + char_values_sage_generic + an_code_sage}
    qexp_function_body_powbasis = {'sage': header +  discrete_log_sage + extend_multiplicatively_sage +  field_and_convert_sage_powbasis + convert_aps + char_values_sage_generic + an_code_sage}
    qexp_function_body_sparse_cyclotomic = {'sage': header +  discrete_log_sage + extend_multiplicatively_sage +  field_and_convert_sage_sparse_cyclotomic + convert_aps + char_values_sage_generic + an_code_sage}





    @staticmethod
    def _qexp_rule(k, j):
        if j == 0:
            return ("If T' is the form T(alpha x + beta y, gamma x + delta y), where alpha delta - beta gamma = +-1\n"
                    "and N | beta, then a(T') = (alpha delta - beta gamma)^k a(T), here with k = %s." % k)
        return ("The weight is det^%s Sym^%s: a(T) is a polynomial P(x, y) of degree %s, and GL_2 acts by\n"
                "rho(g) P(x, y) = det(g)^%s P((x, y) g).  If T' = U^t T U with U in GL_2(Z), N | U[0, 1],\n"
                "then a(T') = rho(U^t) a(T)." % (k, j, j, k))

    @staticmethod
    def _qexp_coeff_shape(j):
        if j == 0:
            return "The coefficient a(T) is a vector of coordinates.  "
        return ("The coefficient a(T) is a list of %s vectors of coordinates: the coefficients of\n"
                "x^%s, x^%s y, ..., y^%s in P(x, y)%s.  " % (j + 1, j, j - 1, j,
                " (for j = 2, P = (x, y) M (x, y)^t for a symmetric matrix M, and\nthe list is M11, 2 M12, M22)" if j == 2 else ""))

    def download_qexp(self, label, lang='sage'):
        """
        The stored Fourier coefficients of a newform (tables smf_qexp_reduction and
        smf_qexp_coeffs), one for each class of indices, in the basis of its coefficient ring.
        """
        lang = self.languages['sage']
        form = db.smf_newforms.lookup(label, ['level', 'weight', 'family', 'hecke_orbit_code'])
        if form is None:
            return abort(404, "Label not found: %s" % label)
        coeffs = {(tuple(r['qf_legendre']), tuple(r['qf_tag'])): r['coeff'] for r in
                  db.smf_qexp_coeffs.search({'hecke_orbit_code': form['hecke_orbit_code']}, ['qf_legendre', 'qf_tag', 'coeff'])}
        if not coeffs:
            return abort(404, "No Fourier coefficients stored for %s" % label)
        hecke_nf = db.smf_hecke_nf.lookup(label, ['field_poly', 'hecke_ring_power_basis', 'hecke_ring_numerators', 'hecke_ring_denominators',
                                                  'qexp_order_index', 'qexp_order_numerators', 'qexp_order_denominators', 'qexp_ideal_index', 'qexp_ideal'])
        level, (k, j) = form['level'], form['weight']
        data = []
        for r in db.smf_qexp_reduction.search({'level': level, 'family': form['family']},
                                              ['qf_legendre', 'qf_tag', 'qf_orbit_rep'], sort=['index']):
            v = coeffs.get((tuple(r['qf_legendre']), tuple(r['qf_tag'])))
            if v is not None:
                data.append([r['qf_orbit_rep'], v])
        poly = hecke_nf['field_poly']
        d = len(poly) - 1
        order_index = hecke_nf.get('qexp_order_index') or 1
        # qexp_ideal_index NULL: only the rational normalization (no maximal order of the field)
        rational_only = hecke_nf.get('qexp_ideal_index') is None
        ideal_index = hecke_nf.get('qexp_ideal_index') or 1
        if order_index > 1:
            # the coefficients are in a basis of the larger order O' (see the explanation)
            basis = [[n, den] for n, den in zip(hecke_nf['qexp_order_numerators'], hecke_nf['qexp_order_denominators'])]
        elif hecke_nf['hecke_ring_power_basis'] or not hecke_nf.get('hecke_ring_numerators'):
            basis = [[[0] * i + [1], 1] for i in range(d)]
        else:
            basis = [[n, den] for n, den in zip(hecke_nf['hecke_ring_numerators'], hecke_nf['hecke_ring_denominators'])]
        if order_index == 1:
            ring = "the coefficient ring O (the ring generated by the Hecke eigenvalues)"
        else:
            ring = ("the order O' = {x : x I in I}, where I is the module the Fourier coefficients\n"
                    "generate; O' contains the coefficient ring O (the ring generated by the Hecke\n"
                    "eigenvalues) with index %s" % order_index)
        o = "O" if order_index == 1 else "O'"
        if rational_only:
            norm = ("The newform is scaled by a rational number so that the coordinates of its Fourier\n"
                    "coefficients in basis_data are coprime integers, the first nonzero coordinate at the\n"
                    "index of least discriminant being positive.  This determines it up to sign only: the\n"
                    "finer normalization by an element of the coefficient field needs the ring of integers,\n"
                    "the class group and the units of the field, which were not computed (the class group\n"
                    "and units are computed under GRH, within 24 hours).")
        elif ideal_index == 1:
            norm = ("The newform is normalized so that its Fourier coefficients generate %s,\n"
                    "which determines it up to a unit of %s." % (o, o))
        else:
            norm = ("No multiple of the newform has Fourier coefficients generating %s (I is not a\n"
                    "principal ideal of %s).  It is normalized so that they generate the ideal J of %s\n"
                    "given by ideal_data (the coordinates in basis_data of a Z-basis of J): among the\n"
                    "integral ideals c I (c in the coefficient field) J is one of least index [%s : J] = %s,\n"
                    "and the least in Hermite normal form if there are several.  This determines the\n"
                    "newform up to a unit of %s." % (o, o, o, o, ideal_index, o))

        explain = rf"""
Fourier coefficients of the paramodular newform {label} of degree 2, weight {form['weight']}
and level N = {level}.  It is
    f(Z) = sum_T a(T) exp(2 pi i tr(T Z)),
over the positive definite half-integral matrices T = [[a, b/2], [b/2, c]] with N | c.
Below, [a, b, c] stands for T, and also for the binary quadratic form a x^2 + b x y + c y^2.

{self._qexp_rule(k, j)}
fourier_data lists one [T, a(T)] for each class of T under these substitutions, for every
class with a member [a, b, c] with a + c/N < {self._qexp_box(data, level)}; the coefficient of
the other members follows from that rule.  (T and its image under a substitution of
determinant -1 are in general listed separately.)

{self._qexp_coeff_shape(j)}The coordinates are in the basis basis_data of {ring},
each basis element given as [numerator, denominator], with the numerator the list of
coefficients of a polynomial in a root nu of the defining polynomial poly_data (constant
term first).  {norm}

To get a dictionary from [a, b, c] to a(T), as an element of the coefficient field
{"(for j > 0, the list of its j + 1 components)" if j else ""}, type "F = make_data()".
"""
        code = """
def make_data():
    R = PolynomialRing(QQ, 'x')
    poly = R(poly_data)
    if poly.degree() == 1:
        K, nu = QQ, -poly[0]
    else:
        K = NumberField(poly, 'nu')
        nu = K.gen()
    basis = [sum(QQ(c) * nu**i for i, c in enumerate(num)) / den for num, den in basis_data]
    elt = lambda v: sum(c * b for c, b in zip(v, basis))
    if weight[1] == 0:
        return {tuple(T): elt(v) for T, v in fourier_data}
    return {tuple(T): [elt(c) for c in v] for T, v in fourier_data}

"""
        explain = "\n".join(" " + line if line else line for line in explain.split("\n"))
        return self._wrap(lang.comment(explain) + code
                          + lang.assign('level', level)
                          + lang.assign('weight', form['weight'])
                          + lang.assign('poly_data', poly)
                          + lang.assign('basis_data', basis)
                          + (lang.assign('ideal_data', hecke_nf['qexp_ideal']) if ideal_index > 1 else '')
                          + lang.assign('fourier_data', data),
                          label + '.qexp',
                          lang=lang,
                          title='Fourier coefficients of newform %s,' % label)

    @staticmethod
    def _qexp_box(data, level):
        """The least B such that the stored representatives all have a + c/N < B."""
        return 1 + max(a + c // level for (a, b, c), _ in data)

    def download_traces(self, label, lang='text'):
        data = self._get_traces(label)
        # to return errors
        if not isinstance(data,list):
            return data
        return self._wrap(Json.dumps(data),
                          label + '.traces',
                          lang=lang,
                          title='Trace form for %s,'%(label))

    @staticmethod
    def _assign_rows(lang, name, rows):
        """
        The assignment of the list ``rows`` to the variable ``name`` in the download language
        ``lang``, one row per line.  The language serializes the values (strings, None, and the
        choice between Magma sequences and lists) and ends the statement.
        """
        if lang.name in ['text', 'csv']:
            # these languages assign nothing; write the list as in the text download
            lang = SMF_download.languages['text']
            start, end = '[', ']'
        else:
            # Magma chooses between a sequence and a list from the types of the entries
            start, end = lang.delim([row for row in rows if row != []], 1)
            if lang.name == 'gp':
                # braces let gp read the list over several lines
                start, end = '{' + start, end + '}'
        body = start + '\n' + ',\n'.join(lang.to_lang(row, level=2) for row in rows) + '\n' + end
        if lang.name == 'text':
            return name + ' = ' + body + '\n'
        return lang.assign(name, body)

    def download_multiple_traces(self, info, spaces=False):
        lang = self.languages.get(info.get(self.lang_key, 'text').strip(), self.languages['text'])
        query = literal_eval(info.get('query', '{}'))
        if spaces:
            count = db.smf_newspaces.count(query)
        else:
            count = db.smf_newforms.count(query)
        limit = 1000
        if count > limit:
            flash_error("We limit downloads of traces to %s forms", limit)
            return redirect(url_for('.index'))
        if spaces:
            res = list(db.smf_newspaces.search(query, projection=['label', 'traces']))
        else:
            res = list(db.smf_newforms.search(query, projection=['label', 'traces']))
        s = ""
        c = lang.comment_prefix
        s += c + ' Query "%s" returned %d %s.\n\n' % (str(info.get('query')), len(res), 'spaces' if spaces else 'forms')
        s += c + ' Below are two lists, one called labels, and one called traces (in matching order).\n'
        s += c + ' Each list of traces starts with a_1 (giving the dimension).\n\n'
        s += self._assign_rows(lang, 'labels', [rec['label'] for rec in res]) + '\n'
        s += self._assign_rows(lang, 'traces', [rec.get('traces') or [] for rec in res])
        return self._wrap(s, 'smf_newspaces_traces' if spaces else 'smf_newforms_traces', lang=lang)

    def download_multiple_space_traces(self, info):
        return self.download_multiple_traces(info, spaces=True)

#    def _download_cc(self, label, lang, col, suffix, title):
#        try:
#            code = encode_hecke_orbit(label)
#        except ValueError:
#            return abort(404, "Invalid label: %s"%label)
#        if not db.mf_hecke_cc.exists({'hecke_orbit_code':code}):
#            return abort(404, "No form found for %s"%(label))
#        def cc_generator():
#            yield '[\n'
#            for ev in db.mf_hecke_cc.search(
#                    {'hecke_orbit_code':code},
#                    ['label',
#                     'embedding_root_real',
#                     'embedding_root_imag',
#                     col],
#                    sort=['conrey_index', 'embedding_index']):
#                D = {'label':ev.get('label'),
#                     col:ev.get(col)}
#                root = (ev.get('embedding_root_real'),
#                        ev.get('embedding_root_imag'))
#                if root != (None, None):
#                    D['root'] = root
#                yield Json.dumps(D) + ',\n\n'
#            yield ']\n'
#        filename = label + suffix
#        title += ' for newform %s,'%(label)
#        return self._wrap_generator(cc_generator(),
#                                    filename,
#                                    lang=lang,
#                                    title=title)
#
#    def download_cc_data(self, label, lang='text'):
#        return self._download_cc(label, lang, 'an_normalized', '.cplx', 'Complex embeddings')
#
#    def download_satake_angles(self, label, lang='text'):
#        return self._download_cc(label, lang, 'angles', '.angles', 'Satake angles')

    def download_embedding(self, label, lang='text'):
        # lambda_p_normalized: pairs [re, im] of iota(lambda_p)/p^(w/2), p < 100, w the motivic weight
        # (2k + j - 3 in degree 2, nk - n(n+1)/2 in degree n > 2);
        # lambda_p_square_normalized: iota(lambda_{p^2})/p^w, p^2 < 100 (None where p | N)
        data = db.smf_hecke_cc.lucky({'label':label},
                                    ['label',
                                     'weight',
                                     'embedding_root_real',
                                     'embedding_root_imag',
                                     'lambda_p_normalized',
                                     'lambda_p_square_normalized',
                                     'exact',
                                     'error_bound'])
        if data is None:
            return abort(404, "No embedded newform found for %s"%(label))
        root = (data.pop('embedding_root_real', None),
                data.pop('embedding_root_imag', None))
        if root != (None, None):
            data['root'] = root
        return self._wrap(Json.dumps(data),
                          label,
                          lang=lang,
                          title='Coefficient data for embedded newform %s,'%label)

    def _orbit_cc_rows(self, label, cols):
        """The newform row (label, weight, hecke_orbit_code, level) and its
        rows of smf_hecke_cc in the order of the embeddings, or an abort response"""
        f = db.smf_newforms.lookup(label, ['label', 'weight', 'hecke_orbit_code', 'level'])
        if f is None:
            return None, abort(404, "Label not found: %s" % label)
        rows = []
        if 'smf_hecke_cc' in db.tablenames:
            rows = list(db.smf_hecke_cc.search({'hecke_orbit_code': f['hecke_orbit_code']}, cols, sort=['embedding_index']))
        if not rows:
            return None, abort(404, "No embeddings stored for %s" % label)
        return (f, rows), None

    def download_embeddings(self, label, lang='text'):
        """All the embeddings of a newform orbit (its rows of smf_hecke_cc), as download_embedding"""
        res, err = self._orbit_cc_rows(label, ['label', 'embedding_root_real', 'embedding_root_imag',
                                               'lambda_p_normalized', 'lambda_p_square_normalized',
                                               'exact', 'error_bound'])
        if err is not None:
            return err
        f, rows = res
        for r in rows:
            root = (r.pop('embedding_root_real', None), r.pop('embedding_root_imag', None))
            if root != (None, None):
                r['root'] = root
        # the motivic weight: 2k + j - 3 in degree 2, nk - n(n+1)/2 in degree n > 2, as on the pages
        w = motivic_weight(int(label.split('.')[0]), f['weight'])
        data = {'label': label, 'weight': f['weight'],
                'normalization': 'lambda_p_normalized: pairs [re, im] of iota(lambda_p)/p^(%d/2) for the primes p < 100; '
                                 'lambda_p_square_normalized: iota(lambda_{p^2})/p^%d for p^2 < 100; null where p divides the level '
                                 'or the value is not known' % (w, w),
                'embeddings': rows}
        return self._wrap(Json.dumps(data), label + '.embeddings', lang=lang,
                          title='Embeddings of newform %s,' % label)

    def download_satake(self, label, lang='text'):
        """The Satake parameters alpha_{p,1}, ..., alpha_{p,4} (pairs [re, im], normalized to be
        unitary for the tempered forms) of every embedding at the good primes p < 100, as on the
        embedded newform pages (WebNewform.satake_parameters): null where the stored values do not
        determine them to 6 digits"""
        if int(label.split('.')[0]) != 2:
            return abort(404, "No Satake parameters for the Siegel modular forms of degree > 2")
        res, err = self._orbit_cc_rows(label, ['label'])
        if err is not None:
            return err
        _, rows = res
        elabels = [r['label'][len(label) + 1:] for r in rows]
        try:
            form = WebNewform.by_label(label, embedding_label=elabels[0])
        except ValueError as e:
            return abort(404, str(e))
        out = []
        for el in elabels:
            form.embedding_label = el
            form.__dict__.pop('_satake_exact', None)       # lazy, depends on the embedding
            form.setup_cc_data({'CC_m': [form.embedding_from_embedding_label(el)]})
            params = {}
            for p in form.cc_good_primes():
                a = form.satake_parameters(p)
                params[str(p)] = None if a is None else [[z.real, z.imag] for z in a]
            out.append({'label': '%s.%s' % (label, el), 'satake_parameters': params})
        data = {'label': label, 'weight': form.weight,
                'normalization': 'alpha_{p,i}: inverse roots of Q_p(p^(-w/2) T), w = 2k + j - 3, Q_p the spin Euler factor; '
                                 'ordered by argument, then absolute value; good primes p < 100 only',
                'embeddings': out}
        return self._wrap(Json.dumps(data), label + '.satake', lang=lang,
                          title='Satake parameters of newform %s,' % label)

    def download_newform(self, label, lang='text'):
        data = db.smf_newforms.lookup(label)
        if data is None:
            return abort(404, "Label not found: %s"%label)
        form = WebNewform(data)
        if form.has_exact_qexp:
            data['qexp'] = form.qexp
            data['traces'] = form.texp
        return self._wrap(Json.dumps(data),
                          label,
                          lang=lang,
                          title='Stored data for newform %s,'%(label))

    def download_newspace(self, label, lang='text'):
        data = db.smf_newspaces.lookup(label)
        if data is None:
            return abort(404, "Label not found: %s"%label)
        space = WebNewformSpace(data)
        data['newforms'] = [form['label'] for form in space.newforms]
        # Oldspace data is not yet available (see WebNewformSpace.__init__)
        # data['oldspaces'] = space.oldspaces
        return self._wrap(Json.dumps(data),
                          label,
                          lang=lang,
                          title='Stored data for newspace %s,'%(label))

    def download_full_space(self, label, lang='text'):
        try:
            space = WebGamma1Space.by_label(label)
        except ValueError:
            return abort(404, "Label not found: %s"%label)
        data = {}
        for attr in ['level', 'weight', 'label', 'oldspaces']:
            data[attr] = getattr(space, attr)
        data['newspaces'] = [spc['label'] for spc, forms in space.decomp]
        data['newforms'] = sum([[form['label'] for form in forms] if spc.get('num_forms') is not None else [None] for spc, forms in space.decomp], [])
        if None in data['newforms']:
            data.pop('newforms')
        data['dimgrid'] = space.dim_grid._grid
        return self._wrap(Json.dumps(data),
                          label,
                          lang=lang,
                          title='Stored data for newspace %s,'%(label))

    def download_spaces(self, info):
        lang = self.languages.get(info.get(self.lang_key, 'text').strip(), self.languages['text'])
        query = literal_eval(info.get('query', '{}'))
        proj = [c for c in ['label', 'analytic_conductor', 'char_order', 'cusp_dim', 'new_cusp_dim', 'num_forms']
                if c == 'label' or c in db.smf_newspaces.search_cols]
        spaces = list(db.smf_newspaces.search(query, projection=proj))
        s = ""
        c = lang.comment_prefix
        s += c + ' Query "%s" returned %d spaces.\n\n' % (str(info.get('query')), len(spaces))
        s += c + ' Below one list called data.\n'
        s += c + ' Each entry in the list has the form:\n'
        s += c + " %s\n" % proj
        s += self._assign_rows(lang, 'data', [[spc.get(col) for col in proj] for spc in spaces])
        return self._wrap(s, 'smf_newspaces', lang=lang)




    # Magma
    """
    For possible later use: functions to cut out a space of modular symbols using a linear combination of T_n's.

    function ModularSymbolsDual(M, V)   // copied from modsym.m
       assert V subset DualRepresentation(M); MM := New(ModSym); MM`root := AmbientSpace(M); MM`is_ambient_space := false;
       MM`dual_representation := V; MM`dimension := Dimension(V); MM`sign := M`sign; MM`F := M`F; MM`k := M`k;
       return MM;
    end function;

    function KernelLinearCombo(I, M)
      //The kernel of I on M, the subspace of M defined as the kernel of sum_i I[i][1]*T_{I[i][2]}.

      cutter := &+[c[2]*DualHeckeOperator(M,c[1]) : c in I];
      W := RowSpace(KernelMatrix(cutter)*BasisMatrix(DualRepresentation(M)));
      N := ModularSymbolsDual(AmbientSpace(M),W);
      return N;
    end function;
    """
    def _magma_ConvertToHeckeField(self, newform, hecke_nf):
        begin = ['function ConvertToHeckeField(input: pass_field := false, Kf := [])',
                 '    if not pass_field then']
        if newform.dim == 1:
            return begin + [
                    '        Kf := Rationals();',
                    '    end if;',
                    '    return [Kf!elt[1] : elt in input];',
                    'end function;',
                    ]
        elif hecke_nf['hecke_ring_cyclotomic_generator'] > 0:
            return begin + [
                    '        Kf := CyclotomicField(%d);' % hecke_nf['hecke_ring_cyclotomic_generator'],
                    '    end if;',
                    '    return [ #coeff eq Kf!0 select 0 else &+[ elt[1]*Kf.1^elt[2] : elt in coeff]  : coeff in input];',
                    'end function;',
                    ]
        elif hecke_nf['hecke_ring_power_basis']:
            return begin + [
                    '        ' + self.assign('magma', 'poly', newform.field_poly, level = 1).rstrip('\n'),
                    '        Kf := NumberField(Polynomial([elt : elt in poly]));',
                    '        AssignNames(~Kf, ["nu"]);',
                    '    end if;',
                    '    Rfbasis := [Kf.1^i : i in [0..Degree(Kf)-1]];',
                    '    inp_vec := Vector(Rfbasis)*ChangeRing(Transpose(Matrix([[elt : elt in row] : row in input])),Kf);',
                    '    return Eltseq(inp_vec);',
                    'end function;',
                    ]
        else:
            return begin + [
                    '        ' + self.assign('magma', 'poly', newform.field_poly, level = 1).rstrip('\n'),
                    '        Kf := NumberField(Polynomial([elt : elt in poly]));',
                    '        AssignNames(~Kf, ["nu"]);',
                    '    end if;',
                    '    ' + self.assign('magma', 'Rf_num', hecke_nf['hecke_ring_numerators']).rstrip('\n'),
                    '    ' + self.assign('magma', 'Rf_basisdens', hecke_nf['hecke_ring_denominators']).rstrip('\n'),
                    '    Rf_basisnums := ChangeUniverse([[z : z in elt] : elt in Rf_num], Kf);',
                    '    Rfbasis := [Rf_basisnums[i]/Rf_basisdens[i] : i in [1..Degree(Kf)]];',
                    '    inp_vec := Vector(Rfbasis)*ChangeRing(Transpose(Matrix([[elt : elt in row] : row in input])),Kf);',
                    '    return Eltseq(inp_vec);',
                    'end function;',
                    ]

    def _magma_MakeCharacters(self, newform, hecke_nf):
        """
            Given a WebNewform r from smf_newforms containing columns
            level,weight,char_orbit_label,char_values
            returns a string containing magma code to create the character
            for r in magma using the default generators.
        """
        level = newform.level
        order = newform.char_values[1]
        char_gens = newform.char_values[2]
        explain = '// To make the character of type GrpDrchElt, type "MakeCharacter_%d_%s();"' % (newform.level, newform.char_orbit_label)
        self.explain.append(explain)
        out = [
                explain,
                'function MakeCharacter_%d_%s()' % (newform.level, newform.char_orbit_label),
                '    ' + self.assign('magma', 'N', level).rstrip('\n'), # level
                '    ' + self.assign('magma', 'order', order).rstrip('\n'), # order of the character
                '    ' + self.assign('magma', 'char_gens', char_gens, level = 1).rstrip('\n'), # generators
                '    ' + self.assign('magma', 'v', newform.char_values[3]).rstrip('\n'),
                '    // chi(gens[i]) = zeta^v[i]',
                '    assert SequenceToList(UnitGenerators(DirichletGroup(N))) eq char_gens;',
                '    F := CyclotomicField(order);',
                '    chi := DirichletCharacterFromValuesOnUnitGenerators(DirichletGroup(N,F),[F|F.1^e:e in v]);',
                '    return MinimalBaseRingCharacter(chi);',
                'end function;',
                '',
                ]
        if hecke_nf is None or hecke_nf['hecke_ring_character_values'] is None:
            return out + [
                    'function MakeCharacter_%d_%s_Hecke(Kf)' % (newform.level, newform.char_orbit_label),
                    '    return MakeCharacter_%d_%s();' % (newform.level, newform.char_orbit_label),
                    'end function;'
                    ]
        else:
            # hecke_nf['hecke_ring_character_values'] = list of pairs
            #   [[m1,[a11,...a1n]],[m2,[a12,...,a2n]],...] where [m1,m2,...,mr]
            #   are generators for Z/NZ and [ai1,...,ain] is the value of chi(mi)
            #   expressed in terms of the Hecke ring basis or in cyclotomic representation
            #   [[c,e]] encoding c x zeta_m^e where m is hecke_ring_cyclotomic_generator
            assert char_gens == [elt[0] for elt in hecke_nf['hecke_ring_character_values']]
            char_values = [elt[1] for elt in hecke_nf['hecke_ring_character_values']]
            explain = '// To make the character of type GrpDrchElt with Codomain the HeckeField, type "MakeCharacter_%d_%s_Hecke();"' % (newform.level, newform.char_orbit_label)
            self.explain.append(explain)
            out += [
                explain,
                'function MakeCharacter_%d_%s_Hecke(Kf)' % (newform.level, newform.char_orbit_label),
                    '    ' + self.assign('magma', 'N', level).rstrip('\n'), # level
                    '    ' + self.assign('magma', 'order', order).rstrip('\n'), # order of the character
                    '    ' + self.assign('magma', 'char_gens', char_gens, level = 1).rstrip('\n'), # generators
                    '    ' + self.assign('magma', 'char_values', char_values, level = 1).rstrip('\n'), # chi(gens[i]) = zeta_n^exp[i]
                    '    assert SequenceToList(UnitGenerators(DirichletGroup(N))) eq char_gens;',
                    '    values := ConvertToHeckeField(char_values : pass_field := true, Kf := Kf); // the value of chi on the gens as elements in the Hecke field',
                    '    F := Universe(values);// the Hecke field',
                    '    chi := DirichletCharacterFromValuesOnUnitGenerators(DirichletGroup(N,F),values);',
                    '    return chi;',
                    'end function;'
                    ]
            return out

    def _magma_ExtendMultiplicatively(self):
        return [
                'function ExtendMultiplicatively(weight, aps, character)',
                '    prec := NextPrime(NthPrime(#aps)) - 1; // we will able to figure out a_0 ... a_prec',
                '    primes := PrimesUpTo(prec);',
                '    prime_powers := primes;',
                '    assert #primes eq #aps;',
                '    log_prec := Floor(Log(prec)/Log(2)); // prec < 2^(log_prec+1)',
                '    F := Universe(aps);',
                '    FXY<X, Y> := PolynomialRing(F, 2);',
                '    // 1/(1 - a_p T + p^(weight - 1) * char(p) T^2) = 1 + a_p T + a_{p^2} T^2 + ...',
                '    R<T> := PowerSeriesRing(FXY : Precision := log_prec + 1);',
                '    recursion := Coefficients(1/(1 - X*T + Y*T^2));',
                '    coeffs := [F!0: i in [1..(prec+1)]];',
                '    coeffs[1] := 1; //a_1',
                '    for i := 1 to #primes do',
                '        p := primes[i];',
                '        coeffs[p] := aps[i];',
                '        b := p^(weight - 1) * F!character(p);',
                '        r := 2;',
                '        p_power := p * p;',
                '        //deals with powers of p',
                '        while p_power le prec do',
                '            Append(~prime_powers, p_power);',
                '            coeffs[p_power] := Evaluate(recursion[r + 1], [aps[i], b]);',
                '            p_power *:= p;',
                '            r +:= 1;',
                '        end while;    ',
                '    end for;',
                '    Sort(~prime_powers);',
                '    for pp in prime_powers do',
                '        for k := 1 to Floor(prec/pp) do',
                '            if GCD(k, pp) eq 1 then',
                '                coeffs[pp*k] := coeffs[pp]*coeffs[k];',
                '            end if;',
                '        end for;',
                '    end for;',
                '    return coeffs;',
                'end function;',
                ]

    def _magma_qexpCoeffs(self, newform, hecke_nf):
        explain = '// To make the coeffs of the qexp of the newform in the Hecke field type "qexpCoeffs();"'
        self.explain.append(explain)
        return [
            'function qexpCoeffs()',
            '    ' + explain,
            '    ' + self.assign('magma', 'weight', newform.weight).rstrip('\n'),
            '    ' + self.assign('magma', 'raw_aps', hecke_nf['ap'], prepend = '    '*2).rstrip('\n'),
            '    aps := ConvertToHeckeField(raw_aps);',
            '    chi := MakeCharacter_%d_%s_Hecke(Universe(aps));' % (newform.level, newform.char_orbit_label),
            '    return ExtendMultiplicatively(weight, aps, chi);',
            'end function;',
            ]

    def _magma_MakeNewformModSym(self, newform, hecke_nf ):
        """
        Given a WebNewform r from smf_newforms containing columns::

            label,level,weight,char_orbit_label,char_values,cutters

        returns a string containing magma code to create the newform
        Galois orbit as a modular symbols space using Hecke cutters in magma.
        """
        N = newform.level
        k = newform.weight
        o = newform.char_orbit_label

        assert k >= 2   # modular symbols only in weight >= 2

        cutters = "[" + ",".join("<%d,R!%s" % (c[0], c[1]) + ">" for c in newform.hecke_cutters) + "]"
        explain = [ '// To make the Hecke irreducible modular symbols subspace (type ModSym)',
                    '// containing the newform, type "MakeNewformModSym_%s();".' % (newform.label.replace(".","_"), ),
                    '// This may take a long time!  To see verbose output, uncomment the SetVerbose line below.'
        ]
        self.explain += explain
        return explain + [
                "function MakeNewformModSym_%s()"  % (newform.label.replace(".","_"), ),
                "    R<x> := PolynomialRing(Rationals());",
                "    chi := MakeCharacter_%d_%s();" % (N, o),
                "    // SetVerbose(\"ModularSymbols\", true);",
                "    Snew := NewSubspace(CuspidalSubspace(ModularSymbols(chi,%d,-1)));" % (k, ),
                "    Vf := Kernel(%s,Snew);" % (cutters,),
                "    return Vf;",
                "end function;",
                ]

    def _magma_MakeNewformModFrm(self, newform, hecke_nf):
        """
        Given a WebNewform r from smf_newforms containing columns::

            label,level,weight,char_orbit_label,char_values

        and h a row from smf_hecke_nf containing columns::

            hecke_ring_numerators,hecke_ring_denominators,
            hecke_ring_cyclotomic_generator

        and v a list whose nth entry is the entry an from the table smf_hecke_nf
        (consisting of a list of integers giving the Hecke eigenvalue
        as a linear combination of the basis specified in the orbit table)
        so in particular v[0] = 0 and v[1] = 1,
        returns a string containing magma code to create the newform
        as a representative q-expansion (type ModFrm) in magma.
        """
        explain = [
                '// To make the newform (type ModFrm), type "MakeNewformModFrm_%s();".' % (newform.label.replace(".", "_"), ),
                '// This may take a long time!  To see verbose output, uncomment the SetVerbose lines below.',
                '// The precision argument determines an initial guess on how many Fourier coefficients to use.',
                '// This guess is increased enough to uniquely determine the newform.'
        ]
        self.explain += explain
        return explain + [
                'function MakeNewformModFrm_%s(:prec:=%d)' % (newform.label.replace(".","_"), newform.dim),
                '    chi := MakeCharacter_%d_%s();' % (newform.level, newform.char_orbit_label),
                '    f_vec := qexpCoeffs();',
                '    Kf := Universe(f_vec);',
                '    // SetVerbose("ModularForms", true);',
                '    // SetVerbose("ModularSymbols", true);',
                '    S := CuspidalSubspace(ModularForms(chi, %d));' % newform.weight,
                '    S := BaseChange(S, Kf);',
                '    maxprec := NextPrime(%d) - 1;' % hecke_nf['maxp'],
                '    while true do',
                '        trunc_vec := Vector(Kf, [0] cat [f_vec[i]: i in [1..prec]]);',
                # weight 1 does not have NewSpace functionality, and anyway that
                # would be an extra possibly expensive linear algebra step
                '        B := Basis(S, prec + 1);',
                '        S_basismat := Matrix([AbsEltseq(g): g in B]);',
                '        if Rank(S_basismat) eq Min(NumberOfRows(S_basismat), NumberOfColumns(S_basismat)) then',
                '            S_basismat := ChangeRing(S_basismat,Kf);',
                '            f_lincom := Solution(S_basismat,trunc_vec);',
                '            f := &+[f_lincom[i]*Basis(S)[i] : i in [1..#Basis(S)]];',
                '            return f;',
                '        end if;',
                '        error if prec eq maxprec, "Unable to distinguish newform within newspace";',
                '        prec := Min(Ceiling(1.25 * prec), maxprec);',
                '    end while;',
                'end function;'
                ]


    def download_newform_to_magma(self, label, lang='magma'):
        data = db.smf_newforms.lookup(label)
        if data is None:
            return abort(404, "Label not found: %s"%label)
        newform = WebNewform(data)
        hecke_nf = self._get_hecke_nf(label)

        self.explain = []
        out = []
        newlines = [''] * 2
        if newform.has_exact_qexp:
            out += self._magma_ConvertToHeckeField(newform, hecke_nf) + newlines

        out += self._magma_MakeCharacters(newform, hecke_nf) + newlines

        if newform.has_exact_qexp:
            # to return errors
            # this line will never be ran if the data is correct
            if not isinstance(hecke_nf, dict): # pragma: no cover
                return hecke_nf  # pragma: no cover
            out += self._magma_ExtendMultiplicatively() + newlines
            out += self._magma_qexpCoeffs(newform, hecke_nf) + newlines


            # The Sturm bound is not enough precision; see Github issue 4354
            # prec = db.smf_newspaces.lucky({'label': newform.space_label}, 'sturm_bound')
            out += self._magma_MakeNewformModFrm(newform, hecke_nf) + newlines
        if newform.hecke_cutters is not None and newform.weight > 1:
            out += self._magma_MakeNewformModSym(newform, hecke_nf)

        outstr = "\n".join(self.explain + out)

        return self._wrap(outstr,
                          label,
                          lang=lang,
                          title='Make newform %s in Magma,'%(label))
