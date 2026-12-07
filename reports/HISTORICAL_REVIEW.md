# Historical review and local continuation

The uploaded evidence contains all fifty-four turbine-year summaries, all fifty-four event source inventories, and all twelve independent reference comparison reports. The reference reports state that each reconstructed table is identical, with verified published checksums and zero differing cells. The corrected acceptance function was executed against all twelve uploaded summary and comparison pairs and accepted them. The original full raw files and retained reconstructed files are on the user's computer; the comparison reports were inspected here, not the full source tables themselves.

The historical paired annual energy discrepancy spans minus 0.0005605895 percent to 0.1709033753 percent. Electrical power is interpreted in kilowatts, with the mapping discrepancy retained in the review notes. Individual wind sensor one is selected before fitting; missing values are not replaced with another sensor. The primary wind speed measurement changes definition. The selected sensor has no finite data in 2016, so the application must distinguish unavailable monitoring from measured normality. No chronological boundary is changed. The mapping for all twelve selected engineering quantities was checked against the uploaded original signal mapping.

The recorded event inventory totals 504,180 entries, including 421,234 with no end and 82,946 with an end. Use recorded status and performance categories rather than classifying by code alone. The configured component stop categories are candidate fault events; they are not evidence of confirmed damage. Ordinary informational entries without ends are point observations; standby information can mark the overlapping interval, but is not extended into an invented duration. Non-informational entries without ends are classified as unknown and conservatively excluded until a later explicit recovery marker or the end of the source year. The exclusion endpoint is labelled as such, not reported as a measured event end. This is a provisional policy, not a validated manufacturer interpretation. Unlogged intervals with sufficient operating measurements are candidate normal periods under the documented exploratory assumption. The fourteen-day fitting exclusion remains unchanged.

## Assumptions requiring acceptance before training

- Ten-minute timestamps are treated as interval ends. The uploaded source preambles confirm Coordinated Universal Time, not which interval boundary is used.
- Wind direction is provisionally interpreted as the clockwise direction from which wind arrives, relative to true north. Nacelle position is provisionally treated as the clockwise heading. These conventions are not verified by the mapping, and orientation and wake displays must be treated as illustrative.
- Pitch retains its original sign and units and is screened without wrapping. The physical zero reference is unverified.
- The static vertical datum is unknown. The flat reference scene is allowed; real raster terrain is blocked until the datum is established.
- The presence of all status sources does not establish that all abnormal events were logged. Candidate normal and candidate fault labels must not be presented as ground truth. Evaluation is exploratory.

## Local continuation in PowerShell

Extract only this replacement package into the existing project, preserving data, reference reports, and the virtual environment. Back up the existing review before overwriting. Then run:

```
python -m pytest -q
python -m scripts.check_training_readiness
```

The second command checks source checksums, reconstruction reports and candidate row counts with no fitting, while approval remains false. It produces `reports/training_readiness.csv`. The minimum required power and rotor speed counts are five hundred in each of the four pre-test partitions; this is a basic necessary check, not a guarantee of calibrated score coverage or successful training. Do not change the split based on held-out results.

If the basic coverage check passes and the reviewer accepts the assumptions above for exploratory research, open `config/review.json`, enter the actual reviewer name, and change `approved` to `true`. Otherwise leave approval false and resolve the assumptions. Then run:

```
python -m scripts.run_everything --skip-download --skip-audit --skip-references
```

For the optional long short-term memory network, install `requirements-sequence.txt` and append `--enable-sequence`. Actual convergence, event alignment, model selection, warning lead times, false alarms, calibration coverage, result plots, public deployment, terrain and browser animation remain unverified here. If any command fails, supply the exact error traceback and the readiness report. No repeat of the full audit is needed for this patch.
