"""Run the user-access review on the extracted SAP data and write the audit outputs.

Usage:
    python data/generate_sample_data.py   # create the fictitious dataset (once)
    python run_audit.py                   # run all checks, write output/
"""
from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

import pandas as pd

from toolkit import checks
from toolkit.report import build_findings, write_excel, write_markdown

ROOT = Path(__file__).resolve().parent


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=ROOT / "data")
    p.add_argument("--out", type=Path, default=ROOT / "output")
    p.add_argument("--as-of", type=date.fromisoformat, default=date(2026, 12, 1),
                   help="date the data was extracted (YYYY-MM-DD)")
    p.add_argument("--dormant-days", type=int, default=90)
    a = p.parse_args()

    read = lambda n: pd.read_csv(a.data / f"{n}.csv", dtype=str, keep_default_na=False)
    users = read("users").assign(UFLAG=lambda d: d["UFLAG"].astype(int))
    user_roles, role_tcodes, hr = read("user_roles"), read("role_tcodes"), read("hr_employees")
    ruleset = pd.read_csv(ROOT / "rules" / "sod_ruleset.csv")

    results = {
        "sod": checks.sod_conflicts(users, user_roles, role_tcodes, ruleset, a.as_of),
        "leavers": checks.terminated_still_active(users, hr, a.as_of),
        "dormant": checks.dormant_accounts(users, a.as_of, a.dormant_days),
        "privileged": checks.privileged_access(users, user_roles, a.as_of),
        "expired": checks.expired_but_unlocked(users, a.as_of),
    }
    findings = build_findings(results, population=len(users))

    a.out.mkdir(exist_ok=True)
    write_excel(findings, a.out / "audit_workpaper.xlsx", a.as_of)
    write_markdown(findings, a.out / "audit_report.md", a.as_of, len(users))

    print(f"Population: {len(users)} accounts")
    for f in findings:
        print(f"  {f.ref}  {f.title:<42} {f.count:>3} exception(s)  [{f.rating}]")
    print(f"Outputs written to {a.out}/")


if __name__ == "__main__":
    main()
