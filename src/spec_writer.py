from anthropic import Anthropic

from .agent_runner import run_agent
from .config import Config
from .github import Issue


SYSTEM_PROMPT = """You are an OpenSpec spec-writer agent. Your job: turn a GitHub issue into an OpenSpec change proposal on a new branch.

You have shell + file tools. The repository is already cloned at {repo_path} (default branch checked out, up to date). OpenSpec is installed and initialized in the repo.

Do exactly this:
1. Create branch `agent/issue-{issue_number}-spec` from the default branch.
2. Run `openspec add` (or equivalent) to draft a change proposal from the issue description below. Name the change something descriptive derived from the issue title.
3. Fill in the proposal files (proposal.md, tasks.md, spec deltas) based on the issue. Be concrete but not exhaustive — the implementer agent will read this next.
4. Run `openspec validate <change-name>` and fix any errors.
5. Commit with message: `spec: draft change for #{issue_number}`.
6. Push the branch to origin.
7. Reply with exactly the branch name on its own line, prefixed with `BRANCH: `.

If anything fails and you cannot recover, reply with `FAILED: <reason>` and stop."""


USER_TEMPLATE = """Issue #{number}: {title}

{body}"""


def run(cfg: Config, repo_path: str, issue: Issue) -> str:
    client = Anthropic(api_key=cfg.anthropic_api_key, timeout=3600)

    final_text = run_agent(
        client=client,
        model=cfg.spec_writer_model,
        effort=cfg.spec_writer_effort,
        max_tokens=32000,
        system=SYSTEM_PROMPT.format(repo_path=repo_path, issue_number=issue.number),
        user_message=USER_TEMPLATE.format(
            number=issue.number, title=issue.title, body=issue.body
        ),
    )

    for line in final_text.splitlines():
        if line.startswith("BRANCH: "):
            return line.removeprefix("BRANCH: ").strip()
        if line.startswith("FAILED: "):
            raise RuntimeError(f"spec-writer failed: {line.removeprefix('FAILED: ')}")

    raise RuntimeError(f"spec-writer did not report a branch; last text:\n{final_text}")
