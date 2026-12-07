# Kelmarsh Studio — visual build six

This upgrade replaces application files only. It does not replace historical measurements, model files, evaluation tables, the approved review configuration, or the measured terrain overlay.

## Installation on Windows

Stop the old application server with Control and C. Extract this archive into the existing project folder, allowing replacement of matching files. Keep the existing virtual environment.

Run the software tests from the project directory:

```powershell
python -m pytest -q
```

The combined suite passed seventy-five tests in the development environment. The Windows result remains to be measured.

The assistant uses a locally downloaded Llama model through Ollama. If Ollama is not installed, obtain the Windows installer from https://ollama.com/download/windows. Start the Ollama application. From PowerShell, run:

```powershell
ollama list
ollama pull llama3.2:3b
```

The second command downloads the three-billion-parameter model if needed. The model download is separate from the wind farm data. Verify that `ollama list` shows `llama3.2:3b`. If the local service is not running, open Ollama or run `ollama serve` in a separate terminal. Do not run another server if one is already listening on port 11434.

Start the project server in the activated virtual environment:

```powershell
python -m uvicorn app:app --port 8006
```

Open http://127.0.0.1:8006 in Chrome and use Control, Shift and R. Look for Visual build 6. The dashboard and solar clock work even if Ollama is unavailable. The assistant displays an actionable error instead of inventing a response. The local model requires free memory and can take longer on its first request. The default model can be replaced by a compatible locally downloaded model using the environment variable `KELMARSH_LLAMA_MODEL` before starting the server. Do not use a cloud model with this local-only design.

## Solar clock and graphics

The default sunlight follows the computer's current absolute time, converted for display to the Europe/London time zone, including daylight saving time. The approximate solar elevation and azimuth use the mean of the six published turbine coordinates, with the local grid-north correction. Lighting updates approximately every ten seconds, and the displayed clock updates every second. The separate historical timestamp still controls the real stored turbine measurements. Toggle Live sun to Replay sun to calculate sunlight at the selected historical interval. If there is no selected interval, current lighting is used. This does not connect the farm to a live measurement feed.

The calculation uses the National Oceanic and Atmospheric Administration general solar position equations: https://gml.noaa.gov/grad/solcalc/solareqns.PDF. This is an astronomical approximation, not a surveyed solar ephemeris. Atmospheric refraction, actual cloud cover, terrain obstruction and lunar phase are not modelled. The sun direction controls the directional light, shadow angle, sunlight colour, sky gradient, and ambient illumination. Daylight, twilight and night are distinct; procedural stars and clouds remain illustrative. Nighttime illumination is an artistic low-light approximation, not measured moonlight. Turbine health indicators remain visible. The underlying measured elevation mesh is unchanged. Vegetation, field colour and painted details are still illustrative; labels avoid overlapping where possible.

## Local assistant

Select a turbine and pause or choose a historical interval, then open Ask about this project using the floating icon. Ask about the selected score, measured versus expected power, fleet comparison, model accuracy, warning cases, event history, the forensic audit, methodology or limitations. The server reads actual stored release tables, the selected frame, nearby recorded events, available audit summaries, geometry, and relevant project document excerpts. It does not send the full historical archive or arbitrary files. Uploaded measurements are not sent to the assistant; upload mode provides project context only. Responses include the names of the evidence sources supplied to the model; this does not certify the model's statements. Questions about other timestamps should be answered by selecting the relevant interval in the dashboard. The assistant is not a certified engineering diagnostic, cannot establish mechanical causation, and can make mistakes. It uses a bounded context rather than unlimited project access. The server only contacts the local Ollama endpoint at 127.0.0.1:11434. No model training is repeated.

## Local acceptance checks

- Verify that the live local date and time match Kelmarsh, not the user's computer time zone.
- Pause historical playback. Set Replay sun, select a summer midday and a winter midnight, and verify bright daylight versus dark sky and low ground illumination. Check morning and evening for changing shadow directions and warmer twilight. Toggle Live sun to return to current conditions. Confirm the measured timestamp has not changed merely from changing the lighting mode.
- Check the overview, inspection and ground camera, turbine labels, airflow, wakes and health indicators in day and night scenes. The scene must not lose its measured terrain.
- Ask the assistant which power prediction model won, how many candidate events were detected, and why the selected turbine has its displayed anomaly score. Verify answers against the evaluation and telemetry panels. Ask for an unavailable quantity and confirm that it does not claim an invented measurement.
- Test the assistant while Ollama is stopped. The application should remain usable with a clear assistant error. Restart Ollama to continue.
- If the graphics fail, open Chrome developer tools using F12 and copy the first console error. If the assistant fails, send the terminal error and the output of `ollama list`. No audit or training rerun is necessary.

## Verification limits

Executed: seventy-five Python tests, nine solar calculation assertions, three JavaScript syntax checks, and Chromium interface checks at three screen sizes using an artificial scene and artificial assistant reply. Evidence retrieval was also executed against the actual uploaded measured release summary files, including the sixty-four candidate events and twenty-five detections. A broader chart browser harness did not complete in the development environment; it is not reported as passed. The full three-dimensional scene and shader were written but not executed here because the browser did not provide a usable graphics context. The local language model was unavailable in the development environment; real generated answers, full selected historical frames and performance on Windows remain unverified. The existing measured release and terrain are not modified by the package.
