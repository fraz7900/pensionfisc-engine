# Audit log

Every figure here is reproduced by `pytest` (tests) or `python scripts/run_audit.py` (checkpoint figures).
Pass criteria were fixed in the build plan **before** each check was run, and failures are kept, not tuned away.

Illustrative calibration from public sources; not an official estimate of the Government of Pakistan.

## Data rules

- Only published sources enter this repository, and every data row carries its citation. Spreadsheets are not tracked
  (`.gitignore` blocks `*.xlsx`; CI checks it).
- Armed-forces pensions are modelled only as the published aggregate budget lines.

## CP0: data (25 Oct 2026)

| Check | Result | Verdict |
|---|---|---|
| National CPI fiscal-year average inflation vs PBS published, FY21-FY26 | 8.90, 12.15, 29.18, 23.41, 4.49, 7.05: all six exact to 0.005pp | PASS |
| Monthly CPI Jul 2019-Sep 2026 complete | 87 months; 34 rebuilt as 0.6015 Urban + 0.3985 Rural (max error 0.013 index points over 50 published months) | PASS |
| Federal pension actuals (Fiscal Operations) | FY14, FY16-FY26 present; **FY15 missing**; **FY21 classification break** flagged in source | FLAG |
| Pension increases 2006-2026 | 22 entries from Finance Division O.M.s, including the 2020 nil year | PASS |

## CP1: scheme rules, V1 rule replication

`schemes/pakistan/federal_civil_db.yaml`: 15 rules, 22 dated versions. Each one cites its source and is marked primary
(O.M. read in full; 12 versions) or secondary (World Bank 2020 or a later O.M. describing the earlier position; 10 versions). Hand-worked examples are in
`tests/test_db_rules_v1.py`.

| Finding | Effect | Verdict |
|---|---|---|
| From 1 Jan 2025 increases are a share of a **baseline** pension and kept as separate amounts (O.M. 9(3)R-6/2024-403); the baseline is net pension on 30.06.2025 minus medical allowance (O.M. 4(1)REG.6/2025) | Increases no longer compound. The 2026 7% is 6.5% of the pension being drawn | PASS (encoded) |
| 24-month averaging from 1 Jan 2025 (O.M. -401); the usual increment in the year of retirement is not averaged (O.M. 04.03.2025, Annex-I) | Averaging is encoded; the increment treatment is **not yet encoded** | FLAG |
| Voluntary-retirement reduction of 3% a year by completed months, capped at 20%, from 10.09.2024 (O.M. -264) | Encoded and tested | PASS |
| 10-year family pension applies only to members becoming eligible on or after 10.09.2024 (O.M. 2024-300) | Existing family pensioners are grandfathered | PASS |
| Multiple pensions barred from 1 Jan 2025: O.M. 9(3)R-6/2024-402 | Resolves the plan's [VERIFY] | PASS |
| 70% / 30 years, 10-year minimum, age 60 and 35% commutation rest on a secondary source (World Bank 2020) | Need the Liberalized Pension Rules 1977 / CSR text | FLAG |
| Commutation factor table not in hand | Lump sums not computed; only the monthly split is | FLAG |

## CP2: indexation vs fiscal rules

| Check | Result | Verdict |
|---|---|---|
| Granted increase minus IMF rule (average of the two prior fiscal years' CPI) | FY23 +4.48; FY24 -3.17; FY25 -11.30; FY26 -6.95; FY27 +1.23 pp. Reproduces the plan's R4 except **FY23, which was +5.4 in the plan and is +4.5** | PASS (plan corrected) |
| Granted minus 80% x average of the three prior years (labelled scenario) | FY24 +4.11; FY25 -2.27; FY26 -8.22; FY27 -2.32 pp | PASS |
| Real value of an existing pension, Jun 2022 to Jul 2026 | **-4.7%**. The first run gave +4.8% because the path started after the April 2022 increase that July 2022 replaced. Fixed, and the function now refuses such starts (regression test) | PASS after fix |

Correction to an earlier conversational claim: the 80%-of-3-year rule exceeded the increase actually granted in
FY25-FY27, **but not in FY24**, where the grant was 4.1pp higher.

## CP3: V2 aggregate back-cast (pre-registered: within 5% each year, within 2% cumulative)

Model: bill = base x indexation index x (1+g)^t, with g fitted on FY16-FY20 and tested on FY22-FY26.

| Indexable share (assumption) | g | Test errors FY22-FY26 | Verdict |
|---|---|---|---|
| 1.0 | 9.6%/yr | +17.7, +17.8, +25.2, +40.0, +49.3% | **FAIL** |
| 0.9 / 0.8 | 10.6 / 11.7%/yr | almost identical | **FAIL** |

The diagnosis splits each year's growth into indexation and a residual:

| FY | Bill | Indexation | Residual |
|---|---|---|---|
| 2017 | +36.5% | +10.0% | **+24.1%** (level jump) |
| 2018-2020 | +9.8 to +17.7% | +10.0% | -0.1 to +7.0% |
| 2021 | -1.6% | 0.0% | -1.6% (classification break) |
| 2022-2023 | +23% | +12-13% | **+9 to +10%** |
| 2024-2026 | +10 to +21% | +7 to +17.5% | -2.0 to +3.2% |

Conclusions:

1. **A single constant growth rate cannot back-cast this bill.** It absorbs the FY17 jump (consistent with, but not
   yet traced to, the retroactive restoration of commuted pensions noted by World Bank 2020) and over-predicts by up
   to 49%.
2. **Indexation explains about 75% of the bill's log growth FY20-FY26** (bill x2.24, indexation x1.83). The
   remainder comes from stock and composition effects, which vary from year to year.
3. Next: a cohort model that separates new retirees from existing pensioners; the FY15 actual; the civil/military
   actual split; and the causes of the FY17 and FY22-FY23 residuals. The V2 criteria stay as registered.

## CP4: primary sources and SBP golden tests (26 Oct 2026)

Sources: *Compendium of Pension Rules and Orders 2018* (Finance Division), the 2021-2026 increase O.M.s, the pay-scale
O.M.s of 2011, 2016, 2017 and 2022, and SBP (2020) Special Section Tables A1, S1.2 and S1.3.

| Check | Result | Verdict |
|---|---|---|
| Rules file moved to primary sources | 19 rules, 40 versions, 32 primary (was 12 of 22). Formula = Liberalized Pension Rules 1977 rule 4(b): 7/300 per completed year, 10-30 years | PASS |
| Commutation history | 50% (1986), 40% (Dec 2001), **35% from 01.07.2005**; restoration withdrawn Dec 2001, reinstated by O.M. of 07.07.2015 | PASS |
| Pay scales transcribed from scanned O.M.s (2008, 2011, 2015, 2016, 2017, 2022: 132 rows) | Every row satisfies max = min + stages x increment | PASS |
| Commutation table (2001, ages 20-80) | Strictly decreasing; age 60 = 12.3719 | PASS |
| Retained-increase list (26 increases) built from SBP Table A1 and extended to FY27 from O.M.s | Contiguous windows, one rate each; matches the 2009-2011, 2015-2017, 2021, 2022 and 2026 O.M.s | PASS |
| **SBP Table A1 error** | A1 ends the 2010 increase for FY17 retirees; the 2016 O.M. keeps it and the 2017 O.M. ends it. Corrected (primary source wins) | FIXED |
| **SBP Table S1.3, retirements in 2015 and 2020** (grades 16 and 17) | 4 of 4 reproduced **to the rupee** (29,460; 27,392; 47,110; 43,676) | PASS |
| **SBP Table S1.3, retirements in 2010** | SBP omits the 2005, 2006 and 2009 increases that the 2010 O.M. para 3 grants; without them the engine gives SBP's 12,016 and 19,018 exactly. The engine follows the O.M. | PASS (SBP error pinned) |
| SBP Table S1.3 grade-17 line items | Misprinted, but SBP's totals follow Table A1; the apparent grade-17 exclusion from 2017/2018 increases is not real | RESOLVED |
| SBP Table S1.2 commutation lump sums | BPS-16 exact; BPS-17 within Rs23 (SBP rounds the commuted portion first) | PASS |
| SBP Table S1.2 item I (retrospective increases with commutation) | Not reproduced: the engine gives Rs9,853 vs SBP's Rs10,245 (Rs392, 2.0% of net payable). The same retiree without commutation (S1.3) matches exactly, so S1.2 is internally inconsistent | FLAG |
| Bug caught by test | New retirees under the baseline method had later increases computed on the pension including retained increases; fixed to the net pension (O.M. -403) | FIXED |

Rules still unencoded: differentiated rates for older pensioners (e.g. 20% vs 15% in 2009-2011), the 2016 25% rate for
pensioners aged 85+, and the Rs15,000 minimum for pensioners aged 75+ (2018).

## CP5: V2 rerun with cohorts (same windows and pass criteria as CP3)

Model (`cohort.py`): bill = a x old stock (retired before FY02) + k x cohorts FY02-FY26. Each cohort enters with
BPS-16 pay in force x 70% x (1 - 35% commuted) x retained-increase multiplier, plus a frozen medical allowance; the
commuted portion is restored after 12 years (from FY16); 2% of pension money exits each year. Only a and k are fitted
(FY16-FY20). **All other assumptions were fixed before the run.**

| | Test errors FY22-FY26 | Max | Cumulative | Verdict |
|---|---|---|---|---|
| CP3 (single growth rate) | +17.7, +17.8, +25.2, +40.0, +49.3% | 49.3% | +32.5% | FAIL |
| **CP5 central** | **+4.3, -1.3, -0.9, +4.2, +4.4%** | **4.4%** | **+2.3%** | **FAIL** (each year passes; cumulative misses 2.0% by 0.3pp) |

Sensitivity runs (post hoc; **not** used to change the verdict): exit rate 1% / 3% gives max 5.9% / 4.0%; retirement
growth -1% / +2% gives 3.9% / 7.6%; restoration from FY17 gives 3.1% max and +0.4% cumulative (would pass); medical
allowance 20% gives 4.5%; BPS-16 minimum instead of maximum gives 4.3%.

Conclusions:

1. **The retained-increase mechanism explains most of what the single growth rate could not.** Errors fell from up to
   49% to under 4.5% in every test year, with no tuning of the fixed assumptions.
2. The entry multipliers show why FY23 was not a jump: the BPS-2022 merger raised pensionable pay by 49% (BPS-16 max
   64,510 to 95,870), but new retirees lost five 10% retained increases (multiplier 1.991 to 1.422). Net of the
   medical allowance, the starting pension per new retiree rose about 11% (FY22 to FY23), far less than the merger
   alone suggests. (A first draft of this line said -25%; that was an arithmetic slip, corrected before release.)
3. **Weak identification, stated plainly:** with 5 calibration years and 2 coefficients, the split between old stock
   and cohorts is not well pinned. The fit puts the pre-FY02 stock at only 7% of the FY16 bill (Rs15.5bn of
   Rs222.5bn), which looks low. Implied cohort size: about 28,700 BPS-16-maximum-equivalent retirements a year
   (civil plus military). Pensioner counts are still the critical missing data.
4. FY16 (+8.0%) and FY17 (-6.7%) calibration errors remain; the FY17 actual is likely a definitional or arrears
   effect (revised estimate Rs245bn vs Rs303.8bn actual).

## CP6-CP7 pre-registration (written 26 Oct 2026, before any result was computed)

Source: KP *Actuarial Valuation of the Pension Fund as at 30.06.2020* (Anwar Associates, June 2021; public), with its
published census (Annex V), basis (Annex II) and results (Tables 2-3).

**Common basis** (the valuation's own): discount 10%; pension increases 8%; medical allowance increases 5%; pay growth
9%; spouse 3 years younger; family pension 75%; commutation 35% at factor 12.37 (age 60); new-retiree uplift 85.2%;
medical allowance 31.25% (BPS 1-15) of net pension. Mortality: the valuation's SLIC (2001-05) table is not obtainable
(SOA link 404, SECP 403), so WPP 2020 Pakistan qx from age 60 is scaled to the valuation's stated life expectancy
(men to age 83, women to age 86 at age 60). Annual payments at mid-year; first-year payments at the current level.

**CP6 (V4), KP pensioner liability.** Retirees: 108,540 men, Rs3.232bn a month; family pensioners: 56,083 women,
Rs1.028bn a month; both on the published age distribution (group midpoints; "above 90" = 92.5). Retirees: life
annuity plus a 75% reversion to a wife (80% married, assumed). Pass: within **+/-15%** of the published
Rs856.360bn (retirees) and Rs215.700bn (family), each.

**CP7, normal cost as % of pensionable pay** (testing PIDE's 33.3% against the actuary's 62.4%). Entry-age normal
cost for one new entrant aged 25, pay growing 9% a year, retiring at 60 (central) with 30+ years of service;
benefits = commutation lump sum + net pension x 1.852 (indexed 8%) + medical allowance (5%) + restoration of the
commuted portion after 12 years + 75% reversion to a wife. In-service decrements: mortality only. Pass: within
**+/-15%** of 62.4% (53.0%-71.8%). PIDE's 33.3% is "consistent" only if some single-assumption sensitivity reaches it.

**CP6b pre-registration** (written after CP6 failed; before the CP6b run): CP6's method omitted a written scheme rule,
the restoration of the commuted portion (35% of gross, i.e. 0.35/0.65 of the pension in payment, indexed) 12 years
after retirement. CP6b adds it for retirees, assuming retirement at 60 (and, for pensioners younger than 60,
3 years since retirement). Everything else is unchanged, including first-year payments at the current level, the
80% married share and the +/-15% band. CP6 stays recorded as FAIL.

## CP6-CP7 results: KP as the fully public case (26 Oct 2026)

**Data audit of the KP 2020 valuation** (Annex V census, Tables 1-3; transcribed to `data/pakistan/kp2020_*.csv`):

| Check | Result | Verdict |
|---|---|---|
| Active pay bill rebuilt from the grade table | Rs11.831bn a month and average Rs23,438: **exact** | PASS (transcription verified) |
| Table totals vs row sums | Pensioners by age 164,621 vs 164,623; actives by age 504,780 vs 504,779; liability parts 3,023.469 vs 3,023.468 | Source rounding; FLAG (immaterial) |
| Actives: valuation data vs Fiscal Risk Statement (same date) | 504,779 vs 564,000 (12% gap) | FLAG: likely non-pensionable or contract staff |
| Replacement rate claim (130%) | Average retiree pension Rs29,777 / average pensionable pay Rs23,438 = 127% | PASS |
| Cost of future accrual vs service cost | Stated 62.4% of pensionable pay; Rs100.855bn service cost / Rs142.0bn payroll = 71.0% | FLAG: internal 9-point gap |
| Gross-pay conversions | 62.4% x 55% = 34.3%, but 36.55% printed; 140% x 55% = 77.0%, but 79.81% printed | FLAG: arithmetic inconsistency in the report |
| PIDE "34% collected by family members" | 34.1% is the family share of pensioner **headcount**; by money it is **24.1%** | PIDE mislabels a headcount share |
| Valuation's projection vs outturn | FY22 Rs95.6bn vs Rs94.6bn actual (+1%); FY25 Rs142.7bn vs Rs160bn (-11%); FY26 Rs161.0bn vs Rs190bn budget (-15%) | The valuation under-predicts from FY25; KP's 2022-2026 increases are not yet in hand to explain why |

**Mortality.** The SLIC (2001-05) table is not obtainable. Population life expectancy at 60 (WPP 2020) is 14.7 years
(men) and 17.5 (women); the valuation's basis implies 23 and 26. Matching it needs qx from age 60 multiplied by
0.369 (men) and 0.359 (women). The pensioner-longevity assumption is the most powerful one in the whole case: with
population mortality the retiree liability is 37% lower.

| Test (registered before running) | Result | Verdict |
|---|---|---|
| CP6 retirees' liability | Rs659.4bn vs Rs856.4bn, **-23.0%** | **FAIL** (method omitted restoration) |
| CP6 family pensioners' liability | Rs191.5bn vs Rs215.7bn, -11.2% | PASS |
| CP6b retirees with restoration (registered after CP6) | Rs798.9bn, **-6.7%** | PASS |
| CP7 normal cost, entrant at 25 retiring at 60 | **50.2%** of pensionable pay vs 62.4%, -19.6% | **FAIL** (method omitted early retirement) |

Post-hoc diagnostics (not used to change verdicts):
- CP6: also paying the July increase in the first year gives +0.8%. Whether KP granted one in July 2020 is
  unverified, so this is not adopted.
- CP7: retiring after 25 years of service (age 50) gives 82.5%. The actuary's 62.4% corresponds to about 38% early
  retirement (illustrative). Punjab's observed early-retirement share (over 60% of new retirees under 60, SBP 2020)
  gives about 70%, close to the 71% implied by the valuation's own service cost.

**Bug caught by an identity test.** The reversionary annuity averaged each life's survival over the year separately,
which gave a same-age couple dying together a positive reversion (0.114). It was fixed to average the joint
probability. Effect on the results: -Rs0.1bn.

**Claim test: "the DB scheme costs 33.3% of pensionable emoluments" (Khalid, Faraz & Irum 2023).**

| Normal cost, % of pensionable pay | |
|---|---|
| Statutory formula only (70% of last pay, no retained increases, medical allowance or restoration) | 24.2% |
| All rules **except** the retained increases (medical allowance, restoration and family pension kept) | 31.4% (so the 85.2% uplift alone adds 18.8 points) |
| Central, all 2020 KP rules | **50.2%** |
| KP actuary (with early retirement) | **62.4%** |
| Retire after 25 years of service | 82.5% |

Every single-assumption sensitivity under the actual rules stays at or above 36.4%, except removing the retained
increases (31.4%). **Verdict: the claim understates the cost by about half.** The figure most likely comes from the
cost as a share of **gross** pay (62.4% x 55% = 34.3%), mislabelled as pensionable emoluments (hypothesis, not
verified). Policy reading: the ad hoc retained increases, medical allowance and restoration together roughly double
the cost of the statutory formula. The new 22% DC contribution (10% employee + 12% employer) is less than half of the
DB cost, which is a fiscal saving bought with a much lower replacement rate (22-30% vs about 130%, R7).

## CP8 pre-registration (26 Oct 2026, before running)

KP valuation projection vs outturn. Method: rescale the valuation's projected pension stream (lump sums unchanged) by
(reported KP increases / the valuation's 8% a year) from FY22, using July increases of 10% (2021), 15% (2022),
17.5% (2023), 15% (2024), 7% (2025). Sources: 2021 notification (primary); 2022-2025 from budget reports (secondary;
2023 is 17% or 17.5%, 2024 is 15% or 17.5% in different reports). Pass: FY25 and FY26 within **+/-10%** of the
outturns (Rs160bn FY25 revised; Rs190bn FY26 budget). Sensitivity: 2024 = 17.5%.

## CP8-CP9 results and the remaining tasks (26 Oct 2026)

| Item | Result | Verdict |
|---|---|---|
| **CP8** KP projection with reported increases (registered above) | FY22 +2.6%; **FY25 +7.0%; FY26 +0.9%** (with the 2024 increase at 17.5%: +8.9%, +2.7%) | **PASS**: the valuation's 11-15% under-prediction is explained by its 8% indexation assumption |
| KP increases 2022-2026 | 15%, 17-17.5%, 15% (or 17.5%), 7%, 7%: budget and press reports; only the 2018 and 2021 notifications are held | FLAG: secondary sources, conflicting for 2023 and 2024 |
| SLIC (2001-05) table | SOA 404 (including web archive), SECP 403, PSoA site has no link | NOT OBTAINED: needs a direct request to PSoA; calibrated WPP stays |
| KP early-retirement experience | The valuation cites rates in an Annex III that is not in the published report; no public counts found | NOT OBTAINED: CP7 stays FAIL; the Punjab-based mixture (about 70%) remains a post-hoc explanation, not a test |
| **CP9** DC model (`dc.py`) identities | Zero returns and flat pay give 22% x 35 years; schedules transcribed; KP default within KP caps (5 tests) | PASS |
| CP9 federal vs KP default outcomes | Federal 25.9% / 23.3% / 25.9%; KP 32.0% / 35.7% / 28.8% of final basic pay (cautious / NBP record / equity stagnation). Default fund +1.1 to +10.2 pts; cash rule +1.6 to +1.7 pts | Deterministic: excludes market risk; 20-year payout is shorter than life expectancy |
| Consistency with R7 | Federal default 23-26% sits inside R7's 22-30% | PASS |

**Corrections made in this round:**
- Plan: the federal DC payout is "at least 20 years or until death, whichever is earlier" (S.R.O. 1728, rule 5(5)), not
  "over 20 years or to age 80". Fixed in the plan text and its weaknesses list.
- `docs/kp_vs_federal.md`, caught by checking the document against computed outputs before release: longevity effect
  +47% (not 60%); KP implied pay Rs17,500 a month (not 17,700); lifecycle gain +1 to +10 points (not +4 to +10);
  NBP-record cash-rule effect +1.6 (not +1.5).

## CP10-CP12 pre-registration (26 Oct 2026, written before any of these runs)

**CP10: why FY17 is Rs303.8bn when the revised estimate is Rs245bn** (`pensionfisc-08g`). Established before the run:
Rs245bn is Khawar's (2024) *revised estimate* for FY17, footnote 1 (made before year-end), not an outturn; the toolkit
uses the fiscal-operations actual ("Superannuation Allowances & Pension", Rs303,766mn). The cumulative quarterly
figures in the fiscal-operations PDFs give a fourth-quarter share of the year's spending of 26.2% (FY14), **21.5%
(FY16), 31.2% (FY17)**, 26.6% (FY18), 25.4% (FY19), 25.7% (FY20). Hypothesis H: the FY16 (+8.0%) and FY17 (-6.7%)
CP5 calibration errors are mostly a booking-timing shift between the two years. Test: replace the FY16 and FY17
actuals with timing-normalised values, Q4 = (Q1 to Q3) x s / (1 - s), where s = 0.2595 is the median Q4 share of the
other four years, and refit CP5 central unchanged. H is **supported** if both FY16 and FY17 calibration errors fall
within +/-3%. This is a post-hoc diagnostic: whatever the result, the CP5 verdict (FAIL) is not changed.

**CP11 (V4): the public federal benchmark, civil DBO Rs2.9tn at 30.06.2021** (SIR Consultants actuarial assessment,
2021, cited by Khawar 2024 p.5; the report itself is unpublished, so its basis, scope and census are unknown).
Method: no federal census is public, so the toolkit can only transfer KP's structure. Toolkit estimate = federal
civil pension cash bill for FY2020-21 (revised estimate Rs120bn, Budget in Brief 2021-22) x KP's ratio of total DBO
to benefits paid in the year to the valuation date (Rs3,023.5bn / Rs81.26bn). Pass: within **+/-25%** of Rs2.9tn
(wider than CP6's 15% because only a ratio is transferred). Disclosure: a rough hand calculation was made before this
band was written. Diagnostic (not pass/fail): the pensioner-only part, using KP's pensioner DBO per rupee of pension
in payment (Rs1,072.1bn / Rs51.12bn a year) and an assumed 80% of the federal cash bill being pension in payment
(KP's FY22 projection: lump sums 20.5% of cash).

**CP12: transition cost of the federal DC scheme** (employer contribution for staff appointed from 01.07.2024).
Assumptions, fixed before the run: workforce = actual strength by BPS on 01.07.2019 (Statistical Bulletin of Federal
Government Employees 2019-20, Table 17: 565,082 including civil armed forces, Railways and Post; latest public
count), held constant. Stationary careers: entry at the grade minimum, one increment a year to the maximum, career
length 33 years, other exits 1% a year, every exit replaced in the same grade. Employer contribution 12% of annual
basic pay; FY25 is the first year; the year's new hires count for half a year. Scales: BPS-2022 for FY25-FY26,
BPS-2026 for FY27; later years reported as a share of the basic pay bill (real terms). Sensitivities: career 28 / 38
years; other exits 0% / 2%; excluding Railways and Post (85,695 in 2019-20, Table 1). Registered check: the
modelled average monthly basic pay per DC member in FY25 is within **+/-25%** of KP's implied Rs17,500 (FY25
employer contributions Rs1.5bn / (59,433 members x 12% x 12); KP's figure is biased down because membership grew
during the year). Reported, not tested: implied intake rate against KP's observed 3.9% a year (59,433 members three
years after June 2022 / 504,779 actives; KP's count includes regularised staff).

## CP10-CP12 results (26 Oct 2026)

| Item | Result | Verdict |
|---|---|---|
| **CP10** Q4 share of the year (computed) | FY14 26.2%, **FY16 21.5%, FY17 31.2%**, FY18 26.6%, FY19 25.4%, FY20 25.7%; median of the other four 25.97% (the registration's 0.2595 was hand-rounded; the code uses the exact median) | |
| CP10 timing-normalised actuals | FY16 Rs236.1bn (+13.5bn), FY17 Rs282.2bn (-21.6bn) | |
| **CP10** CP5 calibration errors, FY16 / FY17 | +8.0% / -6.7% before; **+1.2% / -0.1%** after | **H SUPPORTED** |
| CP10 test window after refit (post hoc) | +3.9, -1.6, -1.2, +3.9, +4.1%; max 4.1%, cumulative +1.96% | CP5 stays **FAIL** as registered; the refit only shows how fragile the 0.3pp miss was |
| **CP11 (V4)** KP ratio transfer | Rs120bn x 37.21 = **Rs4,465bn vs Rs2,900bn, +54%** | **FAIL** |
| CP11 diagnostic: pensioners alone | Rs2,013bn, leaving Rs887bn of the 2.9tn for actives: 0.44x the pensioner part against KP's 1.82x | |
| CP11 post hoc triangulation | Actives on KP's liability per rupee of pay x federal basic pay bill (Rs156bn, BPS-2017, 2019 headcount) = Rs2,146bn; with pensioners **Rs4,159bn** | Agrees with the ratio method within 8% (7.4%) |
| **CP12** FY25 average DC member basic pay | Rs18,570 a month vs KP implied Rs17,527 (+6.0%) | **PASS** |
| CP12 implied intake rate | 3.54% a year vs KP's observed 3.9% (KP's count includes regularised staff) | Consistent |
| CP12 employer contributions (central) | FY25 Rs0.27bn; FY26 Rs0.83bn; **FY27 Rs1.70bn** (0.6% of the FY27 civil DB pension budget of Rs272.5bn) | |
| CP12 contribution as % of the basic pay bill | FY27 0.61%, FY30 1.42%, FY35 2.98%, FY45 6.70%, FY57 11.88% (central). Sensitivities: FY27 Rs1.44bn-1.95bn; FY45 5.7%-8.2% | |

Conclusions:

1. **FY17 (`08g`).** Rs245bn is a revised estimate made before year-end, not an outturn. The FY17 actual is real
   and lasted: FY18 (Rs333.7bn) is the FY17 actual plus the 10% increase. About Rs13.5bn of payments due in FY16
   appear to have been booked in FY17, and correcting for that removes both calibration errors. About Rs8bn of the
   FY17 excess is left after the timing shift; arrears are the likely cause, but this is not verified.
2. **The federal liability (`7m1`).** On KP's valuation basis and structure, the federal civil scheme's DBO at
   30.06.2021 would be about **Rs4.2-4.5tn**, not Rs2.9tn. Two independent transfers (the cash-bill ratio, and
   pensioners plus a pay-bill-scaled active liability) agree within 8%. SIR's figure can be reconciled only if its
   basis is weaker (for example, a higher discount rate relative to indexation), its scope is narrower, or the
   federal actives are much older than KP's. The report and its basis are unpublished, so the cause cannot be
   identified. Khawar's own footnote says present liabilities "would be much higher". **Reading:** treat Rs2.9tn as
   a lower bound until the SIR basis is known. Scope: the federal civil pension budget line includes civil armed
   forces pensioners (confirmed by the user; primary citation still to be added). The workforce bulletin also counts
   civil armed forces, so both sides of the transfer have the same scope.
   Khawar (p.5) also reports the same study's DC-equivalent cost: a contribution of **70% of pensionable
   emoluments** would be needed for new employees. That is a second public benchmark for CP7: the toolkit gives 50.2%
   (central) and 82.5% (retirement after 25 years) on KP's basis, and the KP actuary 62.4%.
3. **The federal transition cost (CP12) is small in cash for a decade, then builds up.** Employer contributions are
   about Rs1.7bn in FY27 (range Rs1.4-2.0bn), against Rs272.5bn for civil DB pensions. In real terms they reach about
   3% of the basic pay bill by FY35, 6.7% by FY45 and the full 12% around FY57. At FY27 pay that is about Rs8bn,
   Rs19bn and Rs33bn a year. The DB bill does not fall until the first DC cohort would have retired (about FY57), so
   these amounts are pure additions for about 30 years.
4. **The trade.** The DC members' pay that the 12% covers would, under DB, accrue a normal cost of 50-62% of
   pensionable pay (CP7 and the KP actuary). By FY45 that is roughly Rs78bn a year of DB accrual avoided (at the lower 50.2%) against
   Rs19bn of contributions (at FY27 pay, on KP's basis; CP7 is still FAIL, so this is illustrative). The cash cost is
   paid now; the saving shows up as liability that never builds up.
5. **Budget line not explained.** The FY27 budget has a new "Pension Fund" grant of Rs70bn (Budget in Brief 2026-27,
   grants to others) and a Rs10bn Federal Pension Fund line. CP12 puts the civilian DC contribution at about Rs2bn,
   so the Rs70bn is not that, unless it includes accrued FY25-FY26 contributions (Rs1.1bn), the armed forces (date
   not yet notified) or capitalisation of a fund. Its purpose is not stated in the documents held.
   Follow-up (26 Oct 2026): the Rs70bn sits in the "Grants to Others" list (Budget in Brief 2026-27 pp.26-27), among
   lump-sum provisions such as "National Economic Initiatives" (Rs361bn) and "Privatization Contingency" (Rs73bn),
   and next to "ADB Pension DLI based grant (Pension)" (Rs15mn). It is separate from the "Federal Pension Fund" line
   under the pension head: Rs10bn (FY25 budget and revised), Rs4.3bn (FY26), Rs10bn (FY27). The press reports that
   FY24's first Rs10bn fund allocation was cut by Rs5bn during the year. The Annual Budget Statement shows only the
   pension function total (Rs1,169bn). No public explanation of the Rs70bn was found (Business Recorder and Finance
   Division pages returned 403; press searches found nothing). Timing: ADB's planned US$500mn results-based pension
   programme is reported to run from November 2026. Reading: a provision whose purpose has not been disclosed, not
   evidence of a funded reserve. The "Details of Demands for Grants" for FY27 would name the administering division
   and object code.
6. Limits of CP12: the 2019 headcount is held flat; hires take the stock's grade mix; increments are annual and
   promotion is ignored; contributions may sit in departmental pay budgets rather than the pension line; and the
   rules pay arrears without automatic enforcement, so cash may lag accrual.

**Source check, 26 Oct 2026 (after CP12):**
- O.M. No.F.1(2)IMP/2026-0004 of 04.08.2026 (`circular_04082026.pdf`; held since 25 Oct but not used until now)
  clarifies that Ad-hoc Relief Allowance-2023 (35% / 30%) and Ad-hoc Relief Allowance-2024 (25% / 20%) stay outside
  BPS-2026. Both are frozen, and new entrants receive them at those rates on the BPS-2022 minimum, notionally, from
  01.07.2026.
- BPS-2026 itself merges only the 2022 and 2025 allowances (O.M. of 21.07.2026, para 2).
- Consequence for CP12: none. DC contributions are on basic pay, so these allowances are outside the base, as
  modelled.
- Consequence for the DB side: the BPS-2026 merger raises pensionable pay for retirements from FY27. The cohort engine
  (`jer`) must take BPS-2026 for FY27 retirees and must not treat the frozen ad hoc reliefs as pensionable.

## Phase 1: CP13 pre-registration, cohort engine (26 Oct 2026, written before the run)

Model (`cohort_engine.py`): bill = a x old stock + k x cohorts FY02-FY26, fitted by least squares on FY16-FY20,
tested on FY22-FY26, the same windows as CP5. Each cohort is now split by retirement type and run off on life
tables, with widows, lump sums, restoration and the medical allowance. Only a and k are fitted.

**Pass bands (unchanged from CP3/CP5):** every test year within +/-5%, cumulative test error within +/-2%. Verdicts
are given separately for each early-retirement share and mortality basis. FY16 and FY17 actuals are the
timing-normalised values from CP10. This was registered here before the run, unlike CP10, where it was post hoc.

**Assumptions** (fixed before the run; A = assumption, D = data, R = rule from a primary source):

| # | Item | Value | Basis |
|---|---|---|---|
| A1 | **Early-retirement share** of each cohort | **10%, 15%, 20%, 25%** (one run each) | No federal figure found in public data (World Bank 2019 and 2020, SBP 2020, Khawar 2024, web search on 26 Oct 2026). The only public figure is **Punjab, January 2019: more than 60% of new retirees under 60, and 67% for BPS-16 and below** (SBP First Quarterly Report 2020-21, Special Section, citing the Punjab Pension Fund). It is provincial, so it is run only as a labelled extra sensitivity (60%), not as a verdict case |
| A2 | Early retiree | Age 55, 25 years' qualifying service (the minimum for voluntary retirement), pay at BPS-16 stage 25 | Assumption; the rules allow it at any age after 25 years |
| A3 | Superannuation retiree | Age 60, 30 years' service, pay at the BPS-16 maximum | As CP5 |
| R4 | Gross pension | 7/300 a year to 30 years (70%) | LPR 1977 rule 4(b) (scheme file) |
| R5 | Voluntary-retirement reduction | 3% a year before 60, capped at 20%, for retirements from 10.09.2024 (15% at 55) | O.M. -264 |
| R6 | Commutation | 35%; factor at age next birthday (60 on superannuation, 56 for an early retiree at 55) | 2001 table |
| A7 | Restoration | After round(commutation factor) years: 12 at 60, 15 at 56; only from FY16 | O.M. 07.07.2015; the period rule is an assumption extended from the age-60 case |
| D8 | Retained increases and medical allowance | As CP5 (`cohort_entry`; medical allowance 25% of net pension, frozen, x1.25 from 2015) | SBP Table A1 + O.M.s |
| D9 | Indexation | Fiscal-year average of the granted-increase path (baseline method from 2025) | O.M.s |
| D10 | **Mortality, central** | WPP 2024 Pakistan 2025 single-age table, qx scaled by a common factor (1.0123) at all ages and for both sexes to the **latest official life expectancy at birth, 67.8 years (Economic Survey of Pakistan 2025-26)**, with births weighted 1.05 males per female. Result: e0 65.4 (men) / 70.3 (women); e60 16.1 / 18.5 | User instruction; Economic Survey via press (pkrevenue.com, APP) |
| A11 | Mortality, sensitivity | KP valuation pensioner basis: e60 23 (men), 26 (women) | CP6 |
| A12 | One mortality table for all years | No improvement over FY02-FY26 | Assumption |
| A13 | Members are men; wives 3 years younger; 80% married | As CP6/CP7 | Assumption |
| R14 | Family pension | 50% before 01.07.2010, 75% from then, of the member's pension being drawn; to the widow for life | O.M. 05.07.2010 |
| A15 | Family pension beyond the widow (children, daughters) | Ignored | Understates; the 10-year limit (O.M. 2024-300) applies only after the spouse |
| A16 | Family pension includes the medical allowance and restored portion in the same proportion | Assumption | |
| A17 | Lump sum in the cash bill | Yes, in the year of retirement | The fiscal-operations pension line includes commutation |
| A18 | Old stock (retired before FY02) | Indexed; all members aged 75 in FY16 (no widows at the base), run off on the same tables with widows added as members die | Assumption; the age is not identifiable |
| A19 | Cohort size | Constant (growth 0), BPS-16 equivalents; retirements spread through the year (half in the first year) | As CP5 |
| A20 | Minimum pension, 24-month average base | Ignored: BPS-16 is above the minimum; at the scale maximum the 24-month average equals final pay without a scale revision in the window (none in FY25-FY26) | |
| A21 | Scope | The whole federal line (civil + military + civil armed forces) modelled as BPS-16-equivalent civilians, as in CP5 | Known limitation: soldiers retire much younger |

## CP13 results (26 Oct 2026)

Mortality after calibration: e0 65.40 (men) / 70.31 (women), both sexes 67.80; e60 16.08 / 18.51.

| Mortality | Early share | Test errors FY22-FY26 | Max | Cumulative | Band verdict | Fitted old stock, FY16 |
|---|---|---|---|---|---|---|
| Population, e0 67.8 | 10% | +0.5, +0.2, -2.5, -0.3, -1.4 | 2.5% | -0.85% | PASS | **-Rs48.1bn (-20%)** |
| | 15% | +0.6, +0.3, -2.5, -0.3, -1.5 | 2.5% | -0.83% | PASS | -Rs47.4bn |
| | 20% | +0.6, +0.4, -2.4, -0.4, -1.5 | 2.4% | -0.82% | PASS | -Rs46.7bn |
| | 25% | +0.6, +0.5, -2.3, -0.4, -1.5 | 2.3% | -0.80% | PASS | -Rs46.0bn |
| | 60% (Punjab, no verdict) | +0.9, +1.0, -1.8, -0.7, -1.8 | 1.8% | -0.68% | | -Rs40.5bn |
| KP pensioner basis | 10%-25% | max 1.7-1.9% | | +0.83% to +0.88% | PASS (all four) | -Rs29.5bn to -28.9bn (-12% to -13%) |
| | 60% (Punjab, no verdict) | max 1.4% | | +0.68% | | -Rs27.1bn |

**Verdict: PASS on the registered bands in all eight cases, but NOT accepted as validated.** Every free fit puts the
pre-FY02 old stock below zero, which is physically impossible. A positivity condition should have been registered and
was not; this is recorded here, and CP13b (below) adds it.

**CP13d diagnostics (post hoc, early share 15%, population mortality):**

| Run | Result |
|---|---|
| Growth FY16 to FY26 | bill x4.24; modelled cohorts x3.76 (constant retirements); old stock x1.32. The fit can only reach x4.24 by making the old stock negative |
| Old stock fixed at 15% / 25% / 35% of FY16 (bracketing KP's 2020 age profile) | cumulative test error -11.8% / -14.9% / -18.1%: **FAIL** |
| Lump sums excluded | free-fit old stock +Rs3.4bn (1%), cumulative -0.79%; with the old stock fixed at 15%: -5.7%. Lump sums grow with gross pay only (no retained increases), which slows the cohort component |
| Retirements growing 2% / 4% / 6% a year | free-fit old stock -4% / +10% / +22% of FY16; with the old stock fixed at 25%, cumulative -9.4% / -3.2% / +3.9% |

Conclusions:

1. **The bill alone cannot identify the old stock, the growth in retirements and the early-retirement share
   together.** The early-retirement share barely moves the back-cast (cumulative -0.85% to -0.80% across 10% to 25%):
   the fitted cohort size absorbs it (39,400 to 40,700 BPS-16-equivalent retirements a year). It matters for cost per
   head and for projections after the 2024 reduction, not for fitting the past.
2. A plausible old stock (20-25% of the FY16 bill) needs the number of new retirements to grow about **5% a year**
   over FY02-FY26. That is consistent with the federal workforce expanding (the bulletin's actual strength rose from
   449,964 in 2010-11 to 565,082 in 2019-20) and with the military share of the bill, but it is not verified.
3. Mortality matters more than the early-retirement share. The pensioner basis (e60 23) gives a smaller negative old
   stock and the opposite sign of cumulative error to population mortality (e60 16.1).
4. The binding data gap is unchanged and now sharper: **annual counts of new federal retirements (and of pensioners)
   by type** (`pensionfisc-1x2`). With them, the old stock and growth are fixed by data and the early-retirement
   share becomes testable.

**CP13b pre-registration (for the next run, not yet run):** the same model with (i) a positivity constraint on both
coefficients, and (ii) retirement growth set from public workforce data before the run: the bulletin's
2010-11 to 2019-20 growth (2.6% a year, including the 2016-17 coverage change) as central, with 0% and 5% as
sensitivities. Bands unchanged. Pass requires the band test and an old stock between 10% and 40% of the FY16 bill.

## CP13b results (26 Oct 2026, as registered above)

24 runs: mortality basis (2) x retirement growth (2.56% bulletin central, 0%, 5%) x early share (10% to 25%).
**All 24 FAIL.** The early share again changes little (at most 0.3pp of cumulative error within any row).

| Mortality | Retirement growth | Old stock, % of FY16 | Test max | Cumulative | Fails on |
|---|---|---|---|---|---|
| Population e0 67.8 | **2.56% (central)** | 0-1% | 2.2-2.4% | +1.47% to +1.52% | old-stock range only (bands pass) |
| | 0% | 0% | 9.0-9.2% | -6.9% to -7.2% | bands and range |
| | 5% | 16-17% | 5.3-5.7% | about +4.1% | bands |
| KP pensioner basis | 2.56% | 9% | 4.5-4.9% | +3.2% to +3.3% | cumulative band; range just below 10% |
| | 0% | 0% | 4.0-4.2% | -2.14% to -2.15% | cumulative (by 0.15pp) and range |
| | 5% | 24-25% | 8.1-8.6% | about +5.8% | bands |

Conclusions:

1. No case reproduces the outturns **and** keeps a plausible old stock. Fit and plausibility pull in opposite
   directions: the growth that a 15-25% old stock needs makes FY25-FY26 too high by 5-9%.
2. The central case (bulletin growth, population mortality) fits within the bands with an old stock of about zero.
   Read literally, everyone retired before FY02 has gone; that is not credible for a scheme that pays widows for life.
3. Most likely explanations, none of them tested: (i) the whole-bill scope, since about 70% is military, with much
   earlier retirement and longer durations (A21); (ii) a slowdown in new retirements or lump sums after the 2024-25
   reforms, which shows up only in the last two test years; (iii) the money-weighting of the BPS-16 representative.
4. **Phase 1 status:** the engine is built and tested (92 tests). It is **not validated** against outturns, and the
   back-cast cannot validate it until counts of retirements and pensioners exist (`pensionfisc-1x2`), or until the
   civil line is modelled on its own (needs civil actuals, `pensionfisc-3nz`). Projections from it must carry this
   caveat.

## Phase 1 audit (26 Oct 2026, after CP13/CP13b)

The registrations above are left as written; corrections are recorded here.

| # | Finding | Severity | Action |
|---|---|---|---|
| F1 | **The 2.56% "bulletin growth" is entirely the 25.5% coverage jump in 2016-17.** Either side of it, actual strength was flat: +0.20% a year (2010-11 to 2015-16) and -0.32% (2016-17 to 2019-20). CP13b's central case therefore had no basis. CP13 conclusion 2 ("consistent with the federal workforce expanding, 449,964 to 565,082") is **withdrawn**. Workforce growth is also a weak proxy for retirements, which follow hiring 25-35 years earlier | High (claim and design) | Corrected here. The 0% runs are the workforce-based case; they fail by -6.9% to -7.2% (population mortality) and -2.14% to -2.15% (pensioner basis) |
| F2 | **Series break inside the back-cast window.** Fiscal Operations label the line "Superannuation Allowances & Pension" to FY20 and "Pension" from FY21. CP3, CP5 and CP13 calibrate on FY16-FY20 and test on FY22-FY26, so every fit spans the change. FY21 was excluded, but the break was not tested. The size is unknown: actual-to-revised ratios are noisy on both sides (FY18 1.00, FY19 1.15, FY20 0.97; FY22 1.00, FY23 1.09, FY24 0.98) | High (affects all back-casts) | Added to explanations. Needs FY20 on the new basis or FY21 on the old one (`pensionfisc-3nz`) |
| F3 | Life expectancy 67.8 is for **2024** (Economic Survey 2025-26, Table 11.1, checked in the primary PDF), not 2025. The 2025 table had been calibrated to it, and the source was cited via press | Low | Fixed: WPP 2024 table for 2024, factor 1.0032 (was 1.0123); e0 65.43 / 70.29, e60 16.14 / 18.55. Rerun: **all 32 verdicts unchanged**; cumulative errors move by at most 0.05pp, the old stock by at most Rs0.2bn. The CP13/CP13b tables above show the first run |
| F4 | `EngineAssumptions.medical_allowance_rate` was never used: the rate comes from the nested `CohortAssumptions`. Changing it would have done nothing | Medium (silent) | Field removed |
| F5 | A6 is inconsistent. The table note says age 60 is used on superannuation (completed age), but A6 uses the next birthday (56) for retirement at 55. By the same convention 55 applies (factor 15.15, not 14.56: lump sum +4%, restoration after 15 years either way) | Low | Recorded as uncertain |
| F6 | A14/A16 checked against the Compendium. Family pension is "75% of Gross or Net Pension, as the case may be" from 01.07.2010, and existing widows get the higher rate from that date without arrears (S.No.91-93): **confirms** using the rate in force each year. Periodic increases on the restored commuted portion are admissible to family pensioners (S.No.8, 2013 letter): consistent with the engine. Whether the family pension includes the medical allowance is **not confirmed** (A16 stays an assumption) | Info | |
| F7 | A17 (lump sums inside the pension line) is supported only by Khawar 2024 p.5 ("commutations claim the lion's share in each year's pension expense"), not by object codes | Medium | Recorded as secondary-sourced |
| F8 | The KP pensioner basis is scaled from age 60, so early retirees aged 55-59 run on unscaled population rates under that basis | Low | Recorded |
| F9 | Claims rechecked against output: "early share changes cumulative error by at most 0.3pp within a row" (largest 0.28pp); "plausible structures overshoot FY25-FY26 by 5-9%" (5.1-8.6%); "central case within the bands" (max 2.4%, cumulative +1.5%); "about 70% military" (Rs742bn of Rs1,055bn, FY26). All hold | Info | |
| F10 | The CP13d lump-sum explanation is reworded: lump sums are a flow tied to each year's retirements, so with constant retirements they grow only with pay scales, while pensions accumulate as a stock. That is why excluding them raises cohort growth (x3.76 to x4.23) | Info | |

**Revised Phase 1 conclusion.** The engine is built and tested but not validated. With retirements held flat, which is the
only workforce-based case after F1, the fit fails by 2-7%, and any plausible old stock makes it worse. Back-casts on
the federal line also span an untested series break (F2). Neither the early-retirement share nor the growth of
retirements can be identified from the bill. **Counts of new retirements and pensioners remain the binding
requirement**, followed by a consistent spending series across FY20-FY21.

## Phase 2: CP15-CP16 pre-registration, valuing active staff (26 Oct 2026, written before any code or run)

**Method (projected unit credit, the IPSAS-39 method that the KP valuation reports under).** For an active member of
age x, service s and annual pensionable pay P, retiring at age R after n = R - x years with total service S = s + n:
liability = P (1+g)^(n-1) x V(R, S) x (s / S) x v^n x survival(x, n). V is the value at retirement, per unit of final
annual pay, of the same benefit package as CP7: commutation lump sum, net pension with retained uplift, medical
allowance, restoration and 75% reversion to a wife. V is computed by the same code as CP7, refactored so that both
use one function; CP7's figures must be unchanged after the refactor.

**CP15 (method test on KP).** Target: KP Table 2, "actives, retirement" **Rs1,555.493bn** at 30.06.2020. Death-in-service
(Rs236.7bn) and invalidity (Rs159.2bn) benefits are not modelled, so the comparison is with the retirement component
only. Pass: within **+/-15%** (the CP6 band). Verdict for each early-retirement case below.

**CP16 (federal transfer, a projection with no target).** The CP15 method on federal grades at 30.06.2021, for
comparison with CP11 (Rs2,146bn post hoc triangulation for actives). No pass band: there is no public federal
figure for actives.

| # | Item | Value | Basis |
|---|---|---|---|
| B1 | KP joint age x service distribution | Built by iterative proportional fitting from the two published marginals (10 age groups, 9 service groups), seeded uniformly over feasible cells (service at most age - 18) | Assumption: the joint distribution is not published |
| B2 | Representative points | Group mid-points; "60+" = 60; service "40-44" = 42 | |
| B3 | Pay by age and service | Central: every cell at the census average (Rs23,438 a month). Sensitivity: pay rising 2.5% a year of service (about one increment), rescaled to the same pay bill | Assumption: pay by age is not published |
| B4 | Basis | KP valuation: discount 10%, pay growth 9%, pension increase 8%, medical allowance increase 5%, retained uplift 85.2%, medical allowance 31.25% of net pension, 80% married, wife 3 years younger, reversion 75%, commutation 35% | Annex II, as CP7 |
| B5 | Mortality | KP valuation tables (WPP 2020 scaled from 60 to e60 23 / 26); unscaled WPP 2020 below 60 (in service) | As CP6/CP7 |
| B6 | Retirement | At 60. Early retirement: **0% (central, as CP7), 10%, 15%, 20%, 25%** of members with under 25 years' service retire when they reach 25 years (if before 60), with no reduction (KP had none in 2020). Members already past 25 years' service retire at 60 | User rule: no public federal or KP rate (Phase 1 search) |
| B7 | Commutation factor | 2001 table at the retirement age (age 60 -> 12.3719); restoration after round(factor) years | Rule and the Phase 1 A7 convention |
| B8 | In-service exits other than death | None (no withdrawal) | Assumption: overstates slightly |
| B9 | Federal grades (CP16) | 2019-20 bulletin headcount by BPS (565,082, including civil armed forces, Railways and Post); a variant excludes Railways and Post (85,695) | Public; scope caveat |
| B10 | Federal pay (CP16) | Each grade's pay at the same position within its scale as KP's census average within the BPS-2017 scale (KP's 2020 pay was on BPS-2017); BPS-2017 scales in force at 30.06.2021 | Assumption |
| B11 | Federal age x service (CP16) | KP's joint distribution (B1), the same for every grade | Assumption: the strongest one in CP16 |

## CP15-CP16 results and Phase 2 audit (26 Oct 2026)

**Clarification of B1, made before the first run and needed for it:** with mid-points, the "0-19" age group (mid 17)
has no feasible cell under "service at most age - 18". Feasibility is therefore tested on group bounds: a cell is
feasible if the service group's lower bound is at most the age group's upper bound minus 18. The KP marginals differ
by one person (504,780 vs 504,779); the service marginal is rescaled to the age total. The rebuilt census gives mean
age 39.0 (published 39) and mean service 13.1 (published 13.5; the gap comes from using mid-points).

**CP15, KP actives' retirement liability vs Rs1,555.5bn (band +/-15%):**

| Attribution | Pay by service | Early 0% | 10% | 15% | 20% | 25% |
|---|---|---|---|---|---|---|
| **s/S (as registered)** | flat (central) | **-45.1% FAIL** | -42.4% | -41.0% | -39.7% | -38.4% |
| s/S (as registered) | +2.5% a year | -33.2% | -30.4% | -29.0% | -27.6% | -26.2% (all FAIL) |
| IPSAS-39 formula (correction) | flat | -33.1% | -31.0% | -30.0% | -29.0% | -27.9% (all FAIL) |
| IPSAS-39 formula (correction) | +2.5% a year | -18.2% FAIL | -16.0% FAIL | **-14.9% PASS** | -13.8% PASS | -12.8% PASS |

**Verdict: the registered method FAILS (central -45%).** The registered attribution (s/S) is a method error. IPSAS 39
attributes benefit under the plan's formula, and 7/300 stops accruing at 30 years, so the earned share is
min(s, 30) / min(S, 30). Corrected, the test passes only in combination with two favourable assumptions (pay rising
with service, early retirement of 15% or more), and only at the edge of the band. It is **not** a clean validation:
three choices (attribution, pay profile, early share) were combined after seeing the registered result.

**Diagnostics (post hoc):**
- Halving in-service mortality below 60 (population rates are likely too high for employees) adds +8.0%.
- **The shortfall matches CP7's.** The actuary's normal cost is 1.244x the model's (62.4% / 50.2%). The same factor
  applied to the corrected, rising-pay, no-early-retirement case gives Rs1,583bn, +1.8% on the target. The
  likelier common cause is therefore the value of benefits per rupee of pay (mortality table, decrements, salary
  scale), not the rebuilt census. Consistent, not proven.

**CP16, federal actives' retirement liability at 30.06.2021** (565,082 members, basic pay bill Rs135bn a year on
BPS-2017; no target):

| Attribution | Pay by service | Early 0% | 10% | 15% | 20% | 25% |
|---|---|---|---|---|---|---|
| s/S (as registered) | flat | Rs811bn | 850 | 870 | 890 | 910 |
| s/S (as registered) | +2.5% | Rs985bn | 1,027 | 1,048 | 1,068 | 1,089 |
| IPSAS-39 formula | flat | Rs987bn | 1,018 | 1,033 | 1,049 | 1,064 |
| IPSAS-39 formula | +2.5% | Rs1,208bn | 1,240 | 1,256 | 1,272 | 1,288 |

Excluding Railways and Post multiplies each figure by 0.848.

**Phase 2 audit findings:**

| # | Finding | Severity |
|---|---|---|
| G1 | The registered attribution was wrong (above). Kept as the registered result; the correction is labelled | High (method) |
| G2 | **CP16 is a scaling exercise.** Liability per rupee of annual pay is 9.30 (federal, corrected, +2.5%, early 15%) against 9.32 for the KP model. With KP's age and service mix (B11), the federal result is KP's ratio times the federal pay bill, and only the grade mix differs. It carries CP15's shortfall in full and adds no independent federal evidence | High (interpretation) |
| G3 | Two federal pay bills disagree. CP16 gives Rs135bn (KP's position within each scale); the CP12 stationary-career model gives Rs156bn at FY21 scales. Same headcount, different within-scale assumptions: a spread of about 15% that passes straight into any liability estimate | Medium |
| G4 | Death-in-service and invalidity benefits are not modelled. In KP they add 25.5% to the retirement component (Rs395.9bn on Rs1,555.5bn) | Medium (scope) |
| G5 | No withdrawals (B8): overstates, against population mortality in service, which understates (+8% if halved). The net direction is unknown | Low |
| G6 | Early retirement without the 2024 reduction is the KP 2020 rule. For federal members after 10.09.2024 the reduction applies, so CP16's early cases overstate slightly for a 2021 date (the rule did not exist then: correct for that date) | Info |
| G7 | Refactor check: CP7's 14 output lines are identical before and after moving the benefit value into `retirement_benefits` | Pass |

**Reading for the federal case.** On KP's basis, scaled to the actuary's benefit valuation (the CP7 factor), federal
actives' retirement liability is roughly Rs1.5tn at 30.06.2021, or about Rs1.9tn including death and invalidity at
KP's ratio. Both figures inherit G2 and G3. The federal figure cannot be independent without federal ages and service
by grade.


## Site models: options, projection, split (written 8 Dec 2026, AFTER the results; not pre-registered)

Scope: `options.py` (one-retiree costing), `projection.py` (financing view), `split_projection.py` (military / civil), exported by
`site_export.py`. These were built after the CP1-CP16 checkpoints and were audited afterwards by independent reviewers; this
section records that audit honestly, including that no criterion was fixed before the runs.

**Reproduced independently** (from the CSVs, without importing these modules; matches to machine precision): default one-retiree
cost Rs13,104,057 (35% commuted, 24-month average, two-year CPI rule, 7% CPI, additive, 10% discount); 36-month averaging -1.609%;
25% vs 35% commuted -0.593% on verified rules and +2.936% with the unverified items; FY27/FY37/FY47 share of net revenue
9.9625 / 7.4855 / 4.8097%; real-value index 0.5758 in FY47; split FY47 4.7793%. A three-yearly baseline review (reviews counted from FY2025, so the first reset follows the FY2028 increase; the restored
portion keeps its own baseline; unverified amounts fold in with the rest) gives Rs15.51m (+18.35%), FY47 share 7.65%,
real-value index 0.921. An earlier version of this option (reviews counted from FY2027, restoration on the pension baseline)
was corrected after an independent review found both slips. These values are pinned in `tests/test_options.py` and `tests/test_projection.py`.

**Rules taken from primary circulars:** the 7% increase of 1 July 2026 applies to retirements on or after that date (O.M.
4(1)/REG.6/2026 para 2); only the 2022 and 2025 increases are named as retained (para 3); 24-month averaging (O.M. -401);
baseline method and its three-yearly review (O.M. 9(3)R-6/2024-403 paras a-d).

**Known limitations (disclosed on the page where they bear on a result):**
1. The default assumes no baseline review for the whole horizon; the review option shows the cost of the alternative.
2. The 25% vs 35% commutation sign is fragile on verified rules (within about 2% either way across the page's options).
3. Retained increases other than 2022, 2025, 2026 and the medical allowance are "unverified" and costed separately; for retirees
   from 2025 the code adds them rather than compounding, which the 04.03.2025 O.M. ("existing practice") may contradict.
4. Restoration of the commuted portion is assumed to receive the same later increases as the pension; the legal basis is
   ambiguous (range -3.1% / +1.1% of the headline).
5. FY27 CPI is the chosen long-run value in the indexation path but the IMF figure in the GDP path; year-to-date CPI is higher.
6. One residual stock growth (3.5%, calibrated FY20-26 and unstable across windows) is applied to the whole line; the
   military / civil split calibrates to 3.14% / 4.34% but the difference lies inside the noise of the budgeted shares.
7. The financing view divides each year's headline increase by one existing cohort's level and ignores new retirees' baselines.
