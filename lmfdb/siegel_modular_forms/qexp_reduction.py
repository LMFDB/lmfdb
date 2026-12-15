# -*- coding: utf-8 -*-
"""
Reduction of the indices of Fourier coefficients of paramodular forms, as used to store them
(smf_lmfdb/db_tables/fourier_tables.py and qexp_from_eigenforms.reduce_signed).

An index T = [a, b, c] with N | c is the matrix [[a, b/2], [b/2, c]], i.e. the binary quadratic
form a x^2 + b xy + c y^2.  For U in GL(2, Z) with N | U[0, 1], a(T[U]) = det(U)^k a(T).  A class
is stored under (qf_legendre, qf_tag): the reduced form of T and a tag in P^1(Z/N) minimized over
the automorphisms of the reduced form; reduce_signed also returns the sign det(U) relating T to
the class (0 when both signs occur, so that a(T) = 0 in odd weight).
"""
from sage.all import ZZ, Matrix, MatrixSpace, BinaryQF, PolynomialRing, pari


def P1N_lex_minimize(vec, level):
    a = vec[0, 0] % level
    if a != 0:
        d = a.gcd(level) % level
        u = (a // d).inverse_mod(level // d)
        while not u.gcd(level) == 1:
            u += (level // d)
        res = (u * vec) % level
        if d != 1:
            mults = [(1 + (level // d) * i) for i in range(d)
                     if ZZ(level).gcd(1 + (level // d) * i) == 1]
            b = res[1, 0]
            m = b
            for u in mults:
                m = min(m, (u * b) % level)
            res[1, 0] = m
    else:
        b = vec[1, 0] % level
        d = b.gcd(level)
        res = Matrix([[0], [d]])
    return res


def reduce_signed(abc, N):
    """For a positive definite index (a, b, c), with the form a x^2 + b xy + N c y^2:
    ((a', b', c'), tag, sign) as stored, with a(T) = sign^k a(class)."""
    a, b, c = abc
    S = MatrixSpace(ZZ, 2, 2)
    qf = BinaryQF(a, b, N * c)
    pol = qf.reduced_form().polynomial()
    x, y = pol.parent().gens()
    ap, bp, cp = pol.coefficient(x**2), pol.coefficient(x * y), pol.coefficient(y**2)
    m1 = S([2 * a, b, b, 2 * N * c])
    m2 = S([2 * ap, bp, bp, 2 * cp])
    u = S(pari.qfisom(m2, m1))
    auts = [S(v) for v in pari.qfauto(m2)[1]]
    key = lambda v: (int(v[0, 0]), int(v[1, 0]))
    v0 = P1N_lex_minimize(S(u ** (-1)) * Matrix([[0], [1]]), N)
    dets = {key(v0): {1}}
    todo = [(v0, 1)]
    while todo:
        v, dv = todo.pop()
        for m in auts:
            w = P1N_lex_minimize(m * v, N)
            dw = dv * int(m.det())
            if dw not in dets.setdefault(key(w), set()):
                dets[key(w)].add(dw)
                todo.append((w, dw))
    tag = min(dets)
    ds = dets[tag]
    sign = 0 if len(ds) == 2 else int(u.det()) * ds.pop()
    return (int(ap), int(bp), int(cp)), tag, sign


# ---------------------------------------------------------------- vector-valued weights
# For a form of weight det^k Sym^j (j > 0) a sign is not enough: a(T) for T in the class of the
# stored representative rep is det(U)^k Sym^j(U^T) a(rep), with T = U^T rep U and N | U[0, 1]
# (smf_lmfdb/db_tables/qexp_classes.py: class_transform, act).

_AUT_GROUPS = {}


def _gauss(a, b, c):
    """The reduced form (a', b', c') of a x^2 + b x y + c y^2 > 0 and M in SL_2(Z) with
    M^T [[2a, b], [b, 2c]] M = [[2a', b'], [b', 2c']]."""
    M = [[1, 0], [0, 1]]
    while True:
        if c < a:
            a, b, c = c, -b, a
            M = [[M[0][1], -M[0][0]], [M[1][1], -M[1][0]]]
            continue
        if not -a < b <= a:
            t = (a - b) // (2 * a)
            a, b, c = a, b + 2 * t * a, a * t * t + b * t + c
            M = [[M[0][0], M[0][0] * t + M[0][1]], [M[1][0], M[1][0] * t + M[1][1]]]
            continue
        if a == c and b < 0:
            a, b, c = c, -b, a
            M = [[M[0][1], -M[0][0]], [M[1][1], -M[1][0]]]
            continue
        return (a, b, c), MatrixSpace(ZZ, 2, 2)([M[0][0], M[0][1], M[1][0], M[1][1]])


def _aut_group(R):
    """All the automorphisms of the reduced form R (qfauto gives generators)."""
    if R not in _AUT_GROUPS:
        S = MatrixSpace(ZZ, 2, 2)
        x, y, z = R
        gens = [S(v) for v in pari.qfauto(S([2 * x, y, y, 2 * z]))[1]]
        one = S(1)
        one.set_immutable()
        grp, todo = {one}, [one]
        while todo:
            h = todo.pop()
            for g in gens:
                gh = g * h
                gh.set_immutable()
                if gh not in grp:
                    grp.add(gh)
                    todo.append(gh)
        _AUT_GROUPS[R] = list(grp)
    return _AUT_GROUPS[R]


def class_transform(abc, rep, N):
    """U in GL_2(Z) with N | U[0, 1] and U^T T_rep U = T, for indices abc = (a, b, m) and rep of
    one class (T = [[a, b/2], [b/2, N m]]); None if there is none."""
    Rt, Mt = _gauss(int(abc[0]), int(abc[1]), int(N * abc[2]))
    Rr, Mr = _gauss(int(rep[0]), int(rep[1]), int(N * rep[2]))
    if Rt != Rr:
        return None
    Mti = Mt.inverse()
    for g in _aut_group(Rt):
        U = Mr * g * Mti
        if U[0, 1] % N == 0:
            return U.change_ring(ZZ)
    return None


def act(coeff, U, k, j):
    """det(U)^k Sym^j(U^T) on a coefficient given as its j + 1 components (row i: the coefficient of
    x^(j - i) y^i of P(x, y), rho(g) P(x, y) = det(g)^k P((x, y) g)), each a list of coordinates."""
    R = PolynomialRing(ZZ, ['x', 'y'])
    x, y = R.gens()
    X, Y = U[0, 0] * x + U[0, 1] * y, U[1, 0] * x + U[1, 1] * y
    s = ZZ(U.det()) ** k
    d = len(coeff[0])
    out = [[0] * d for _ in range(j + 1)]
    for i in range(j + 1):
        for (ex, ey), c in (s * X**(j - i) * Y**i).dict().items():
            for t in range(d):
                out[ey][t] += int(c) * int(coeff[i][t])
    return out
