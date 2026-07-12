import subprocess

from .config import Config
from .github import Issue


PROMPT_TEMPLATE = """You are an implementation agent. Implement the OpenSpec change proposal drafted on the current branch, then open a draft PR.

The repository is at your current working directory. The spec branch `{branch}` is already checked out.

Do exactly this:
1. Read the OpenSpec change proposal on this branch (proposal.md, tasks.md, spec deltas). Understand what needs to be built.
2. Implement the change: edit source files, add new files as needed.
3. Run the project's test suite. If tests fail because of your changes, fix them. If tests were already failing before your changes, note it in the PR body but don't try to fix unrelated failures.
4. Commit your work with a clear message referencing #{issue_number}.
5. Push the branch.
6. Open a DRAFT PR with `gh pr create --draft --title "..." --body "..."`. The body must include `Closes #{issue_number}`.
7. Reply with exactly the PR URL on its own line, prefixed with `PR: `.

If anything fails and you cannot recover, reply with `FAILED: <reason>` and stop.

Issue #{number}: {title}
"""


def run(cfg: Config, repo_path: str, issue: Issue, branch: str) -> str:
    prompt = PROMPT_TEMPLATE.format(
        branch=branch,
        issue_number=issue.number,
        number=issue.number,
        title=issue.title,
    )

    result = subprocess.run(
        [
            "opencode", "run", prompt,
            "--auto",
            "--model", cfg.implementer_model,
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
        if line.startswith("PR: "):
            return line.removeprefix("PR: ").strip()
        if line.startswith("FAILED: "):
            raise RuntimeError(f"implementer failed: {line.removeprefix('FAILED: ')}")

    raise RuntimeError(f"implementer did not report a PR URL; output:\n{result.stdout}")
