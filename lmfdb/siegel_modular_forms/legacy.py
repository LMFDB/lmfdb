# -*- coding: utf-8 -*-
"""
Redirects from the URLs of the old Siegel modular forms pages (the samples of smf_samples, the
families of smf_families and the L-functions of the samples) to the newform, space and search pages.

An old sample is resolved at request time, so the redirect survives a relabelling: an Eisenstein
series ('F'), Klingen Eisenstein series ('Q') or Saito-Kurokawa lift ('P') goes to the unique orbit
of that type at its level and weight, any other form ('G') to the orbit with its dimension and trace
of lambda_2 (from smf_ev).  The samples whose stored eigenvalues are wrong (Klingen series of weight
24 to 38, Eisenstein series of weight 38 to 48) are of the first kind, so they resolve by type.
"""
from fractions import Fraction

from flask import redirect, url_for
from lmfdb import db
from lmfdb.utils import flash_info

# 'collection.name': (level, k, j, type, dimension, trace of lambda_2 or None[, degree]), the degree 2
# when it is not given; None: not in the database (the samples of degree 4 and weight 16)
SAMPLES = {
    'Kp.2_PY2_277': (277, 2, 0, 'G', 1, '-2'),
    'Kp.2_PY2_349': (349, 2, 0, 'G', 1, '-2'),
    'Kp.2_PY2_353': (353, 2, 0, 'G', 1, '-1'),
    'Kp.2_PY2_389': (389, 2, 0, 'G', 1, '-1'),
    'Kp.2_PY2_461': (461, 2, 0, 'G', 1, '0'),
    'Kp.2_PY2_523': (523, 2, 0, 'G', 1, '-1'),
    'Kp.2_PY2_587_minus': (587, 2, 0, 'G', 1, '-3'),
    'Kp.2_PY2_587_plus': (587, 2, 0, 'G', 1, '-1'),
    'Sp4Z.10_E': (1, 10, 0, 'F', 1, None),
    'Sp4Z.10_Maass': (1, 10, 0, 'P', 1, None),
    'Sp4Z.12_E': (1, 12, 0, 'F', 1, None),
    'Sp4Z.12_Klingen': (1, 12, 0, 'Q', 1, None),
    'Sp4Z.12_Maass': (1, 12, 0, 'P', 1, None),
    'Sp4Z.14_E': (1, 14, 0, 'F', 1, None),
    'Sp4Z.14_Maass': (1, 14, 0, 'P', 1, None),
    'Sp4Z.16_E': (1, 16, 0, 'F', 1, None),
    'Sp4Z.16_Klingen': (1, 16, 0, 'Q', 1, None),
    'Sp4Z.16_Maass': (1, 16, 0, 'P', 2, None),
    'Sp4Z.18_E': (1, 18, 0, 'F', 1, None),
    'Sp4Z.18_Klingen': (1, 18, 0, 'Q', 1, None),
    'Sp4Z.18_Maass': (1, 18, 0, 'P', 2, None),
    'Sp4Z.20_E': (1, 20, 0, 'F', 1, None),
    'Sp4Z.20_Klingen': (1, 20, 0, 'Q', 1, None),
    'Sp4Z.20_Maass': (1, 20, 0, 'P', 2, None),
    'Sp4Z.20_Ups': (1, 20, 0, 'G', 1, '-840960'),
    'Sp4Z.22_E': (1, 22, 0, 'F', 1, None),
    'Sp4Z.22_Klingen': (1, 22, 0, 'Q', 1, None),
    'Sp4Z.22_Maass': (1, 22, 0, 'P', 3, None),
    'Sp4Z.22_Ups': (1, 22, 0, 'G', 1, '-2215680'),
    'Sp4Z.24_E': (1, 24, 0, 'F', 1, None),
    'Sp4Z.24_Klingen': (1, 24, 0, 'Q', 2, None),
    'Sp4Z.24_Maass': (1, 24, 0, 'P', 3, None),
    'Sp4Z.24_Ups_I': (1, 24, 0, 'G', 1, '-5560320'),
    'Sp4Z.24_Ups_II': (1, 24, 0, 'G', 1, '-6465024'),
    'Sp4Z.26_E': (1, 26, 0, 'F', 1, None),
    'Sp4Z.26_Klingen': (1, 26, 0, 'Q', 1, None),
    'Sp4Z.26_Maass': (1, 26, 0, 'P', 3, None),
    'Sp4Z.26_Ups_I': (1, 26, 0, 'G', 1, '-5276160'),
    'Sp4Z.26_Ups_II': (1, 26, 0, 'G', 1, '-18063360'),
    'Sp4Z.28_E': (1, 28, 0, 'F', 1, None),
    'Sp4Z.28_Klingen': (1, 28, 0, 'Q', 2, None),
    'Sp4Z.28_Maass': (1, 28, 0, 'P', 4, None),
    'Sp4Z.28_Ups': (1, 28, 0, 'G', 3, '-137681664'),
    'Sp4Z.30_E': (1, 30, 0, 'F', 1, None),
    'Sp4Z.30_Klingen': (1, 30, 0, 'Q', 2, None),
    'Sp4Z.30_Maass': (1, 30, 0, 'P', 4, None),
    'Sp4Z.30_Ups': (1, 30, 0, 'G', 4, '-374036736'),
    'Sp4Z.32_E': (1, 32, 0, 'F', 1, None),
    'Sp4Z.32_Klingen': (1, 32, 0, 'Q', 2, None),
    'Sp4Z.32_Maass': (1, 32, 0, 'P', 4, None),
    'Sp4Z.32_Ups': (1, 32, 0, 'G', 5, '-2026982400'),
    'Sp4Z.34_E': (1, 34, 0, 'F', 1, None),
    'Sp4Z.34_Klingen': (1, 34, 0, 'Q', 2, None),
    'Sp4Z.34_Maass': (1, 34, 0, 'P', 5, None),
    'Sp4Z.34_Ups': (1, 34, 0, 'G', 6, '-10591282176'),
    'Sp4Z.36_E': (1, 36, 0, 'F', 1, None),
    'Sp4Z.36_Klingen': (1, 36, 0, 'Q', 3, None),
    'Sp4Z.36_Maass': (1, 36, 0, 'P', 5, None),
    'Sp4Z.36_Ups': (1, 36, 0, 'G', 8, '-29594784000'),
    'Sp4Z.38_E': (1, 38, 0, 'F', 1, None),
    'Sp4Z.38_Klingen': (1, 38, 0, 'Q', 2, None),
    'Sp4Z.38_Maass': (1, 38, 0, 'P', 5, None),
    'Sp4Z.38_Ups': (1, 38, 0, 'G', 8, '-20954776320'),
    'Sp4Z.40_E': (1, 40, 0, 'F', 1, None),
    'Sp4Z.40_Klingen': (1, 40, 0, 'Q', 3, None),
    'Sp4Z.40_Maass': (1, 40, 0, 'P', 6, None),
    'Sp4Z.40_Ups': (1, 40, 0, 'G', 11, '-1134293690880'),
    'Sp4Z.42_E': (1, 42, 0, 'F', 1, None),
    'Sp4Z.42_Klingen': (1, 42, 0, 'Q', 3, None),
    'Sp4Z.42_Maass': (1, 42, 0, 'P', 6, None),
    'Sp4Z.42_Ups': (1, 42, 0, 'G', 12, '-3058161415680'),
    'Sp4Z.44_E': (1, 44, 0, 'F', 1, None),
    'Sp4Z.44_Klingen': (1, 44, 0, 'Q', 3, None),
    'Sp4Z.44_Maass': (1, 44, 0, 'P', 6, None),
    'Sp4Z.44_Ups': (1, 44, 0, 'G', 14, '5369579792640'),
    'Sp4Z.46_E': (1, 46, 0, 'F', 1, None),
    'Sp4Z.46_Klingen': (1, 46, 0, 'Q', 3, None),
    'Sp4Z.46_Maass': (1, 46, 0, 'P', 7, None),
    'Sp4Z.46_Ups': (1, 46, 0, 'G', 16, '-32359465155840'),
    'Sp4Z.48_E': (1, 48, 0, 'F', 1, None),
    'Sp4Z.48_Klingen': (1, 48, 0, 'Q', 4, None),
    'Sp4Z.48_Maass': (1, 48, 0, 'P', 7, None),
    'Sp4Z.48_Ups': (1, 48, 0, 'G', 19, '46371619055616'),
    'Sp4Z.4_E': (1, 4, 0, 'F', 1, None),
    'Sp4Z.50_E': (1, 50, 0, 'F', 1, None),
    'Sp4Z.50_Klingen': (1, 50, 0, 'Q', 3, None),
    'Sp4Z.50_Maass': (1, 50, 0, 'P', 7, None),
    'Sp4Z.50_Ups': (1, 50, 0, 'G', 20, None),
    'Sp4Z.52_E': (1, 52, 0, 'F', 1, None),
    'Sp4Z.52_Klingen': (1, 52, 0, 'Q', 4, None),
    'Sp4Z.52_Maass': (1, 52, 0, 'P', 8, None),
    'Sp4Z.52_Ups': (1, 52, 0, 'G', 24, None),
    'Sp4Z.54_E': (1, 54, 0, 'F', 1, None),
    'Sp4Z.54_Klingen': (1, 54, 0, 'Q', 4, None),
    'Sp4Z.54_Maass': (1, 54, 0, 'P', 8, None),
    'Sp4Z.54_Ups': (1, 54, 0, 'G', 26, None),
    'Sp4Z.56_E': (1, 56, 0, 'F', 1, None),
    'Sp4Z.56_Klingen': (1, 56, 0, 'Q', 4, None),
    'Sp4Z.56_Maass': (1, 56, 0, 'P', 8, None),
    'Sp4Z.56_Ups': (1, 56, 0, 'G', 29, None),
    'Sp4Z.58_E': (1, 58, 0, 'F', 1, None),
    'Sp4Z.58_Klingen': (1, 58, 0, 'Q', 4, None),
    'Sp4Z.58_Maass': (1, 58, 0, 'P', 9, None),
    'Sp4Z.6_E': (1, 6, 0, 'F', 1, None),
    'Sp4Z.8_E': (1, 8, 0, 'F', 1, None),
    'Sp4Z_2.10_E': (1, 10, 2, 'Q', 1, None),
    'Sp4Z_2.14_C': (1, 14, 2, 'G', 1, '-19200'),
    'Sp4Z_2.16_C': (1, 16, 2, 'G', 2, '-58752'),
    'Sp4Z_2.18_C': (1, 18, 2, 'G', 2, '-28032'),
    'Sp4Z_2.20_C1': (1, 20, 2, 'G', 1, '-99840'),
    'Sp4Z_2.20_C2': (1, 20, 2, 'G', 2, '780288'),
    'Sp4Z_2.20_E': (1, 20, 2, 'Q', 1, None),
    'Sp4Z_2.22_C': (1, 22, 2, 'G', 5, '3744000'),
    'Sp4Z_2.24_C': (1, 24, 2, 'G', 5, '9924480'),
    'Sp4Z_2.26_C': (1, 26, 2, 'G', 8, '81251712'),
    'Sp4Z_2.28_C': (1, 28, 2, 'G', 10, '228145920'),
    'Sp4Z_2.30_C': (1, 30, 2, 'G', 11, '873326592'),
    'Sp6Z.12_Miyawaki': (1, 12, 0, 'M', 1, None, 3),
    'Sp6Z.14_Miyawaki': (1, 14, 0, 'M', 1, None, 3),
    'Sp8Z.10_Ikeda': (1, 10, 0, 'I', 1, None, 4),
    'Sp8Z.12_Ikeda': (1, 12, 0, 'I', 1, None, 4),
    'Sp8Z.12_Miyawaki': (1, 12, 0, 'M', 1, None, 4),
    'Sp8Z.14_Ikeda': (1, 14, 0, 'I', 2, None, 4),
    'Sp8Z.14_Miyawaki': (1, 14, 0, 'M', 1, None, 4),
    'Sp8Z.16_Ikeda': None,
    'Sp8Z.16_Miyawaki': None,
    'Sp8Z.16_Other_I': None,
    'Sp8Z.16_Other_II': None,
    'Sp8Z.8_Ikeda': (1, 8, 0, 'I', 1, None, 4),
}

# old family: (family, level, weight query[, degree]) of the new search; missing: no counterpart
FAMILIES = {
    'Sp6Z': ('K', 1, None, 3),
    'Sp8Z': ('K', 1, None, 4),
    'Sp4Z': ('K', 1, '1-200'),
    'Sp4Z_2': ('K', 1, '(1,2)-(200,2)'),
    'Sp4Z_j': ('K', 1, None),
    'Kp': ('K', None, '2'),
    'Gamma_2': ('P', 2, None),
    'Gamma0_2': ('S', 2, None),
    'Gamma0_3': ('S', 3, None),
}


def resolve_sample(key):
    """The label of the newform of the old sample 'collection.name', or None"""
    v = SAMPLES.get(key)
    if v is None:
        return None
    N, k, j, typ, dim, tr = v[:6]
    degree = v[6] if len(v) > 6 else 2
    rows = list(db.smf_newforms.search({'degree': degree, 'level': N, 'family': 'K', 'weight': [k, j]},
                                       ['label', 'aut_rep_type', 'dim', 'trace_lambda_p']))
    if typ == 'G':
        rows = [r for r in rows if r['dim'] == dim and r.get('trace_lambda_p')
                and r['trace_lambda_p'][0] is not None and Fraction(int(r['trace_lambda_p'][0])) == Fraction(tr)]
    else:
        rows = [r for r in rows if r['aut_rep_type'] == typ]
    return rows[0]['label'] if len(rows) == 1 else None


def label_url(label):
    g, F, N, k, j, c, x = label.split('.')
    return url_for('smf.by_url_newform_label', degree=int(g), family=F, level=int(N),
                   weight=k + '.' + j, char_orbit_label=c, hecke_orbit=x)


def space_url(N, k, j, degree=2):
    """The space page if the space is in the database, else the search for it"""
    if db.smf_newspaces.exists({'label': '%d.K.%d.%d.%d.a' % (degree, N, k, j)}):
        return url_for('smf.by_url_space_label', degree=degree, family='K', level=N,
                       weight='%d.%d' % (k, j), char_orbit_label='a')
    return url_for('smf.index', degree=degree, family='K', level=N, weight='(%d,%d)' % (k, j), aut_rep_type='any')


def redirect_sample(key):
    label = resolve_sample(key)
    if label:
        return redirect(label_url(label), 301)
    v = SAMPLES.get(key)
    if v:
        flash_info("The Siegel modular form %s of the old pages is not in the database; this is its space." % key)
        return redirect(space_url(v[0], v[1], v[2], v[6] if len(v) > 6 else 2), 302)
    flash_info("The Siegel modular form %s of the old pages is not in the database." % key)
    return redirect(url_for('smf.index'), 302)


def redirect_family(name):
    f = FAMILIES.get(name)
    if f is None:
        flash_info("The family %s of the old Siegel modular forms pages is not in the database." % name)
        return redirect(url_for('smf.index'), 302)
    fam, N, weight = f[:3]
    # the old collections listed the forms of every type
    args = {'search_type': 'List', 'family': fam, 'aut_rep_type': 'any'}
    if len(f) > 3:
        args['degree'] = f[3]
    if N is not None:
        args['level'] = N
    if weight is not None:
        args['weight'] = weight
    return redirect(url_for('smf.index', **args), 301)


def redirect_space(k, j):
    """The old space M_{k,j}(Sp(4,Z))"""
    return redirect(space_url(1, k, j), 301)


def redirect_lfunction(weight, orbit):
    """The old L-function of the sample Sp4Z.<weight>_<orbit>: the L-function of its newform if
    the LMFDB has it, else the newform page"""
    label = resolve_sample('Sp4Z.%s_%s' % (weight, orbit))
    if label is None:
        return redirect_sample('Sp4Z.%s_%s' % (weight, orbit))
    url = label_url(label)
    if db.lfunc_instances.exists({'url': url.strip('/')}):
        return redirect(url_for('l_functions.l_function_smf_page', **dict(zip(
            ['degree', 'family', 'level', 'weight', 'char_orbit_label', 'hecke_orbit'],
            [int(label.split('.')[0]), label.split('.')[1], int(label.split('.')[2]),
             '.'.join(label.split('.')[3:5])] + label.split('.')[5:]))), 301)
    flash_info("The L-function of this Siegel modular form is not in the database yet.")
    return redirect(url, 302)
