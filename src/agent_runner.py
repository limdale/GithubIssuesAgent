from anthropic import Anthropic

from .tools import TOOL_SCHEMAS, execute_tool


def run_agent(
    client: Anthropic,
    model: str,
    effort: str,
    max_tokens: int,
    system: str,
    user_message: str,
) -> str:
    """Manual agentic loop with streaming (required for large max_tokens).

    Returns the final assistant text.
    """
    messages: list[dict] = [{"role": "user", "content": user_message}]
    final_text = ""

    while True:
        with client.messages.stream(
            model=model,
            max_tokens=max_tokens,
            thinking={"type": "adaptive"},
            output_config={"effort": effort},
            system=system,
            tools=TOOL_SCHEMAS,
            messages=messages,
        ) as stream:
            response = stream.get_final_message()

        for block in response.content:
            if block.type == "text":
                final_text = block.text

        if response.stop_reason == "end_turn":
            return final_text

        if response.stop_reason == "pause_turn":
            messages.append({"role": "assistant", "content": response.content})
            continue

        messages.append({"role": "assistant", "content": response.content})
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                result = execute_tool(block.name, block.input)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": result,
                })
        messages.append({"role": "user", "content": tool_results})
