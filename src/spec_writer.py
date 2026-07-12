import subprocess

from .config import Config
from .github import Issue


PROMPT_TEMPLATE = """You are an OpenSpec spec-writer. Turn the GitHub issue below into an OpenSpec change proposal on a new branch.

The repository is at your current working directory (default branch checked out, up to date). OpenSpec is installed and initialized in the repo.

Do exactly this:
1. Create branch `agent/issue-{issue_number}-spec` from the default branch.
2. Run `openspec add` to draft a change proposal from the issue description below. Name the change something descriptive derived from the issue title.
3. Fill in the proposal files (proposal.md, tasks.md, spec deltas) based on the issue. Be concrete but not exhaustive — the implementer agent will read this next.
4. Run `openspec validate <change-name>` and fix any errors.
5. Commit with message: `spec: draft change for #{issue_number}`.
6. Push the branch to origin.
7. Reply with exactly the branch name on its own line, prefixed with `BRANCH: `.

If anything fails and you cannot recover, reply with `FAILED: <reason>` and stop.

Issue #{number}: {title}

{body}
"""


def run(cfg: Config, repo_path: str, issue: Issue) -> str:
    prompt = PROMPT_TEMPLATE.format(
        issue_number=issue.number,
        number=issue.number,
        title=issue.title,
        body=issue.body,
    )

    result = subprocess.run(
        [
            "opencode", "run", prompt,
            "--auto",
            "--model", cfg.spec_writer_model,
        ],
        cwd=repo_path,
        capture_output=True,
        text=True,
        timeout=3600,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"opencode exited {result.returncode}\n"
            f"--- stdout ---\n{result.stdout}\n"
            f"--- stderr ---\n{result.stderr}"
        )

    for line in result.stdout.splitlines():
        if line.startswith("BRANCH: "):
            return line.removeprefix("BRANCH: ").strip()
        if line.startswith("FAILED: "):
            raise RuntimeError(f"spec-writer failed: {line.removeprefix('FAILED: ')}")

    raise RuntimeError(f"spec-writer did not report a branch; output:\n{result.stdout}")
