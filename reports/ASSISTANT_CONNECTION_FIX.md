# Kelmarsh assistant connection repair

Extract over the Engineering Edition project, after the satellite update. No data, terrain, models, or release files are included or altered. This replaces the current application backend and assistant module, the latest satellite-aware main JavaScript file (only evidence heading changed), and the assistant tests.

Changes: 300-second configurable local model request timeout; 16,000-character evidence budget; 8,192-token model context; 384 generated-token cap; ten-minute model keep-alive; priority for selected telemetry and compact summaries; distinct network and timeout errors; verified direct creator attribution for narrowly matched questions, with no claim of model inference.

PowerShell, in the project folder and active virtual environment:

```powershell
Invoke-RestMethod http://127.0.0.1:11434/api/tags
$body = @{model='llama3.2:3b'; messages=@(@{role='user';content='Reply with OK.'}); stream=$false; keep_alive='10m'; options=@{num_predict=16;num_ctx=4096}} | ConvertTo-Json -Depth 6
Invoke-RestMethod -Uri http://127.0.0.1:11434/api/chat -Method Post -ContentType 'application/json' -Body $body -TimeoutSec 300
python -m uvicorn app:app --port 8014
```

Open http://127.0.0.1:8014 and press Ctrl+Shift+R. Test creator attribution, then ask a technical question to verify actual model inference. Creator attribution is served directly from the project profile for supported simple questions; it does not prove Ollama works. A local model can take time depending on hardware and memory. The model service remains private. No public deployment is provisioned by this patch.

Optional environment settings (set in the same terminal before launching): KELMARSH_OLLAMA_TIMEOUT, KELMARSH_EVIDENCE_CHARS, KELMARSH_LLAMA_CONTEXT. Evidence is bounded and can omit some details; use specific questions.

Verification: 93 Python tests passed in the reconstructed Engineering Edition source; JavaScript syntax check passed. No actual Ollama inference or browser rendering was executed here. The precise cause of the user's local timeout remains unconfirmed.
