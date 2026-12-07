# Kelmarsh Studio — reference-quality rendering, visual build seven

## Installation

This is a cumulative visual build six and seven upgrade. Extract directly into the existing Kelmarsh Digital Twin folder, allowing replacement of matching files. Stop the previous server first. Keep the existing Python environment, review configuration, measured terrain and trained release. Do not run the training pipeline again.

```powershell
python -m pytest -q
python -m uvicorn app:app --port 8007
```

Open http://127.0.0.1:8007 in Chrome. Reload without cached files using Control, Shift and R. Verify the heading says Visual build 7. Use Hide inspector for a wider, unobstructed scene. The Telemetry and Evidence buttons separate the measured signals and anomaly explanations without losing either view. The assistant still uses the local Llama model; follow the solar and assistant guide if it has not been installed. The live solar clock remains independent of the selected historical measurement time.

## Visual decisions and limitations

The field colour texture is generated at 4096 by 4096 pixels, with less pronounced crop lines and larger variations in colour. Foliage meshes have irregular silhouettes and varying vertex colours. Shrubs form more continuous but irregular hedgerows; tree crowns have multiple lobes rather than one spherical surface. The turbine nacelle has a rounded industrial cross section; the original turbine dimensions, rotor axis, pitch, measured rotor speed, and position are retained. Nighttime terrain lighting is reduced and illustrative red aviation markers are visually distinct from anomaly health markers. The sky shader uses a continuous procedural cloud layer and directional illumination instead of rectangular cloud sprites. No cloud, star, aviation light, manufacturer surface detail or vegetation observation is claimed. The real elevation grid and its documented provisional vertical alignment remain unchanged. Actual rendering quality and frame rate need to be checked locally. The scene is not certified to look like the supplied photographs.

## Registered aerial imagery — the most important route to real land-cover appearance

The measured elevation raster contains heights, not a photograph. A suitable, licensed, natural-colour orthorectified aerial image of the same five-kilometre tile can replace the procedural field texture. The Environment Agency offers project-based vertical aerial photography under the Open Government Licence. Availability at Kelmarsh has not been established. Its catalogue is https://environment.data.gov.uk/dataset/dae203a8-ba24-4c54-bab0-866b9faadb58 and the survey portal is https://environment.data.gov.uk/survey. Reuse the already downloaded search-area shapefile and check whether the vertical aerial photography product offers a natural-colour image covering grid tile SP77NW. Do not assume nationwide photography coverage. Download only imagery with a licence permitting the intended local use and any intended public redistribution. Keep the licence and metadata. Do not use a screenshot from a map service or a photograph of a different farm as if it were Kelmarsh.

Place the georeferenced, eight-bit natural-colour raster or rasters in `data/terrain/aerial`. The installer accepts one or more images with red, green and blue band interpretations and a defined coordinate reference system. It mosaics and reprojects them onto the exact terrain rectangle in British National Grid coordinates, rejecting uncovered pixels. It does not silently fill missing areas or modify elevations. A four-thousand-and-ninety-six pixel square texture is the default display resolution, which is approximately 1.22 metres per pixel over the five-kilometre tile; this is not necessarily the source image resolution. Photographs may include baked-in shadows and vegetation appearance from their capture date; they are not real-time observations. High-resolution source photographs and detailed vegetation surveys would be needed for photographic ground-level fidelity.

Example command after obtaining suitable imagery (the example filename is a placeholder, not a claimed publisher filename):

```powershell
python -m scripts.install_aerial_texture --tile data/terrain/aerial/YOUR_IMAGE.tif --source "YOUR ACTUAL IMAGE SOURCE AND SURVEY DATE" --licence "YOUR ACTUAL IMAGE LICENCE"
```

For multiple files, list their paths after the tile option. The tool writes a fingerprinted image and a matching aerial texture manifest under `public/release`. It fingerprints the source files, existing geometry and terrain overlay. If coverage fails, the previous manifest remains unchanged. Restart the server after installation. The dashboard identifies the aerial imagery source when the texture actually loads. Illustrative hedgerows are disabled on aerial imagery rather than falsely claiming their locations are surveyed. The distant landscape remains illustrative. An optional image that fails validation leaves the measured terrain and procedural texture usable, with a visible warning. Remove the optional aerial texture manifest to return to the procedural ground; no model training is needed.

## Actual browser acceptance — no artificial data

With the server running, open a second terminal and install the browser automation package if needed. Installed Google Chrome is used, not a new browser download.

```powershell
python -m pip install playwright
python -m scripts.capture_reference_views --url http://127.0.0.1:8007
```

The utility opens the actual local application in Chrome, selects historical solar lighting, and captures the summer midday and winter midnight overview and ground perspectives. The historical measurements are selected from the real release; unavailable observations remain unavailable. It saves four images and a browser error log under `reports/reference_rendering`. This script has been written and syntax checked but not executed against a running measured scene here. If capture fails, use Chrome directly and send the browser error log plus the first console error. After capture, return to Live sun for actual current Kelmarsh lighting. Confirm the actual photographs or rendered screenshots show distinct sunlight direction, night darkness, readable glass controls, measured terrain, and correct turbine foundations. The presence of a screenshot is not a photographic quality certificate.

## Verification status

Seventy-nine Python tests passed in the development environment, including four new aerial imagery tests with artificial raster inputs. The test checks north-up texture alignment, full coverage, preservation of geometry and terrain, server image delivery, rejection of outdated terrain association and rejection of an elevation raster masquerading as a photograph. The first layout check failed because the stylesheet guard still expected build six; it was corrected and the layout check passed at all three sizes. Browser checks exercise the new inspector controls, solar mode switch and assistant request and response display using an artificial scene and assistant reply. The solar calculation checks and module syntax checks passed. The full graphics renderer is written but not executed here: external Three.js retrieval failed and Chromium did not provide a usable WebGL context. Actual aerial coverage and imagery installation, complete rendering, local capture utility, Llama inference and performance remain unverified. No actual model retraining, measured data modification or new scientific performance results occurred.
