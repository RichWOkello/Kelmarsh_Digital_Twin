# Measurement header encoding correction

The coverage diagnostic supplied by the user shows that complete input and target counts are zero for all 120 fitting combinations. The problem arises before event exclusions: nine measurement names containing the degree symbol return no finite values. Electrical power, rotor speed and individual wind sensor one load successfully. The configuration previously used the operating system default character encoding. A Windows code page 1252 decoding of the original configuration reproduces the observed failure on the uploaded 2016 pilot measurement table. This is the supported diagnosis, although the user's local process encoding was not directly inspected.

The corrected loader explicitly reads the configuration and compressed audited measurements using Unicode Transformation Format, eight-bit encoding, allowing an optional byte order mark. If an exact reviewed header is absent it raises an actionable error instead of quietly making an empty measurement column. The independent reference path applies the same header check. This stricter check is justified by the full uploaded signal inventory, which contains all twelve selected headers for all fifty-four turbine-years. Real missing values remain missing, including the entire 2016 history of individual wind sensor one. No substitution, interpolation or angular transformation is performed.

The training entry point, terrain preparation script and training notebook use explicit encoding when reading the configuration. No change has been made to the review configuration itself, the event logic, model settings, physical screening, chronological split or exclusion buffers.

## Local installation and checks

Extract the archive into the existing project folder, accepting replacement of the listed files. Do not delete the data, virtual environment or configuration. The archive contains full replacement files, not partial source fragments.

In the activated PowerShell terminal run:

```powershell
python -m pytest -q
```

The executed Linux result was fifty-seven passing tests. Local warnings and timing may differ. If any test fails, preserve the complete traceback.

```powershell
python -m scripts.check_training_readiness
```

This reuses the existing audited measurements and reference reports. It must still meet the original minimum coverage requirement. If it passes, upload the resulting `reports/training_readiness.csv` for review. If coverage remains insufficient, rerun `python diagnose_kelmarsh_coverage.py` and upload the newly generated coverage diagnostic archive. Do not approve training or relax the exclusion rules merely to obtain nonzero counts. Real-data model performance is not yet measured.
