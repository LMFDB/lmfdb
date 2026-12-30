# The bookkeeping that _check_locks does on rows of userdb.ongoing_operations
# before an upload, tested on hand-built rows so that no database is written.

from datetime import datetime, timedelta

from lmfdb.lmfdb_database import _describe_claims, _split_claims

NOW = datetime(2026, 12, 9, 12, 0)


def row(logid, finishing, GB, days_old, table="nf_fields", ts=None):
    """A row as selected by _check_locks; finish rows have no space_impact"""
    space = None if finishing else int(GB * 10**9)
    return (logid, finishing, space, ts, NOW - timedelta(days=days_old), table, "file_update", "someone")


def test_split_claims():
    ops = [
        row(1, False, 5, 0), row(1, True, 0, 0),    # finished
        row(2, False, 7, 1),                         # in progress
        row(3, False, 600, 30),                      # never logged its end
        row(4, False, 1, 40), row(4, True, 0, 40),   # finished long ago, not stale
    ]
    finished, claims, stale = _split_claims(ops, NOW - timedelta(days=3))
    assert finished == {1, 4}
    assert [op[0] for op in claims] == [2]
    assert [op[0] for op in stale] == [3]


def test_describe_claims_gives_dates_and_skips_empty_claims():
    claims = [row(2, False, 35.58, 1), row(5, False, 0, 1, table="smf_newforms")]
    assert _describe_claims(claims) == "nf_fields:file_update by someone at 2026-12-08 12:00 for 35.58GB"
    assert _describe_claims(claims[1:]) == ""
