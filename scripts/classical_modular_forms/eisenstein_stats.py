"""
Compute the statistics behind the classical modular forms statistics page and
the summary on its browse page, which count cuspidal newforms and Eisenstein
newforms separately.

Every block on the statistics page is restricted by ``is_cuspidal``, and the
summary counts newforms, newspaces and embeddings of each kind.  This script
stores all of these in the stats and counts tables, so that the pages read
them instead of counting at request time.

It needs a connection that can write the stats tables (editor credentials in
config.ini).  The stats tables are renamed together with their tables by
``merge_eisenstein_tables.py``, so it can be run before or after the swap.
It only adds statistics; existing ones are kept.

Usage, from the root of the lmfdb repository::

    sage -python scripts/classical_modular_forms/eisenstein_stats.py
"""
import os
import sys
import time

sys.path.append(os.path.join(os.path.dirname(os.path.realpath(__file__)), "../.."))

from lmfdb import db  # noqa: E402
from lmfdb.website import app  # noqa: E402
from lmfdb.classical_modular_forms.main import CMF_stats, EIS_EMBEDDING_QUERY  # noqa: E402


def main():
    newforms, newspaces, hecke_cc = db.mf_newforms_eis, db.mf_newspaces_eis, db.mf_hecke_cc_eis
    for table in (newforms, newspaces, hecke_cc):
        if not table.stats.saving:
            raise RuntimeError("Statistics on %s would not be saved" % table.search_table)
    t0 = time.time()
    # The summary on the browse and statistics pages
    for cuspidal in (True, False):
        newforms.stats.count({'is_cuspidal': cuspidal})
        newspaces.stats.count({'num_forms': {'$gt': 0}, 'is_cuspidal': cuspidal})
    hecke_cc.stats.count({})
    hecke_cc.stats.count(EIS_EMBEDDING_QUERY)
    print("Summary counts done (%.0fs)" % (time.time() - t0))
    # The blocks of the statistics page; url_for needs an application context
    with app.test_request_context():
        stats = CMF_stats()
        for attr in stats.stat_list:
            t = time.time()
            stats.setup(attributes=[dict(attr)])
            print("%s %s done (%.0fs)" % (attr['cols'], attr.get('constraint'), time.time() - t))
    print("All done (%.0fs)" % (time.time() - t0))


if __name__ == "__main__":
    main()
