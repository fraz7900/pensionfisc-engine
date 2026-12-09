# KP and federal pensions: how the DC schemes compare, and what the KP analysis teaches the federal case

Sources: *KP Contributory Provident Fund Rules, 2022* (KP Gazette, 23 Aug 2022); *Federal Government Defined
Contribution Pension Fund Scheme Rules, 2024*, S.R.O. 1728(I)/2025 (Gazette of Pakistan, 8 Sep 2025); Finance Division
O.M.s of 2 and 11 Aug 2026; KP Fiscal Risk Statement FY2025-26; KP actuarial valuation as at 30.06.2020; press reports
where marked. Numbers are reproduced by `scripts/run_audit.py` (CP6-CP9); see AUDIT.md.

## 1. The two DC schemes, rule by rule

| Feature | KP (CPF Rules 2022) | Federal (S.R.O. 1728/2025) | Same? |
|---|---|---|---|
| Who is covered | Civil servants recruited after the KP Civil Servants (Amendment) Act 2022 (in force 7 Jun 2022), **and** anyone regularised after it, whatever the regularisation date | Civil servants appointed on or after 01.07.2024; civil armed forces from 01.07.2024; armed forces from a date still to be notified; contract staff from the date of regular appointment; **excludes** pre-2024 regular staff moving to another post | Different |
| Contributions | 12% employer + 10% employee of pensionable pay; optional extra | 12% + 10% (civilians); **armed forces rates left blank** | Same (civilians) |
| Pensionable pay | Running basic pay + personal pay; no allowances | Running basic pay + personal pay | Same |
| Vehicle | Voluntary Pension System Rules 2005, through pension fund managers; conventional or Shariah | Same, plus NBFC regulations 2008; separate "Employer Pension Fund" per manager | Same core |
| **Default fund** | **Lifecycle:** 100% money market for 3 years, then 30% equity index, 10% active equity, 30% debt, 30% money market up to 30, falling to 10/0/10/80 by 60 | **100% money market at every age** | **Different** |
| Equity caps (if the member chooses) | 0% for 3 years; total 50% / 40% / 30% / 20% up to ages 30 / 40 / 50 / 60 | Identical | Same |
| Cash at retirement | **Up to 20%** | **Up to 25%** | Different |
| Rest of the balance | Invested at least 20 years or until death, whichever is earlier | Same | Same |
| Leaving before retirement | May opt out and **withdraw 100%** | **Transfer** to another pension fund; entitlement on resignation or dismissal "to be prescribed" | Different |
| Withdrawal while in service | Banned; if breached, employer contributions stop until repaid **plus 1% a month** | Banned unless ordered by the employer | KP stricter |
| Late contributions | **State Bank debits the government** after a 2-month delay | Paid in arrears; no automatic enforcement | Different |
| Death and disability | Mandatory insurance through the fund manager | Same | Same |
| Administration | Pension Office/Cell in the Finance Department; interim profit-earning bank accounts written into the rules | Accountant General plus a dedicated non-bank finance company; 15 fund managers listed in Aug 2026 | Different |
| Time from start date to operation | Rules 2 months after the start date (Jun to Aug 2022); interim Bank of Khyber account; SECP reported the move to VPS accounts complete by Nov 2023; 59,433 members by Jun 2025 (press) | Start date 01.07.2024; rules gazetted Sep 2025; fund managers Aug 2026; "operational phase" declared 11 Aug 2026 | Federal about 2 years slower |

**What the default-fund difference is worth** (`dc.py`; 35-year career, 22% contributions, real pay growth 1.5%,
real returns net of fees, the rest of the balance paid as level real income over 20 years):

| Real net returns | Federal income at retirement (% of final basic pay) | KP | Difference from default fund | Difference from cash rule |
|---|---|---|---|---|
| Cautious: money market 0.5%, debt 1.5%, equity 4.5% | 25.9% (balance 6.6x pay) | 32.0% (7.6x) | +4.1 pts | +1.7 pts |
| NBP 2013-2026 record: 0.1%, 1.4%, 10.8% (an equity boom) | 23.3% | 35.7% | +10.2 pts | +1.6 pts |
| Equity stagnation: 0.5%, 1.5%, 1.0% | 25.9% | 28.8% | +1.1 pts | +1.7 pts |

Read this with care. The model is deterministic, so it shows KP's expected gain from equity but not the risk
attached to it. Part of KP's higher income is simply less cash taken at retirement. And 20 years of income is shorter
than the 23-26 years of life expectancy at 60 on the pensioner basis.

Against the old DB promise, both are small. A KP retiree under the 2020 rules starts on about **98.5% of final
basic pay** (net pension x 1.852 + medical allowance), after a lump sum of about 3 years' pay, with full indexation,
restoration and family pension to follow.

## 2. What is the same in the old DB schemes

Both run the same formula (7/300 a year to 70%), commutation (35% at the 2001 factors), restoration after the
commutation period, the medical allowance (25%/20% of net pension, uprated 25%) and retained increases for new
retirees. KP's increases since 2021 have broadly mirrored the federal ones: 10%, 15%, 17-17.5%, 15% (or 17.5%), 7%,
7%, mostly from press reports. **Possible difference:** the 2026 KP increase is reported as 7% of the pension drawn on
30.06.2026 (compounding), while the federal 2026 increase is 7% of a fixed baseline (O.M. -403). This is not verified
from the KP notification.

## 3. Lessons from the KP analysis for the federal case

1. **Publish the census and the valuation.** KP's 2020 valuation publishes a grouped census and the full basis. That
   alone let this toolkit reproduce the pensioner liability within 7% (CP6b) and reconcile the valuation's projection
   with outturns within 7% (CP8). The federal scheme publishes neither, which is the binding constraint on CP5. ADB
   TA 58372 Output 1 (actuarial assessment) is the natural vehicle.
2. **Indexation assumptions, not demography, drove the KP forecast error.** The valuation assumed 8% increases; actual
   increases of 10-17.5% explain essentially all of its 11-15% under-prediction by FY25-FY26. For the federal case,
   any projection must model the increase rule explicitly (which the baseline method of 2025 now makes predictable)
   and report results under the IMF two-year CPI rule and the as-granted path.
3. **The retained increases are the largest cost lever in a DB scheme.** On KP's basis they add 18.8 points to the
   normal cost (31.4% to 50.2% of pay). The KP actuary estimated that phasing them out would cut active members'
   liability by 30.7%. The federal 2022 merger removed five of them, but new retirees still receive the 2011, 2015 and
   2022-2025 increases. Freezing that list is the federal analogue.
4. **Pensioner longevity is the largest valuation assumption.** Moving from population mortality to the pensioner
   basis raises the KP retiree liability by about 47% (Rs542bn to Rs799bn). A federal valuation needs a
   pensioner-specific table. SLIC (2001-05) is an insured-lives table and is not publicly available; an AGPR pensioner
   experience study would be better.
5. **Early retirement costs a lot; the federal penalty works.** Retiring after 25 years of service raises the KP
   normal cost from 50.2% to 82.5% of pay. Applying the federal 2024 rule (3% a year, capped at 20%) to that case
   brings it to 66.0%. KP still allows early retirement at 25 years' service or age 55.
6. **DC design choices the federal scheme could take from KP:** a lifecycle default (+1 to +10 points of replacement
   rate on the scenarios above, at the cost of market risk); automatic State Bank enforcement of employer
   contributions, which matters because contributions are a budget line that comes under fiscal pressure; and interim
   profit-earning accounts written into the rules, so that a two-year implementation gap does not cost members
   returns.
7. **DC lessons running the other way, from federal to KP:** KP's 100% withdrawal on leaving service is a leakage risk
   for adequacy; the federal transfer-only rule preserves retirement savings. Neither scheme pays a life annuity, so
   both leave longevity risk after 20 years.
8. **Transition cost starts small but builds up.** KP paid Rs1.5bn of employer contributions in FY25 (about 59,000
   members), under 1% of its Rs160bn pension bill. Implied pensionable pay is about Rs17,500 a month per member, which
   is plausible for a mid-year ramp-up of mostly junior hires (an order-of-magnitude check only). The double burden
   grows with each intake for about 35 years. **Federal analogue (CP12):** on the 2019 federal headcount (565,082),
   KP's figures serve as a check. The model's FY25 pay per member is within 6% of KP's, and its intake rate (3.5% a
   year) is close to KP's observed 3.9%. The federal employer contribution is about Rs1.7bn in FY27 (Rs1.4-2.0bn),
   against Rs272.5bn for civil DB pensions. It reaches about 3% of the basic pay bill by FY35, 6.7% by FY45 and 12%
   around FY57, and the DB bill does not start to fall before then.
