# Literature review: Pakistan public-sector pensions (26 Oct 2026)

Each claim is checked against the toolkit's own data. "Check" = what `pensionfisc` data show; "Use" = what the
toolkit takes from the source.

## Primary and official sources

| Source | What it gives | Use |
|---|---|---|
| Finance Division, *Compendium of Pension Rules and Orders 2018* | Liberalized Pension Rules 1977 rule 4(b) (7/300 per year, 10-30 years); 2001 commutation table; commutation caps 50% / 40% / 35%; minimum pension 2008-2018; medical allowance 2010-2011; every increase O.M. to 2018 with the clauses for future retirees | Primary source for about 20 rule versions; retained-increase windows checked against it |
| SBP First Quarterly Report 2020-21, Special Section | Table A1 (increases retained by each retirement year, FY97-FY20); worked pensions (S1.2, S1.3); Punjab early-retirement share | Retained-increase data (one year corrected); golden tests (4 exact) |
| World Bank (2019) issues paper; World Bank (2020) assessment | Scheme parameters; military 72% of federal pension spending (2017); effective accrual about 4.1% | Secondary source for parameters; benchmark |
| KP Finance Department, *Fiscal Risk Statement FY2025-26* | 564,000 actives and 170,000 pensioners (June 2020); 555,664 and about 230,000 (FY26); liability Rs3tn (June 2020), about Rs4.5tn (FY26); spending Rs160bn (FY25), Rs190bn (FY26), Rs208bn (FY27 projected); contributory scheme from June 2022 at 10% employee / 12% employer | **Fully public calibration case** (see below) |

## Analytical literature

| Source | Main claims | Check | Verdict |
|---|---|---|---|
| Khalid, Faraz & Ashraf (2021), *PDR* 60(2) / PIDE Viewpoint 22 (2020); Faraz (2021) | Pension spending grows "around 25%" a year and doubles every four years; 78% (FY19) and 87% (FY20) of PSDP; 56% of current spending by 2050; military 75.67% of the FY20 budget | Federal actuals grew 19.1% a year FY16-FY20 and 14.4% a year FY20-FY26; the 87% uses the FY20 revised estimate (Rs463.4bn), and the actual was Rs447.3bn. The military share is consistent with our 73-78%. The 2050 figure is a trend extrapolation, not a model | Growth rate **overstated**; shares consistent |
| Khalid, Faraz & Irum (2023), *Lahore J. Econ.* 28(2) and PIDE WP 2023:9 | Civil pensions 24% of the federal bill; pension cost "33.3% of pensionable emoluments" (vs 10-15% globally); DC at 15/20/25% of pay; KP pensioner facts | Their projection freezes nominal civil pensions at the FY20 budget estimate (Rs93.9bn) and then cuts them 5% a year, which implies Rs89bn in FY26 against a FY26 budget estimate of **Rs243bn**. It also moves all current staff to DC in 2020, with no transition cost for accrued DB rights. The 5% exit rate conflicts with their own KP data (about 100 terminations a year) | Projection **not usable**; data points and scenario framing are useful |
| Siddique (2020), PIDE blog, citing a PIDE thesis (*Fiscal Impact of Demographic Transition*) | Pension spending rises from 1.2% to 3.5% of GDP; demographic transition costs 4% of GDP | Not verified: PIDE blocks automated access. The 1.2% baseline (2015) is not comparable with our federal 0.76-0.79% (it likely includes provinces) | **Unverified**; cite only after reading the thesis |
| Farooq (2025), PIDE *Discourse* | Summarises the above | Repeats the 25% growth figure; "one trillion dollars" should read rupees | Low value |

## Ideas adopted

1. **KP as the second, fully public calibration case.** KP has public counts of pensioners and actives, a published
   actuarial liability (June 2020, in `public/pakistan/provinces/`), spending outturns, a DC scheme since 2022 at the
   same 10%/12% rates as the federal scheme, and 22 KP employer pension funds in the MUFAP snapshots. That makes it the
   only case where every validation tier can run on public data. Derived facts: pensioners grew 5.6% a year
   (2020-2026), and the average pension in FY26 was about Rs68,800 a month (Rs190bn / 230,000 / 12).
2. **Test the "33.3% of pensionable pay" claim.** The cohort engine can compute the DB normal cost of a new entrant
   under the actual rules (retained increases, restoration, family pension). That turns an unsourced figure into a
   reproducible number.
3. **Standard diagnostics.** Report the entry-exit ratio and the years-since-retirement profile (KP: 21,736
   pensioners at 10-15 years since retirement; 1,377 above 50 years) for any calibrated scheme.
4. **Contribution-rate scenarios (15/20/25%)** stay as standard outputs, but with the transition double burden
   computed properly, which the PIDE projection omits.
5. **Exit-rate prior.** KP's very low terminations and its family-pension share (34% of pension money goes to family
   members, 24% to spouses) suggest that money-weighted exits are lower than the 2% assumed in CP5. The CP5
   sensitivity at 1% did fit slightly worse, so this needs pensioner data, not a change of assumption.

## Leads not yet obtained

- Ahmed, Amin, Bakhtiar & Javed (2021), *Government Pension & Fiscal Sustainability in Khyber Pakhtunkhwa*,
  SDPI/SEED: the source of the KP years-since-retirement profile. Only the SDPI project page was found.
- The PIDE thesis *Fiscal Impact of Demographic Transition in Pakistan* (blocked to automated access).
- The KP actuarial valuation 2022 report referred to in the Fiscal Risk Statement (June 2020 basis).

## Update: claims tested against the KP 2020 valuation (CP6-CP7, see AUDIT.md)

- **"Pensions cost 33.3% of pensionable emoluments" (Khalid, Faraz & Irum 2023): understated by about half.** Under
  KP's 2020 rules and the actuary's own basis, the entry-age normal cost is 50.2% of pensionable pay (retiring at
  60), against the actuary's 62.4%. It reaches 33% only if the retained increases are removed. The figure matches
  the cost as a share of *gross* pay (34.3%), which suggests a mislabel.
- **"34% of pensions collected by family members" (same paper): a headcount share.** By money it is 24.1%.
- The KP valuation (Anwar Associates, 2021) has its own internal inconsistencies (71% vs 62.4%; gross-pay
  conversions), recorded in AUDIT.md CP6-CP7.

## Khawar (2024), *Deferred Dreams: Navigating Pakistan's Public Sector Pension Crisis* (CDPR, Insights for Change)

Read in full on 26 Oct 2026. What it gives the toolkit:

- **Benchmarks (the SIR Consultants 2021 actuarial study, as cited by Khawar 2024; the study itself is not public):** civil DBO Rs2.9tn at
  30.06.2021, which the author says understates present liabilities; and a DC contribution of 70% of pensionable
  emoluments needed for new employees. These are used in CP11 and as a CP7 cross-check.
- **Budget series:** revised estimates (FY15 219, FY16 236, FY17 245, FY18 333, FY19 342bn). These are not outturns;
  CP10 explains the FY17 gap against the fiscal-operations actual.
- **Rules and claims:** an effective accrual of 4.09% a year of basic pay with post-retirement allowances (citing
  World Bank 2020), against 2.33% statutory; replacement rates above 100%; restoration after about 12 years since
  the 2015 Supreme Court decision; over the decade, military pensions grew 4x and civil 5x.
- **Reform history:** the 2001, 2009 and 2020 commissions, whose reports were never published. The 2020 proposals
  (36-month base, family pension limited to 10 years, one pension per person, inflation-linked increases) were largely
  enacted in 2024-25, in modified form (a 24-month base; the 10-year limit for new cases only).
- **Political economy, for the DC design:** the transition double burden grows with each intake; regularised ad hoc
  staff resist DC (KP's CPF Rules 2022 bring the regularised in explicitly); military pensions dominate the bill;
  adequacy must be a stated goal.
