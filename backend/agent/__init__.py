"""Claude client, environment settings, and tool helpers.

`agent_service` holds `AgentService`, which calls Claude on Bedrock and
stores every session turn. `agent_config_service` holds the environment
settings that call needs. `agent_tools` holds `ToolRegistryService`, the one
list of tools every session offers Claude, and `build_tool_input_schema`, which
describes a tool's arguments. `session_tool_loop` runs a session's tool calls.
"""
