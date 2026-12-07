# Kelmarsh visual build four

Stop the current application server with Control and C. Extract the replacement archive into the existing project root and replace the indicated files. Do not remove the trained release, original data, terrain overlay or virtual environment. The patch contains no trained measurements, models or terrain files.

From the activated PowerShell environment run:

    python -m uvicorn app:app --port 8005

Open http://127.0.0.1:8005 and press Control, Shift and R. Look for Visual build 4 beside the farm heading. If port 8005 is occupied, stop the existing server or use port 8006. Do not start training again.

## Design and scientific boundaries

The dashboard uses translucent white surfaces, background blur, layered highlights, restrained shadows and darker readable text. Existing chart containment and all data endpoints are preserved. The measured elevation mesh is unchanged. A separate illustrative horizon mesh joins the exact edge of the measured display grid. Its distant heights are generated for visual context and are not measured elevations. The sky, field patterns, trees and hedgerows are illustrative, not a geographical survey. No new terrain data is required. Turbine dimensions and measured movements are retained. The ground camera uses the displayed surface height; this is a visual camera position, not a surveying result.

## Local verification

- Confirm the build label, white translucent panels, and six selectable turbines.
- Confirm the terrain source label states measured terrain and provisional alignment, and the scene disclosure identifies the illustrative horizon and vegetation.
- Use Overview, Ground view and Inspect. Ensure the distant ground extends beyond the measured patch and the camera does not enter the central surface.
- Compare rotor speed, pitch, orientation and health against the same selected timestamp in the preceding release. Test playback and event navigation.
- Load both charts and check that neither crosses its card boundary. Change signal and check unavailable messages.
- Switch to economy rendering if the scene is slow. If rendering fails, open Chrome developer tools with Control, Shift and J and copy the first red error.
- Run the existing software tests with `python -m pytest -q` if desired. This patch does not change Python application code.

Executed here: JavaScript syntax checks, artificial height interpolation and browser chart layout checks. The full three-dimensional graphics and actual release have not been executed here. This is a procedural environment, not photorealistic surveyed scenery.
