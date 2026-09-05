import os
import subprocess
import sys
import traceback
from datetime import datetime

from . import github
from .config import Config
from .github import (
    LABEL_FAILED, LABEL_IMPLEMENT_READY, LABEL_PROCESSING, LABEL_PR_OPENED,
    LABEL_SPEC_DONE, LABEL_SPEC_READY,
)


def _spawn(module: str, issue_number: int) -> None:
    """Run `python -m <module> <issue_number>` in a fresh subprocess.

    Streams the child's stdout/stderr directly to ours. Raises on non-zero exit.
    """
    print(f"[checker] spawning {module} for issue #{issue_number}", flush=True)
    result = subprocess.run(
        [sys.executable, "-m", module, str(issue_number)],
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"{module} exited {result.returncode}")


def _dispatch(
    cfg: Config,
    issue: github.Issue,
    module: str,
    trigger_label: str,
    success_label: str,
) -> None:
    """Run one subagent, managing labels around it.

    On success: remove trigger, transition processing → success terminal.
    On failure: leave trigger in place, transition processing → failed, comment
    traceback on the issue. Developer clears agent-failed to retry.
    """
    fresh = github.get_issue(cfg.repo, issue.number)
    if LABEL_PROCESSING in fresh.labels:
        print(f"issue #{issue.number}: already processing; skipping")
        return
    if LABEL_FAILED in fresh.labels:
        print(f"issue #{issue.number}: agent-failed set; clear it to retry")
        return

    github.add_label(cfg.repo, issue.number, LABEL_PROCESSING)
    try:
        _spawn(module, issue.number)
        github.remove_label(cfg.repo, issue.number, trigger_label)
        github.transition_label(cfg.repo, issue.number, LABEL_PROCESSING, success_label)
    except Exception as e:
        tb = traceback.format_exc()
        github.transition_label(cfg.repo, issue.number, LABEL_PROCESSING, LABEL_FAILED)
        github.comment(
            cfg.repo, issue.number,
            f"{module} failed:\n\n```\n{e}\n```\n\n<details><summary>trace</summary>\n\n```\n{tb}\n```\n</details>",
        )


def main() -> int:
    cfg = Config.from_env()
    os.environ["GH_TOKEN"] = cfg.gh_token

    github.ensure_labels_exist(cfg.repo)
    issues = github.list_open_issues(cfg.repo)

    dispatched = 0
    for issue in issues:
        if LABEL_SPEC_READY in issue.labels:
            print(f"--- issue #{issue.number}: {issue.title} (spec-ready)")
            _dispatch(cfg, issue, "src.spec_writer", LABEL_SPEC_READY, LABEL_SPEC_DONE)
            dispatched += 1
        if LABEL_IMPLEMENT_READY in issue.labels:
            print(f"--- issue #{issue.number}: {issue.title} (implement-ready)")
            _dispatch(cfg, issue, "src.implementer", LABEL_IMPLEMENT_READY, LABEL_PR_OPENED)
            dispatched += 1

    if dispatched == 0:
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{ts}] no new GitHub issues tagged spec-ready or implement-ready to process")
    return 0


if __name__ == "__main__":
    sys.exit(main())
