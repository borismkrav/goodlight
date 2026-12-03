"""Models for the session routes that are not part of a session's payload.

`SessionListFilter` names the three lists the session rail can show. The payload of
one session, `SessionDetail`, lives in `models.py` next to `Plan`, because every plan
route returns it too.
"""

from typing import Literal

# Which sessions the session rail lists. `this_plan` is one plan's sessions, `general`
# is the sessions with no plan, and `all` is every session of the person.
SessionListFilter = Literal["this_plan", "general", "all"]
