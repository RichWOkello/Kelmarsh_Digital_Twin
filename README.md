# Kelmarsh — Intelligent Wind Farm Digital Twin

**An engineering and machine learning portfolio project by [Richard Wanjala Okello](https://github.com/RichWOkello).**

Kelmarsh is a wind farm in Northamptonshire, England, with six Senvion MM92 turbines and a combined rated capacity of 12.3 MW. This project explores how the farm's historical operating measurements can be turned into a useful condition-monitoring system, rather than just a collection of charts.

The idea is straightforward: learn how a turbine normally behaves under different operating conditions, compare that expectation with what was actually recorded, and investigate persistent differences. The digital twin brings those measurements and model outputs into an interactive three-dimensional scene.

## Explore the project

- [Interactive 3D Digital Twin](https://richwokello.github.io/Kelmarsh_Digital_Twin/)
- [Streamlit Dashboard](https://kelmarshdigitaltwin-richardwanjalaokello.streamlit.app/)

Both editions are publicly accessible without
requiring a local installation.

| Edition | What it offers |
| --- | --- |
| [GitHub Pages](https://richwokello.github.io/Kelmarsh_Digital_Twin/) | The original Engineering Edition interface adapted for static hosting, with seven days of historical measurements, animated 3D, fleet controls, a map fallback and an evidence-based browser assistant. Link becomes available once Pages is deployed. |
| Streamlit | Embeds the same interactive 3D dashboard and browser assistant, with additional Python analytics for fleet comparisons, historical readings, charts and model evaluation. Entry point: `streamlit_app/app.py`. See the publishing guide to deploy it; the hosted URL will be added after verification. |
| Full Engineering Edition | Local FastAPI and Three.js application with 2016–2024 replay, engineering simulations, condition reports and an optional project assistant. |

The two hosted portfolio editions are deliberately smaller than the full local application. They use a reviewed historical export, not a live connection to the wind farm. They do not host Llama or run the full inference backend.

## What the data says

The original Kelmarsh dataset covers 2016–2024 at ten-minute intervals. The project audited all 54 turbine-year files and trained normal-behaviour models on the reviewed data. The following results come from the completed original-data evaluation, not the seven-day demonstration or a new training run.

| Metric | Held-out result (2023–2024) |
| --- | ---: |
| Mean power prediction R² across six turbines | 0.9893 |
| Mean power prediction absolute error | 43.80 kW |
| Recorded candidate fault episodes detected | 25 of 61 (40.98%) |
| Candidate episodes not assessable | 3 |
| Mean warning lead time among detected episodes | 13.63 days |
| Unmatched alarm episodes | 77 |

Power prediction worked particularly well, but predicting power accurately is not the same as reliably detecting faults. The warning evaluation missed 36 assessable candidate episodes. That is an important limitation, not a result to hide. Recorded events are candidate fault episodes rather than independently confirmed mechanical diagnoses.

## How it works

1. **Audit the data.** Check timestamps, overlapping exports, duplicate records, missing readings, signal definitions, units and event intervals. Keep original files separate from reviewed data.
2. **Learn normal behaviour.** Compare binned reference curves, gradient boosting and fully connected neural networks. Model selection uses shared validation errors. Training precedes 2021; validation uses 2021; residual and alarm calibration use separate periods in 2022; testing uses 2023–2024.
3. **Monitor residuals.** Compare measurements with expected values, standardise the residuals using healthy calibration statistics, and smooth the combined score causally. Persistent exceedances flag deviations for investigation.
4. **Investigate in context.** Compare the selected turbine with the rest of the fleet, inspect historical events and replay recorded wind, rotor speed and component measurements in the digital twin.

## Inside the Engineering Edition

- A six-turbine 3D scene with measured elevation data where available, animated rotor motion, wind and illustrative wakes. Real-time and historical solar lighting can be switched independently of historical telemetry.
- A fleet control room, component inspection schematic, model-relative energy shortfall estimates and downloadable condition investigations.
- A separate what-if workspace for pitch, yaw and wind-speed scenarios, and an approximate Jensen wake model. These are educational engineering estimates, not a calibrated manufacturer controller or computational fluid dynamics model.
- An evidence-based project assistant that answers documented questions directly and optionally uses Llama through Ollama for more complex questions. Local inference can time out; the assistant reports that limitation instead of inventing answers.

## Run locally

Python 3.12 is recommended. On Windows, open the repository in Visual Studio Code and use PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8014
```

Open [http://127.0.0.1:8014](http://127.0.0.1:8014). A clean clone does not contain the full reviewed release or trained model files, so the full historical application requires local data preparation first. Follow the [real-data run sheet](reports/REAL_DATA_RUN_SHEET.md) and [review guide](reports/REVIEW_GUIDE.md). The complete build entry point is `python -m scripts.run_everything`; the source-review checkpoint must be completed before training. Do not overwrite an existing reviewed release just to launch the application.

For an existing reviewed release, export a compact portfolio copy after reviewing the redistribution terms:

```powershell
.\.venv\Scripts\python.exe -m scripts.export_portfolio --publish-reviewed
.\.venv\Scripts\python.exe -m http.server 8020 --bind 127.0.0.1 --directory docs
```

Open [http://127.0.0.1:8020](http://127.0.0.1:8020). To run the analytical edition, use `python -m pip install -r streamlit_app/requirements.txt` and `python -m streamlit run streamlit_app/app.py` in an appropriate Python environment. Both editions read the same exported historical data. The Streamlit 3D tab embeds the deployed GitHub Pages edition; publish Pages first. For local development, set `KELMARSH_PAGES_URL=http://127.0.0.1:8020/` before launching Streamlit. Browser-only answers use documented evidence, not Llama. New-file inference and trained-model surfaces require the full local application. See [the publishing guide](PORTFOLIO_PUBLISHING.md) for GitHub Pages and Streamlit deployment.

For the optional local assistant, install Ollama and run `ollama pull llama3.2:3b`. The full dashboard can answer documented questions without the model. No paid model service is required for the local setup.

## Repository structure

| Path | Contents |
| --- | --- |
| `notebooks/` | Data acquisition, forensic audit, training and evaluation |
| `source/` | Data processing, models, monitoring, engineering calculations and assistant |
| `digital_twin/` | Full interactive application interface |
| `scripts/` | Build, verification, terrain and publishing utilities |
| `docs/` | Static GitHub Pages edition and reviewed portfolio export |
| `streamlit_app/` | Hosted analytical edition |
| `reports/` | Methodology, review protocols and engineering documentation |
| `tests/` | Software tests, including synthetic fixtures |
| `public/release/` | Generated local serving release, excluded from version control |

## Limitations and next steps

The project is an exploratory monitoring system, not an operational protection or maintenance decision system. Direction and elevation alignment conventions retain provisional assumptions. Measured terrain was integrated later; satellite imagery installation has not been confirmed, and field textures, vegetation, turbine shapes and atmospheric effects may be illustrative. Current weather, where available in the full edition, is model-estimated and separate from recorded turbine data.

The optional recurrent temperature model has not been trained in the evaluated release. Gearbox-temperature modelling, false-alarm reduction, uncertainty calibration and original-versus-reconstructed model evaluation remain areas for further investigation; research utilities are included, but new performance gains have not been established. Remaining useful life estimation needs verified component failure and replacement histories.

## Data sources and attribution

- Charlie Plumley and Roberta Takeuchi, *Kelmarsh wind farm data*, version 4 (2025), Cubico Sustainable Investments Ltd. [Zenodo dataset](https://doi.org/10.5281/zenodo.16807551), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This project audits, deduplicates and screens the source measurements, derives residuals and scores, and publishes a limited historical subset after review.
- Environment Agency, [LiDAR Composite Digital Terrain Model (1 m)](https://www.data.gov.uk/dataset/01b3ee39-da3f-47b6-83da-dc98e73a461f/lidar-composite-digital-terrain-model-dtm-1m). Terrain display is resampled and alignment is provisional. Retain the actual tile's attribution and licence information when publishing.
- Independently reconstructed dataset: [Zenodo record 23171808](https://zenodo.org/records/23171808). Its reconstruction checks are separate from the outstanding model-evaluation comparison.
- [Open-Meteo](https://open-meteo.com/) for current weather estimates in the full application.

See [DATA_LICENSE.md](DATA_LICENSE.md) for original data attribution. The dataset licence does not automatically grant a licence to the project's source code. The project is independent and is not endorsed by the data provider or wind farm operator.

## About the creator

I'm Richard Wanjala Okello, with a background in control engineering and an interest in data science, machine learning and industrial systems. Kelmarsh brings those interests together: the engineering behaviour of a real machine, the measurements that describe it, and the challenge of turning those measurements into something useful.

[GitHub profile](https://github.com/RichWOkello) · [Project repository](https://github.com/RichWOkello/Kelmarsh_Digital_Twin)

