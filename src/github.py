import json
import subprocess
from dataclasses import dataclass


# Triggers — developer applies these to request work.
LABEL_SPEC_READY = "spec-ready"
LABEL_IMPLEMENT_READY = "implement-ready"

# Lock — set while a subagent is running against this issue.
LABEL_PROCESSING = "agent-processing"

# Terminal states.
LABEL_SPEC_DONE = "agent-spec-done"
LABEL_PR_OPENED = "agent-pr-opened"
LABEL_FAILED = "agent-failed"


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
    """Create the trigger/state labels if they don't exist. Safe every tick."""
    for label, color, desc in [
        (LABEL_SPEC_READY, "0075ca", "Request the spec-writer subagent"),
        (LABEL_IMPLEMENT_READY, "d876e3", "Request the implementer subagent"),
        (LABEL_PROCESSING, "fbca04", "A subagent is currently working on this issue"),
        (LABEL_SPEC_DONE, "c2e0c6", "Spec-writer completed successfully"),
        (LABEL_PR_OPENED, "0e8a16", "Implementer opened a PR for this issue"),
        (LABEL_FAILED, "b60205", "Subagent failed — clear this label to retry"),
    ]:
        _gh(
            "label", "create", label,
            "--repo", repo,
            "--color", color,
            "--description", desc,
            "--force",
            check=False,
        )
