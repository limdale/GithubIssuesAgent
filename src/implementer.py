import argparse
import os
import sys

from . import github, repo
from ._opencode import run_opencode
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

    stdout = run_opencode(
        agent="implementer",
        model=cfg.implementer_model,
        prompt=prompt,
        cwd=repo_path,
    )

    for line in stdout.splitlines():
        if line.startswith("PR: "):
            pr_url = line.removeprefix("PR: ").strip()
            print(f"[implementer] resolved PR: {pr_url}", flush=True)
            return pr_url
        if line.startswith("FAILED: "):
            raise RuntimeError(f"implementer: {line.removeprefix('FAILED: ')}")

    raise RuntimeError(f"implementer: did not report a PR URL; output:\n{stdout}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run implementer on a single issue, standalone."
    )
    parser.add_argument("issue_number", type=int, help="GitHub issue number")
    parser.add_argument(
        "--branch",
        help="Spec branch to implement on. Defaults to agent/issue-<N>-spec.",
    )
    parser.add_argument(
        "--repo-path",
        help="Use an existing clone at this path instead of cloning fresh.",
    )
    args = parser.parse_args()

    cfg = Config.from_env()
    os.environ["GH_TOKEN"] = cfg.gh_token

    issue = github.get_issue(cfg.repo, args.issue_number)
    branch = args.branch or f"agent/issue-{args.issue_number}-spec"
    repo_path = args.repo_path or repo.clone_repo(cfg)
    repo.checkout_branch(repo_path, branch)

    pr_url = run(cfg, repo_path, issue, branch)
    print(f"PR: {pr_url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
