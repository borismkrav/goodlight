"""Write the bulleted lists that the plan services hand to Claude as context.

The shot list, the Shoot Day schedule, and the kit list each describe their
rows to Claude as one `- ` line per row. An empty list still needs a line, or
Claude reads a heading with nothing under it and may guess what belongs there,
so an empty list is written as a placeholder such as `- none yet`. Every
service writes its lists through `join_bullet_lines`, so the rule is in one
place.
"""

NONE_YET_PLACEHOLDER = "- none yet"
NOTHING_YET_PLACEHOLDER = "- nothing yet"


def join_bullet_lines(*, bullet_lines: list[str], empty_placeholder: str) -> str:
    """Join bullet lines into one block, or return the placeholder when there are none.

    Args:
        bullet_lines: One line per row, each already starting with `- `.
        empty_placeholder: The line Claude reads for an empty list, either
            `NONE_YET_PLACEHOLDER` or `NOTHING_YET_PLACEHOLDER`.

    Returns:
        The lines joined by newlines, or the placeholder.
    """
    if not bullet_lines:
        return empty_placeholder
    return "\n".join(bullet_lines)
