# Kelmarsh public assistant reliability upgrade

## Install once

1. Keep Cloudflare running. Stop the Python public demonstration server on port 8015 (Ctrl+C).
2. Extract this ZIP into the original `Kelmarsh_Digital_Twin` folder, replacing the named source and test files. Do not extract into the separate demonstration folder.
3. From the original folder in VS Code PowerShell:

```powershell
.\.venv\Scripts\python.exe -m scripts.serve_public_demo --refresh-code
.\.venv\Scripts\python.exe -m scripts.serve_public_demo --serve --enable-chat
```

If the demonstration has never been prepared, use `--prepare` first instead of `--refresh-code`. Review public files and assets before enabling chat. Refresh code only updates the six explicitly named application files; the existing demo release, terrain, imagery and trained models are not recopied or changed. Stop the server before refreshing. Keep Ollama running for complex questions. The old temporary URL remains usable only if its Cloudflare tunnel is still running.

Open the dashboard and hard-refresh (Ctrl+Shift+R). Its assistant header should say `PROJECT EVIDENCE · OPTIONAL LLAMA`.

## Test questions

- Who did it?
- Tell me about this project.
- Explain how anomaly detection works.
- Which model performed best and why?
- Summarise the early warning results and limitations.
- Explain the data audit and reconstruction defects.
- Explain the selected turbine's anomaly score.
- What is the electrical power?
- Compare the six turbines.
- Show turbine four.

Documented facts are routed directly to read-only release data and methodology. Numerical answers are computed from current release tables or the selected historical frame, with missing values explicitly marked. Creator and repository links use the verified configured profile. The audit's detailed counts are not claimed if the public serving copy does not include those records. Navigation remains a validated command, never arbitrary model output.

Complex questions use a compact evidence packet (maximum 4,500 characters), 4,096-token model context, maximum 128 generated tokens and 20-minute model keep-alive. The model request has a 22-second socket timeout and a 25-second application-side inference deadline, excluding evidence lookup and transport. The browser has a separate 40-second request abort. If inference fails, the application returns a labelled evidence-only fallback, not a fabricated model answer. A single local worker prevents concurrent model requests; a timeout does not guarantee that Ollama immediately stops its own generation. A separate gateway allowance keeps several fast questions usable while the model is busy. Public uploads remain blocked and rate limits remain enabled. Full-history gearbox scans are serialized.

No retraining or new model installation is required. Do not expose Ollama's own port to the internet.

## Verification and limits

The reconstructed project passed 120 Python tests. JavaScript syntax checked with Node. The focused tests use synthetic data and simulated model responses. The actual user-supplied evaluation tables were also checked: gradient boosting won 21 validation selections, neural networks won 9; held-out power mean R² 0.9893 and MAE 43.80 kW; 25/61 candidate events detected, mean lead 13.63 days among detected events. These are existing results, not retrained results. Actual Windows runtime, GPU rendering, Cloudflare traffic and real Ollama inference were not executed here. Free Quick Tunnel links are temporary, not permanent hosting. The upgrade does not change the nighttime graphics or install satellite imagery.

## Future updates

After reviewing the changed files, stage only the included files and commit/push to GitHub. For subsequent assistant code changes stop the public demo, run `--refresh-code`, then serve again. This refresh operation is deliberately limited to the named application files. If a later upgrade modifies other files, review and rebuild the public demo separately rather than assuming refresh includes them.
