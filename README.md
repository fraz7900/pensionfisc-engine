# pensionfisc

An open-source Python toolkit for costing public pension reform, starting with Pakistan's federal
civil-service scheme as the reference case.

> Status: pre-release (v0.0.1). Illustrative calibration from public sources; not an official estimate
> of the Government of Pakistan.

The scenario tool built on this engine: <https://fraz7900.github.io/tools/pensionfisc/>. Its data file is produced by
`scripts/export_site_data.py`; the engine does the computing and the page only displays the result.

Every scheme rule is stored with its legal citation and the date it takes effect
(`src/pensionfisc/schemes/pakistan/federal_civil_db.yaml`). Every result claimed in the documentation
is backed by a test and logged in [`AUDIT.md`](AUDIT.md).

```bash
pip install -e ".[dev]"
pytest
python scripts/run_audit.py   # reproduces every checkpoint figure in AUDIT.md
```
