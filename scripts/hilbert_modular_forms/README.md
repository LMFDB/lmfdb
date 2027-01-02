# Building the proof-of-concept HMF tables

These scripts fill the `_test` tables behind the Hecke character and Hilbert modular
form pages of the `hecke-characters-poc` branch. This file records how the loaded data
was produced, so that it can be rebuilt from scratch. Each script's docstring gives its
options in full.

Run every `sage -python` command from the root of this lmfdb checkout: the scripts put
the current directory on `sys.path`. The Magma commands run from the root of a
hilbertmodularforms checkout.

Fields so far: 2.2.5.1 (Q(√5)), 2.2.12.1 (Q(√3)), 2.2.40.1 (Q(√10)).

## Software

**hilbertmodularforms.** The loaded data came from master at 6ced7b2 (21 December 2026)
with these fixes merged in:

| PR | Fix |
|---|---|
| #606 | twist factor for nebentypus of order > 2 in the definite method |
| #607 | oldforms at primes dividing the nebentypus conductor |
| #608 | Hecke field in non-parallel weight |
| #609 | definite spaces with nebentypus χ get the character χ, not its conjugate |
| #611 | cached Hecke algebra after SetRationalBasis |
| #612 | HeckeCharacterSubspace on the narrow class group; zero space for a character of the wrong signature |

The Q(√10) rows were rebuilt on 24 December 2026 from the same tree, with #612 at
b39891a, its revised version, which keeps the narrow class of the diamond generators. The
first Q(√10) load came from an earlier version of #612 and held every Hecke system twice,
once under each class character: 2374 orbits, against 1224 after the rebuild. The rebuild
ran an older copy of `export_body.m`, which decomposed the whole space when its
character subspace was zero. At level 1.1, weight (2,2), that gave the space of the
class character new dimension 2 and a copy of the trivial-character form, although its
cusp dimension is 0. `poc_rows.py` refuses this, so that record was set to new dimension 0
with no forms before building the rows. The current `export_body.m` gives new dimension 0
there.

Later PRs are not in that tree. Of these, #613 (cached projection), #617 (indefinite
method with a character) and #619 (projection in the indefinite method) change how a
space is computed but should not change the data; rebuilding with them is a useful check.
The q-expansions of forms whose character has order 6, 8 or 9 need the fix on
#620 (`fix/qexp-character-field`, which includes #614); the loaded data used it for those forms. Without it the export skips their
a_n.

**L-function calculator.** [edgarcosta/lfunctions](https://github.com/edgarcosta/lfunctions),
built with `./configure && make lib`. Build the driver as the header of `hmf_lfunc.cpp`
says.

**Database.** `config.ini` with read access for every step; write access only for the
`load_tables.py` steps.

## 1. Hecke characters

```bash
sage -python scripts/hecke_characters/hecke_chars.py 2.2.5.1 500 chars
sage -python scripts/hecke_characters/magma_crosscheck.py 2.2.5.1 chars check.m
magma -b check.m
sage -python scripts/hecke_characters/load_tables.py _test chars
```

The first command writes `char_hecke_groups_<field>.jsonl` and
`char_hecke_orbits_<field>.jsonl`. The orbit file is an input to every HMF step below.
The second and third commands check them against Magma.

## 2. Export the spaces from Magma

`make_export.py` writes the Magma driver for one field: a header with the field, its
primes and its levels in LMFDB label order, then one of the `*_body.m` files.

```bash
sage -python scripts/hilbert_modular_forms/make_export.py 2.2.5.1 300 export_2.2.5.1.m
sage -python scripts/hilbert_modular_forms/make_export.py 2.2.5.1 300 export_eis_2.2.5.1.m --eis
sage -python scripts/hilbert_modular_forms/make_export.py 2.2.5.1 150 lfx_2.2.5.1.m --lfunc
```

The second argument bounds the level norms in the header. The `maxnorm` given to Magma
must not exceed it.

Then, from the hilbertmodularforms checkout, one run per field and range of weights. Runs
can be split by `minnorm`/`maxnorm` to use several cores.

```bash
# cusp forms, with q-expansions (qprec) and every character
magma -b out:=s5_w22.jsonl maxnorm:=300 weights:="2,2" qprec:=200 noguard:=1 export_2.2.5.1.m
magma -b out:=s5_wo.jsonl maxnorm:=150 weights:="3,3;4,4;2,4;4,2" qprec:=200 noguard:=1 export_2.2.5.1.m

# characters of order 3 and more, kept in a separate file
magma -b out:=c5.jsonl maxnorm:=295 weights:="2,2" qprec:=200 noguard:=1 minorder:=3 maxorder:=100 export_2.2.5.1.m

# Atkin-Lehner eigenvalues, trivial character only
magma -b out:=a5.jsonl maxnorm:=300 weights:="2,2" alonly:=1 export_2.2.5.1.m

# Eisenstein newforms with their constant terms; Eisenstein weights are scalars
magma -b out:=e5.jsonl maxnorm:=300 weights:="2" qprec:=200 export_eis_2.2.5.1.m
magma -b out:=e5b.jsonl maxnorm:=150 weights:="3;4" qprec:=200 export_eis_2.2.5.1.m

# eigenvalues at the primes the L-functions need
magma -b out:=lf5.jsonl maxnorm:=150 weights:="2,2;3,3;4,4;2,4;4,2" lfx_2.2.5.1.m
```

The bounds loaded so far:

| Field | Weight (2,2) | Other weights |
|---|---|---|
| 2.2.5.1 | level norm ≤ 300 (characters of order ≥ 3: ≤ 295) | ≤ 150 |
| 2.2.12.1 | ≤ 100 | ≤ 39 |
| 2.2.40.1 | ≤ 93 | ≤ 16 |

Run the Atkin-Lehner export (`alonly`) with the same package tree as the cusp form export.
`poc_rows.py` refuses an Atkin-Lehner orbit that matches no newform. A file made before
#612 holds the copies that #612 removes, so it fails that check.

## 3. Rows for the HMF tables

```bash
sage -python scripts/hilbert_modular_forms/poc_rows.py 2.2.5.1 chars/char_hecke_orbits_2.2.5.1.jsonl rows \
    s5_w22.jsonl s5_wo.jsonl c5.jsonl --al a5.jsonl --eis e5.jsonl e5b.jsonl
sage -python scripts/hilbert_modular_forms/link_lmfdb.py 2.2.5.1 rows
sage -python scripts/hilbert_modular_forms/bc_cm.py 2.2.5.1 chars/char_hecke_orbits_2.2.5.1.jsonl rows
sage -python scripts/hilbert_modular_forms/hecke_cc.py 2.2.5.1 rows --table-suffix _test
```

- `poc_rows.py` writes `hmf_newspaces`, `hmf_newforms`, `hmf_hecke_nf` and
  `hmf_qexp_fields`. It stops if the package's new dimension disagrees with the one
  found by inverting the newform counts, or if an Atkin-Lehner orbit is left unmatched.
- `link_lmfdb.py` records the label of the matching newform in the current LMFDB HMF
  tables (parallel weight 2, trivial character), where there is one.
  Over Q(√10), 264 forms of the old tables match no form of trivial character. Each
  matches exactly one form whose character is induced from the class character: their
  eigenvalues are not all real, which rules out trivial character. The old tables record
  no character, so they mix the two.
- `bc_cm.py` adds self-twists, CM and base change from Q.
- `hecke_cc.py` writes the complex embeddings (`hmf_hecke_cc`).

`crosscheck_lmfdb.py` compares an export with the old `hmf_forms` data, where they overlap.

## 4. L-functions

```bash
sage -python scripts/hilbert_modular_forms/lfunctions.py 2.2.5.1 rows hmf_lfunc.exe lf5.jsonl --out rows/hmf_lfunc_2.2.5.1.jsonl
```

This writes one row per embedding (`hmf_lfunc`) and sets `lmfdb_label` where
`lfunc_lfunctions` has the same L-function. Loaded so far: Q(√5) at level norm ≤ 99 and
122–139, and Q(√3) at ≤ 13.

The stored Euler factors (`euler_factors`, at p < 114) need a_P at every prime of K above p.
The `lfx` driver exports them, but rows built from an export made before that change lack
the factors at inert p with p² past the calculator's range. They can be rebuilt without
running the calculator again:

```bash
# a_P at the primes above p < 114 only; no check of the zeros, so this is fast
magma -b out:=eu5.raw.jsonl maxnorm:=150 weights:="2,2;3,3;4,4;2,4;4,2" euleronly:=1 lfx_2.2.5.1.m
# Euler factors only: label, prelabel, euler_factors, euler_primes
sage -python scripts/hilbert_modular_forms/lfunctions.py 2.2.5.1 rows hmf_lfunc.exe eu5.raw.jsonl --out eu5.jsonl --euler-only
# keep the labels of the rows being merged into, then merge; the script refuses rows
# whose prelabel differs, factors that disagree, and Euler-only rows with no row to merge into
python3 scripts/hilbert_modular_forms/merge_euler_factors.py rows/hmf_lfunc_2.2.5.1.jsonl eu5_kept.jsonl rows/hmf_lfunc_2.2.5.1.merged.jsonl
```

Only `euler_factors` and `euler_primes` change, so a loaded table can be updated in place,
row by row, without deleting anything. The rows directory must be the one the L-function
rows were built from: matching against older rows with duplicate forms fails with
"2 matches for a form".

## 5. Load

```bash
sage -python scripts/hilbert_modular_forms/load_tables.py _test rows
```

`load_tables.py` deletes every row of the field from each table before inserting each
file. Give it the field's complete rows in one file per table, not a part of them.

The knowls the pages use are in `knowls.yaml`.

## Checks on the package

`package_checks/` holds Magma scripts for the conventions the design document relies on:
the q-expansion normalisation, the modularity of forms with nebentypus, and the
Eisenstein constant terms. Run them with `magma -b` from the hilbertmodularforms checkout.
