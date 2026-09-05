# Stashed: Docker packaging

Status: **stashed** — dropped in favor of bare-metal execution on the host. Revisit if you want to move this off your laptop (VPS, CI runner, cloud VM).

## Why we dropped it

- We're running locally on macOS via cron for now.
- The extra Docker layer added friction (env-file mounts, volume mounts for opencode auth, container image maintenance) without benefit at this scale.
- Bare-metal is one shell script (`scripts/run.sh`) + a venv.

## When to revisit

- **Moving to a server.** Docker gives you reproducible deployment.
- **Multiple environments** (staging repo vs prod repo) — different containers with different env files.
- **CI-triggered runs** — most CI runners speak Docker natively.
- **Distributing to teammates** — one image vs "install python 3.12, gh, node, npm, openspec, opencode, ...".

## The design we had

### `Dockerfile`

```dockerfile
FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    curl \
    ca-certificates \
    gnupg \
    && curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg \
       | dd of=/usr/share/keyrings/githubcli-archive-keyring.gpg \
    && chmod go+r /usr/share/keyrings/githubcli-archive-keyring.gpg \
    && echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" \
       > /etc/apt/sources.list.d/github-cli.list \
    && apt-get update && apt-get install -y --no-install-recommends gh nodejs npm \
    && rm -rf /var/lib/apt/lists/*

RUN npm install -g @fission-ai/openspec@latest opencode-ai@latest

WORKDIR /app

COPY pyproject.toml ./
RUN pip install --no-cache-dir -e .

COPY src ./src

ENV PYTHONUNBUFFERED=1

ENTRYPOINT ["python", "-m", "src.checker"]
```

### `compose.yaml`

```yaml
services:
  checker:
    build: .
    image: issue-agents:latest
    env_file: .env
    volumes:
      # Mount host's opencode auth so the container inherits your Zen/Go login.
      # Run `opencode auth login --provider opencode-go` on the host once
      # before first use to populate ~/.local/share/opencode/auth.json.
      - ~/.local/share/opencode:/root/.local/share/opencode:ro
```

### `scripts/run.sh` (Docker variant)

```bash
#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose run --rm checker
```

### Cron entry

```
*/10 * * * * /Users/dale/Projects/agents/scripts/run.sh >> /var/log/issue-agents.log 2>&1
```

## Gotchas we hit or would hit

- **`docker compose up` is wrong for our shape.** We're a one-shot fire-and-forget process. Use `docker compose run --rm checker`; `up` would spam "exited 0" every tick.
- **The `--rm` flag matters.** Without it, every tick leaves a dead container in `docker ps -a`. Weekly cron cleanup or `--rm`.
- **OpenCode auth in the container.** Auth lives in `~/.local/share/opencode/auth.json` on the host after `opencode auth login`. Mount it read-only. Do NOT bake credentials into the image.
- **The provider key vs model prefix quirk.** Provider is `opencode-zen` but model IDs are prefixed `opencode-go/...` (Go is the subscription, Zen is the routed provider).
- **OpenSpec + opencode npm packages.** The exact package names — `@fission-ai/openspec` and `opencode-ai` — were educated guesses. Verify before build with `npm search openspec` and `npm search opencode`.

## Migration path (if we revive)

1. Restore `Dockerfile` and `compose.yaml` above.
2. Update `scripts/run.sh` to call `docker compose run --rm checker`.
3. Remove `.venv`-related setup from docs — no longer needed.
4. Optionally add a `.dockerignore` covering `.venv`, `tmp/`, `__pycache__`, `.env`.
5. Verify `opencode auth list` inside the container after mounting.
6. Cron entry stays the same; the shell script is the seam.
