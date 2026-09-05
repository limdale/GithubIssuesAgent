# Stashed: agent-agnostic LLM provider abstraction

Status: **stashed** — superseded (mostly) by delegating everything to `opencode`. Revisit only if we ever pull the agent loop back in-process.

## The original problem

Before we handed the agent loop to `opencode`, we had our own tool-runner in Python (`agent_runner.py`, `tools.py`) that called the Anthropic API directly. This meant:

- Swapping the LLM provider required editing Python.
- Different subagents (spec_writer vs implementer) couldn't easily use different providers.
- Anthropic-specific features (adaptive thinking, effort, prompt caching) were baked into the runner.

The idea was to introduce a thin `LLMProvider` protocol so:

1. **Swap the LLM provider per subagent.** Spec writer on Claude, implementer on GPT-5, or the other way around. Local LLM via Ollama for either.
2. **Keep the same tool loop.** The `spec_writer` and `implementer` *roles* stay the same; only the underlying model changes.

## Why it's stashed

Moving to `opencode` for the tool loop gave us provider-agnosticism for free — opencode already routes to any provider (Anthropic, OpenAI, Zen, Ollama, etc.) via its own auth + model config. We just pass a model string.

The abstraction would only be relevant again if we:
- Drop `opencode` and re-implement the tool loop in Python.
- Or want tighter control over Anthropic-specific features (adaptive thinking, prompt caching) that `opencode` doesn't expose.

## The design (for reference)

**Recommended approach if we revive this:** roll our own thin `LLMProvider` interface, use each provider's native SDK. Not LiteLLM.

Reasoning:
- The API surface we need is tiny: `(system, messages, tools) → (text, tool_calls, stop_reason)`. Every major provider supports this natively.
- LiteLLM adds a dep and an indirection layer. Its tool-calling normalization can be lossy.
- Anthropic-specific features are worth preserving without workarounds.
- Adding a new provider is ~50 lines.

### Architecture sketch

Three layers, replacing our old `agent_runner.py`:

**1. Abstract interface (`src/llm/base.py`)**

```python
class LLMSession(Protocol):
    def send(self, user_input) -> AssistantResponse: ...

class LLMProvider(Protocol):
    def start_session(self, system: str, tools: list[Tool]) -> LLMSession: ...

# Simple dataclasses:
Tool               # { name, description, input_schema }
ToolCall           # { id, name, input }
ToolResult         # { tool_call_id, content }
AssistantResponse  # { text, tool_calls, stop_reason }
```

Each **Session** owns its own conversation state internally. The runner only calls `session.send()`. This hides provider-specific message-format quirks inside the provider.

**2. Concrete providers**

- `src/llm/anthropic.py`
- `src/llm/openai.py`
- `src/llm/ollama.py`

Each wraps its native SDK, uses streaming, translates our normalized types to/from the provider's format. Provider-specific kwargs (thinking, effort, caching) go in the provider constructor.

**3. Factory (`src/llm/factory.py`)**

```python
make_provider(kind: str, model: str, **kwargs) -> LLMProvider
```

Routes `kind` to the right class.

**4. `agent_runner.py` becomes provider-agnostic**

```python
session = provider.start_session(system, tools)
response = session.send(user_message)
while response.stop_reason != "end_turn":
    if response.stop_reason == "pause_turn":
        response = session.send(None)
        continue
    results = [ToolResult(tc.id, execute_tool(tc.name, tc.input)) for tc in response.tool_calls]
    response = session.send(results)
return response.text
```

### Preserving Anthropic-specific features

`thinking`, `effort`, and prompt caching are wins we wouldn't want to lose. Approach: they're constructor args on `AnthropicProvider`, ignored by other providers.

Env vars use a provider-prefixed scheme:

```
SPEC_WRITER_PROVIDER=anthropic
SPEC_WRITER_MODEL=claude-sonnet-4-6
SPEC_WRITER_ANTHROPIC_THINKING=adaptive
SPEC_WRITER_ANTHROPIC_EFFORT=high

IMPLEMENTER_PROVIDER=openai
IMPLEMENTER_MODEL=gpt-5
IMPLEMENTER_OPENAI_REASONING_EFFORT=high
```

### Migration phases

1. **Add the abstraction, port Anthropic first.** Behavior should be identical.
2. **Add OpenAI provider.** Use `chat.completions.create(stream=True)` with tools.
3. **Add Ollama provider.** Native `/api/chat` — unlocks zero-cost local model runs.
4. **Add config plumbing.** Env vars, factory, docs.

### Risks

- **Tool-call streaming differences.** Anthropic emits tool_use blocks whole; OpenAI streams deltas. Provider handles it internally.
- **Local models struggle with tool calling.** Especially for the implementer role. Recommend keeping implementer on a strong model.
- **No unified cost tracking.** Each provider returns its own usage numbers.

### Open questions if we ever revisit

1. Which providers should ship in v1? Default proposal: Anthropic + OpenAI + Ollama.
2. Is "swap the whole agent program" in scope (e.g. plug in Aider)? Not hard to add — each subagent becomes a `Runner` protocol with `run(cfg, ...) -> result`.
3. Do we care about cost visibility across providers? If yes, normalize usage tracking as part of the interface.
4. Where does prompt caching go? Anthropic-specific for now, hidden inside `AnthropicProvider`. If OpenAI/Gemini add similar, lift into the interface.
