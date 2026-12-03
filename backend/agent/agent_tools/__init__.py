"""The session tools Claude may call, and the schema helper every tool uses.

`tool_registry_service` holds `ToolRegistryService`, the one place that lists
every session tool and runs it, plus the tool search tool. `tool_schema`'s
`build_tool_input_schema` turns a Pydantic model into the input schema of a
Claude tool. The registry uses it, and so do the schedule, location candidate,
and gear services for the single tool each of them forces Claude to call.
"""
