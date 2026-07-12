import json
import subprocess
from dataclasses import dataclass


LABEL_PROCESSING = "agent-processing"
LABEL_PR_OPENED = "agent-pr-opened"
LABEL_FAILED = "agent-failed"
STATE_LABELS = {LABEL_PROCESSING, LABEL_PR_OPENED, LABEL_FAILED}


@dataclass(frozen=True)
class Issue:
    number: int
    title: str
    body: str
    labels: list[str]


def _gh(*args: str, check: bool = True) -> str:
    result = subprocess.run(
        ["gh", *args], capture_output=True, text=True, check=check
    )
    return result.stdout


def list_open_issues(repo: str) -> list[Issue]:
    out = _gh(
        "issue", "list",
        "--repo", repo,
        "--state", "open",
        "--limit", "100",
        "--json", "number,title,body,labels",
    )
    raw = json.loads(out)
    return [
        Issue(
            number=item["number"],
            title=item["title"],
            body=item.get("body") or "",
            labels=[l["name"] for l in item.get("labels", [])],
        )
        for item in raw
    ]


def get_issue(repo: str, number: int) -> Issue:
    out = _gh(
        "issue", "view", str(number),
        "--repo", repo,
        "--json", "number,title,body,labels",
    )
    item = json.loads(out)
    return Issue(
        number=item["number"],
        title=item["title"],
        body=item.get("body") or "",
        labels=[l["name"] for l in item.get("labels", [])],
    )


def add_label(repo: str, issue_number: int, label: str) -> None:
    _gh("issue", "edit", str(issue_number), "--repo", repo, "--add-label", label)


def remove_label(repo: str, issue_number: int, label: str) -> None:
    _gh(
        "issue", "edit", str(issue_number),
        "--repo", repo, "--remove-label", label,
        check=False,
    )


def transition_label(repo: str, issue_number: int, remove: str, add: str) -> None:
    remove_label(repo, issue_number, remove)
    add_label(repo, issue_number, add)


def comment(repo: str, issue_number: int, body: str) -> None:
    _gh("issue", "comment", str(issue_number), "--repo", repo, "--body", body)


def ensure_labels_exist(repo: str) -> None:
    """Create the agent-* labels if they don't exist. Safe to call every tick."""
    for label, color, desc in [
        (LABEL_PROCESSING, "fbca04", "Being processed by the issue agent"),
        (LABEL_PR_OPENED, "0e8a16", "PR opened by the issue agent"),
        (LABEL_FAILED, "b60205", "Issue agent failed to process this issue"),
    ]:
        _gh(
            "label", "create", label,
            "--repo", repo,
            "--color", color,
            "--description", desc,
            "--force",
            check=False,
        )
