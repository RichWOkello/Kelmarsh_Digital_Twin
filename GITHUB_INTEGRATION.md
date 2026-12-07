# GitHub creator integration

Apply this patch after the Engineering Edition, automatic satellite landscape and assistant connection repair, satellite retrieval repair, and creator wording update. It replaces app.py, source/project_assistant.py and digital_twin/index.html based on those packages, and adds the public GitHub metadata module, independent browser assets and tests. It does not replace main.js, scene.js, imagery, models, release data, or .gitignore.

The creator section displays links to RichWOkello and Kelmarsh_Digital_Twin, an avatar and public bio if available, public repository count, stars, forks, primary language and last push time. Unknown values remain unavailable, not zero. The server caches unauthenticated GitHub REST API results for 15 minutes, including failed retrievals, to limit requests. This does not fetch commit history or count commits. No access token is required and no project data or chatbot question is sent to GitHub. The assistant includes the confirmed links in its creator profile and retrieves public metadata for relevant GitHub questions.

Restart the server: `python -m uvicorn app:app --port 8014`. Hard-refresh the browser. Open About the creator. For an API check, visit http://127.0.0.1:8014/api/github-profile. Test the chatbot with `GitHub link` and `How many stars does the GitHub repository have?` (the latter requires working Ollama).

Verification: targeted Python tests with mocked metadata, cache, offline fallback and assistant retrieval; JavaScript syntax check and Python compilation. No actual live GitHub request, browser layout or Llama inference was executed for this patch. Review the local changes before publishing. The complete local project may differ from the source reconstructed from earlier upgrades.
