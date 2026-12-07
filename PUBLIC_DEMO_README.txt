Kelmarsh local public demonstration gateway

1. Extract scripts/serve_public_demo.py into the existing project.
2. In the project PowerShell terminal, run:
   .\.venv\Scripts\python.exe -m scripts.serve_public_demo --prepare
3. Review the new sibling Desktop/Kelmarsh_Public_Demo directory (manifest, events, asset files and data licence). It is a separate copy of selected serving data and application code. No raw data, reports or private review files are included. The source code and release still require review; the tool cannot certify privacy or rights.
4. Run locally:
   .\.venv\Scripts\python.exe -m scripts.serve_public_demo --serve
   Open http://127.0.0.1:8015. Uploads and the assistant are disabled by default. After review and verifying local Ollama, restart with --serve --enable-chat if desired. The assistant has reduced project evidence, because private reports are not copied.
5. Stop the old cloudflared tunnel only. After checking public contents and local operation, start:
   cloudflared tunnel --url http://127.0.0.1:8015
   This tunnel has NO visitor authentication. Anyone with the URL can access the allowed endpoints. Do not expose port 8014 or 11434. Keep the public demo and tunnel running. Stop the tunnel to end access.

Shared limits: 30 requests/sec sustained, burst 60; six expensive requests per minute, burst 3; one expensive request in flight; 24 requests in flight; POST body 64 KiB. These are demonstration safeguards, not a comprehensive security audit. Quick Tunnels are temporary and do not guarantee availability. If the demo folder already exists, rename it before rebuilding; no files are overwritten automatically.

Verification: 10 synthetic ASGI gateway checks passed and Python syntax compilation passed. No actual external tunnel, live release, graphics rendering or Ollama inference was tested here.
