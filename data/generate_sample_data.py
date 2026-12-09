"""Generate a fictitious SAP user-access dataset for "Nordwind Trading GmbH".

The data imitates simplified extracts of standard SAP tables:
  USR02     -> users.csv        (user master: type, validity, last logon, lock status)
  AGR_USERS -> user_roles.csv   (which role is assigned to which user)
  AGR_1251  -> role_tcodes.csv  (which transaction codes each role allows)
plus an HR leavers list (hr_employees.csv), as an auditor would request from HR.

A fixed random seed makes the output reproducible. A handful of control
weaknesses are planted on purpose so the checks have something to find.
All names and data are invented.
"""
from __future__ import annotations

import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

SEED = 42
EXTRACT_DATE = date(2026, 12, 1)  # the day the auditor received the data
OUT_DIR = Path(__file__).resolve().parent

FIRST = ["Anna", "Ben", "Clara", "David", "Elif", "Felix", "Greta", "Hakan", "Ines", "Jonas",
         "Katja", "Lukas", "Mara", "Niklas", "Ozan", "Paula", "Ralf", "Sara", "Tobias", "Ute",
         "Vera", "Wolf", "Yasemin", "Zeynep", "Moritz", "Lea", "Emre", "Hanna", "Jan", "Selin"]
LAST = ["Schmidt", "Yilmaz", "Weber", "Fischer", "Kaya", "Wagner", "Becker", "Demir", "Hoffmann",
        "Koch", "Richter", "Celik", "Klein", "Wolf", "Neumann", "Arslan", "Braun", "Zimmermann"]

# Business roles and the transaction codes they grant (simplified AGR_1251).
ROLES = {
    "Z_AP_CLERK": ["FB60", "MIRO", "FBL1N"],
    "Z_AP_PAYMENTS": ["F110", "FBL1N"],
    "Z_VENDOR_MASTER": ["XK01", "XK02", "FK03"],
    "Z_PURCHASER": ["ME21N", "ME22N", "ME23N"],
    "Z_WAREHOUSE": ["MIGO", "MB52"],
    "Z_AR_CLERK": ["F-28", "FB75", "FBL5N"],
    "Z_CUSTOMER_MASTER": ["XD01", "XD02", "FD03"],
    "Z_GL_ACCOUNTANT": ["FB50", "F-02", "FS10N"],
    "Z_GL_PERIOD_CLOSE": ["OB52"],
    "Z_HR_ADMIN": ["PA30", "PA40", "PA20"],
    "Z_PAYROLL": ["PC00_M99_CALC", "PC00_M99_CIPE"],
    "Z_USER_ADMIN": ["SU01", "SU10"],
    "Z_ROLE_ADMIN": ["PFCG", "SUIM"],
    "Z_DISPLAY_ALL": ["FK03", "FD03", "ME23N", "MB52", "FS10N", "PA20"],
    "SAP_ALL": ["*"],  # SAP's built-in "everything" profile, modelled here as a role
}

# Normal role sets by department (no conflicts by design).
DEPARTMENT_ROLES = {
    "Accounts Payable": [["Z_AP_CLERK", "Z_DISPLAY_ALL"], ["Z_AP_PAYMENTS", "Z_DISPLAY_ALL"]],
    "Procurement": [["Z_PURCHASER", "Z_DISPLAY_ALL"], ["Z_VENDOR_MASTER", "Z_DISPLAY_ALL"]],
    "Warehouse": [["Z_WAREHOUSE", "Z_DISPLAY_ALL"]],
    "Accounts Receivable": [["Z_AR_CLERK"], ["Z_CUSTOMER_MASTER"]],
    "General Ledger": [["Z_GL_ACCOUNTANT", "Z_DISPLAY_ALL"], ["Z_GL_PERIOD_CLOSE", "Z_DISPLAY_ALL"]],
    "Human Resources": [["Z_HR_ADMIN"], ["Z_PAYROLL"]],
    "IT": [["Z_USER_ADMIN"], ["Z_ROLE_ADMIN"]],
}


def _username(first: str, last: str, taken: set[str]) -> str:
    base = (first[0] + last).upper()[:12]
    name, i = base, 1
    while name in taken:
        i += 1
        name = f"{base[:10]}{i}"
    taken.add(name)
    return name


def generate() -> dict[str, pd.DataFrame]:
    rng = random.Random(SEED)
    taken: set[str] = set()
    users, hr, assignments = [], [], []

    # 1) Regular employees
    for idx in range(60):
        first, last = rng.choice(FIRST), rng.choice(LAST)
        uname = _username(first, last, taken)
        dept = rng.choice(list(DEPARTMENT_ROLES))
        roles = rng.choice(DEPARTMENT_ROLES[dept])
        last_logon = EXTRACT_DATE - timedelta(days=rng.randint(0, 25))
        users.append(dict(BNAME=uname, FULL_NAME=f"{first} {last}", USTYP="A", DEPARTMENT=dept,
                          GLTGB="9999-12-31", TRDAT=last_logon.isoformat(), UFLAG=0))
        hr.append(dict(EMPLOYEE_ID=f"E{1000 + idx}", BNAME=uname, FULL_NAME=f"{first} {last}",
                       DEPARTMENT=dept, STATUS="Active", TERMINATION_DATE=""))
        assignments += [dict(BNAME=uname, AGR_NAME=r) for r in roles]

    regular = [u["BNAME"] for u in users]

    # 2) Planted weaknesses -------------------------------------------------
    # 2a) Segregation-of-duties conflicts: extra roles given to existing users
    sod_plants = [("Z_VENDOR_MASTER", "Z_AP_PAYMENTS"),   # SOD-01
                  ("Z_PURCHASER", "Z_AP_CLERK"),           # SOD-03
                  ("Z_AP_CLERK", "Z_AP_PAYMENTS"),         # SOD-04
                  ("Z_HR_ADMIN", "Z_PAYROLL"),             # SOD-06
                  ("Z_USER_ADMIN", "Z_ROLE_ADMIN")]        # SOD-07
    for (a, b), uname in zip(sod_plants, rng.sample(regular, len(sod_plants))):
        for r in (a, b):
            if not any(x["BNAME"] == uname and x["AGR_NAME"] == r for x in assignments):
                assignments.append(dict(BNAME=uname, AGR_NAME=r))

    # 2b) Leavers whose SAP account is still active (terminated in HR, not locked in SAP)
    for i, uname in enumerate(rng.sample(regular, 3)):
        rec = next(h for h in hr if h["BNAME"] == uname)
        term = EXTRACT_DATE - timedelta(days=rng.randint(20, 150))
        rec["STATUS"] = "Terminated"
        rec["TERMINATION_DATE"] = term.isoformat()
        u = next(x for x in users if x["BNAME"] == uname)
        # last logon around the last working day; one account was used AFTER the person left
        last = term + timedelta(days=12) if i == 0 else term - timedelta(days=rng.randint(0, 5))
        u["TRDAT"] = last.isoformat()
    # ...and one leaver handled correctly (locked), so the check is not trivially "all leavers"
    ok_leaver = next(u for u in users if u["BNAME"] not in
                     [h["BNAME"] for h in hr if h["STATUS"] == "Terminated"])
    next(h for h in hr if h["BNAME"] == ok_leaver["BNAME"]).update(
        STATUS="Terminated", TERMINATION_DATE=(EXTRACT_DATE - timedelta(days=60)).isoformat())
    ok_leaver["UFLAG"] = 64  # 64 = locked by administrator in SAP

    # 2c) Dormant accounts: no logon for a long time
    leaver_ids = {h["BNAME"] for h in hr if h["STATUS"] == "Terminated"}
    for uname in rng.sample([u for u in regular if u not in leaver_ids], 4):
        u = next(x for x in users if x["BNAME"] == uname)
        u["TRDAT"] = (EXTRACT_DATE - timedelta(days=rng.randint(120, 400))).isoformat()

    # 2d) Privileged and generic accounts
    users += [
        dict(BNAME="FIREFIGHTER01", FULL_NAME="Emergency access", USTYP="A", DEPARTMENT="IT",
             GLTGB="9999-12-31", TRDAT=(EXTRACT_DATE - timedelta(days=3)).isoformat(), UFLAG=0),
        dict(BNAME="ITADMIN", FULL_NAME="IT shared admin", USTYP="A", DEPARTMENT="IT",
             GLTGB="9999-12-31", TRDAT=(EXTRACT_DATE - timedelta(days=1)).isoformat(), UFLAG=0),
        dict(BNAME="BATCH_FI", FULL_NAME="Finance batch jobs", USTYP="B", DEPARTMENT="IT",
             GLTGB="9999-12-31", TRDAT="", UFLAG=0),
        dict(BNAME="TEMP_AUDIT", FULL_NAME="External auditor 2025", USTYP="A", DEPARTMENT="External",
             GLTGB="2025-12-31", TRDAT="2025-11-28", UFLAG=0),
    ]
    assignments += [dict(BNAME="FIREFIGHTER01", AGR_NAME="SAP_ALL"),
                    dict(BNAME="ITADMIN", AGR_NAME="SAP_ALL"),
                    dict(BNAME="BATCH_FI", AGR_NAME="Z_AP_PAYMENTS"),
                    dict(BNAME="TEMP_AUDIT", AGR_NAME="Z_DISPLAY_ALL")]
    # 2e) A dialog user that has never logged on
    never = rng.choice(regular)
    next(u for u in users if u["BNAME"] == never)["TRDAT"] = ""

    role_tcodes = [dict(AGR_NAME=r, OBJECT="S_TCODE", LOW=t) for r, ts in ROLES.items() for t in ts]

    return {
        "users": pd.DataFrame(users),
        "user_roles": pd.DataFrame(assignments).drop_duplicates(),
        "role_tcodes": pd.DataFrame(role_tcodes),
        "hr_employees": pd.DataFrame(hr),
    }


def main() -> None:
    for name, df in generate().items():
        df.to_csv(OUT_DIR / f"{name}.csv", index=False)
        print(f"wrote {name}.csv ({len(df)} rows)")


if __name__ == "__main__":
    main()
