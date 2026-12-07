# Kelmarsh visual upgrade

Install the complete replacement files over the existing trained project. Do not recreate the environment, download the measurements again, or train the models again. The package does not contain or replace the original data, the reviewed configuration, trained models, the reduced historical replay, evaluation outputs, or the release manifest.

## Installation on Windows

1. Stop the application server in the terminal where it is running by pressing Control and C. Stop both earlier servers if both ports are still running. Do not terminate unrelated Python processes.
2. Keep a backup of the replaced application files. Extract the visual upgrade archive directly into the existing `Kelmarsh_Digital_Twin` folder and replace the corresponding files when prompted. No nested project folder should be created.
3. Open the existing project in Visual Studio Code and keep the established virtual environment active. In PowerShell run `python -m pytest -q`. The executed Linux result is sixty-four passing tests; Windows results and dependency warnings may differ. If any test fails, send the full traceback rather than continuing.
4. Run `python -m uvicorn app:app --port 8001` and open `http://127.0.0.1:8001`. Refresh the browser using Control, Shift and R to retrieve the new browser modules. If that port is occupied, stop the earlier project server or use another free port.
5. The default view uses the held-out historical interval beginning January 2023. Select any available interval if measurements are missing. The application uses the existing release endpoints, not a substitute dataset. The top six detected cases are selected from the actual evaluation results at runtime. They are examples, not a complete detection-rate report; the evaluation table retains the full list.

## What changed

- A larger, responsive scene with glass-style overlay controls and a more compact asset inspection panel.
- Improved turbine geometry, illustrative access pads, natural lighting and shadows, deterministic agricultural texture and subtle wake streamlines. Published coordinates and hub heights remain unchanged. Visual foundation supports bridge the flat reference plane; they are not actual surveyed structures.
- Overview, ground view, selected turbine inspection and cinematic camera movement. Dragging the camera stops the cinematic tour. Economy quality reduces the rendering resolution and disables shadows.
- A north-up overhead map showing the verified relative positions and the current health colours, with selectable markers.
- Airflow and wake switches. Fullscreen playback shortcuts and ten-minute stepping. The actual displayed interval is retained until a requested frame is received. Wind summaries are calculated from available measurements; wind direction conventions remain provisional.
- Measured warning-case cards with direct navigation to the first matched alarm and recorded candidate event. Filter and paginate the nearby event list without removing its timeline markers. Separate historical and preliminary upload labels. Existing history, power surface, contribution explanations, peer evidence and evaluation remain accessible.
- The revised terrain installer writes a separate overlay without changing geometry, models or model evaluation files in the trained release. The geometry endpoint validates the overlay against the original geometry file and retains the original measured terrain or flat ground when no overlay exists. An invalid supplied overlay causes an explicit error.

The graphics use the same pinned Three.js version and Plotly version as the existing project; internet access to their content delivery servers is still required. No new mandatory installation is needed for the visual upgrade.

## Local browser acceptance checklist

Record a pass, failure or not yet measured for each check. These checks are written but not executed against the user's full release in the current conversation.

- All six towers render at the actual relative positions shown in the north-up overhead map. Compare `http://127.0.0.1:8001/api/geometry` with the original static data. Hub heights are 78.5 metres for turbines one, two, four and five, and 68.5 metres for three and six. Rotor diameter is 92 metres.
- Orbit, zoom, select each turbine, use the overhead map, inspect one asset, enter ground view, reset the camera and start and stop the cinematic tour. Test fullscreen and economy quality. Confirm the viewport is not covered by an error message.
- Use a known historical interval. Compare `http://127.0.0.1:8001/api/frame?time=2023-01-01T00:00:00Z` (or another available time) with the signal panel. Confirm measured rotor speed drives rotation at six degrees per second per revolution per minute; zero stops it and missing speed hides the rotor. Compare each blade angle and nacelle direction with its recorded signal. Missing nacelle direction hides the assembly; missing pitch uses an explicitly disclosed neutral visual pose. The exact rotor phase was not measured. Directional conventions are provisional.
- Test airflow and wake switches. Wind ribbons are illustrative, not measured velocity fields. Check that the measured health field matches the scene and overhead map colours. For missing scores, the colour must remain grey. A red alarm pulses unless reduced motion is preferred.
- Scrub the historical slider, change playback speed, pause and step forward or back. Confirm the displayed timestamp matches the rendered frame. Try an interval with unavailable readings; no artificial numbers should appear. The farm power total is marked partial if fewer than six turbines report power.
- Open the measured warning cases and select the first matched alarm for turbine four's longest matched case (the uploaded release reports approximately 29.26 days). Compare the date with `failures.csv`; jump to the recorded event. The time slider uses the ten-minute measurement grid, so it floors an event timestamp to the nearest preceding grid time. The association is not proof of causation.
- Compare signal history and residuals, generate the healthy power surface at an available interval, inspect the evaluation tables, filter nearby events, and check the file upload panel. Upload analysis must remain preliminary, without a claimed persistent alarm.
- Confirm the terrain label says flat reference ground unless a valid reviewed terrain overlay has been installed. The agricultural texture and model shapes are illustrative even when measured terrain is present.
- Open browser developer tools and inspect console errors. If the graphics library cannot load, check internet access, then reload. If a problem persists, send a screenshot and the exact console error.

## Real terrain without retraining

The official static elevations are present, but their vertical reference remains unconfirmed. No actual terrain raster has been supplied or downloaded here. Do not substitute guessed elevations or approve a datum solely to improve the appearance.

1. Run `python -m scripts.install_terrain_overlay` to print the exact site bounds from the trained geometry. The uploaded geometry gives west 471313.975, south 278139.028, east 472732.968, north 279200.044 in British National Grid metres. This rectangle is within the five-kilometre north-west quadrant of the SP77 grid square; confirm the identifier and coverage in the official download viewer.
2. Open the Environment Agency 2022 one-metre composite digital terrain model catalogue: https://www.data.gov.uk/dataset/01b3ee39-da3f-47b6-83da-dc98e73a461f/lidar-composite-digital-terrain-model-dtm-1m . Choose the ground elevation model, not the surface model. Download the five-kilometre geographic tagged image raster tile covering the printed bounds. Keep its original metadata and licence attribution (Environment Agency, Open Government Licence version three). Put the extracted original one-metre raster in `data/terrain/tiles`.
3. Obtain documented evidence from the publisher that the static turbine elevation vertical reference is Ordnance Datum Newlyn, matching the raster. Save the supporting source information in `data/terrain/static_datum_evidence.txt` and the official tile provenance, release and download details in `data/terrain/raster_provenance.txt`. If the datum remains unknown or differs, stop; the flat reference scene remains honest.
4. Only after confirming the common datum, use PowerShell:

```powershell
$tiles = @(Get-ChildItem data/terrain/tiles -Filter *.tif | ForEach-Object FullName)
python -m scripts.install_terrain_overlay --tiles @tiles --static-datum-evidence data/terrain/static_datum_evidence.txt --raster-provenance data/terrain/raster_provenance.txt --confirm-common-datum
```

The installer validates the coordinate system and one-metre resolution, checks missing raster samples, and compares the six foundation elevations with the original static file. A difference greater than five metres is rejected. This provisional tolerance is a screening rule, not proof of a correct vertical datum. The output is `public/release/terrain_overlay.json`; the original trained geometry and manifest remain unchanged. The manifest describes the original training release, while the geometry endpoint and browser label describe the currently installed terrain overlay. If you remove the overlay and refresh, the original flat reference ground returns. No model fitting is needed.

## Record the upgraded application

After the browser checklist passes, optionally install the recording library and browser if needed:

```powershell
python -m pip install playwright
python -m playwright install chromium
python -m scripts.record_walkthrough --url http://127.0.0.1:8001
```

The recording command requires a running local application and actual released measurements. It saves the recording and screenshots under `reports/screen_recording`. The recorder is written but not executed against the user's release here.

## Verification and limits

The full automated software suite was executed in Linux, returning sixty-four passing tests. Seven new tests cover terrain overlay acceptance, rejection and static browser control identifiers. Both modified browser modules passed JavaScript syntax checks. The actual uploaded geometry and evaluation files were read through the application endpoints, confirming six verified positions, sixty-four candidate events and twenty-five detected candidate events. The full historical replay, event table and fitted model bundle remain on the user's computer and were not included in the uploaded results archive. Empty frame handling was verified against the available partial release.

Actual browser navigation was attempted but Chromium returned a policy error blocking the local address. The external Three.js download also failed in this environment. Consequently the new three-dimensional renderer, interactive controls, terrain installation on real raster files and recording are written but not executed against the full release. No claim of photorealistic rendering, measured terrain, tested frame rate or final deployment is made. The previous screenshot demonstrates that the original renderer worked on the user's computer, not that this revised version has been rendered. No original data, model parameters, evaluation results, split or alarm thresholds were modified. The optional recurrent model and the separate source sensitivity evaluation were not run in this visual upgrade.
