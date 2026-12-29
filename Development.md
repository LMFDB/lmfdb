LMFDB Developer's Guide
=======================

This document describes the development process of the LMFDB. In addition, it
describes the principles behind the pages in the LMFDB, the writing style, the
use of knowls, and the URLs of the home pages of mathematical objects. This
document is not meant as a rigid set of rules. Rather, it is intended to help
speed the creation and adoption of new material, and to help maintain a unified
design as the website grows.

If you are interested in developing the LMFDB, it would be a very good idea to
introduce yourself to the current developers, who can then help you get
involved in current development meetings.


Setup
=====

To set up your system for development see [Code development and sharing your
work](https://github.com/LMFDB/lmfdb/blob/main/GettingStarted.md#running).


Adding material to the LMFDB
============================

New pages are developed through an iterative process that involves input from
both experts and nonexperts. The goal is to make everyone happy.

A principle to keep in mind is that a novice must be able to click their way
around the site, exploring objects about which they might know very little;
at the same time, an expert has to be able to quickly find what they are
looking for.




Structural Conventions
======================

Below, we describe several of the structural conventions used in the LMFDB. Note
that we also have styling conventions for the content of individual pages. These
styling conventions are described in [StyleGuide.md](./StyleGuide.md).

Pages in the LMFDB
------------------

- Each mathematical object in the LMFDB has a "home page".
- This home page should have a mathematically meaningful URL.
- The home pages can be reached by browse pages and search pages.
- On both the "home page" for an object and on the browse pages and search
  pages, knowls provide information about technical terms.

We elaborate on these four points.

### Homepages

Every object in the LMFDB has a "home page". The home page of a
mathematical object is based on the idea of a home page of an individual
mathematician, or the wikipedia article of someone famous.

An object's home page should provide a wide variety of information about the
object. Basic information, of interest to both experts and non-experts,
should appear near the top. More specialized information should appear
near the bottom.

In the upper right corner of each home page should be the "properties" box,
summarizing the most basic facts about the object. The information in the
properties box should also appear in the body of the page.

Below the properties box is the "Related objects" box, containing links to
the home pages of related objects. Below the related objects box is the
"Downloads box", containing links to data and code. And below the downloads
box is the "Learn more about" box, containing information about the
completeness and source of the shown data.

Standard practice for creating the home page for a new object is to copy the
template for an existing object with a good home page. *(This has often been
elliptic curves or global number fields in the past --- classical modular
forms have some newer features and might be copied now too)*. The "Properties
box" and other features will already be there, and you can use them without
necessarily knowing all the details of how the templates work.

Descriptions of the terminology on the home page for an object should be put in
knowls. This allows nonexperts to find basic information without
forcing experts to skim through documentation. The links to the knowls should
be the words being defined. **Don't add extraneous words like "click here"**.

For a given type of object, all of the home pages should have the same entries.
If some piece of data is not known for an object, still list that entry and
say "data not computed", or some similar phrase if that does not properly
capture the situation.  The only exception is if some property only makes sense
for certain objects in that class.  For example, number field pages only have
a section for Reflection fields if the number field is a CM field.  But all
number field pages have a place to show the regulator even though it has not
been computed in all cases.

When creating a new home page for an object, get feedback from both experts
and nonexperts about the order in which the information appears on the
home page, and the categories in which to group the material. If there is a
question about whether something should go on a home page, frequently the
answer is "yes"; the main exception is when the information is not of wide interest or if it more properly belongs on the home page of a related object.

In practice, it is a good idea to get feedback from the current group of
established LMFDB developers frequently.

*Historical note*: the properties box is also known as the "Lady Gaga" box, or
the "Gaga box". The name comes from John Voight's presentation at an LMFDB
workshop, where he used Lady Gaga's Wikipedia article as an illustration
of the value of gathering basic information in the upper-right corner of a
home page.


### Browse and search pages

The entry point to most mathematical objects in the LMFDB is through browse
and search pages. The upper portion of these pages (the part that is visible
in a typical browser when first visiting the page) should contain two things:

1. At the top should be a variety of links to specific objects, and to
   search pages where reasonable search parameters have already been
   selected. The point is that a novice should be able to click around with
   their mouse and explore the topic, without needing to fill out a form
   or even know anything about the topic to proceed.

2. Below the top section, but still visible without scrolling far, should be a
   search form which is suitable for use by experts.

Other material can appear in the lower portion of browse and search pages.

#### Search box examples

Each input box in a search array can provide example input in two different ways, and they play different roles:

* `example` is the light grey text shown *inside* the input box (it is rendered as the HTML `placeholder` attribute).

* `example_span` is the text shown in the "e.g. ..." column *beside* the box. If it is not given it defaults to the value of `example`.

Since `example` appears inside the box, a user will naturally assume it is something they could have typed themselves. It should therefore satisfy both of the following properties:

1. It should be a syntactically valid example: i.e. typing it into the box and pressing enter should return a result page rather than an error.

2. The resulting search should be non-empty: i.e. there is at least one object in the database matching the provided example.

`example_span` is not subject to these constraints. It sits outside the box and is free to describe a range of possibilities, list alternatives, or mention syntax that only makes sense in combination with other inputs.

Here are some examples of good code for search boxes:

```python
# Search box for searching Galois images
galois_image = TextBox(
    name="galois_image",
    label=r"Galois image",
    knowl="ec.galois_image_search",
    example="7Cs.2.1",
    example_span="7Cs.2.1 or 17B")

# Search box for searching intermediate fields
subfield = TextBox(
    name="subfield",
    label="Intermediate field",
    knowl="nf.intermediate_fields",
    example="x^2-5",
    example_span="2.2.5.1 or x^2-5 or a " + display_knowl("nf.nickname", "field nickname"))
```

### Knowls

In order to be able to write or edit knowls, it is necessary to contact the
current developers of the LMFDB.

#### Anatomy of a knowl

There are three components to a knowl.

1. Identifier: this indicates where the knowl fits into the hierarchy of
   information in the LMFDB, but the scheme is not as elaborate or as rigid as
   URLs.

   Example: ec.q.conductor has `ec.q` as hierarchies.

   Consult with experts before trying to introduce new first or second-level
   identifiers. It is tedious to alter identifiers and change the places they
   are used afterwards.

2. Description/title: this consists of several words that describes the knowl
   and helps distinguish it among knowls on similar topics.

   Example: "Conductor of an elliptic curve over Q". Notice that this
   description would be inadequate if it were any shorter.

3. Content: this is the text that appears when someone clicks on the knowl.

  As originally envisioned by Harald Schilly, knowls should contain a
  relatively small amount of information (because it is better to have
  knowls-within-knowls so the reader can determine what additional
  information is needed), and the content of a knowl is *context
  independent*. This means that the information should make sense wherever it
  might appear.

  In the example of "Conductor of an elliptic curve over Q", the definitions
  in most textbooks may not be suitable for the content of the knowl,
  because the phrasing may not make sense unless the reader has read previous
  content in the text.

  Note that years of schooling have trained people to write in a linear
  fashion where each idea flows into the next. This training might not be
  helpful in writing knowls, as they should be *context independent*.
  Try not to think about the specific situation in which you want to use
  the knowl: write something that makes sense in all other places where
  others might use it.


#### Using knowls

Knowls are used in several ways:

1. To provide supplementary information (such as a definition) on a web
   page.

2. To provide all the material on a webpage in a way that can be easily
   edited. (Though this is relatively rare).

The above is a list of how knowls are *currently* being used in the LMFDB.
This might change over time.


### URLs

One of the fundamental principles of the LMFDB is that mathematical objects
should have a "home page" (described above).

As much as possible, the URLs for home pages of objects in the LMFDB
should be

1. mathematically meaningful
2. human readable
3. permanent
4. suitable for inclusion in a bibliography

Here and throughout this document, we say "should" instead of "must", with
the understanding that some compromises will be inevitable.

Here are some conventions the LMFDB uses:

1. If X is the URL of an object, then L/X is the URL of its standard
   L-function. According to the Langlands program, other L-functions
   associated to X may be written in the form L(s, X, rho). Examples include

   - L(s, f, sym^2)
   - L(s, f, spin)

   These should then have URLs, respectively,

   - `L/SymmetricPower/2/<url_for_f>`
   - `L/spin/<url_for_f>`

2. The group comes before the field. For example, GL2/Q could occur in the URL
   of some object.

3. The "type of object" should come first. For example, some top level
   URLs for home pages include

   - /ArtinRepresentation
   - /Character
   - /EllipticCurve
   - /L
   - /ModularForm

   There are other top level URLs, and not all top level URLs have
   home pages for mathematical objects below them.

4. "Nicknames" can sometimes be used for popular number fields. These include
   - QsqrtN: where N can be a positive or negative integer. For example,
     Qsqrt7 or Qsqrt-5
   - Q: the rationals
   - Qi: `Q(\sqrt{-1})`
   - QzetaN: the Nth cyclotomic field

   For example, the search page
   https://www.lmfdb.org/ModularForm/GL2/Q/holomorphic/ allows
   Qsqrt5 as a search parameter for the coefficient field.

   Note that number fields like Qsqrt5 has an "official name" as well as a
   nickname. Many discussions have occurred about what appropriate labels for
   objects should be. Examine the structure of existing objects in the
   LMFDB very closely to maintain correct labels and relationships.

5. The URL of an object provides successively narrower descriptions of the
   object. After some number of levels (depending on the object), one is
   faced with the issue of naming a specific object. This final specification
   can be done with a label, or with a hierarchy/directory-style
   specification.

   For example, the following examples are currently in use, and these URLs
   should be considered permanent:

   - `/ArtinRepresentation/\<dim>/\<conductor>/\<label>`
   - `/Character/Dirichlet/\<modulus>/\<label>`
   - `/EllipticCurve/Q/\<label>`
   - `/GaloisGroup/\<label>`
   - `/padicField/\<label>`
   - `/ModularForm/GL2/Q/holomorphic/\<label>`
   - `/ModularForm/GL2/Q/Maass/\<label>`
   - `/Motive/Hypergeometric/Q/\<label>`
   - `/NumberField/\<label>`

In practice, prior to deciding on a labeling scheme for new objects, one
should talk to the current LMFDB developers (who now have a lot of experience
in considering labeling schemes).


Templates
---------

Pages are displayed through flask+jinja templates. A template has several
typical variables:

 * title - that appears on several places
 * properties - right hand bar, see below
 * bread - breadcrumb hierarchy, i.e. [ ('name', 'url'), ... ]
 * sidebar - additional sidebar entries. The data structure is
   `[ ('topic', [ ('text', 'url'), ...]), ... ]`.

   - Note that `info.downloads`, `info.friends`, and `info.learnmore` have the
     same structure, though the names might differ from page to page.

 * credit - small credits note at the bottom
 * support - either a default or a line that says who has supported this.

For more details read templates/homepage.html


The idea is to extend "homepage.html" and replace the content block:

```
{% block content %}
   ... your stuff ...
{% endblock %}
```


CSS
---

The css should be kept in the .css files in lmfdb/templates/ and loaded into
homepage.html.  Preferably, new css should be added to:

 * style.css - contains the majority of the css, for example, for the
   properties and sidebar variables.

The colors are defined in `lmfdb_utils.color` (in `packages/lmfdb-utils`), and are available in
Jinja as `color.header_background` for example.  Please use the colors
defined there rather than specific colors to facilitate future changes.


Code Organization / Blueprints
------------------------------

Each part of the website should be a Python module [1] and a proper flask
Blueprint [2]. Look at how /knowledge/ is done, especially knowledge/__init__.py
and knowledge/main.py. Also, templates and static files specific to the module
should be in their respective "templates" and "static" folders, e.g.
/knowledge/templates/.

[1] https://docs.python.org/tutorial/modules.html
[2] https://flask.pocoo.org/docs/blueprints/


Packages
--------

Two parts of the LMFDB's code are useful without the website, so they live in
`packages/` instead of `lmfdb/` and are published on PyPI:

 * [lmfdb-client](packages/lmfdb-client/README.md) is the connection to the
   database.  It is for people who want to query the LMFDB from Python without
   running the website, and replaces lmfdb-lite, a separate repository with its
   own copy of the connection settings.
 * [lmfdb-utils](packages/lmfdb-utils/README.md) has the search forms, search
   parsing, results tables, downloads and statistics.  It is for other websites
   built like the LMFDB, which would otherwise copy these files.

The website uses both from your checkout, so a change to them takes effect like
any other change, and one pull request can change the website and the packages
together.

Where to make a change:

 * Connecting to the database, or what happens when an editor changes data:
   `packages/lmfdb-client/lmfdb_client`.  If it needs the rest of the website
   (editing knowls, verification), use the subclasses in
   `lmfdb/lmfdb_database.py`.
 * A search box, column type, parser or display function that any website could
   use: `packages/lmfdb-utils/lmfdb_utils`.  This code cannot import `lmfdb`.
   When it needs something from the website, such as the title of a knowl, add a
   method with a default to `Site` in `lmfdb_utils/site.py`, and the LMFDB's
   version to `lmfdb/site.py`.
 * A parser that knows about LMFDB labels: `lmfdb/utils/lmfdb_search_parsing.py`.

In the website, keep importing utilities from `lmfdb.utils`, wherever they are
defined.  The modules that moved to lmfdb-utils also keep their old names, so
`from lmfdb.utils.search_columns import MathCol` works.


Code Attribution
----------------

Each file should begin with a short copyright information, mentioning the people
who are mainly involved in coding this particular python file. 


Testing
-------

- Any contribution to the main LMFDB branch must *pass all the tests*. The tests query the database set in your `config.ini` (by default `devmirror.lmfdb.xyz`), so they also need a network connection. To run the full test suite, use the `test.sh` script in the top-level folder of the repository:
  ```
  ./test.sh
  ```
  It takes a few minutes. If sage or some additional parts are missing it may fail,
  consider updating
  (see [Getting Started](https://github.com/LMFDB/lmfdb/wiki/GettingStarted))

- The full test suite is rather large, so while developing it is usually easier to run only the tests for the part of the LMFDB you are working on. To do this, you can give one or more folders or files as arguments to `test.sh`:
  ```
  ./test.sh lmfdb/elliptic_curves                      # one section
  ./test.sh lmfdb/elliptic_curves/test_ell_curves.py   # one file
  ./test.sh lmfdb/number_fields lmfdb/galois_groups    # several sections
  ./test.sh -n 3 lmfdb/elliptic_curves                 # in parallel, on 3 cores
  ```
  You can also run just a single test function by giving its file, class and name, separated by `::`
  ```
  ./test.sh lmfdb/elliptic_curves/test_ell_curves.py::EllCurveTest::test_isogeny_class
  ```

- New blueprints and features should include a `test_<name>.py` file
  which runs tests on all functions.

- A code coverage diagnostic can be obtained via
  ```
  ./test.sh coverage
  ```
  (optionally followed by folders or files, as above), which produces coverage scores saved in `lmfdb/htmlcov`.

### Query tape

The devmirror test jobs in CI do not fetch most of their data from devmirror, whose bandwidth is limited. They replay database results from a *query tape*: a SQLite file published as `dbtape.sqlite.gz` in the [`ci-dbtape` release](https://github.com/LMFDB/lmfdb/releases/tag/ci-dbtape). The plugin that records and replays it is `conftest.py`, at the top of the repository.

- Queries missing from the tape go to devmirror as usual, so a pull request that adds queries still works; those queries just run live. Each test job's summary says how many queries the tape served, and its `dbtape-log-*` artifact lists the ones it did not.
- Every run of the Tests workflow on `main` (each push, and one a day) records what its tests fetched and publishes a new tape, unless another run published one while it was recording. Pushes to `alpha` do the same for its own tape, `dbtape-alpha.sqlite.gz`. Runs on `alpha` and pull requests into it combine the two, using the newest recording of each query, so `main`'s daily run keeps the queries they share fresh. Only results read to the end are recorded, so a search that a test stops reading early always runs live.
- Results for a table go stale when the table is edited. LMFDB logs every psycodict editing operation (`reload`, `update_from_file`, `add_column`, ...) in `userdb.dbrecord`, and when the public `lmfdb` role can read that table's `tablename` and `time` columns, replays fetch tables edited since they were recorded from the database instead. So after changing data that a pull request depends on, rerunning its tests is enough.
- Knowls are saved without that log, so for `kwl_knowls` the tape stores a fingerprint of the table (its row count with a sum of the ids of the transactions that wrote its rows) and treats the table as edited when the fingerprint changes.
- Queries on the `userdb` schema (accounts and the edit log) are never recorded or replayed: the tape is public. Neither are queries that read no table (such as `pg_is_in_recovery()`, which differs between grace and devmirror) or whose SQL the plugin cannot follow.
- The catalog results (psycodict's registry of tables and columns) go stale after any logged edit, and also when a fingerprint of the table definitions changes, which catches tables dropped or renamed: psycodict does not log those.
- For an edit neither shows, such as one made with raw SQL, run the Tests workflow on `main` (or `alpha`, for its tape) from the Actions tab with the table names in `stale_tables` (or `all`). Nothing goes stale with age alone, so a recording run that cannot read the edit log or a fingerprint fails and publishes nothing; a replay that cannot only warns.

To run tests locally against the tape:
```
curl -L https://github.com/LMFDB/lmfdb/releases/download/ci-dbtape/dbtape.sqlite.gz | gunzip > dbtape.sqlite
DBTAPE_MODE=replay PYTHONHASHSEED=0 ./test.sh lmfdb/elliptic_curves
```
On `alpha`, fetch `dbtape-alpha.sqlite.gz` too, run `python3 conftest.py combine dbtape-both.sqlite dbtape.sqlite dbtape-alpha.sqlite`, and set `DBTAPE_FILE=dbtape-both.sqlite`.
and `python3 conftest.py describe dbtape.sqlite` summarizes what it holds.

A first tape, or a refresh with `stale_tables=all`, cannot be recorded through devmirror within a test job's time limit: the largest test files fetch about 50 MB each. Record it against grace, devmirror's primary, instead, as the public `lmfdb` role (`user = lmfdb`, `password = lmfdb` in the `[postgresql]` section of `config.ini`) and with the psycodict version CI installs, and upload it (this needs write access to LMFDB/lmfdb):
```bash
rm -rf dbtape-out dbtape.sqlite.gz
jq -r '.[] | select(.server == "devmirror" and .files != "lint") | .files' .github/workflows/matrix_includes.json | tr ' ' '\n' > dbtape-files.txt
DBTAPE_SEED=$(date +%s) DBTAPE_MODE=record DBTAPE_FILE=none DBTAPE_OUT=dbtape-out tox -e tests -- $(cat dbtape-files.txt)
test $(ls dbtape-out/*.sqlite | wc -l) -eq $(wc -l < dbtape-files.txt) &&
  python3 conftest.py merge dbtape.sqlite dbtape-out/*.sqlite &&
  gzip -9 dbtape.sqlite &&
  gh release upload ci-dbtape dbtape.sqlite.gz --clobber --repo LMFDB/lmfdb
```
The plugin refuses to record as a role that can read user passwords, such as an editor's. It has to be grace (or devmirror itself), not a copy restored from a dump: the `kwl_knowls` fingerprint is built from the transaction ids that wrote its rows, which only a replica shares, so a tape recorded from a copy makes every replay fetch the knowls again until the next recording on `main`. `DBTAPE_SEED` gives every test process the same random objects, which merging requires. Failing tests still leave a tape, but the last command uploads only if every test file ran to the end and left one. If the release does not exist yet, create it first with `gh release create ci-dbtape --repo LMFDB/lmfdb --prerelease --latest=false --title "CI query tape" --notes "See Query tape in Development.md"`. The runs on `main` continue from the uploaded tape.

Code Snippets 
-------------

Many of the LMFDB pages include code snippets which describe how to generate the objects on the page using computer algebra systems such as SageMath, Magma, pari/GP or Oscar. To add code snippets to a new page, the relevant code is placed in a file named `code.yaml`. The file should always define the languages used using the `prompt` tag, for example: 
```
prompt:
  sage:   'sage'
  pari:   'gp'
  magma:  'magma'
  oscar:  'oscar'
```

The code snippets should be formatted as template strings, which will then be formatted in the code when the page is loaded.
```yaml # From number_fields/code.yaml
field:
  comment: Define the number field
  sage: x = polygen(QQ);  K.<a> = NumberField(%s)
  pari: K = bnfinit(%s, 1)
  magma: R<x> := PolynomialRing(Rationals()); K<a> := NumberField(%s);
  oscar: Qx, x = polynomial_ring(QQ); K, a = number_field(%s)
```

### Snippet testing

Sometimes computer algebra systems make breaking changes which render the code snippets invalid. To catch this, there's a testing system for snippets implemented in `lmfdb/tests/generate_snippet_tests.py`. This runs the code line by line in the various CAS-es. It does not test correctness of the results, only consistency, by comparing with previous results stored in the `lmfdb/tests/snippet_tests` directory. Normally (and at the time of writing), this is run automatically by Github Actions, which generates the relevant log files. However, it is possible to run it manually using the CLI tool

```bash
sage --python ./lmfdb/tests/generate_snippet_tests.py  -h
```
which takes a number of arguments (of which one of the positional arguments `generate` and `test` are required). 

To specify which code snippets should be tested in the Github Action, add a tag of the form 

```yaml
# e.g. in /lmfdb/number_fields/code.yaml
...
snippet_test:                   
  testQ: 
    label: 1.1.1.1
    langs:
      - sage
      - magma
      - oscar
      - gp
    url: NumberField/1.1.1.1/download/{lang}
```

The tag `langs` here is optional, and if omitted, all (available) languages in the `prompt` tag will be used. 

### Snippet test and generate Github Actions

Part of the code snippet testing system is a pair of code actions to generate evaluation log files automatically. The first one runs when a change to a `code*.yaml` file is pulled to the main branch, and if so, regenerates the evaluation files. If the output is different from the previous evaluation files, it will make a pull request, allowing you to manually check that the output is as expected. The logic is in `.github/workflows/snippet_generate.yml`.

Additionally, there's a second CI action which runs twice a month and checks that the evaluations are consistent - it can also be run on demand. This ensures that if and when SageMath (or another CAS) deprecates a function, we'll know without having to wait for someone to update the yaml files, rerun the code or submit a bug report. If this action generates a different output than what's stored in the evaluation files, it will error, and upload the diff as an artifact. This is in `.github/workflows/snippet_test.yml`. Furthermore, it will create/update an issue (see https://github.com/LMFDB/lmfdb/issues/6810 for example) which keeps track of all the evaluation errors.


Pro Tip: Debugging
-------------------

Adding
```
  import pdb; pdb.set_trace()
```
somewhere in a python file (e.g. protected inside a sensible if) will pause the execution of the program; 
this puts you inside an interactive python debugger, where you can:

- check for the local variables with `dir()`, 
- you can execute arbitrary python code (e.g. to inspect objects),
- use `pp <var name>` to pretty print variables,
- continue executing code using the `n` command.

If you get lost, the command `bt` shows you exactly where you
are, and `up` helps you to get one step up on the stack.
Of course, `help <command>` will tell you more.

Git Tips
=========

Contributing to the LMFDB requires some familiarity with git, a popular version control system which LMFDB uses. The LMFDB code base is hosted on Github, which is a common hosting service owned by Microsoft.
- [Official git tutorial](https://git-scm.com/docs/gittutorial) and [Github's git guide](https://github.com/git-guides)
- Use a global .gitignore file to exclude temporary files like `.DS_Store` or `main.py~`; [copy-paste ready instructions on github](https://help.github.com/articles/ignoring-files#global-gitignore).
- Configure your global .gitconfig for shortcuts or global configuration options; for example:
  ```
[alias]
		st=status
		aliases=!git config --get-regexp 'alias.*' | colrm 1 6 | sed 's/[ ]/ = /'
		ci=commit
		br=branch
		co=checkout
		df=diff
		who=shortlog -s --
		ll = log --oneline --graph --decorate -25
		lla = log --oneline --graph --decorate --all -25
		wdiff=diff --word-diff=color
[color]
	ui = auto
	branch = auto
	diff = auto
	interactive = auto
	status = auto
	```

Server Hook
-----------

This is in the `hooks/post-receive` in the bare Git repo:

```
#!/bin/sh
# update the lmfdb-git-beta or -prod server depending on the branch
# this is based on https://stackoverflow.com/a/13057643/54236

restart() {
    echo "updating $1"
    export GIT_WORK_TREE=/home/lmfdbweb/lmfdb-git-$1
    git checkout $1 -f
    echo 'git HEAD now at' `git rev-parse HEAD`
    bash ~/restart-$1
}

while read oldrev newrev refname
do
    branch=$(git rev-parse --symbolic --abbrev-ref $refname)
    case $branch in
        prod) restart $branch
              ;;

        beta) restart $branch
              ;;
    esac
done
```
