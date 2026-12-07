# Forensic audit protocol and decision register

## Evidence levels

Published inventory and reported defects are external evidence. They are not independent observations from this project. The build environment could not resolve the Zenodo host. The source check therefore completed zero of 54 requested turbine-year scans, and no metadata checksum was verified. See `source_check/run_status.json` and `test_results.txt`. The exact signal dictionary, static coordinates and full numerical findings remain pending.

## Known problems to independently investigate

The Park and colleagues preprint (https://doi.org/10.5194/wes-2026-166) reports that the 2016 annual files omit the first 288 ten-minute intervals; 2023 and 2024 contain 81 cumulative segments; and signal logging begins at different points in the nine-year record. It also reports a change in the main wind speed definition around 2017–2018, energy export jitter, a grid voltage convention change, and impossible or sentinel sensor readings. The preprint is under review. Its referee raises questions about the relative accuracy of the two wind speed sensors, so neither sensor is automatically treated as ground truth.

## Decision register

| Check | Rule | Action and rationale |
|---|---|---|
| Source provenance | Compare each file against the published Message Digest 5 checksum | Refuse missing or mismatched archives; record result. No source file is modified. |
| Timestamp interpretation | Published export convention is Coordinated Universal Time; parse timestamps, require exact ten-minute grid and declared year | Log invalid, out-of-year and off-grid source rows. Exclude from canonical review copy only; original remains available. |
| Missing intervals | Compare unique timestamp index against full calendar year, including leap years | Write exact missing timestamps; do not fill them. The 2016 start gap is explicitly measured against the calendar grid. |
| Repeated timestamps | Preserve first source occurrence and compare every later populated value to the first | Record multiplicity, later populated rows, conflicts and restart positions. Conflicts require review; no merging. For 2023 and 2024 compare published counts and block count. Empty later copies are expected by the published reconstruction. The raw-string comparison is conservative and can flag equivalent alternate numeric representations. |
| Missing signal values | Record finite numeric count and first and last observed values per signal | Distinguish within-span gaps from before-first or after-last missingness. No imputation. A missing column is identified from absence in annual inventories. First observed is not necessarily first logged. |
| Frozen signal | Six or more identical consecutive numeric values without a time gap | Flag for review, not removal; control settings and stopped rotors can legitimately be constant. |
| Broad physical range | Wind speed 0–40 metres per second; power −100 to 2300 kilowatts; rotor speed 0–20 revolutions per minute; pitch −180 to 180 degrees; temperature −40 to 180 degrees Celsius, only when header units match recognised tokens | Flag outside ranges, not automatic exclusion. Temperature upper limit is a broad project screening choice, not a manufacturer threshold. Negative wind speeds include possible sentinel values. Pitch wrapping must be verified before any transformation. Unrecognised headers receive no physical range rule. |
| Units | Inventory exact header units and candidate mapping row numbers | Preserve the full original mapping for human review. Mapping rows must be read before approving features. In particular, another public project reports a power unit discrepancy between mapping and export header; independently resolve it. |
| Wind sensor identity | Monthly mean difference against two candidate definitions, using jointly finite measurements within 0–40 metres per second; diagnostic tolerance 0.02 metres per second | Record paired count and differences. Do not splice channels or declare a sensor correct. Small sample months are not conclusive. |
| Energy versus power | For exact matching export headers only, compare energy export against mean power divided by six; report interval residuals, complete-day sums and annual paired sums | No conversion of energy into power for modelling. Negative consumption and differing electrical scope may legitimately differ. The rated interval energy is 341.67 kilowatt-hours; exceeding it is a review flag, not proof of sensor error. Daily percentages only calculated where expected energy exceeds 1200 kilowatt-hours. |
| Voltage | Candidate phase channels and grid voltage; compare ratios near one and square root of three; flag grid readings around 700 volts | Report candidates and ratio flags; do not rescale automatically. Mapping and wiring definitions require review. |
| Events | Inventory non-measurement comma-separated archive members | Leave classification, interval semantics and joining to Stage 2. |

## Remaining acceptance checks

1. Obtain and checksum-verify all nine annual archives and metadata.
2. Run the audit for all 54 turbine-years and inspect errors and actual outputs. The full-scale parser and runtime have not been validated against the real export format. The parser expects the published trailing delimiter convention and selects declared columns; unexpected additional fields require manual source inspection.
3. Validate the 12 reconstructed turbine-year files against the published derived reference (including values, not just row counts). This independent comparison has not yet been run; a checksum-verified value comparison script is supplied.
4. Inspect the verified static table; confirm turbine identifiers, latitude, longitude, elevation, rotor diameter, rated power and both hub heights. No coordinates are invented in this package.
5. Review and approve signal definitions, measurement aggregation, units, coverage and any change in semantics. Complete the feature review template. Only then select model features. Decide on comparable wind speed periods and electrical power semantics.
6. Assess every flag category, document disposition and limitations. Approve the stage before event alignment.

## Scope boundaries

No failure labels, health labels, training data, thresholds, predictions or three-dimensional assets are created. Audit rules may be revised after actual source inspection, with changes recorded and tests rerun. The project will not claim early warning performance until the held-out evaluation is performed.

## Freeze the chronological split before evaluating

The held-out period remains 2023 and 2024. Any change to the split must be decided and written in the source-review notes before any held-out prediction errors, failure detection outcomes or alarm rates are viewed. The only permitted basis for a change is independent data audit evidence, such as sensor onset, changed measurement definitions, unavailable event coverage or unresolved reconstruction problems. Never select a split because it gives a more favourable score. Preserve the original decision and report any revised experiment separately.

The sensitivity script runs two independent builds with the same source review, chronological boundaries, random seed, feature rules, audit masks and event history. The original variant uses first occurrences obtained directly from the publisher's original annual archives. It does not train or evaluate on repeated export rows as though they were independent observations. The reference variant substitutes the separately downloaded checksum-verified reconstructed measurements for 2023 and 2024. Earlier measurements and event files are identical. The existing strict equality and audit acceptance gates remain in force: if a reference comparison fails, stop and investigate before reporting results. Exact agreement is therefore expected when the verified reconstruction agrees; this is a provenance sensitivity check, not a comparison against a knowingly defective last-occurrence or uncorrected duplicate policy. No numerical sensitivity results have yet been measured.
