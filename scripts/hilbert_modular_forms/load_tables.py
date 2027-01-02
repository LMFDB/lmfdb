"""
Create and fill the proof-of-concept HMF tables from the files written by
poc_rows.py.  Needs a config.ini with write access.

    sage -python scripts/hilbert_modular_forms/load_tables.py _test datadir [table stem ...]

With table stems (e.g. hmf_hecke_cc), only those tables are created or changed.

If a table already exists, its rows for the fields present in the data files
are replaced.
"""

import glob
import json
import os
import sys

sys.path.insert(0, os.getcwd())
from lmfdb import db

SPACE_COLS = [
    ("label", "text", "label of the space: field - level - weight - character orbit letters"),
    ("field_label", "text", "LMFDB label of the totally real field"),
    ("level_label", "text", "LMFDB ideal label of the level"),
    ("level_norm", "integer", "norm of the level"),
    ("nk2", "bigint", "N(n) prod_i k_i^2: the level norm times the squares of the weights, the analogue of N k^2 for classical forms"),
    ("weight", "smallint[]", "weight vector, in the order of the real embeddings of the LMFDB field page"),
    ("is_parallel", "boolean", "whether the weight is parallel"),
    ("char_orbit_label", "text", "label of the Galois orbit of the nebentypus, a Hecke character of modulus the level"),
    ("char_orbit_letters", "text", "the orbit letters of the nebentypus label"),
    ("char_order", "integer", "order of the nebentypus"),
    ("char_conductor_label", "text", "ideal label of the finite part of the conductor of the nebentypus"),
    ("char_is_trivial", "boolean", "whether the nebentypus is trivial"),
    ("is_cuspidal", "boolean", "whether this is a space of cusp forms (true) or of Eisenstein series (false)"),
    ("cusp_dim", "integer", "dimension of the space of cusp forms"),
    ("eis_dim", "integer", "for Eisenstein spaces, the dimension of the space of Eisenstein series E_k(N, chi); null for cusp spaces"),
    ("new_dim", "integer", "dimension of the new subspace"),
    ("old_dim", "integer", "dimension of the old subspace"),
    ("forms_computed", "boolean", "whether the newforms were computed (num_forms and hecke_orbit_dims are null if not)"),
    ("num_forms", "integer", "number of Galois orbits of newforms"),
    ("hecke_orbit_dims", "integer[]", "dimensions of the Galois orbits of newforms, in label order"),
    ("hecke_primes", "text[]", "labels of the primes at which traces are stored"),
    ("traces", "numeric[]", "traces of a_p on the new subspace at hecke_primes"),
]

FORM_COLS = [
    ("label", "text", "label of the newform orbit: space label - orbit letters"),
    ("space_label", "text", "label of the space"),
    ("field_label", "text", "LMFDB label of the totally real field"),
    ("level_label", "text", "LMFDB ideal label of the level"),
    ("level_norm", "integer", "norm of the level"),
    ("nk2", "bigint", "N(n) prod_i k_i^2: the level norm times the squares of the weights, the analogue of N k^2 for classical forms"),
    ("weight", "smallint[]", "weight vector"),
    ("char_orbit_label", "text", "label of the Galois orbit of the nebentypus"),
    ("char_order", "integer", "order of the nebentypus"),
    ("orbit_index", "smallint", "position of the orbit: by dimension, then traces of a_p at primes in label order"),
    ("dim", "integer", "number of newforms in the orbit: the degree of the coefficient field, over F when the weight is not parallel"),
    ("field_poly", "numeric[]", "polredabs defining polynomial of the coefficient field (as an absolute field), constant term first"),
    ("hecke_primes", "text[]", "labels of the primes at which traces are stored"),
    ("traces", "numeric[]", "traces of a_p from the coefficient field to Q, at hecke_primes"),
    ("is_galois_invariant", "boolean", "whether the traces at conjugate primes agree (necessary for base change from Q); null for non-parallel weight"),
    ("is_cuspidal", "boolean", "whether this is a cusp form (true) or an Eisenstein series (false)"),
    ("eis_eta_orbit", "text", "for an Eisenstein newform E_k(eta, psi): the orbit label of the primitive character eta"),
    ("eis_psi_orbit", "text", "for an Eisenstein newform E_k(eta, psi): the orbit label of the primitive character psi"),
    ("field_poly_is_reduced", "boolean", "whether field_poly is the polredabs-reduced polynomial (degree at most 16); above that it is reduced with polredbest only"),
    ("lmfdb_label", "text", "label of the same newform in hmf_forms (parallel weight 2, trivial character), if there is one"),
    ("self_twists", "jsonb", "orbit labels of the primitive quadratic Hecke characters chi with f (x) chi = f (checked at the first primes); null for Eisenstein series"),
    ("is_cm", "boolean", "whether one of the self-twists is odd at every real place, so that f has CM by the extension it cuts out"),
    ("base_change", "jsonb", "pairs [classical newform label, twist]: f (x) twist is the base change of the classical newform, twist being null or the orbit label of a primitive quadratic character; checked on traces"),
    ("is_base_change", "boolean", "true if f is the base change of a classical newform; false if the weight is not parallel or the traces at conjugate primes differ; null if not determined"),
    ("atkin_lehner", "jsonb", "for trivial character: pairs [prime label, sign] for the primes dividing the level, the sign being the eigenvalue of the Atkin-Lehner operator W_q (q the exact power of the prime dividing the level, normalized by Nm(q)^((k0-2)/2)) when it is +-1, and null when it is not rational (see hmf_hecke_nf.al_eigenvalues); null for nontrivial character"),
    ("fricke_sign", "smallint", "product of the Atkin-Lehner signs (eigenvalue of the Fricke involution) when they are all +-1; null otherwise"),
    ("eis_cusp_constant", "jsonb", "for an Eisenstein newform E_k(eta, psi), k >= 2: the constant kappa of Dasgupta-Kakde Theorem 4.5, so that the normalized constant term at a cusp (A, lambda), A = (alpha *; gamma *), is kappa sgn(-gamma)^q_eta sgn(alpha)^q_psi eta(c_A/cond psi) psi^-1(a_A) when gcd(c_A, level) = cond psi and 0 otherwise. Keys: M (kappa lies in Q(zeta_M)), coords (rational coefficients on the powers of zeta_M = exp(2 pi i/M)), sqrt ([a, b, d] with kappa = a + b sqrt(d), d squarefree, when kappa has degree at most 2; else null), approx ([real, imaginary] parts as strings). For an orbit of dimension > 1 it is for one pair (eta, psi) in the orbit, the one the export used; null for cusp forms"),
    ("eis_signs", "jsonb", "for an Eisenstein newform E_k(eta, psi): [q_eta, q_psi], the sign vectors of eta and psi at the real places (chi((x)) = prod over places with q_v = 1 of sgn(x_v), for x = 1 mod the conductor); null for cusp forms"),
]

HECKE_COLS = [
    ("label", "text", "label of the newform orbit"),
    ("field_poly", "numeric[]", "defining polynomial of the coefficient field in which the eigenvalues are given, constant term first"),
    ("hecke_primes", "text[]", "labels of the primes"),
    ("eigenvalues", "jsonb", "a_p at hecke_primes, each as rational coefficients (strings) on the power basis of a root of field_poly"),
    ("al_eigenvalues", "jsonb", "for trivial character: pairs [prime label, eigenvalue of the normalized Atkin-Lehner operator W_q] for the primes dividing the level, in the same form as eigenvalues; null otherwise"),
    ("an", "jsonb", "a_n at the ideals of hmf_qexp_fields (label order), in the same form as eigenvalues; null if not computed"),
    ("eis_constant_terms", "jsonb", "for an Eisenstein newform: pairs [component label bb, constant term at infinity c_bb(0)] for the components of hmf_qexp_fields, in the same form as eigenvalues; c_bb(0) = 2^-n eta(m) L(psi eta^-1, 1-k) for any ideal m on component bb when cond eta = 1, and 0 otherwise; null for cusp forms"),
    ("base_field_gen", "jsonb", "in non-parallel weight, where the coefficient field contains F: the generator of F (the root of its LMFDB polynomial) as rational coefficients (strings) on the power basis of a root of field_poly; null in parallel weight"),
    ("lfunc_primes", "text[]", "labels of the primes above the first 30 rational primes (p < 114, the Euler factors stored in lfunc_lfunctions), in label order: the primes at which a_p is needed for the Euler factors of the L-function; null for Eisenstein series"),
    ("lfunc_eigenvalues", "jsonb", "a_p at lfunc_primes, in the same form as eigenvalues (U_p eigenvalues at primes dividing the level)"),
    ("base_field_place", "smallint", "in non-parallel weight: the real place of F (1-based, in the order of the LMFDB field page) to which the complex embeddings of the newform restrict on F, F embedded by base_field_gen; null in parallel weight"),
]

CC_COLS = [
    ("label", "text", "label of the embedding: newform orbit label - c.j"),
    ("hecke_orbit_label", "text", "label of the newform orbit"),
    ("field_label", "text", "LMFDB label of the totally real field"),
    ("char_label", "text", "label of the Hecke character of the embedding, a member of the nebentypus orbit"),
    ("char_index", "integer", "c: the index of the character in its Galois orbit"),
    ("embedding_index", "integer", "j: the index of the embedding among those with character c, ordered by the vector of ι(a_p) at the primes in label order, real parts first, then imaginary parts"),
    ("embedding_m", "integer", "position of the embedding among all embeddings of the orbit, ordered by (c, j)"),
    ("embedding_root_real", "double precision", "real part of the image of the root of field_poly of hmf_hecke_nf"),
    ("embedding_root_imag", "double precision", "imaginary part of the image of the root of field_poly of hmf_hecke_nf"),
    ("ap_normalized", "jsonb", "pairs [re, im] of ι(a_p)/N(p)^((k0-1)/2) at the primes of hmf_hecke_nf, k0 the largest weight"),
    ("angles", "jsonb", "Satake angles at hecke_primes: the Satake parameters are the roots of x^2 - a x + χ(p), a the normalized eigenvalue, and the angle is the smaller of their arguments divided by 2π, in (-1/2, 1/2] (as mf_hecke_cc); null at primes dividing the level"),
    ("dual_embedding_m", "integer", "embedding_m of the complex conjugate embedding"),
    ("dual_label", "text", "label of the complex conjugate embedding"),
]

LFUNC_COLS = [
    ("label", "text", "label of the embedding of the newform whose L-function this is (as hmf_hecke_cc)"),
    ("hecke_orbit_label", "text", "label of the newform orbit"),
    ("field_label", "text", "LMFDB label of the totally real field"),
    ("prelabel", "text", "the LMFDB L-function label without its index: degree-conductor-central character-spectral label"),
    ("degree", "smallint", "degree of the L-function, twice the degree of the field"),
    ("conductor", "bigint", "conductor of the L-function, d_F^2 N(level)"),
    ("motivic_weight", "smallint", "motivic weight, k0 - 1 for k0 the largest weight"),
    ("analytic_normalization", "double precision", "(k0 - 1)/2: L(s) here is the arithmetic L-function at s + analytic_normalization"),
    ("self_dual", "boolean", "whether the Dirichlet coefficients are real"),
    ("nu_real_doubled", "smallint[]", "the k_i - 1, sorted: Gamma factors Gamma_C(s + (k_i - 1)/2)"),
    ("euler_factors", "jsonb", "for each prime p in euler_primes, the coefficients [re, im] of the Euler factor at p, in arithmetic normalization"),
    ("euler_primes", "integer[]", "the primes p < 114 at which the Euler factor is stored (those where a_P is known for every P over p)"),
    ("bad_primes", "integer[]", "the primes below 114 dividing the conductor"),
    ("nmax", "integer", "the number of Dirichlet coefficients the calculator used"),
    ("rank", "smallint", "analytic rank: order of vanishing at the centre"),
    ("root_number", "text[]", "real and imaginary parts of the root number, as decimal strings"),
    ("leading_term", "text", "leading Taylor coefficient at the centre, as a decimal string"),
    ("positive_zeros", "text[]", "the first zeros on the critical line with positive imaginary part, as decimal strings"),
    ("dual_zeros", "text[]", "the first zeros of the dual L-function, when not self-dual"),
    ("plot_delta", "double precision", "step in t of plot_values"),
    ("plot_values", "double precision[]", "Z(t) at t = 0, plot_delta, 2 plot_delta, ..."),
    ("errors", "bigint", "error flags of the calculator (2^34: it could not confirm by Turing's method that no zero is missing)"),
    ("warnings", "text", "warnings printed by the calculator"),
    ("lmfdb_label", "text", "label of the L-function in lfunc_lfunctions with the same prelabel and first zero, if any"),
]

QEXP_COLS = [
    ("label", "text", "label of the field"),
    ("field_label", "text", "label of the field"),
    ("norm_bound", "integer", "a_n is stored for the ideals of norm up to this bound"),
    ("components", "text[]", "labels of the narrow class representatives bb: the least ideal, in label order, of each narrow class"),
    ("ideals", "text[]", "labels of the ideals n of norm up to norm_bound, in label order"),
    ("ideal_components", "text[]", "for each ideal n, the label of the component bb of the q-expansion where a_n appears: n bb' is narrowly principal, bb' = bb d^-1"),
    ("nus", "jsonb", "for each ideal n, the totally positive generator nu of n bb' in the fundamental domain, as coefficients on the power basis of the field; a(nu) = a_n nu^((k-k0)/2)"),
]


def make_table(name, cols, description, sort):
    if name in db.tablenames:
        table = db[name]
        for col, typ, desc in cols:
            if col not in table.search_cols:
                table.add_column(col, typ, description=desc)
        return table
    search = {}
    for col, typ, _ in cols:
        search.setdefault(typ, []).append(col)
    db.create_table(name, search, "label", table_description=description,
                    col_description={c: d for c, _, d in cols}, sort=sort)
    return db[name]


def load(suffix, datadir, stems=None):
    specs = [("hmf_newspaces", SPACE_COLS, "Spaces of Hilbert cusp forms (proof of concept)",
              ["field_label", "level_norm", "level_label", "weight", "char_orbit_letters"]),
             ("hmf_newforms", FORM_COLS, "Galois orbits of Hilbert newforms (proof of concept)",
              ["field_label", "level_norm", "level_label", "weight", "char_orbit_label", "orbit_index"]),
             ("hmf_hecke_nf", HECKE_COLS, "Hecke eigenvalues of Hilbert newforms (proof of concept)", None),
             ("hmf_qexp_fields", QEXP_COLS, "Indexing of Hilbert modular form q-expansions by field (proof of concept)", ["field_label"]),
             ("hmf_hecke_cc", CC_COLS, "Complex embeddings of Hilbert newforms (proof of concept)",
              ["hecke_orbit_label", "embedding_m"]),
             ("hmf_lfunc", LFUNC_COLS, "L-functions of complex embeddings of Hilbert newforms (proof of concept)",
              ["hecke_orbit_label", "label"])]
    for stem, cols, desc, sort in specs:
        if stems and stem not in stems:
            continue
        table = make_table(stem + suffix, cols, desc, sort)
        for path in sorted(glob.glob(os.path.join(datadir, stem + "_*.jsonl"))):
            rows = [json.loads(line) for line in open(path)]
            fields = {r["label"].split("-")[0] for r in rows}
            for f in fields:
                table.delete({"$or": [{"label": f}, {"label": {"$startswith": f + "-"}}]})
            table.insert_many(rows)
            print("%s: %d rows from %s" % (table.search_table, len(rows), os.path.basename(path)))


if __name__ == "__main__":
    load(sys.argv[1], sys.argv[2], sys.argv[3:])
