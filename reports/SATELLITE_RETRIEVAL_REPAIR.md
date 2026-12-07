# Satellite retrieval repair

This patch replaces only the satellite installer and its tests. It does not replace the dashboard, assistant, terrain or trained models.

Run `python -m scripts.install_satellite_mosaic --tiles-only` in the existing virtual environment. The alternate route uses the 2016 EOX Sentinel-2 WMTS JPEG tiles at zoom 14, requests only the tiles intersecting the measured terrain envelope, and publishes the resulting texture only after coverage validation. The command without `--tiles-only` tries the WMS map request first and then WMTS if the image request or decoding fails. Both routes use the same licensed imagery, not Google Earth.

Attribution: EOxCloudless https://cloudless.eox.at by EOX IT Services GmbH (Contains modified Copernicus Sentinel data 2016). CC BY 4.0. See https://cloudless.eox.at/documentation/faq and https://cloudless.eox.at/documentation/usage. Keep source attribution in the dashboard.

Seven focused tests passed using simulated images, including geographic bounds, tile ordering, JPEG decoding, rejection of blank imagery and fallback publication. No live imagery was downloaded in this environment (DNS lookup failed). If the alternate service fails on your computer, preserve the displayed server error and do not repeatedly retry. Existing terrain and previously installed imagery stay in place when installation fails before publication.
