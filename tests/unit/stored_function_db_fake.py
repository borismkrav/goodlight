"""A `DbService` stand-in that sends each stored function call to a fake method.

Services call `DbService.call_sp_one(sp_name="planner.get_plan",
parameters={"_plan_id": ...}, row_model=Plan)`. A test fake that subclasses
`StoredFunctionDbFake` writes one ordinary method per stored function, named
after the part of `sp_name` after the dot (`get_plan`), and receives the
arguments without the leading `_` (`plan_id=...`). That keeps each fake
readable and lets a test check the exact stored function a service ran.
"""

from typing import Any

from psycopg.types.json import Jsonb
from pydantic import BaseModel


def fields_from_parameters(*, parameters: dict[str, object]) -> dict[str, Any]:
    """Return the stored function arguments as keyword arguments for a fake method.

    The leading `_` is removed from each name, and a `Jsonb` value is
    unwrapped to the dict or list it holds, so the fake sees plain Python
    values.
    """
    fields: dict[str, Any] = {}
    for parameter_name, parameter_value in parameters.items():
        field_name = parameter_name.removeprefix("_")
        if isinstance(parameter_value, Jsonb):
            fields[field_name] = parameter_value.obj
        else:
            fields[field_name] = parameter_value
    return fields


class StoredFunctionDbFake:
    """Base class for a test fake of `DbService`.

    Each `call_sp_*` method finds the fake method named after the stored
    function and returns what it returns. A missing method raises
    `AttributeError`, which shows the test called a stored function the
    fake does not expect.
    """

    def call_sp_one(
        self, *, sp_name: str, parameters: dict[str, object], row_model: type[BaseModel]
    ) -> Any:
        """Return the one row the fake method builds."""
        del row_model
        return self._call_fake_method(sp_name=sp_name, parameters=parameters)

    def call_sp_one_or_none(
        self, *, sp_name: str, parameters: dict[str, object], row_model: type[BaseModel]
    ) -> Any:
        """Return the row or None the fake method builds."""
        del row_model
        return self._call_fake_method(sp_name=sp_name, parameters=parameters)

    def call_sp_many(
        self, *, sp_name: str, parameters: dict[str, object], row_model: type[BaseModel]
    ) -> Any:
        """Return the rows the fake method builds."""
        del row_model
        return self._call_fake_method(sp_name=sp_name, parameters=parameters)

    def close(self) -> None:
        """Do nothing. The fake holds no connection."""

    def _call_fake_method(self, *, sp_name: str, parameters: dict[str, object]) -> Any:
        """Call the method named after the stored function with its arguments."""
        function_name = sp_name.split(".")[-1]
        fake_method = getattr(self, function_name)
        return fake_method(**fields_from_parameters(parameters=parameters))
