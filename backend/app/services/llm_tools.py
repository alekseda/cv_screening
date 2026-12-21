"""
Builds the tool-related request arguments for a "call exactly this one tool"
Claude request, adapted to the model being called.

Every Claude call in this codebase is a structured-extraction call: one tool,
and the answer is that tool's input. Older models (Claude 3.x and the 4.x
family - e.g. the Haiku 4.5 structuring tier) enforce that with a forced
`tool_choice={"type": "tool", ...}`. Newer models such as Claude Sonnet 5.5
reject forced tool choice with a 400 error, so for them we:

- send `tool_choice={"type": "auto"}` (every system prompt here already says
  "Always respond by calling the <name> tool"),
- mark the tool `strict: true` when its schema fits strict tool use's limits,
  so the tool input is guaranteed to match the schema, and
- send `thinking={"type": "between_tools"}`, the lowest thinking setting,
  which keeps these calls running without up-front thinking as they did on
  the older models (thinking is on by default on Sonnet 5.5 and counts
  toward max_tokens).

Callers still look for the tool_use block by type and treat its absence as a
failure, which also covers the auto case where the model answers without
calling the tool.

Strict tool use limits (see the Claude docs, "Structured outputs schema
rules"): at most 16 union-typed parameters (e.g. "type": ["string", "null"])
and 24 optional parameters per request, and no numeric/string length
constraints. The resume and JD schemas exceed the union limit, so their
callers pass strict=False.
"""
from typing import Any

# Model ID prefixes that accept a forced tool_choice. Anything else is treated
# as a newer model that needs the auto + strict path.
_FORCED_TOOL_CHOICE_PREFIXES = (
    "claude-3",
    "claude-haiku-4",
    "claude-sonnet-4",
    "claude-opus-4",
)


def supports_forced_tool_choice(model: str) -> bool:
    return model.startswith(_FORCED_TOOL_CHOICE_PREFIXES)


def _strict_schema(schema: Any) -> Any:
    """Returns a copy of a JSON schema with additionalProperties: false on
    every object, which strict tool use requires."""
    if isinstance(schema, dict):
        out = {key: _strict_schema(value) for key, value in schema.items()}
        if out.get("type") == "object":
            out["additionalProperties"] = False
        return out
    if isinstance(schema, list):
        return [_strict_schema(item) for item in schema]
    return schema


def tool_call_kwargs(model: str, tool: dict, *, strict: bool) -> dict[str, Any]:
    """Keyword arguments for client.messages.create that make the model answer
    by calling `tool`. Pass strict=True only for schemas within strict tool
    use's limits (see module docstring)."""
    if supports_forced_tool_choice(model):
        return {
            "tools": [tool],
            "tool_choice": {"type": "tool", "name": tool["name"]},
        }

    request_tool = dict(tool)
    if strict:
        request_tool["input_schema"] = _strict_schema(tool["input_schema"])
        request_tool["strict"] = True

    return {
        "tools": [request_tool],
        "tool_choice": {"type": "auto"},
        # Sent via extra_body so it works with the pinned anthropic SDK
        # version, which predates the `thinking` parameter.
        "extra_body": {"thinking": {"type": "between_tools"}},
    }
