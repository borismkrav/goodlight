"""Turn a Pydantic model into the JSON schema the Claude tool API accepts.

A tool definition sent to Claude carries an `input_schema`: the JSON
schema (field names, types, and which fields are required) the model fills
in when it calls the tool. Pydantic generates that schema, but puts nested
models under a `$defs` table and points at them with `$ref`. The Anthropic
tool API does not follow those pointers, so `build_tool_input_schema`
copies each definition into place and drops the `title` keys Pydantic adds.
`ShootScheduleService`, `LocationCandidateService`, `UserService`, and
`ToolRegistryService` all build tool definitions, so the walk lives here
and each of them calls it.
"""

from pydantic import BaseModel


def build_tool_input_schema(*, input_model: type[BaseModel]) -> dict:
    """Return `input_model` as a flat JSON schema with no `$ref` or `title`.

    Args:
        input_model: The Pydantic model whose fields become the tool
            arguments.

    Returns:
        The schema with every `$ref` replaced by its definition and every
        `title` key removed.
    """
    schema = input_model.model_json_schema()
    definitions = schema.pop("$defs", {})
    return _inline_refs(node=schema, definitions=definitions)


def _inline_refs(*, node: object, definitions: dict) -> object:
    """Replace every `$ref` under `node` with the definition it points to.

    `title` keys are dropped on the way because they repeat the field name
    and add tokens to every request without telling the model anything new.

    Args:
        node: The schema node being walked. A dict, a list, or a leaf.
        definitions: The `$defs` table removed from the root schema.

    Returns:
        The same node with references inlined and titles removed.
    """
    if isinstance(node, dict):
        if "$ref" in node:
            definition_name = str(node["$ref"]).rsplit(sep="/", maxsplit=1)[-1]
            return _inline_refs(
                node=definitions[definition_name],
                definitions=definitions,
            )
        return {
            key: _inline_refs(node=value, definitions=definitions)
            for key, value in node.items()
            if key != "title"
        }
    if isinstance(node, list):
        return [_inline_refs(node=item, definitions=definitions) for item in node]
    return node


# Keywords the strict tool schema rejects, with the words used to keep the
# rule visible to the model after the keyword is removed.
UNSUPPORTED_STRICT_KEYWORDS = {
    "minimum": "minimum {value}",
    "maximum": "maximum {value}",
    "exclusiveMinimum": "greater than {value}",
    "exclusiveMaximum": "less than {value}",
    "multipleOf": "multiple of {value}",
    "minLength": "at least {value} characters",
    "maxLength": "at most {value} characters",
    "minItems": "at least {value} items",
    "maxItems": "at most {value} items",
}


def forbid_extra_properties(*, node: object) -> object:
    """Add `additionalProperties: false` to every object schema under `node`.

    A tool sent with `strict: true` must say that its objects accept no
    keys beyond the listed ones. Pydantic leaves that out by default. The
    same schema may not carry value limits such as `minimum` or `maxItems`.
    Each one is removed and written into the node's `description` instead.
    Pydantic still enforces the limit when the arguments are validated.
    Every property is also listed as required. Under `strict`, the model
    writes only the required keys, so an optional field with a default
    would be left out even when the user's message states it. A field that
    may be absent is already typed as nullable, so the model sends `null`.

    Args:
        node: The schema node being walked. A dict, a list, or a leaf.

    Returns:
        The same node with every `"type": "object"` dict closed.
    """
    if isinstance(node, dict):
        closed_node = {
            key: forbid_extra_properties(node=value)
            for key, value in node.items()
            if key not in UNSUPPORTED_STRICT_KEYWORDS
        }
        limit_texts = [
            wording.format(value=node[keyword])
            for keyword, wording in UNSUPPORTED_STRICT_KEYWORDS.items()
            if keyword in node
        ]
        if limit_texts:
            existing_description = closed_node.get("description", "")
            limits_sentence = f"Limits: {', '.join(limit_texts)}."
            closed_node["description"] = f"{existing_description} {limits_sentence}".strip()
        if closed_node.get("type") == "object":
            closed_node["additionalProperties"] = False
            if closed_node.get("properties"):
                closed_node["required"] = list(closed_node["properties"])
        return closed_node
    if isinstance(node, list):
        return [forbid_extra_properties(node=item) for item in node]
    return node
