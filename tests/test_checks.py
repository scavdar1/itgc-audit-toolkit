"""Small, hand-made fixtures: each test proves a check catches what it should and nothing else."""
from datetime import date
from pathlib import Path

import pandas as pd

from toolkit import checks

AS_OF = date(2026, 12, 1)
RULES = pd.read_csv(Path(__file__).resolve().parents[1] / "rules" / "sod_ruleset.csv")


def users(*rows):
    cols = ["BNAME", "FULL_NAME", "USTYP", "DEPARTMENT", "GLTGB", "TRDAT", "UFLAG"]
    return pd.DataFrame(rows, columns=cols)


ROLE_TCODES = pd.DataFrame([
    ("Z_VENDOR", "S_TCODE", "XK01"), ("Z_PAY", "S_TCODE", "F110"),
    ("Z_DISPLAY", "S_TCODE", "FK03"), ("SAP_ALL", "S_TCODE", "*"),
], columns=["AGR_NAME", "OBJECT", "LOW"])


def test_sod_conflict_found_only_for_user_with_both_sides():
    u = users(("ALICE", "Alice Demo", "A", "AP", "9999-12-31", "2026-11-30", 0),
              ("BOB", "Bob Demo", "A", "AP", "9999-12-31", "2026-11-30", 0))
    roles = pd.DataFrame([("ALICE", "Z_VENDOR"), ("ALICE", "Z_PAY"), ("BOB", "Z_PAY")],
                         columns=["BNAME", "AGR_NAME"])
    out = checks.sod_conflicts(u, roles, ROLE_TCODES, RULES, AS_OF)
    assert list(out["BNAME"]) == ["ALICE"]
    assert list(out["rule_id"]) == ["SOD-01"]


def test_locked_user_is_not_reported_for_sod():
    u = users(("ALICE", "Alice Demo", "A", "AP", "9999-12-31", "2026-11-30", 64))
    roles = pd.DataFrame([("ALICE", "Z_VENDOR"), ("ALICE", "Z_PAY")], columns=["BNAME", "AGR_NAME"])
    assert checks.sod_conflicts(u, roles, ROLE_TCODES, RULES, AS_OF).empty


def test_leaver_with_unlocked_account_is_reported():
    u = users(("ALICE", "Alice Demo", "A", "AP", "9999-12-31", "2026-11-20", 0),
              ("BOB", "Bob Demo", "A", "AP", "9999-12-31", "2026-10-01", 64))
    hr = pd.DataFrame([("ALICE", "Alice Demo", "Terminated", "2026-11-01"),
                       ("BOB", "Bob Demo", "Terminated", "2026-10-01")],
                      columns=["BNAME", "FULL_NAME", "STATUS", "TERMINATION_DATE"])
    out = checks.terminated_still_active(u, hr, AS_OF)
    assert list(out["BNAME"]) == ["ALICE"]
    assert bool(out["logon_after_termination"].iloc[0]) is True


def test_dormant_threshold_and_never_logged_on():
    u = users(("OLD", "Old User", "A", "IT", "9999-12-31", "2026-07-01", 0),
              ("NEW", "New User", "A", "IT", "9999-12-31", "2026-11-25", 0),
              ("NEVER", "Never User", "A", "IT", "9999-12-31", "", 0),
              ("BATCH", "Batch job", "B", "IT", "9999-12-31", "", 0))
    out = checks.dormant_accounts(u, AS_OF, threshold_days=90)
    assert set(out["BNAME"]) == {"OLD", "NEVER"}


def test_privileged_access_flags_sap_all():
    u = users(("ADMIN", "Shared admin", "A", "IT", "9999-12-31", "2026-11-30", 0),
              ("ALICE", "Alice Demo", "A", "AP", "9999-12-31", "2026-11-30", 0))
    roles = pd.DataFrame([("ADMIN", "SAP_ALL"), ("ALICE", "Z_DISPLAY")], columns=["BNAME", "AGR_NAME"])
    out = checks.privileged_access(u, roles, AS_OF)
    assert list(out["BNAME"]) == ["ADMIN"]


def test_expired_unlocked_account():
    u = users(("TEMP", "Temp User", "A", "Ext", "2025-12-31", "2025-11-01", 0),
              ("OK", "Ok User", "A", "Ext", "2025-12-31", "2025-11-01", 64))
    assert list(checks.expired_but_unlocked(u, AS_OF)["BNAME"]) == ["TEMP"]
