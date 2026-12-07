# Kelmarsh public deployment

This is an additive deployment patch for the published Engineering Edition. It does not modify the existing app, training pipeline, `.gitignore`, or local release. It has not been deployed. The public copy needs a reviewed serving release and a Linux server with Docker Compose. A suggested starting size is x86-64, 8 virtual CPUs, 16 GB RAM, 80 GB or more disk after measuring the release; CPU-only Llama may still be slow. Increase resources if load testing requires it. A domain and DNS A record pointing to the server are required for the documented HTTPS setup. Keep SSH restricted to the administrator and expose only ports 80/443 for the website. Do not expose Ollama or the backend ports.

## On your Windows computer

From the existing project root, in the activated Python environment:

```powershell
python -m scripts.prepare_public_release
```

This is inspection only. Review the listed manifest, event descriptions, feature disposition and imagery attribution; verify the licence for every included source. The serving data is derived from CC BY 4.0 Kelmarsh data; additional terrain and imagery require their own attribution. The model archive is trusted local output. The export omits raw files, local review.json, audit_status.json and unreviewed audit inventories; assistant answers relying exclusively on those sources may be less complete. The manifest may contain the public creator/reviewer name. Never upload confidential data. If the actual release is absent, stop rather than fabricate data.

```powershell
python -m scripts.prepare_public_release --export
```

The archive is written to the parent folder (`Desktop` in the current installation). Exact local versions of core numerical and serving dependencies are exported to reduce cross-platform joblib version mismatch; Linux wheel availability and successful model deserialization must be verified on the host. This exporter refuses sequence-enabled releases: those need a compatible PyTorch environment. The local files remain intact. Do not add the archive to Git.

Review and commit the new deployment source files in Git:

```bash
git add Dockerfile.public Dockerfile.public.dockerignore compose.public.yml deploy/ scripts/prepare_public_release.py
git diff --cached --stat
git commit -m "Prepare secure public deployment"
git push
```

## On your Ubuntu hosting server

Create a server and a non-root sudo administrator with SSH key access. Install Docker Engine and the Compose plugin following https://docs.docker.com/engine/install/ubuntu/ . The commands below assume the admin has authorized Docker access (membership of the Docker group is root-equivalent; use sudo for Docker commands if preferred).

Clone the public repository into your home directory:

```bash
git clone https://github.com/RichWOkello/Kelmarsh_Digital_Twin.git ~/kelmarsh
```

From your Windows PowerShell terminal, replace the placeholders with your server administrator and IP address:

```powershell
scp "$env:USERPROFILE\Desktop\Kelmarsh_Public_Release.tar.gz" ADMIN@SERVER_IP:~/kelmarsh-release.tar.gz
```

Back on your server, extract only your own trusted export into the cloned repository:

```bash
cd ~/kelmarsh
tar -tzf ~/kelmarsh-release.tar.gz | head -20
tar -xzf ~/kelmarsh-release.tar.gz
chmod -R a+rX public/release
chmod a+r deploy/serving-lock.txt

docker compose --env-file deploy/runtime.env -f compose.public.yml config --quiet
docker compose --env-file deploy/runtime.env -f compose.public.yml up -d --build
docker compose --env-file deploy/runtime.env -f compose.public.yml exec ollama ollama pull llama3.2:3b
curl -fsS http://127.0.0.1:7860/api/status
```

Confirm `ready: true`. Inspect logs and smoke-test the actual Llama model and release BEFORE exposing the site:

```bash
docker compose --env-file deploy/runtime.env -f compose.public.yml exec ollama ollama run llama3.2:3b 'Reply OK'
docker compose --env-file deploy/runtime.env -f compose.public.yml logs --tail=80 dashboard ollama
```

You can preview privately from Windows, with an SSH connection running:

```powershell
ssh -N -L 17860:127.0.0.1:7860 ADMIN@SERVER_IP
```

Visit http://127.0.0.1:17860 in a browser. Test historical frame, all six turbines, charts, surfaces and chatbot questions. If models fail with dependency mismatch, fix the serving environment rather than retraining or suppressing warnings. If release content is licensed and privacy-reviewed, check daylight/night rendering and weather. Public users must not upload confidential measurements. Confirm credits for terrain and imagery.

## Enable public HTTPS

Use your own domain/subdomain, point its A record at the server, and open TCP 80 and 443 in the hosting firewall. Set the actual domain before starting the public profile:

```bash
export KELMARSH_DOMAIN=YOUR_ACTUAL_DOMAIN
docker compose --env-file deploy/runtime.env -f compose.public.yml --profile public up -d
```

Caddy handles TLS certificates for the domain when DNS and port access are correct. Verify from a phone using mobile data and test a real model-generated reply, not only creator attribution. The public gateway limits request size, general traffic and expensive actions; expensive actions share one concurrent slot and six requests/minute with a small burst. Users may receive 429 when busy. This is intentionally conservative for a small CPU-only portfolio deployment; not an enterprise security or availability guarantee. Add authentication or a stronger abuse-management layer if public traffic grows. Review server logs, memory and disk; pin the tested container image digests before long-term use. Docker images in this template use rolling tags and have not been run in the authoring environment. Public chatbot responses may be slow and can be incorrect. Do not claim live farm telemetry, manufacturer-approved control or completed scientific experiments.

Add the verified HTTPS URL to the GitHub About website field and README only after the external test succeeds.
