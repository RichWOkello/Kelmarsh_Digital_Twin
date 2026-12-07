# Kelmarsh satellite landscape update

Requires the Engineering Edition (Builds 9–13), its aerial texture installer, and the existing reviewed terrain overlay. Extract this patch into the project root, replacing the two dashboard files. From the activated virtual environment run:

```powershell
python -m scripts.install_satellite_mosaic
```

On success restart `python -m uvicorn app:app --port 8013` and hard-refresh. The scene displays the registered satellite texture with source attribution. This update selects the 2016 EOxCloudless Sentinel-2 mosaic to allow portfolio use under CC BY 4.0. Imagery is historical, not live; it is coarser than the Google Earth reference, and does not establish current roads, tree placement or individual turbine platforms. The existing renderer hides illustrative hedgerows when an actual texture is loaded. No OpenStreetMap vector layer is installed by this patch. Google Earth image pixels are not included or used as a model texture.

Source: EOxCloudless https://cloudless.eox.at by EOX IT Services GmbH (Contains modified Copernicus Sentinel data 2016). Licence: https://creativecommons.org/licenses/by/4.0/. The downloaded regional image is reprojected and resampled to the measured terrain; do not redistribute raw tiles as a standalone dataset. Service documentation: https://cloudless.eox.at/documentation/faq and https://cloudless.eox.at/documentation/usage.

The installer makes one regional WMS request, validates the response and delegates to the existing coverage and fingerprint checks. Network failure or invalid imagery does not replace a valid installed texture. If the service is unavailable, retain the existing scene and retry later, or use the previous licensed GeoTIFF installer. The existing measurements, trained models, chatbot, solar calculation and terrain heights are not changed.

Verification: four focused Python tests passed using synthetic imagery (projection envelope, north-up orientation and mask, invalid image rejection, full installation and preservation of terrain/previous manifest). Node syntax check passed for the updated dashboard module. External imagery acquisition could not be executed here due to DNS/network restrictions; no real texture is bundled and no GPU rendering was verified. Full project test suite was not rerun.
