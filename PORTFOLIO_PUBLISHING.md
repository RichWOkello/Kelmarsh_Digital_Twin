# Publish Kelmarsh for free

The public browser edition reuses the original Engineering Edition interface and Three.js scene, rather than building a second design. Streamlit embeds that same deployed page and adds its own analytics tabs. Both read a reviewed seven-day sample of the original held-out measurements. The full local FastAPI dashboard, source training data, models and optional Ollama runtime remain separate.

## 1. Install and export

Extract this archive directly into the existing `Kelmarsh_Digital_Twin` directory. Replace the matching files. Do not delete `public/release`, `models` or `data`. The archive does not contain historical readings, generated data, credentials or model files. It changes the hosted editions, not `digital_twin/` or the FastAPI backend.

Review the source dataset and terrain redistribution terms and the content of the selected export, including event descriptions. From the project root, in PowerShell:

```powershell
.\.venv\Scripts\python.exe -m scripts.export_portfolio --publish-reviewed
```

The default sample is 1 June 2023 through 8 June 2023 (exclusive). The export schema is version 2; the old export must be regenerated because it lacks component evidence, alarm fields, events and calibration thresholds. The source files are untouched. Full held-out evaluation metrics and candidate-event summaries are retained, but replay is limited to the published interval. The script does not export raw archives, model binaries, the private review configuration or aerial photography. If the event file is absent the dashboard states that event evidence is unavailable. Review the exported data and geometry before staging. The licence and source links are displayed in the page footer. Confirm attribution against the specific installed terrain tile before publishing.

## 2. Test the standalone interface locally

```powershell
.\.venv\Scripts\python.exe -m http.server 8020 --bind 127.0.0.1 --directory docs
```

Open http://127.0.0.1:8020/ and force-refresh. If an old preview already uses 8020, stop it first. Check historical telemetry, six turbine controls, animation, timeline, signal history, fleet control room, wake calculator, what-if calculator, report download and the creator profile. The replay opens at a measured noon interval when available, and the sun button switches between historical and current astronomical time. Night fill is an artistic illumination aid, not an astronomical moonlight model. Browser rendering requires WebGL and access to the Three.js and Plotly CDNs. The map, inspector and data remain available if 3D fails. Live weather and GitHub public statistics depend on their external services.

Open **Ask about this project**. Try `Who developed this project?`, `Best model`, `Early warnings`, `Explain how anomaly detection works`, `Compare the six turbines`, `Inspect turbine 4`, and `Tell me more` after a creator question. The browser assistant uses deterministic project evidence; it does not use or pretend to use Llama. Unsupported questions receive an explicit limitation. A separate local or hosted model is needed for open-ended inference. Upload-based model prediction and trained-model surface generation remain local-only. Out-of-sample replay commands and case buttons cannot silently jump to unrelated dates.

## 3. Push and publish Pages

Review `git status --short`, `.gitignore`, the new files and the generated `docs/data` export. Check that private files and large data remain excluded. Then stage the reviewed changes, inspect `git --no-pager diff --cached --stat`, commit and push to `origin main`. In repository Settings → Pages, set Source to Deploy from a branch, Branch to `main`, directory to `/docs`, then Save. Expected page: https://richwokello.github.io/Kelmarsh_Digital_Twin/. Verify it in the browser before deploying Streamlit.

## 4. Streamlit

For local preview, leave the static preview server running in its own terminal. In another PowerShell terminal:

```powershell
$env:KELMARSH_PAGES_URL = 'http://127.0.0.1:8020/'
.\.venv\Scripts\python.exe -m pip install -r streamlit_app/requirements.txt
.\.venv\Scripts\python.exe -m streamlit run streamlit_app/app.py
```

The first tab embeds the full shared interface (including the assistant), and the other tabs contain native Streamlit analytics. The local environment variable is not required on Streamlit Community Cloud. There the app embeds the deployed Pages URL. If the embed is blocked, visitors can open the same dashboard using the full-screen link. The embedded view has its own replay state; it is not synchronized with the separate native Streamlit controls.

On https://share.streamlit.io/, create a public app from `RichWOkello/Kelmarsh_Digital_Twin`, branch `main`, file `streamlit_app/app.py`, with Python 3.12. Choose the free app URL if available. No token, Ollama, paid hosting or Cloudflare connection is required. Community Cloud can sleep and may enforce resource limits. Both public editions are independent of the laptop once deployed.

## Validation status

Python compilation and JavaScript module syntax checks passed. A fixture export used actual uploaded model evaluation tables and geometry with synthetic measurements only for software tests; no synthetic data is included in this archive. Twenty Node checks passed for the static adapter, exact model evaluation values, missing-data handling, assistant answers, navigation, scenario and wake calculations. HTML IDs and relative asset references were checked. Chromium navigation was blocked by the execution environment; full WebGL rendering, mobile layout, live weather, GitHub statistics and the Streamlit runtime/hosted iframe still require verification on the actual deployments. Neither site has been published by this archive.
