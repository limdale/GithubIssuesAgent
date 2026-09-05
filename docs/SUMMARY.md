# Project summary

Automated GitHub issue → OpenSpec proposal → PR pipeline. Runs bare-metal on the host, invoked on a cron. Delegates the real agentic work (spec drafting + code implementation) to the `opencode` CLI, which routes through the OpenCode Zen provider (paid via the OpenCode Go subscription).

## What it does, one run

1. `scripts/run.sh` sources `.env` and runs `python -m src.checker`.
2. `checker.py` lists open GitHub issues for `$REPO` via `gh`.
3. `filter.py` keeps only issues without any `agent-*` label.
4. For each such issue:
   - Re-fetch the issue (double-check lock — narrows the race with a concurrent tick).
   - Label it `agent-processing`.
   - Clone `$REPO` fresh into `./tmp/repo/` (wiped every run).
   - `spec_writer.py` runs `opencode run` in the cloned repo — drafts an OpenSpec proposal on branch `agent/issue-<N>-spec`, commits locally, returns the branch name.
   - `checker.py` pushes that branch to origin.
   - `implementer.py` runs `opencode run` on the same repo — reads the spec, implements it, runs tests, commits, pushes, opens a **draft PR** with `Closes #<N>`.
   - On success: transition label `agent-processing` → `agent-pr-opened` and comment the PR URL on the issue.
   - On any exception: transition to `agent-failed` and comment the error + traceback on the issue.

## File layout

```
/Users/dale/Projects/agents/
├── .env / .env.example       # config
├── .gitignore                # ignores tmp/, .venv, __pycache__, .env, etc.
├── pyproject.toml            # zero runtime deps; just `pip install -e .`
├── scripts/
│   └── run.sh                # sources .env, runs `python -m src.checker`
├── src/
│   ├── __init__.py
│   ├── checker.py            # entry point: poll → filter → orchestrate → labels
│   ├── config.py             # env → dataclass
│   ├── filter.py             # swappable issue predicate (default: no agent-* label)
│   ├── github.py             # thin wrappers over `gh` CLI + label constants
│   ├── spec_writer.py        # subprocess wrapper: opencode → openspec proposal
│   ├── implementer.py        # subprocess wrapper: opencode → PR
│   └── _opencode.py          # shared helper: runs `opencode run` with live-tee output
├── tmp/                      # gitignored; per-run clone lives at tmp/repo/
└── docs/
    └── SUMMARY.md            # this file
```

## Label state machine

Labels are auto-created on first run (`github.ensure_labels_exist`).

- **no `agent-*` label** — eligible for processing.
- **`agent-processing`** — soft lock; issue is being worked on right now.
- **`agent-pr-opened`** — terminal success. PR URL is commented on the issue.
- **`agent-failed`** — terminal failure. Traceback commented on the issue.

To reprocess a failed issue, manually remove the `agent-failed` label.

## Configuration (`.env`)

```
GH_TOKEN=...                                    # needs repo write + PR create
REPO=owner/repo                                 # target repo
GIT_AUTHOR_NAME="Issue Agent"                   # quoted — spaces would break `source .env`
GIT_AUTHOR_EMAIL=bot@example.com

SPEC_WRITER_MODEL=opencode-go/deepseek-v4-flash # cheap, plenty smart for drafting
IMPLEMENTER_MODEL=opencode-go/kimi-k2.7-code    # coding-specialized
```

`work_dir` defaults to `tmp/repo` (project-relative). Override with `WORK_DIR=...` env if you ever want to change it — currently not exposed but easy to add.

Opencode auth is **not** in `.env`. Auth lives in `~/.local/share/opencode/auth.json`, populated once on the host via:

```
opencode auth login --provider opencode-go
```

## How to run

**One-time setup:**
```
cd /Users/dale/Projects/agents
python3.12 -m venv .venv
.venv/bin/pip install -e .
cp .env.example .env         # fill in values
gh auth login                # if you haven't
opencode auth login --provider opencode-go
```

**Manual run:**
```
./scripts/run.sh
```

**Cron:**
```
*/10 * * * * /Users/dale/Projects/agents/scripts/run.sh >> /Users/dale/Projects/agents/checker.log 2>&1
```

## Key design decisions and why

- **opencode owns the tool loop.** We used to have a custom Anthropic tool loop (`agent_runner.py`, `tools.py` with `bash`/`read`/`write`/`edit`). Dropped in favor of shelling out to `opencode run` — opencode already provides a battle-tested agent runtime with all those tools, and this lets us swap models freely without maintaining provider abstractions.
- **OpenCode Zen instead of Anthropic API.** Flat $10/month cap on Zen vs pay-per-token on the Anthropic API. Even a handful of Opus 4.7 runs per week exceeds that.
- **Fire-and-forget invocation.** No long-running daemon. Each cron tick starts fresh, exits when done. Simpler than Docker or a persistent service.
- **State lives on GitHub labels, not local disk.** Container/machine can be wiped anytime — the labels tell us what's already been done.
- **Docker was tried, then removed.** Overkill for a bare-metal single-machine cron. All setup is now on the host.
- **Absolute path passed to `opencode --dir`.** Relative paths get resolved by the child process relative to *its* cwd, which meant `--dir tmp/repo` became `tmp/repo/tmp/repo` and opencode fell back to scanning upward — which found *this* project instead of the clone. Fixed by resolving to absolute in `_opencode.py`.
- **spec_writer does not push.** The orchestrator (`checker.py`) explicitly pushes the spec branch after `spec_writer.run()` returns. Ensures the spec exists on origin even if the agent forgot step 6, and gives us a checkpoint before the more expensive implementer run.

## Known gaps

1. **Concurrency lock is soft.** Two simultaneous ticks could both pick the same issue in the millisecond window between "re-fetch" and "add label." Rare, but possible. A real fix would need a comment-based lock or an atomic label-with-check API (which GitHub doesn't offer).
2. **No cost visibility.** OpenCode Zen limits are checked by opencode itself; we don't parse its output for spend. If we hit the monthly cap mid-run, we'd see a failure — recoverable, but not proactive.
3. **Sequential per tick.** If 5 issues arrive at once, they process one after the other. Fine now; parallelize when it hurts.
4. **No test framework.** Nothing has automated tests. Everything's verified by running against a test repo.
5. **`gh repo clone` uses gh's stored auth.** If you use multiple GitHub accounts, make sure `gh auth status` points at the one that owns the token in `GH_TOKEN`.
6. **The `openspec` npm package name** in earlier Dockerfile setup was `@fission-ai/openspec` — verify it's still what you have installed globally on the host (`npm ls -g openspec` or similar).

## Ideas we considered and set aside

Full write-ups for each:

- **Agent-agnostic LLM provider abstraction** — [`docs/stashed-agent-agnostic.md`](./stashed-agent-agnostic.md). Superseded by opencode owning the tool loop; revisit if we ever pull the loop back in-process.
- **Docker packaging** — [`docs/stashed-docker.md`](./stashed-docker.md). Dropped in favor of bare-metal cron; revisit when moving off the laptop (VPS, CI, cloud VM).
- **Context enrichment (issue comments + git tags)** — [`docs/stashed-context-enrichment.md`](./stashed-context-enrichment.md). Feed spec_writer more than just the issue OP so it doesn't miss context from the comment thread.

Not written up:

- **Local models via Ollama for the implementer** to eliminate all API cost. Deemed too risky — local model tool-calling quality is materially worse than hosted for agentic coding.
- **Triage step** — Haiku (or Zen's cheapest model) classifies an issue as "actionable" vs "needs human" before the expensive implementer runs. Would drop into `filter.py` naturally.

## What to check when returning to this project

- `git log --oneline -20` for recent changes.
- `./scripts/run.sh` on a low-stakes test repo to verify end-to-end still works.
- OpenCode Zen dashboard for usage against the monthly cap.
- Any open PRs from prior runs that need review.
