from .github import Issue, STATE_LABELS


def select_issues(issues: list[Issue]) -> list[Issue]:
    """Default filter: any issue with no agent-* label.

    Swap this out for label-gated processing (e.g. require 'agent-ready') by
    changing the predicate below. The checker only calls this function.
    """
    return [i for i in issues if not (STATE_LABELS & set(i.labels))]
