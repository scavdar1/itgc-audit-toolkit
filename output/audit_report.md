# User Access Review – Audit Report

**Entity:** Nordwind Trading GmbH (fictitious)  
**System:** SAP ERP (simulated extract)  
**Data as of:** 2026-12-01  
**Population:** 64 user accounts

## Summary

| Ref | Finding | Rating | Exceptions |
|---|---|---|---|
| F-01 | Segregation of duties conflicts | High | 5 |
| F-02 | Leavers with active SAP accounts | High | 3 |
| F-03 | Dormant and never-used accounts | Medium | 7 |
| F-04 | Unrestricted privileged access (SAP_ALL) | High | 2 |
| F-05 | Expired accounts not locked | Medium | 1 |

## F-01 – Segregation of duties conflicts

**Rating:** High · **ITGC area:** Logical access – SoD · **ISO/IEC 27001:2022:** A.5.3 Segregation of duties

**Criteria.** Conflicting duties (e.g. maintaining vendors and paying them) should be assigned to different people.

**Condition.** 5 exception(s) found.

| BNAME | rule_id | process | conflict | tcodes | roles | risk_level | risk |
|---|---|---|---|---|---|---|---|
| IZIMMERMAN2 | SOD-01 | Procure to Pay | Maintain vendor master data + Execute payment run | F110, XK01, XK02 | Z_AP_PAYMENTS, Z_VENDOR_MASTER | High | A user could create a fictitious vendor and pay it. |
| GWEBER | SOD-03 | Procure to Pay | Create purchase order + Post vendor invoice | FB60, ME21N, ME22N, MIRO | Z_AP_CLERK, Z_PURCHASER | High | A user could raise a purchase order and approve the matching invoice for payment. |
| GBECKER | SOD-04 | Procure to Pay | Post vendor invoice + Execute payment run | F110, FB60, MIRO | Z_AP_CLERK, Z_AP_PAYMENTS | High | A user could enter an invoice and pay it without independent review. |
| TWOLF | SOD-06 | Hire to Retire | Maintain employee master data + Run payroll | PA30, PA40, PC00_M99_CALC, PC00_M99_CIPE | Z_HR_ADMIN, Z_PAYROLL | High | A user could create a ghost employee and pay them through payroll. |
| HWEBER2 | SOD-07 | Basis / Security | Maintain users + Maintain roles | PFCG, SU01, SU10 | Z_ROLE_ADMIN, Z_USER_ADMIN | High | A user could create a role with any access and assign it to themselves or others. |

**Risk.** One person could complete a fraudulent transaction from start to finish without anyone noticing.

**Recommendation.** Remove one side of each conflict; where that is not possible, document a mitigating control (e.g. monthly review of the user's transactions by a manager).

## F-02 – Leavers with active SAP accounts

**Rating:** High · **ITGC area:** Logical access – user de-provisioning · **ISO/IEC 27001:2022:** A.5.18 Access rights; A.6.5 Responsibilities after termination

**Criteria.** Accounts of employees who leave should be locked on or before their last working day.

**Condition.** 3 exception(s) found.

| BNAME | FULL_NAME | TERMINATION_DATE | TRDAT | days_since_termination | logon_after_termination |
|---|---|---|---|---|---|
| HZIMMERMANN | Hakan Zimmermann | 2026-07-18 | 2026-07-16 | 136 | False |
| UHOFFMANN | Ute Hoffmann | 2026-08-04 | 2026-08-02 | 119 | False |
| AWEBER | Anna Weber | 2026-11-11 | 2026-11-23 | 20 | True |

**Risk.** A former employee (or someone using their credentials) could still access and change financial data.

**Recommendation.** Lock these accounts immediately, review their activity after the termination date, and automate the HR-to-IT leaver notification.

## F-03 – Dormant and never-used accounts

**Rating:** Medium · **ITGC area:** Logical access – periodic access review · **ISO/IEC 27001:2022:** A.5.18 Access rights

**Criteria.** Accounts not used for 90 days should be reviewed and locked if no longer needed.

**Condition.** 7 exception(s) found.

| BNAME | FULL_NAME | DEPARTMENT | TRDAT | days_since_logon | reason |
|---|---|---|---|---|---|
| GWEBER | Greta Weber | Accounts Payable |  |  | Never logged on |
| ZFISCHER | Zeynep Fischer | Human Resources | 2025-11-27 | 369 | No logon for 369 days |
| MRICHTER | Mara Richter | IT | 2026-03-05 | 271 | No logon for 271 days |
| SARSLAN | Selin Arslan | Procurement | 2026-04-28 | 217 | No logon for 217 days |
| HRICHTER | Hanna Richter | Accounts Payable | 2026-05-16 | 199 | No logon for 199 days |
| HZIMMERMANN | Hakan Zimmermann | General Ledger | 2026-07-16 | 138 | No logon for 138 days |
| UHOFFMANN | Ute Hoffmann | IT | 2026-08-02 | 121 | No logon for 121 days |

**Risk.** Unused accounts are an easy target because nobody notices if they are misused.

**Recommendation.** Lock accounts with no logon for over 90 days after confirming with the line manager; add this check to the quarterly access review.

## F-04 – Unrestricted privileged access (SAP_ALL)

**Rating:** High · **ITGC area:** Logical access – privileged access · **ISO/IEC 27001:2022:** A.8.2 Privileged access rights

**Criteria.** Full access should only be granted temporarily, to named individuals, through a logged emergency-access (firefighter) process.

**Condition.** 2 exception(s) found.

| BNAME | FULL_NAME | DEPARTMENT | AGR_NAME | shared_or_generic |
|---|---|---|---|---|
| FIREFIGHTER01 | Emergency access | IT | SAP_ALL | True |
| ITADMIN | IT shared admin | IT | SAP_ALL | True |

**Risk.** Users with full access can bypass every other control; shared accounts make actions untraceable to a person.

**Recommendation.** Remove SAP_ALL from standing accounts, replace shared admin accounts with named ones and log and review every firefighter session.

## F-05 – Expired accounts not locked

**Rating:** Medium · **ITGC area:** Logical access – user administration · **ISO/IEC 27001:2022:** A.5.16 Identity management

**Criteria.** Accounts past their validity date should be locked and removed.

**Condition.** 1 exception(s) found.

| BNAME | FULL_NAME | GLTGB | TRDAT |
|---|---|---|---|
| TEMP_AUDIT | External auditor 2025 | 2025-12-31 | 2025-11-28 |

**Risk.** Low direct risk because SAP blocks logon after the validity date, but it shows user housekeeping is not performed.

**Recommendation.** Lock and delete expired accounts as part of the user-administration routine.

---
_Generated by itgc-audit-toolkit. All data is fictitious._
