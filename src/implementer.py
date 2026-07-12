from anthropic import Anthropic

from .agent_runner import run_agent
from .config import Config
from .github import Issue


SYSTEM_PROMPT = """You are an implementation agent. Your job: implement an OpenSpec change proposal that was drafted on a branch, then open a draft PR.

You have shell + file tools. The repository is at {repo_path} and the spec branch `{branch}` is already checked out.

Do exactly this:
1. Read the OpenSpec change proposal on this branch (proposal.md, tasks.md, spec deltas). Understand what needs to be built.
2. Implement the change: edit source files, add new files as needed.
3. Run the project's test suite. If tests fail because of your changes, fix them. If tests were already failing before your changes, note it in the PR body but don't try to fix unrelated failures.
4. Commit your work with a clear message referencing #{issue_number}.
5. Push the branch.
6. Open a DRAFT PR with `gh pr create --draft --title "..." --body "..."`. The body must include `Closes #{issue_number}`.
7. Reply with exactly the PR URL on its own line, prefixed with `PR: `.

If anything fails and you cannot recover, reply with `FAILED: <reason>` and stop."""


USER_TEMPLATE = """Implement the spec on branch `{branch}` for issue #{number}: {title}"""


def run(cfg: Config, repo_path: str, issue: Issue, branch: str) -> str:
    client = Anthropic(api_key=cfg.anthropic_api_key, timeout=3600)

    final_text = run_agent(
        client=client,
        model=cfg.implementer_model,
        effort=cfg.implementer_effort,
        max_tokens=64000,
        system=SYSTEM_PROMPT.format(
            repo_path=repo_path, branch=branch, issue_number=issue.number
        ),
        user_message=USER_TEMPLATE.format(
            branch=branch, number=issue.number, title=issue.title
        ),
    )

    for line in final_text.splitlines():
        if line.startswith("PR: "):
            return line.removeprefix("PR: ").strip()
        if line.startswith("FAILED: "):
            raise RuntimeError(f"implementer failed: {line.removeprefix('FAILED: ')}")

    raise RuntimeError(f"implementer did not report a PR URL; last text:\n{final_text}")
