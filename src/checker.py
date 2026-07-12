import os
import shutil
import subprocess
import sys
import traceback
from pathlib import Path

from . import github, spec_writer, implementer
from .config import Config
from .filter import select_issues
from .github import (
    LABEL_PROCESSING, LABEL_PR_OPENED, LABEL_FAILED, STATE_LABELS,
)


def _clone_repo(cfg: Config) -> str:
    """Clone the repo into a fresh work dir and return the path."""
    work = Path(cfg.work_dir)
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)

    subprocess.run(
        ["gh", "repo", "clone", cfg.repo, str(work)],
        check=True, capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(work), "config", "user.name", cfg.git_author_name],
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(work), "config", "user.email", cfg.git_author_email],
        check=True,
    )
    return str(work)


def _push_branch(repo_path: str, branch: str) -> None:
    print(f"[checker] pushing branch {branch} to origin", flush=True)
    result = subprocess.run(
        ["git", "-C", repo_path, "push", "-u", "origin", branch],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"git push failed (exit {result.returncode})\n"
            f"--- stdout ---\n{result.stdout}\n"
            f"--- stderr ---\n{result.stderr}"
        )


def _process(cfg: Config, issue: github.Issue) -> None:
    fresh = github.get_issue(cfg.repo, issue.number)
    if STATE_LABELS & set(fresh.labels):
        print(f"issue #{issue.number} already has a state label; skipping")
        return

    github.add_label(cfg.repo, issue.number, LABEL_PROCESSING)
    try:
        repo_path = _clone_repo(cfg)
        branch = spec_writer.run(cfg, repo_path, issue)
        _push_branch(repo_path, branch)
        pr_url = implementer.run(cfg, repo_path, issue, branch)
        github.transition_label(cfg.repo, issue.number, LABEL_PROCESSING, LABEL_PR_OPENED)
        github.comment(cfg.repo, issue.number, f"Opened draft PR: {pr_url}")
    except Exception as e:
        tb = traceback.format_exc()
        github.transition_label(cfg.repo, issue.number, LABEL_PROCESSING, LABEL_FAILED)
        github.comment(
            cfg.repo, issue.number,
            f"Agent processing failed:\n\n```\n{e}\n```\n\n<details><summary>trace</summary>\n\n```\n{tb}\n```\n</details>",
        )


def main() -> int:
    cfg = Config.from_env()
    os.environ["GH_TOKEN"] = cfg.gh_token

    github.ensure_labels_exist(cfg.repo)
    issues = select_issues(github.list_open_issues(cfg.repo))
    if not issues:
        print("no new issues")
        return 0

    print(f"processing {len(issues)} issue(s)")
    for issue in issues:
        print(f"--- issue #{issue.number}: {issue.title}")
        _process(cfg, issue)
    return 0


if __name__ == "__main__":
    sys.exit(main())
