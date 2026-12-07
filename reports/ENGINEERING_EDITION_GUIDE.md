# KELMARSH — Intelligent Wind Farm Digital Twin

**Engineering edition (combined roadmap Builds 9–13). Project owner: Richard Wanjala Okello.**

This is an in-place code upgrade for the existing, reviewed Kelmarsh project. It is not a new dataset release. It contains no generated measurements, original/reconstructed archive, LiDAR raster, trained model or actual aerial imagery. Extract into the existing project root. Do not delete data or public/release. Do not repeat the audit or training for the dashboard installation. Keep a backup of the existing project or commit the source first. The new package includes the Build 8 visual files, creator profile and label update, but not the older historical data-review patches; it assumes those were installed as in the existing project.

## Start on Windows in VS Code

Stop the existing Uvicorn server with Ctrl+C. Extract the archive into `C:\Users\levono\Desktop\Kelmarsh_Digital_Twin`, selecting Replace files. With the existing virtual environment active:

```powershell
python -m pytest -q
ollama list
# Only if llama3.2:3b is not already present:
ollama pull llama3.2:3b
python -m uvicorn app:app --port 8013
```

Open http://127.0.0.1:8013 in Chrome, Ctrl+Shift+R. The hero now has Enter digital twin, Engineering control room and About the creator. In the control room, pause historical replay before investigating a specific interval. Weather updates every ten minutes and can be refreshed on demand. Open-Meteo is an external model-data service, not a farm telemetry connection. It receives only the fixed approximate farm centroid, never historical measurements. Weather requests may fail offline. The scenery then remains illustrative. Current weather is applied only when Live sun is enabled; Replay sun uses illustrative atmospheric conditions because historical weather retrieval was not implemented. The clock, day/night, temperature and cloud coverage remain separately labelled. Rain is an animated visual effect, not a precipitation measurement simulation. No snow accumulation is implemented.

## 1. Aerial photography and graphics

The real five-kilometre terrain is preserved. The existing aerial installer maps a licensed, georeferenced RGB raster to the actual British National Grid terrain, with full-coverage and checksum checks. The fallback remains illustrative. Do not use the reference screenshots as map imagery.

- Source: Environment Agency vertical aerial photography, [dataset and licence](https://www.data.gov.uk/dataset/4921f8a1-d47e-458b-873b-2a489b1c8165), [Defra data portal](https://environment.data.gov.uk/dataset/dae203a8-ba24-4c54-bab0-866b9faadb58). Data is project-specific; coverage of SP77NW has not been verified. Check survey footprints before downloading. The required five-kilometre British National Grid bounds are 470000–475000 east and 275000–280000 north. A photograph covering only part of the mesh is rejected.
- Download a lawful natural-colour, georeferenced raster or mosaic of tiles covering those bounds, extract to `data/terrain/aerial`. If the data format is JPEG2000 rather than GeoTIFF, it may work when the raster has explicit RGB bands, CRS and transform. Keep original licence and source/date information.

```powershell
$tiles = @(Get-ChildItem data/terrain/aerial -Recurse -File -Include *.tif,*.tiff,*.jp2 | ForEach-Object FullName)
python -m scripts.install_aerial_texture --tile $tiles --source "Environment Agency vertical aerial photography (survey year and tile)" --licence "Open Government Licence v3.0" --size 4096
```

Replace the source and licence arguments with the actual verified metadata. If the installer reports incomplete coverage, obtain matching neighbouring tiles or use the fallback. Do not falsely label a satellite screenshot as registered aerial imagery. The rendered 4096-pixel texture will not preserve every original photograph pixel. Vegetation and turbine shapes remain illustrative. No actual image was acquired in the upgrade environment, and photographic equivalence was not verified.

Weather source: https://open-meteo.com/en/docs (current model estimates; check API terms before commercial use). Current weather influences cloud amount, lighting, fog/visibility and rain. The app does not replace historical turbine speed or temperature with current weather.

## 2. Engineering workspace

The Jensen/Park wake calculation uses 92-metre rotor diameter, verified horizontal positions, hub elevations, a mean historical wind vector as an imperfect freestream proxy, positive measured rotor speed and power for active upstream turbines, an assumed constant thrust coefficient (default 0.8) and expansion coefficient (default 0.075). Wake radius R + kx; centre deficit (1 − sqrt(1 − Ct))/(1 + 2kx/D)^2. The receiving rotor's circular overlap fraction weights individual deficits, with root-sum-square combination. Assumptions are uncalibrated and direction conventions are provisional. The animation uses the same adjustable expansion/deficit formula for visual parcel motion but is not a full flow-field solution. See https://wes.copernicus.org/articles/4/287/2019/ for context on calibrated Jensen models.

The separate what-if simulator uses a generic cubic curve with assumed cut-in, rated and cut-out speeds of 3, 12 and 25 m/s and a cosine-cubed pitch/yaw heuristic. It is not an Senvion control model or a control command. A true pitch-controller simulation needs manufacturer aerodynamic curves, inertia and control parameters. Historical energy shortfall is max(expected − measured, 0) / 6 kilowatt-hours for an eligible ten-minute interval; it is not proven lost generation. Model-relative performance is measured/expected, not thermodynamic efficiency. The yaw proxy assumes the same true-north convention; no causal yaw loss claim. Standardized component residual magnitudes are deviation proxies, not a validated degradation index. Remaining useful life is explicitly unavailable until verified component replacements, failure histories and censoring are supplied.

The six asset cards use the currently selected release interval, not demo values. Click any card for the three-dimensional inspection. The interactive schematic cutaway is two-dimensional and illustrative; component readings and historical plots are selected from the actual release. Missing values remain unavailable. The condition report exports JSON or printable HTML; open HTML locally and print to PDF if desired. It includes measured values, expected values, residuals, fleet context, nearby events, and attribution. It is not a confirmed mechanical diagnosis or actionable maintenance procedure.

## 3. Llama copilot

`Ask about this project` retains local Ollama and the creator profile. The assistant retrieves bounded project evidence, including selected historical rows, results and selected code/documentation. It cites source names supplied to it, but model wording and citations still require verification. Explicit commands are parsed by a deterministic allowlist, not executed from arbitrary generated Llama code. Try:

- Show turbine four
- Replay 2023-01-03 13:20 UTC
- Show charts
- Compare turbines
- Show failure events
- Show me the most significant gearbox anomaly for turbine four
- Generate maintenance report
- Who built this project?

The gearbox command searches eligible 2023–2024 absolute standardized gearbox oil temperature residuals, then selects the maximum and opens the associated signal chart. It is not proof of a physical fault. For conversational queries outside the command grammar the Llama assistant answers from project evidence. No model inference is required for allowlisted navigation. The actual local Llama runtime was not available in the upgrade environment. Verify responses on the laptop. GitHub and portfolio URLs have not been supplied; no fabricated links are shown.

## 4. Scientific research (separate, optional, real-data execution required)

None of these tasks are required to start the dashboard. Run them from the project root in another terminal. Existing results must not be presented as newly improved metrics. The tests have already been inspected, so the following research is exploratory; a truly independent prospective evaluation is still needed.

```powershell
python -m scripts.engineering_science --gearbox-challenger
```

This reads the active release, evaluates a fixed threshold multiplier/persistence grid using the original event evaluation logic, calibrates an empirical 90% gearbox-temperature prediction interval on the independent early-2022 scale partition, and compares a causal lagged-input gradient-boosted challenger with the original on shared test rows. It does not tune or promote the model from the test set. Temporal dependence and distribution shift mean that nominal coverage is not a guarantee. Outputs are under `reports/engineering_research`; click Load research results in the dashboard. The manifest hash must match the active release. The scientific code was syntax-checked, and the source release was absent here; full training and evaluation are not executed. Do not infer any accuracy increase yet.

To compare original and reconstructed source evaluations without repeating the original build:

```powershell
python -m scripts.compare_existing_release
```

It checks the original review fingerprint and training policy, then rebuilds the reference release in `reports/sensitivity/compare_existing/reference`. This needs the independently verified reference files already used in the original project. It retains unmatched records in the comparison tables and does not promote the reference release. No prior original-source training is repeated.

Optional recurrent model experiment (separate output):

```powershell
python -m pip install -r requirements-sequence.txt
python -m scripts.build_project --enable-sequence --output reports/sensitivity/sequence_experiment
```

This trains the existing optional long short-term memory temperature model candidates in the reviewed chronological pipeline. Read the validation and held-out results before claiming improvements. Do not overwrite `public/release`. If the optional output already has a manifest, choose a new output path. The original release remains unchanged. Independent fault diagnosis and remaining-life validation require data not supplied to the project.

## 5. Deployment preparation (not published)

A Docker Compose configuration is supplied, binding the dashboard to loopback and Ollama to a private Docker network. It is a local pre-deployment configuration, not an authenticated public service. Requires Docker Desktop or a suitable Linux host, sufficient RAM, disk space and the actual reviewed release directory. The full public release may be large; review provider storage and memory limits. Keep raw measurements, review records and any files not licensed for redistribution out of the public deployment. Check the release licence and aerial attribution. A public environment should have HTTPS, rate limits on expensive report/search/assistant endpoints, authentication where appropriate, request size and concurrency limits, an explicit public data review, monitoring, and a model service sized for concurrent users. Do not expose Ollama port 11434 to the public internet. The local Compose file intentionally binds only 127.0.0.1; add a properly configured HTTPS reverse proxy on the hosting server for public access. Do not publish until real-data end-to-end and GPU browser verification are complete.

```powershell
docker compose -f compose.engineering.yml up -d --build
docker compose -f compose.engineering.yml exec ollama ollama pull llama3.2:3b
```

Local container address: http://127.0.0.1:7860. Docker was not executed here. No public URL has been created. The original project has a Dockerfile and serving dependencies; Compose config adds the private Ollama service and read-only active release mount. The assistant now accepts only loopback or the private Compose service as an operator-configured base URL. For production pin tested image versions/digests and review deployment resources. The current app still requires network access for pinned Three.js and Plotly CDN assets. 

## Verification and limitations

Read `reports/engineering_edition_test_results.txt`. Tests are software checks, not physical validation. The browser checks use artificial frames, fake API responses and a scene stub. A WebGL scene, full local release, actual external weather, Llama inference, actual aerial photo, science experiments and Docker/public hosting must still be tested. The profile, release data, terrain overlay and models remain untouched by the installation. The original trained metrics are unchanged until a separately reviewed experiment demonstrates otherwise. No public deployment or confirmed fault labels are claimed.
