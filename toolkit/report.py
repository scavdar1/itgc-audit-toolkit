"""Turn check results into audit findings (Excel workpaper + Markdown report).

Each finding follows the classic audit-finding structure:
  Criteria  – what should be in place (the control / standard)
  Condition – what we actually found (the exceptions)
  Risk      – why it matters
  Recommendation – what management should do
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pandas as pd


@dataclass
class Finding:
    ref: str
    title: str
    itgc_area: str
    iso27001: str
    criteria: str
    risk: str
    recommendation: str
    exceptions: pd.DataFrame = field(repr=False)
    population: int = 0

    @property
    def count(self) -> int:
        return len(self.exceptions)

    @property
    def rating(self) -> str:
        if self.count == 0:
            return "No exception"
        if "risk_level" in self.exceptions and (self.exceptions["risk_level"] == "High").any():
            return "High"
        return {"F-01": "High", "F-02": "High", "F-04": "High"}.get(self.ref, "Medium")


def build_findings(results: dict[str, pd.DataFrame], population: int) -> list[Finding]:
    return [
        Finding("F-01", "Segregation of duties conflicts", "Logical access – SoD",
                "A.5.3 Segregation of duties",
                "Conflicting duties (e.g. maintaining vendors and paying them) should be assigned to different people.",
                "One person could complete a fraudulent transaction from start to finish without anyone noticing.",
                "Remove one side of each conflict; where that is not possible, document a mitigating control "
                "(e.g. monthly review of the user's transactions by a manager).",
                results["sod"], population),
        Finding("F-02", "Leavers with active SAP accounts", "Logical access – user de-provisioning",
                "A.5.18 Access rights; A.6.5 Responsibilities after termination",
                "Accounts of employees who leave should be locked on or before their last working day.",
                "A former employee (or someone using their credentials) could still access and change financial data.",
                "Lock these accounts immediately, review their activity after the termination date, and automate the HR-to-IT leaver notification.",
                results["leavers"], population),
        Finding("F-03", "Dormant and never-used accounts", "Logical access – periodic access review",
                "A.5.18 Access rights",
                "Accounts not used for 90 days should be reviewed and locked if no longer needed.",
                "Unused accounts are an easy target because nobody notices if they are misused.",
                "Lock accounts with no logon for over 90 days after confirming with the line manager; add this check to the quarterly access review.",
                results["dormant"], population),
        Finding("F-04", "Unrestricted privileged access (SAP_ALL)", "Logical access – privileged access",
                "A.8.2 Privileged access rights",
                "Full access should only be granted temporarily, to named individuals, through a logged emergency-access (firefighter) process.",
                "Users with full access can bypass every other control; shared accounts make actions untraceable to a person.",
                "Remove SAP_ALL from standing accounts, replace shared admin accounts with named ones and log and review every firefighter session.",
                results["privileged"], population),
        Finding("F-05", "Expired accounts not locked", "Logical access – user administration",
                "A.5.16 Identity management",
                "Accounts past their validity date should be locked and removed.",
                "Low direct risk because SAP blocks logon after the validity date, but it shows user housekeeping is not performed.",
                "Lock and delete expired accounts as part of the user-administration routine.",
                results["expired"], population),
    ]


def write_excel(findings: list[Finding], path: Path, as_of: date) -> None:
    summary = pd.DataFrame([dict(Ref=f.ref, Finding=f.title, Rating=f.rating, Exceptions=f.count,
                                 ITGC_area=f.itgc_area, ISO_27001_2022=f.iso27001,
                                 Recommendation=f.recommendation) for f in findings])
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        summary.to_excel(xw, sheet_name="Summary", index=False, startrow=2)
        ws = xw.sheets["Summary"]
        ws["A1"] = f"User access review – Nordwind Trading GmbH (fictitious) – data as of {as_of.isoformat()}"
        for f in findings:
            f.exceptions.to_excel(xw, sheet_name=f"{f.ref} {f.title}"[:31], index=False)
        for sheet in xw.sheets.values():
            for col in sheet.columns:
                width = max(len(str(c.value)) if c.value is not None else 0 for c in col)
                sheet.column_dimensions[col[0].column_letter].width = min(max(10, width + 2), 60)


def _md_table(df: pd.DataFrame, max_rows: int = 15) -> str:
    if df.empty:
        return "_No exceptions._"
    shown = df.head(max_rows).astype(object).where(df.head(max_rows).notna(), "")
    head = "| " + " | ".join(shown.columns) + " |"
    sep = "|" + "---|" * len(shown.columns)
    body = "\n".join("| " + " | ".join(str(v) for v in row) + " |" for row in shown.itertuples(index=False))
    more = f"\n\n_…and {len(df) - max_rows} more (see Excel workpaper)._" if len(df) > max_rows else ""
    return f"{head}\n{sep}\n{body}{more}"


def write_markdown(findings: list[Finding], path: Path, as_of: date, population: int) -> None:
    lines = [
        "# User Access Review – Audit Report",
        "",
        f"**Entity:** Nordwind Trading GmbH (fictitious)  ",
        f"**System:** SAP ERP (simulated extract)  ",
        f"**Data as of:** {as_of.isoformat()}  ",
        f"**Population:** {population} user accounts",
        "",
        "## Summary",
        "",
        "| Ref | Finding | Rating | Exceptions |",
        "|---|---|---|---|",
    ]
    lines += [f"| {f.ref} | {f.title} | {f.rating} | {f.count} |" for f in findings]
    for f in findings:
        lines += [
            "",
            f"## {f.ref} – {f.title}",
            "",
            f"**Rating:** {f.rating} · **ITGC area:** {f.itgc_area} · **ISO/IEC 27001:2022:** {f.iso27001}",
            "",
            f"**Criteria.** {f.criteria}",
            "",
            f"**Condition.** {f.count} exception(s) found.",
            "",
            _md_table(f.exceptions),
            "",
            f"**Risk.** {f.risk}",
            "",
            f"**Recommendation.** {f.recommendation}",
        ]
    lines += ["", "---", "_Generated by itgc-audit-toolkit. All data is fictitious._", ""]
    path.write_text("\n".join(lines), encoding="utf-8")
