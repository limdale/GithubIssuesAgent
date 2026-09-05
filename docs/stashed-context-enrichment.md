# Stashed: enrich spec_writer context with git tags and issue comments

Status: **stashed** — not yet needed. Revisit when we observe spec_writer missing context that was available on GitHub.

## The problem

Today `spec_writer` gets only `issue.title + issue.body` as context. That's often enough, but real issues frequently carry crucial context in places we're not looking:

- **Issue comments** — clarifications ("actually let's do X instead"), constraints raised by maintainers, decisions made in discussion, references to other issues/PRs.
- **Referenced issues / PRs** — `#123`, `owner/repo#456` links.
- **Git tags** — release milestones. If the issue implies "for the next 2.x release", the spec should know what version we're targeting.
- **Recent git history for related files** — what conventions does the codebase follow? What did the last person do?

Missing this context can produce specs that:
- Contradict decisions made in the comment thread.
- Duplicate discarded approaches.
- Miss version/compatibility constraints.

## The idea

Feed additional context to `spec_writer` so its proposal reflects the *actual* state of the discussion, not just the OP.

## Design options

### Option A: Always pull, add to prompt

Pre-fetch a fixed set of extras and stuff them into the prompt.

- `gh issue view N --comments --json comments` → include all comments verbatim.
- `git tag --sort=-creatordate | head -20` → include recent tags with dates.
- `gh issue view N --json body,comments,timelineItems` → also include timeline (linked PRs, cross-referenced issues).

**Pros:** simple, deterministic.
**Cons:** more tokens per run; may include noise (bot comments, reactions, off-topic tangents).

### Option B: Signal-driven — spec_writer decides

Give spec_writer tools (through opencode) to pull whatever it wants. Trust the agent.

But: opencode already has `bash`. The agent *could* run `gh issue view N --comments` on its own. The question is whether it knows to.

**Pros:** flexible, no waste.
**Cons:** relies on the agent thinking to look. Adding a nudge in the system prompt ("if the issue has comments, read them before drafting") gets us most of the way there for free.

### Option C: Filter-triggered pre-fetch

In `checker.py` or `filter.py`, check whether the issue has comments or referenced tags/PRs. If yes, pre-fetch and pass as extra context. Skip for issues with no signals.

**Pros:** middle ground — no waste for simple issues, full context for complex ones.
**Cons:** more code to maintain.

## Recommended approach

Start with a **tiny slice** of Option A:

1. Add `github.get_issue_comments(repo, number) -> list[str]` — one `gh issue view N --comments --json comments` call.
2. Enrich the `Issue` dataclass with `comments: list[str]`.
3. In `spec_writer.PROMPT_TEMPLATE`, add a section **only if comments exist**:

   ```
   Discussion in comments:
   {comments as bulleted list}
   ```

That covers 80% of the value with ~20 lines of code. Skip tags and timeline for now — no evidence they're the bottleneck.

## Later, if the tiny slice isn't enough

- Add referenced-issue resolution: parse `#N` mentions in body/comments, pull those too.
- Add git tag context: if an issue mentions a version, pull `git show <tag>` info.
- Filter noise: drop comments from known bots (`dependabot[bot]`, etc.), drop pure reactions.
- Add a system-prompt nudge to spec_writer: "If you need more context than what's provided, use `gh` and `git` to look."

## Implementation sketch

**`src/github.py`:**
```python
def get_issue_comments(repo: str, number: int) -> list[str]:
    out = _gh(
        "issue", "view", str(number),
        "--repo", repo,
        "--json", "comments",
    )
    data = json.loads(out)
    return [c["body"] for c in data.get("comments", [])]
```

**`src/github.py` (Issue dataclass):**
```python
@dataclass(frozen=True)
class Issue:
    number: int
    title: str
    body: str
    labels: list[str]
    comments: list[str] = field(default_factory=list)
```

**`src/checker.py` (in `_process`, after re-fetch):**
```python
comments = github.get_issue_comments(cfg.repo, issue.number)
issue = replace(issue, comments=comments)
```

**`src/spec_writer.py` prompt template:**
```
{comments_section}

Issue #{number}: {title}

{body}
```

Where `comments_section` is empty string if no comments, otherwise:
```
Discussion in comments:
- {comment 1}
- {comment 2}
...
```

## Open questions

- **Comment noise.** Do we filter bot comments (`user.login` ending in `[bot]`)? Do we care about reactions?
- **Order.** Newest-first (recent context wins) or chronological (natural reading order)?
- **Length cap.** What if there are 100 comments? Truncate or summarize? For now, punt — real issues rarely have that many.
- **Author signal.** Do we tag comments by author (maintainer vs random user)? Sometimes matters.

## When to actually build this

**Trigger:** we see a spec_writer output that clearly missed context that was in the issue's comment thread. Until then, this is speculative. Comments-in-prompt costs tokens even when unused.
