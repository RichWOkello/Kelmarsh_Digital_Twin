# Public chatbot request-limit repair

Extract into the original Kelmarsh_Digital_Twin project, replacing scripts/serve_public_demo.py. Stop only the Python public demonstration process with Ctrl+C and restart in the original project directory:

```powershell
.\.venv\Scripts\python.exe -m scripts.serve_public_demo --serve --enable-chat
```

Do not run --prepare again. Keep the existing cloudflared process pointing to port 8015. Close other dashboard tabs, pause historical replay, and test one question at a time, starting with “Who developed this project?” and then “Which machine learning model performed best?” The first is a direct creator-profile answer, the second requires actual inference.

The existing UI sends a command request before each ordinary inference request. The old gateway charged both against one bucket (burst 3). This replacement gives chat and analysis distinct bounded budgets: 6 chat requests/minute (burst 3), 12 command/report/surface requests/minute (burst 6), one in-flight chat and one in-flight analysis, at most 24 total requests and 22 ordinary concurrent requests, general rate 30/sec burst 60. Existing allowlist and body size checks remain. Responses identify the limit reached and include Retry-After. These are global demonstration safeguards, not production security guarantees.

Seven synthetic ASGI tests passed; Python syntax compiled. Actual Ollama performance and Cloudflare request completion were not tested. The cause of the screenshot's specific 429 is not independently confirmed. A long inference may still time out or occupy the single chat slot. If that happens inspect the public Python terminal and test Ollama locally. No changes to the isolated release or scene files are needed.
