import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    gh_token: str
    repo: str
    git_author_name: str
    git_author_email: str
    spec_writer_model: str
    implementer_model: str
    work_dir: str = "/tmp/agent-work"

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            gh_token=os.environ["GH_TOKEN"],
            repo=os.environ["REPO"],
            git_author_name=os.environ.get("GIT_AUTHOR_NAME", "Issue Agent"),
            git_author_email=os.environ.get("GIT_AUTHOR_EMAIL", "bot@example.com"),
            spec_writer_model=os.environ["SPEC_WRITER_MODEL"],
            implementer_model=os.environ["IMPLEMENTER_MODEL"],
        )
