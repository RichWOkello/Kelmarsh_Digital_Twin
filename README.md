# KELMARSH — Intelligent Wind Farm Digital Twin

**Engineering edition — Richard Wanjala Okello.** See [the combined roadmap installation and verification guide](reports/ENGINEERING_EDITION_GUIDE.md) for the new control room, environmental weather, engineering wake estimates, copilot, and isolated scientific research. Existing reviewed releases are not overwritten.

---
title: Kelmarsh Wind Farm Digital Twin
emoji: 🌬️
colorFrom: green
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
---

# Kelmarsh — Wind Farm Intelligence

An explainable normal-behaviour monitoring system and interactive three-dimensional digital twin for six real Senvion MM92 wind turbines. The aim is to spot persistent deviations from normal operation and investigate the recorded event history, not to claim that every abnormality is a diagnosed mechanical failure.

## Delivery status — not yet measured

All seven stages have software implementations. The original Zenodo server could not be resolved from the development environment. **No real data was downloaded, no real model was fitted, no actual failure warning lead time was measured, no terrain raster was obtained, and no public deployment or genuine screen recording exists yet.** The original static and signal mapping files must be reviewed before fitting. The application starts in an honest setup-required state. The automated tests use artificial fixtures only and are not operational results. See `reports/implementation_status.md` and `reports/test_results.txt`.

## Project question

Can departures from a turbine's expected electrical, mechanical and thermal response be detected before recorded fault episodes, while keeping false alarms low? How does comparison with the other five turbines help interpret the evidence?

## Review correction and real-data instructions

All complete replacement source files are included in this folder. Begin with [the numbered Windows run sheet](reports/REAL_DATA_RUN_SHEET.md), [terrain and browser verification](reports/TERRAIN_AND_BROWSER_CHECKLIST.md), and [the function guide](reports/FUNCTION_GUIDE.md). Run `python -m scripts.compare_evaluations` after retaining the reference files and approving the actual source review. The two complete evaluations use the same policies and independent reconstructed input files for the held-out period. No comparison values or genuine result figures exist yet.

For a container deployment serving a selected optional recurrent model, build with `--build-arg ENABLE_SEQUENCE=1` (or configure the equivalent hosting build setting). Without that optional dependency, serving a selected recurrent model requires installing it first.

## Quick start on Windows

Extract the folder, open it in Visual Studio Code, and open Git Bash in the root directory. Python 3.12 is recommended. Run:

```bash
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
python -m pytest -q
python -m uvicorn app:app --port 8000
```

Open http://127.0.0.1:8000. The interface is available before data preparation; the farm is not invented. The browser requires internet access for the pinned Three.js and Plotly libraries. A graphics-enabled browser is required for the three-dimensional scene.

## Complete build

Allocate substantial free disk space (at least 30 gigabytes recommended; actual peak usage and memory are unbenchmarked). Full data preparation is computationally heavy. A Google Colab runtime can be used, but it may require persistent storage and multiple sessions; its resource limits are not guaranteed to support the full audit. Start with a pilot if desired:

```bash
python -m scripts.download_data --years 2016
python -m scripts.run_audit --years 2016 --turbines 1 --output data/audited/pilot
```

Then build all stages with one entry point:

```bash
python -m scripts.run_everything
```

This downloads and verifies the nine annual archives, inventories original metadata, audits all 54 turbine-year files, generates candidate signal mappings, and downloads and compares the twelve independently reconstructed files one at a time. It pauses at an engineering source-review checkpoint. This is not a request for another chat confirmation: the review is necessary to choose the real source headers and classify events correctly. Follow `reports/REVIEW_GUIDE.md`. Copy the example review configuration, fill in actual evidence, and approve only when justified. With the data reviewed and the terrain raster acquired, resume:

```bash
python -m scripts.run_everything --skip-download --skip-audit --skip-references --terrain path/to/terrain.tif --terrain-source "Environment Agency one-metre terrain model; actual tiles and date" --terrain-datum "reviewed vertical datum"
```

Without a terrain file the code permits a clearly labelled flat reference ground, but the real-terrain requirement remains incomplete. The source review must describe the same vertical reference. The scripts refuse to overwrite an existing completed release. Move the old `public/release` aside before intentionally rebuilding. Restart the web server after training, then open the application.

## Repository tour

| Folder | Responsibility |
|---|---|
| `config` | Pinned publisher checksums and source review configuration |
| `data` | Local raw data, audit outputs and metadata (not committed) |
| `notebooks` | Stage one forensic audit and complete Google Colab training workflow |
| `source` | Acquisition, audit, features, event alignment, normal behaviour modelling, alarm scoring, evaluation, geographic processing |
| `scripts` | Repeatable build, source inspection, reference comparison, plots and recording |
| `digital_twin` | Browser scene, turbine geometry, animated wind field, replay controls and visual interface |
| `public/release` | Reduced reviewed historical data, fitted models and evaluation outputs; generated locally |
| `tests` | Automated software tests using test-only artificial data |
| `reports` | Scientific protocol, review guide, test output, limitations and generated plots |

## Methodology and interview defence

- **Data quality first.** A preprint documents overlapping 2023 and 2024 export segments, measurement definition changes, late signal onset and physical inconsistencies. Keep raw source files immutable, compare every later copy, flag anomalies, compare the reconstructed tables with the published reference and preserve a disposition count for each selected signal. Never interpolate missing historical sensor readings. Suspected frozen runs are review flags because constant pitch or a stopped rotor may be legitimate.
- **Operating condition.** Use source-coded events with explicit time intervals and category precedence. Unknown events remain unknown; curtailment, standby, planned work and stops do not define healthy operation. For training, require positive generation and exclude intervals around recorded faults and maintenance. For monitoring, do not require measured power to exceed a limit, since low power can itself indicate abnormal behaviour.
- **Chronological separation.** Train before 2021; select models in 2021; estimate robust residual centre and scale in the first half of 2022; calibrate alarm thresholds in the second half of 2022; test only in 2023 and 2024. Purge the final fourteen days of each fitting partition from healthy selection. The held-out outcome labels are not used for fitting or threshold choice. Scores before 2023 are retrospective and not prospective warning evidence.
- **Models.** Compare a half-metre-per-second binned median power curve with gradient boosting and a small fully connected neural network, with and without blade pitch. Predict power, rotor speed and available verified temperatures independently per turbine. Standardise neural network inputs and target using training data only. Use a fixed random seed and cap the training sample at 60,000 points per target to limit resource usage. Choose the lowest shared-validation mean absolute error. Report unavailable targets rather than fabricate them. The optional long short-term memory network uses twelve consecutive ten-minute observations for temperature targets. It is disabled by default; install `requirements-sequence.txt` and pass `--enable-sequence` to compare it with the simpler models on common chronological validation rows. Its training and real-data performance are not yet measured. If a simpler model wins, the selected flag records that outcome. The fully connected network records iteration count, stopping status and warnings.
- **Anomaly score.** Centre each residual using its healthy calibration median and divide by a robust spread, with small physical noise floors. Average absolute standardised residuals across the full calibrated target set. Smooth causally with an exponentially weighted moving average of span 36 ten-minute intervals, requiring six consecutive eligible observations. Restart after gaps. Amber is the 99th percentile and red is the 99.5th percentile with six consecutive exceedances. Estimate threshold uncertainty with day-block resampling. The empirical percentile is not a guaranteed false-alarm rate; the actual episode rate is evaluated separately. A changing target set receives no score rather than an invalid threshold comparison.
- **Fleet comparison.** Compare each standardised residual with the median of at least three other generating eligible turbines, excluding the selected turbine. This is supplementary evidence rather than part of the individual alarm threshold. Shared environmental conditions are not identical, and farm-wide abnormalities may cancel out in peer comparison. The viewer can inspect both.
- **Evaluation.** A fault episode merges closely spaced recorded fault events within one day. Evaluate the predeclared thirty-day window, require at least 144 monitored intervals and a fully held-out window, and match an alarm start to at most one eligible incident. Report detected and missed episodes, lead time, unassessable events, monitoring coverage and false alarm episodes per thirty monitored days outside fault windows. Event logs do not guarantee independently confirmed component failure; unknown faults can contaminate apparent healthy periods. The implementation uses this fixed warning horizon rather than claiming optimisation on test results.
- **Explanation.** Smoothed per-target absolute standardised residual contributions sum to the alarm score. Display the direction and magnitude of the current measurement difference, contribution percentages and fleet differences. The evidence is descriptive, not a causal diagnosis.

## Digital twin

The source static file is transformed into metres using British National Grid coordinates; north is negative scene depth, with true-north grid convergence accounted for. The optional raster is sampled onto a 121 by 121 mesh with source attribution and an elevation agreement check. Turbine rotor diameter is 92 metres; the six hub heights are verified before rendering. Three blades use per-blade measurements where available, otherwise a clearly documented neutral visual pose. Rotor animation uses measured ten-minute average speed in physical revolutions per minute, but the instantaneous phase is illustrative. Nacelle yaw uses the reviewed absolute facing convention. Missing readings remain unavailable. The wake cones and animated ribbons are illustrative, not validated fluid calculations. Wind is averaged across available turbine directions using vector arithmetic; wake orientation is local. No downstream loss is claimed from geometry alone.

Replay covers the entire historical period with ten-minute steps, variable playback speed, turbine selection, all-history event markers and detailed nearby event lists. The healthy power surface fixes the other inputs to the selected measurement and masks approximately unsupported wind conditions. The upload mode accepts a comma-separated file with `timestamp`, `turbine` and exact original reviewed headers. Explicit time zones and ten-minute alignment are required. Uploads receive preliminary instantaneous residuals only: absent operating-state and prior context mean calibrated persistent alarms cannot honestly be produced.

## Results and visualisations

After real fitting, `python -m scripts.plot_results` generates the following figures. They are intentionally absent in the untrained delivery:

- `reports/figures/power_model_comparison.png`
- `reports/figures/false_alarm_rate.png`
- `reports/figures/warning_lead_time.png`

The complete training notebook displays those figures with explanatory text, along with the evaluation tables. No fictional result plot is included. To capture a genuine walkthrough once the real release is running:

```bash
python -m pip install playwright
python -m playwright install chromium
python -m scripts.record_walkthrough
```

The recording requires a working graphics-enabled browser. A script is included, not a claimed recording.

## Public deployment

The selected platform is Hugging Face Spaces with a container. It allows browser-native Three.js and keeps the Python server focused on historical queries and inference. Create a new Space, choose Docker, and push this repository after producing a reviewed release. The supplied Dockerfile exposes port 7860. Keep raw files out of version control and use large-file storage for any reduced release files above the host's per-file limit. Match training and serving versions of scikit-learn, NumPy and joblib; freeze the successful training environment for deployment. Never load models from untrusted users. Check storage, memory and hosting limits before publishing. The repository alone can deploy an empty setup page, but a real-data portfolio link requires uploading the reviewed artifacts and checking the public page. No hosting account access or deployment has been performed here.

## Sources and licence

- Charlie Plumley and Roberta Takeuchi, Cubico Sustainable Investments, Kelmarsh wind farm data version four: https://doi.org/10.5281/zenodo.16807551 (Creative Commons Attribution 4.0 International).
- Park and colleagues, structural defects in the Kelmarsh open dataset, under review: https://doi.org/10.5194/wes-2026-166; reconstructed reference: https://zenodo.org/records/23171808.
- United Kingdom Environment Agency, one-metre composite elevation model: https://www.data.gov.uk/dataset/01b3ee39-da3f-47b6-83da-dc98e73a461f/lidar-composite-digital-terrain-model-dtm-1m. Verify the actual raster, coverage, licence and attribution when downloaded.

See `DATA_LICENSE.md`. Preserve source attribution and document modifications in any published derivative. This is an academic portfolio project, not a certified operational protection or maintenance system.
