"""Convert a Python float into the type Postgres expects for a `numeric` stored function argument.

`to_numeric_parameter` is the one place that knows how to send a decimal
number to a stored function. Every service that calls a function with a
`numeric` parameter (the gear catalog's crop factor, a plan's rental cost)
uses it, so the rule is not copied into each service.
"""

from decimal import Decimal


def to_numeric_parameter(*, number: float | None) -> Decimal | None:
    """Convert a float to a `Decimal` so Postgres receives a `numeric` argument.

    psycopg sends a Python float as `double precision`. The stored functions
    declare `numeric` parameters, and Postgres does not pick a function when a
    `double precision` argument has to become `numeric` implicitly: the call
    fails with "function ... does not exist". A `Decimal` is sent as
    `numeric`. The text form of the float is used so 1.4 stays 1.4 instead of
    1.399999...

    Args:
        number: The value, or None.

    Returns:
        The same value as a `Decimal`, or None.
    """
    if number is None:
        return None
    return Decimal(str(number))
