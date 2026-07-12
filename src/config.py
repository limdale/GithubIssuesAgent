import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    anthropic_api_key: str
    gh_token: str
    repo: str
    git_author_name: str
    git_author_email: str
    spec_writer_model: str
    spec_writer_effort: str
    implementer_model: str
    implementer_effort: str
    work_dir: str = "/tmp/agent-work"

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            anthropic_api_key=os.environ["ANTHROPIC_API_KEY"],
            gh_token=os.environ["GH_TOKEN"],
            repo=os.environ["REPO"],
            git_author_name=os.environ.get("GIT_AUTHOR_NAME", "Issue Agent"),
            git_author_email=os.environ.get("GIT_AUTHOR_EMAIL", "bot@example.com"),
            spec_writer_model=os.environ.get("SPEC_WRITER_MODEL", "claude-sonnet-4-6"),
            spec_writer_effort=os.environ.get("SPEC_WRITER_EFFORT", "high"),
            implementer_model=os.environ.get("IMPLEMENTER_MODEL", "claude-opus-4-7"),
            implementer_effort=os.environ.get("IMPLEMENTER_EFFORT", "xhigh"),
        )
