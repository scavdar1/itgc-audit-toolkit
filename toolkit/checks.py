"""Automated user-access control tests (IT General Controls – Logical Access).

Every check takes the extracted tables and returns a DataFrame of exceptions,
one row per user (or user + rule). An empty DataFrame means the control
operated effectively for that test.
"""
from __future__ import annotations

from datetime import date

import pandas as pd

LOCKED_FLAGS = {32, 64, 128}  # SAP USR02-UFLAG values that mean "locked"
PRIVILEGED_ROLES = {"SAP_ALL", "SAP_NEW"}


def _active_dialog_users(users: pd.DataFrame, as_of: date) -> pd.DataFrame:
    """Users who can log on interactively today: dialog type, not locked, still valid."""
    u = users.copy()
    valid_to = pd.to_datetime(u["GLTGB"], errors="coerce")
    is_valid = valid_to.isna() | (valid_to >= pd.Timestamp(as_of))
    is_unlocked = ~u["UFLAG"].isin(LOCKED_FLAGS)
    return u[(u["USTYP"] == "A") & is_valid & is_unlocked]


def user_tcodes(user_roles: pd.DataFrame, role_tcodes: pd.DataFrame) -> pd.DataFrame:
    """Expand role assignments into the transaction codes each user can run."""
    tc = role_tcodes[role_tcodes["OBJECT"] == "S_TCODE"][["AGR_NAME", "LOW"]]
    return user_roles.merge(tc, on="AGR_NAME").rename(columns={"LOW": "TCODE"})


def sod_conflicts(users, user_roles, role_tcodes, ruleset, as_of) -> pd.DataFrame:
    """Users who can perform BOTH sides of a segregation-of-duties rule."""
    active = set(_active_dialog_users(users, as_of)["BNAME"])
    ut = user_tcodes(user_roles, role_tcodes)
    ut = ut[ut["BNAME"].isin(active)]
    rows = []
    for _, rule in ruleset.iterrows():
        a, b = set(rule["tcodes_a"].split("|")), set(rule["tcodes_b"].split("|"))
        for bname, grp in ut.groupby("BNAME"):
            codes = set(grp["TCODE"])
            if "*" in codes:  # full access is reported by the privileged-access check
                continue
            hit_a, hit_b = codes & a, codes & b
            if hit_a and hit_b:
                roles_a = sorted(grp[grp["TCODE"].isin(hit_a)]["AGR_NAME"].unique())
                roles_b = sorted(grp[grp["TCODE"].isin(hit_b)]["AGR_NAME"].unique())
                rows.append(dict(BNAME=bname, rule_id=rule["rule_id"], process=rule["process"],
                                 conflict=f'{rule["function_a"]} + {rule["function_b"]}',
                                 tcodes=", ".join(sorted(hit_a | hit_b)),
                                 roles=", ".join(sorted(set(roles_a) | set(roles_b))),
                                 risk_level=rule["risk_level"], risk=rule["risk_description"]))
    return pd.DataFrame(rows)


def terminated_still_active(users, hr, as_of) -> pd.DataFrame:
    """HR leavers whose SAP account can still log on."""
    leavers = hr[hr["STATUS"] == "Terminated"][["BNAME", "FULL_NAME", "TERMINATION_DATE"]]
    active = _active_dialog_users(users, as_of)[["BNAME", "TRDAT"]]
    df = leavers.merge(active, on="BNAME")
    df["days_since_termination"] = (pd.Timestamp(as_of) - pd.to_datetime(df["TERMINATION_DATE"])).dt.days
    logon = pd.to_datetime(df["TRDAT"], errors="coerce")
    df["logon_after_termination"] = logon > pd.to_datetime(df["TERMINATION_DATE"])
    return df.sort_values("days_since_termination", ascending=False)


def dormant_accounts(users, as_of, threshold_days: int = 90) -> pd.DataFrame:
    """Active dialog users with no logon in the last `threshold_days` days, or never."""
    active = _active_dialog_users(users, as_of).copy()
    last = pd.to_datetime(active["TRDAT"], errors="coerce")
    active["days_since_logon"] = (pd.Timestamp(as_of) - last).dt.days.astype("Int64")
    mask = active["days_since_logon"].isna() | (active["days_since_logon"] > threshold_days)
    out = active[mask][["BNAME", "FULL_NAME", "DEPARTMENT", "TRDAT", "days_since_logon"]]
    out = out.assign(reason=out["days_since_logon"].apply(
        lambda d: "Never logged on" if pd.isna(d) else f"No logon for {int(d)} days"))
    return out.sort_values("days_since_logon", ascending=False, na_position="first")


def privileged_access(users, user_roles, as_of) -> pd.DataFrame:
    """Active users holding full-access roles such as SAP_ALL."""
    active = _active_dialog_users(users, as_of)[["BNAME", "FULL_NAME", "DEPARTMENT"]]
    priv = user_roles[user_roles["AGR_NAME"].isin(PRIVILEGED_ROLES)]
    df = active.merge(priv, on="BNAME")
    df["shared_or_generic"] = ~df["FULL_NAME"].str.contains(r"^[A-ZÇĞİÖŞÜ][a-zçğıöşü]+ [A-ZÇĞİÖŞÜ]", regex=True)
    return df


def expired_but_unlocked(users, as_of) -> pd.DataFrame:
    """Accounts past their validity date that were never locked (housekeeping finding)."""
    u = users.copy()
    valid_to = pd.to_datetime(u["GLTGB"], errors="coerce")
    mask = (valid_to < pd.Timestamp(as_of)) & ~u["UFLAG"].isin(LOCKED_FLAGS)
    return u[mask][["BNAME", "FULL_NAME", "GLTGB", "TRDAT"]]
