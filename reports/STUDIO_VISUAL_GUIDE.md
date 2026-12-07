# Kelmarsh Studio — visual build five

This is a complete set of replacement files for the existing trained project, not a new training release. The design uses the four supplied visual references: layered translucent blue-white glass, a scene-wide monitoring workspace, natural agricultural scenery, and a more detailed wind turbine. These references are not themselves terrain photographs of Kelmarsh and have not been used as geographic textures.

## Installation on Windows

Stop the application server with Control and C in the terminal that started it. Extract the compressed upgrade into the existing Kelmarsh_Digital_Twin project folder, replacing the matching files. Keep the existing virtual environment, models, historical release, configuration, and raw data.

From a PowerShell terminal in the project directory with the virtual environment active, run:

```powershell
python -m pytest -q
```

The combined software suite returned 69 passing tests in the development environment. Local results must be verified independently.

To expand the existing measured display from the central crop to the whole downloaded terrain tile, run:

```powershell
python -m scripts.expand_measured_terrain --tile data/terrain/tiles/SP77nw_DTM_1m.tif --accept-provisional-alignment
```

This step is optional but recommended for the full countryside view. It requires the existing terrain overlay and the previously downloaded one-metre raster. It does not download anything. It samples a 501 by 501 grid across the measured tile, checks all six foundation heights again, rejects missing values, validates the candidate overlay, and preserves the previous overlay in `public/release/terrain_overlay.before_studio.json`. The display grid has approximately ten-metre spacing across the five-kilometre tile; it is not a one-metre rendering grid. The publisher's vertical reference remains unconfirmed. The expanded mesh is not yet verified against the actual raster in this environment. If the expansion fails, the existing smaller measured terrain remains available. Do not force acceptance of invalid values.

Then start the server:

```powershell
python -m uvicorn app:app --port 8005
```

Open `http://127.0.0.1:8005` and use Control, Shift and R to reload. If port 8005 is occupied, stop the earlier server or choose an unused port. The page should display Visual build 5. Keep the running terminal open.

## Browser acceptance checklist

- Check that the icon navigation rail, translucent cards, compact map, and floating asset inspector are visible. The map must not fill the entire viewport.
- Select all six turbines from the map and inspect their measured power, rotor speed, expected signals and residuals.
- Use Overview, Ground view, Inspect and Cinematic tour. The turbine labels should remain small and readable. The rotor should retain three blades and the original dimensions.
- Pause replay, step backwards and forwards ten minutes, and verify timestamp and telemetry changes. Check wind and wake controls and the quality toggle. Check fullscreen and the camera reset.
- Scroll to the signal graphs, generate the healthy power surface, and verify chart containment and missing-value messages.
- Jump to a recorded warning case and verify that the selected event, turbine and timestamp correspond.
- Check the terrain heading. It must say measured terrain with provisional vertical alignment, and identify whether the full measured tile or local display mesh is in use. The surrounding horizon beyond the tile, field boundaries, vegetation, sky, paint, foundations and turbine component shapes remain illustrative.
- If rendering is slow, switch to economy quality. The upgraded scenery is not benchmarked on the user's integrated graphics processor.

To undo the expanded mesh while retaining the rest of the upgrade, stop the server and run:

```powershell
Copy-Item public/release/terrain_overlay.before_studio.json public/release/terrain_overlay.json -Force
```

Only run the restoration command if the backup exists. No model training is required.

## Verification limits

The Python software tests, JavaScript syntax checks and Chromium dashboard layout tests were executed. Browser checks use artificial input records and a locally installed plotting library. The external Three.js library was unavailable in this environment, so the new scene, sky shader, camera motion, labels, vegetation and turbine materials are written but not executed against the actual release. The complete local rendering must be checked before calling the visual upgrade finished. The scenery is procedural, not a photograph, satellite mosaic, manufacturer drawing or physically validated simulation. No scientific metrics or model selection records have been changed.
