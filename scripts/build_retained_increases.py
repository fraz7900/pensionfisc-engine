"""Build data/pakistan/retained_increases.csv: which past pension increases a new retiree receives, by retirement FY.

Retirement FY97-FY20: SBP (2020) Annexure II Table A1, checked against the increase O.M.s in the
Compendium of Pension Rules and Orders 2018. FY21 onward: the 2021-2026 increase O.M.s (sources per row).

Usage: python scripts/build_retained_increases.py
"""
from __future__ import annotations

import csv
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "src" / "pensionfisc" / "data" / "pakistan"
A1_SOURCE = "SBP First Quarterly Report 2020-21, Special Section, Annexure II Table A1"
# A1 column (fiscal year of the increase) -> effective date (Compendium Chapter XI statement of increases)
EFFECTIVE = {"FY97": "1997-03-01", "FY00": "1999-07-01", "FY02": "2001-12-01", "FY04": "2003-07-01",
             "FY05": "2004-07-01", "FY06": "2005-07-01", "FY07": "2006-07-01", "FY08": "2007-07-01",
             "FY09": "2008-07-01", "FY10": "2009-07-01", "FY11": "2010-07-01", "FY12": "2011-07-01",
             "FY13": "2012-07-01", "FY14": "2013-07-01", "FY15": "2014-07-01", "FY16": "2015-07-01",
             "FY17": "2016-07-01", "FY18": "2017-07-01", "FY19": "2018-07-01", "FY20": "2019-07-01"}
LAST_A1_ROW = 2020
UNVERIFIED_FY27 = ("2026 O.M. 4(1)/REG.6/2026 para 3 names only the 2022 and 2025 increases for retirements from "
                   "01.07.2026; retention for FY27+ retirees unverified")
# Increases whose eligibility window for new retirees runs past FY20, from the O.M.s.
EXTENSIONS = {  # increase column -> (last retirement FY or None, source, note)
    "FY12": (None, "O.M. 4(1)-Reg.6/2021 dated 08.07.2021 para 2; not ceased by O.M. 4(1)-Reg.6/2022-486", UNVERIFIED_FY27),
    "FY16": (None, "O.M. 4(1)-Reg.6/2021 dated 08.07.2021 para 2; not ceased by O.M. 4(1)-Reg.6/2022-486", UNVERIFIED_FY27),
    "FY17": (2022, "ceased for retirements on/after 01.07.2022: O.M. 4(1)-Reg.6/2022-486 para 2", ""),
    "FY18": (2022, "ceased for retirements on/after 01.07.2022: O.M. 4(1)-Reg.6/2022-486 para 2", ""),
    "FY19": (2022, "ceased for retirements on/after 01.07.2022: O.M. 4(1)-Reg.6/2022-486 para 2", ""),
    "FY20": (2022, "ceased for retirements on/after 01.07.2022: O.M. 4(1)-Reg.6/2022-486 para 2", ""),
}
# Where the primary O.M. contradicts Table A1, the O.M. wins: column -> (last retirement FY, source).
PRIMARY_OVERRIDES = {
    "FY11": (2017, "O.M. F.4(1)-Reg.6/2016-870 dated 01.07.2016 para 3 keeps the 2010 increase for retirements from "
                   "01.07.2016; O.M. F.4(1)-Reg.6/2017-831 dated 03.07.2017 discontinues it from 01.07.2017 "
                   "(Table A1 ends it one year early)"),
}
NEW_INCREASES = [  # effective, percent, first FY, last FY, source, note
    ("2021-07-01", 10.0, 2022, 2022, "O.M. 4(1)-Reg.6/2021-486 dated 08.07.2021 para 3; ceased by O.M. 4(1)-Reg.6/2022-486", ""),
    ("2022-07-01", 15.0, 2023, None, "O.M. 4(1)-Reg.6/2022-486 dated 01.07.2022 para 1; kept by O.M. 4(1)/REG.6/2026 para 3", ""),
    ("2023-07-01", 17.5, 2024, None, "O.M. F.4(1)-Reg.6/2023 dated 05.07.2023 para 2", UNVERIFIED_FY27),
    ("2024-07-01", 15.0, 2025, None, "O.M. F.4(1)-Reg.6/2023 dated 10.07.2024 para 2", UNVERIFIED_FY27),
    ("2025-07-01", 7.0, 2026, None, "O.M. 4(1)REG.6/2025 dated 07.07.2025 para 2; kept by O.M. 4(1)/REG.6/2026 para 3", ""),
    ("2026-07-01", 7.0, 2027, None, "O.M. 4(1)/REG.6/2026 dated 29.07.2026 para 2", ""),
]


def fy(label: str) -> int:
    yy = int(label[2:])
    return 1900 + yy if yy >= 90 else 2000 + yy


def a1_windows() -> list[dict]:
    with (DATA / "sbp2020_tableA1_increases_by_retirement_year.csv").open(newline="") as handle:
        cells = list(csv.DictReader(handle))
    # A1 also shows increases received later as a pensioner (columns after the retirement year, where older
    # cohorts sometimes got higher rates). Retention at retirement uses only columns up to the retirement year.
    at_retirement = [c for c in cells if fy(c["increase_fy"]) <= fy(c["retirement_fy"])
                     and c["value"] not in ("0", "D")]
    out = []
    for col in sorted({c["increase_fy"] for c in cells}, key=fy):
        retained = sorted(fy(c["retirement_fy"]) for c in at_retirement if c["increase_fy"] == col)
        if not retained:
            continue
        if retained != list(range(retained[0], retained[-1] + 1)):
            raise SystemExit(f"{col}: retention window is not contiguous: {retained}")
        values = {c["value"] for c in at_retirement if c["increase_fy"] == col}
        if len(values) != 1:
            raise SystemExit(f"{col}: more than one rate {values}")
        value = values.pop()
        low, high = (25.0, 20.0) if value == "25/20" else (float(value), float(value))
        last, source, note = retained[-1], A1_SOURCE, ""
        if col in EXTENSIONS and last == LAST_A1_ROW:
            last, extra, note = EXTENSIONS[col]
            source = f"{A1_SOURCE}; {extra}"
        if col in PRIMARY_OVERRIDES:
            last, extra = PRIMARY_OVERRIDES[col]
            source, note = f"{A1_SOURCE}; overridden by {extra}", "Table A1 corrected"
        out.append({"effective": EFFECTIVE[col], "percent_bps1_16": low, "percent_bps17_22": high,
                    "first_retirement_fy": retained[0], "last_retirement_fy": "" if last is None else last,
                    "source": source, "note": note})
    return out


def main() -> None:
    rows = a1_windows() + [{"effective": e, "percent_bps1_16": p, "percent_bps17_22": p, "first_retirement_fy": f,
                            "last_retirement_fy": "" if l is None else l, "source": s, "note": n}
                           for e, p, f, l, s, n in NEW_INCREASES]
    with (DATA / "retained_increases.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} increases written")


if __name__ == "__main__":
    main()
