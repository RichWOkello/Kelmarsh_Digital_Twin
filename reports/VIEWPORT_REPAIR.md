# Viewport layout repair

Extract the contents into the existing Kelmarsh Digital Twin project folder. Replace the existing document and two browser modules; the stylesheet has a new filename. Stop the earlier application server from its own terminal with Control and C. Start the new server in the active Python environment:

```powershell
python -m uvicorn app:app --port 8002
```

Open http://127.0.0.1:8002 in Chrome. Press Control, Shift and R. Look for the label Visual build 2, a full-size three-dimensional scene, a small map in the upper right corner, and the camera and playback controls at the bottom. No retraining or historical audit is required. If the scene is still absent, open the browser developer console with F12, select Console and capture the red errors. The browser layout was tested with a blank graphics canvas; the full live three-dimensional renderer remains unverified in this correction.

Optional software verification: `python -m pytest -q`. Actual result in the build environment: sixty-four passed in 4.58 seconds.
