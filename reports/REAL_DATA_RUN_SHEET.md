# Windows real-data run sheet

Run these commands in Git Bash inside Visual Studio Code, from the extracted project root. Commands are written but not executed on Windows or against real Kelmarsh measurements. Do not substitute artificial test fixtures for measurements. The full build may consume substantial disk space and memory; provision at least 40 gigabytes of free storage for original archives, audited tables, retained reference files and separate evaluation releases. Actual peak use has not been measured. Preserve the source review and all logs. For every failure, paste the exact command, complete error traceback and the last printed progress lines; do not paste credentials.

1. Create and activate a Python 3.12 environment.

   ```bash
   py -3.12 -m venv .venv
   source .venv/Scripts/activate
   python --version
   ```

   Expect Python 3.12 followed by its installed patch version. If creation fails, paste `py -0p` and the traceback. If activation fails, paste `pwd` and `ls -la .venv/Scripts`.

2. Install the dependencies.

   ```bash
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
   ```

   Expect installation to finish without an error. Paste the package name and the complete installation error if it fails. For the optional long short-term memory network, also run:

   ```bash
   python -m pip install -r requirements-sequence.txt
   ```

   Expect the optional PyTorch package to install. If it fails, continue without the optional flag, explicitly report the model as not yet measured, and paste the installation error.

3. Run software tests before using real data.

   ```bash
   python -m pytest -q
   ```

   Expect all collected tests to pass, not a particular execution time. Paste the full failure summary and traceback if any fail. These tests are not actual model performance.

4. Download the 2016 archive and all static and mapping metadata.

   ```bash
   python -m scripts.download_data --years 2016
   ```

   Expect each requested file path after a verified download or verification of a cached file. Paste the failed filename and the network or checksum error. Never bypass a checksum failure; move the invalid file outside the raw directory before retrying.

5. Independently verify the downloaded 2016 and metadata files.

   ```bash
   python -m scripts.verify_downloads --years 2016
   ```

   Expect each file to report verified and the process to exit successfully. Paste the filename and verification output if it fails. The tool compares local bytes with the existing published manifest; it does not create new publisher checksums.

6. Audit turbine one in 2016 and generate source previews and candidates.

   ```bash
   python -m scripts.run_audit --years 2016 --turbines 1 --output data/audited/pilot
   python -m scripts.inspect_sources
   python -m scripts.suggest_review --audit data/audited/pilot
   ```

   Expect an audit summary with one completed turbine-year, source previews and possible mapping matches. Inspect `data/audited/pilot/run_status.json` and `data/audited/pilot/errors.csv`; paste their contents and any exception if the pilot fails. The candidate list is not approval.

7. Start the human source review.

   ```bash
   cp -n config/review.example.json config/review.json
   code config/review.json
   ```

   Expect a configuration editor containing empty fields and approval set to false. Use `reports/REVIEW_GUIDE.md` and the actual source previews and mapping. Fill the signal headers, units, mapping rows, timestamp convention, event schema and static columns as evidence permits. Keep approval false until the full audit and all twelve reference checks succeed. Paste unresolved header names or event descriptions if assistance is needed. If `code` is unavailable, open the file through the Visual Studio Code Explorer.

8. Acquire and audit the full historical dataset and retain the independent references.

   ```bash
   python -m scripts.run_everything
   ```

   Expect all nine archives to be verified, all 54 turbine-years to be audited, source candidates to be generated and all twelve reference comparisons to be written. The command deliberately exits with status two at the approval checkpoint if the configuration is still unapproved. That is expected, not a training failure. Paste `data/audited/full/run_status.json`, `data/audited/full/errors.csv`, and the failing reference report or traceback if anything else fails. If the source review fails, do not train. To verify all source archives separately run `python -m scripts.verify_downloads --all`.

9. Complete the source review and decide the split before viewing any test result.

   ```bash
   code config/review.json
   ```

   Expect the editor to reopen the local review. Examine every audit summary and reference comparison, then document the actual evidence in the notes and set the approval flags only when justified. Document why the fixed split is defensible using audit evidence alone. Any alternative split must be recorded before viewing results; see the audit protocol. Paste unresolved review items rather than guessing. The review is deliberately not auto-filled.

10. Optionally prepare real terrain before building. Follow `reports/TERRAIN_AND_BROWSER_CHECKLIST.md`. For flat reference ground, omit all terrain flags. For a verified raster, add these three flags to the next build command, substituting your actual source and vertical reference: `--terrain data/terrain/farm.tif --terrain-source "Environment Agency 2022 one-metre composite; reviewed tile names" --terrain-datum "Ordnance Datum Newlyn"`. Use that datum only if it matches the documented static source.

11. Fit models, calibrate alarms and build the local release.

   ```bash
   python -m scripts.run_everything --skip-download --skip-audit --skip-references
   ```

   To include the optional sequence model, append `--enable-sequence` after installing its requirements. Expect progress for six turbines and a readiness manifest only on successful completion. Never assume the neural network converged; inspect the comparison records. Paste the failing turbine and traceback. If a previous completed release exists, move it to a separate directory before rebuilding. Do not delete previous evidence.

12. Run the independent evaluation sensitivity comparison, using the same optional model setting as the primary build.

   ```bash
   python -m scripts.compare_evaluations
   ```

   Append `--enable-sequence` only if it was enabled in the primary run. Expect two separate fitted releases under `reports/sensitivity` and three side-by-side comparison tables. Identical values are plausible because the verified original first-occurrence reconstruction and independent reference may agree exactly. Paste any reference checksum error, merge error, or comparison table showing differences. The command refuses to overwrite a completed release; use a new `--output` directory for a new experiment.

13. Generate the three figures from the actual completed release.

   ```bash
   python -m scripts.plot_results
   ls reports/figures
   ```

   Expect `power_model_comparison.png`, `false_alarm_rate.png`, and `warning_lead_time.png`. A figure can legitimately report no eligible detected faults. Paste the plotting traceback or missing file list if necessary. No figure is supplied as a substitute for real results.

14. Start the local application and leave the terminal running.

   ```bash
   python -m uvicorn app:app --port 8000
   ```

   Expect the local server address `http://127.0.0.1:8000`. Open it in your browser and follow the rendering checklist. Paste the server error and browser developer console errors if the scene does not render. If the release is absent the application must display not yet measured.

15. Record the walkthrough in a second Git Bash terminal while the server is running.

   ```bash
   source .venv/Scripts/activate
   python -m pip install playwright
   python -m playwright install chromium
   python -m scripts.record_walkthrough
   ls reports/screen_recording
   ```

   Expect a browser recording and an overview screenshot only after a reviewed release is available and the scene loads. Inspect the actual video before describing it as a successful walkthrough. Paste the recording traceback and browser console errors if it fails. If hardware rendering is unavailable, use the browser manually and a local screen recorder, documenting that difference.

16. Inspect convergence, selected models and final scientific evidence.

   ```bash
   python -c "import pandas as pd; d=pd.read_csv('public/release/model_metrics.csv'); print(d[d.partition.eq('validation')].to_string(index=False))"
   python -c "import pandas as pd; print(pd.read_csv('public/release/evaluation.csv').to_string(index=False))"
   ```

   Expect actual validation errors, selected flags, convergence diagnostics and held-out evaluation values, not a predetermined result. Paste these tables for interpretation. Record any non-convergence, missing target or unassessable event. Only after the actual measurements, rendering and recordings have been verified should the implementation status be updated.
