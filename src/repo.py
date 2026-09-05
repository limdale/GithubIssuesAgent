import shutil
import subprocess
from pathlib import Path

from .config import Config


def clone_repo(cfg: Config) -> str:
    """Clone the target repo into a fresh work dir and return the path."""
    work = Path(cfg.work_dir)
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)

    print(f"[repo] cloning {cfg.repo} into {work}", flush=True)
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


def push_branch(repo_path: str, branch: str) -> None:
    print(f"[repo] pushing branch {branch} to origin", flush=True)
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


def get_head_sha(repo_path: str) -> str:
    result = subprocess.run(
        ["git", "-C", repo_path, "rev-parse", "HEAD"],
        check=True, capture_output=True, text=True,
    )
    return result.stdout.strip()


def checkout_branch(repo_path: str, branch: str) -> None:
    """Ensure `branch` is checked out. Fetches from origin first."""
    print(f"[repo] checking out branch {branch}", flush=True)
    subprocess.run(
        ["git", "-C", repo_path, "fetch", "origin", branch],
        check=True, capture_output=True,
    )
    subprocess.run(
        ["git", "-C", repo_path, "checkout", branch],
        check=True, capture_output=True,
    )
