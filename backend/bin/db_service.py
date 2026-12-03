"""Call Postgres functions through a bounded pool of connections.

`DbService` is the only class that opens a Postgres connection. It keeps a
pool of at most `MAXIMUM_POOL_CONNECTIONS` connections to the URL
`DatabaseSettings` builds out of the `POSTGRES_*`
variables. A caller passes three things: the stored function to run (such
as `planner.get_plan`), the arguments, and the Pydantic model one returned
row must match. `call_sp_one`, `call_sp_one_or_none`, and `call_sp_many`
check the row count and return validated models. A stored function is a
Postgres function in `database/migrations` that reads or writes rows.

This class knows nothing about plans, gear, or any other workflow. The
service that uses a stored function owns the method that calls it, so a new
feature adds code to its own service and never to this file. Argument names
start with `_` so Postgres does not read them as a column of the same name.
"""

import re
from typing import Literal, TypeVar, overload

from psycopg import sql
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, TypeAdapter

from database.database_settings import DatabaseSettings

PLAIN_SQL_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

# The most connections the pool opens. Postgres allows 100 clients by default
# and refuses the rest, so the app stays well under that however many worker
# threads run. A call that finds all of them busy waits for one to be returned.
MAXIMUM_POOL_CONNECTIONS = 20

RowT = TypeVar("RowT", bound=BaseModel)


class UnexpectedRowCount(Exception):
    """Raised when a stored function returns a row count the call does not allow.

    `call_sp_one` allows one row. `call_sp_one_or_none` allows zero or one.
    The function name is on the exception so the failing call is visible
    without reading the traceback frames.

    Attributes:
        sp_name: The function that returned the rows.
        allowed_count: `one` or `one_or_none`.
        actual_count: How many rows the function returned.
    """

    def __init__(
        self,
        *,
        sp_name: str,
        allowed_count: Literal["one", "one_or_none"],
        actual_count: int,
    ) -> None:
        """Store the function name and the row counts that disagreed.

        Args:
            sp_name: The function that returned the rows.
            allowed_count: The count the call allows.
            actual_count: How many rows the function returned.
        """
        self.sp_name = sp_name
        self.allowed_count = allowed_count
        self.actual_count = actual_count
        super().__init__(
            f"{sp_name} returned {actual_count} rows, allowed {allowed_count}"
        )


class DbService:
    """Postgres connections used to call stored functions.

    The routes run on worker threads, and the web server starts and stops
    those threads as load changes. A call borrows a connection from the pool
    for the length of one function call and returns it, so the number of
    open connections depends on the pool size and never on how many threads
    have existed. Calls on different threads run at the same time on
    different connections. Each `call_sp_*` method runs one function and
    commits. The pool replaces a connection that has broken. `close` logs
    every connection out.
    """

    def __init__(self, *, database_settings: DatabaseSettings | None = None) -> None:
        """Open the connection pool and check that Postgres accepts a login.

        `database_settings` defaults to `DatabaseSettings.load_from_env()`
        so `DbService()` uses the `POSTGRES_*` variables from `.env`.
        A caller can pass settings with different connection values. The
        `database_url` property is passed to psycopg as is. Autocommit stays
        off so a successful call can commit and a failed one can roll back,
        leaving the connection usable. Waiting for the first connection here
        makes a wrong host or password fail when the app starts, not on the
        first request.

        Args:
            database_settings: Connection values. When omitted, they are read
                from the environment.
        """
        if database_settings is None:
            database_settings = DatabaseSettings.load_from_env()
        self._connection_pool = ConnectionPool(
            conninfo=database_settings.database_url,
            min_size=1,
            max_size=MAXIMUM_POOL_CONNECTIONS,
            kwargs={"autocommit": False},
            open=True,
        )
        self._connection_pool.wait()

    def close(self) -> None:
        """Close every connection in the pool.

        Postgres keeps a session until the client disconnects. Closing here
        releases those sessions instead of waiting for the process to exit.
        """
        self._connection_pool.close()

    def call_sp_one(
        self,
        *,
        sp_name: str,
        parameters: dict[str, object],
        row_model: type[RowT],
    ) -> RowT:
        """Run one function and return the single validated row.

        The function is required to return one row. Zero rows and more than
        one row are both `UnexpectedRowCount`, so a caller that needs one
        plan cannot treat a missing row as success.

        Args:
            sp_name: `name` or `schema.name` of the function to run.
            parameters: Argument names and values, in call order.
            row_model: The Pydantic model for one returned row.

        Returns:
            The one row as `row_model`.

        Raises:
            UnexpectedRowCount: The function did not return exactly one row.
            ValidationError: A column does not match `row_model`.
        """
        rows = self._fetch_rows(sp_name=sp_name, parameters=parameters)
        return self._validate_rows(
            sp_name=sp_name,
            rows=rows,
            row_model=row_model,
            allowed_count="one",
        )

    def call_sp_one_or_none(
        self,
        *,
        sp_name: str,
        parameters: dict[str, object],
        row_model: type[RowT],
    ) -> RowT | None:
        """Run one function and return one validated row, or None.

        No row is a normal result for a lookup by id. More than one row is
        `UnexpectedRowCount`, because these functions identify one record.

        Args:
            sp_name: `name` or `schema.name` of the function to run.
            parameters: Argument names and values, in call order.
            row_model: The Pydantic model for one returned row.

        Returns:
            The row as `row_model`, or None when the function returned nothing.

        Raises:
            UnexpectedRowCount: The function returned more than one row.
            ValidationError: A column does not match `row_model`.
        """
        rows = self._fetch_rows(sp_name=sp_name, parameters=parameters)
        return self._validate_rows(
            sp_name=sp_name,
            rows=rows,
            row_model=row_model,
            allowed_count="one_or_none",
        )

    def call_sp_many(
        self,
        *,
        sp_name: str,
        parameters: dict[str, object],
        row_model: type[RowT],
    ) -> list[RowT]:
        """Run one function and return every validated row.

        An empty list is a valid result. A list screen and a name search
        both use this when zero matches is a normal answer.

        Args:
            sp_name: `name` or `schema.name` of the function to run.
            parameters: Argument names and values, in call order.
            row_model: The Pydantic model for one returned row.

        Returns:
            One `row_model` per row, in the order the function returned them.

        Raises:
            ValidationError: A column does not match `row_model`.
        """
        rows = self._fetch_rows(sp_name=sp_name, parameters=parameters)
        return self._validate_rows(
            sp_name=sp_name,
            rows=rows,
            row_model=row_model,
            allowed_count="many",
        )

    def _fetch_rows(
        self,
        *,
        sp_name: str,
        parameters: dict[str, object],
    ) -> list[dict[str, object]]:
        """Run one Postgres function and return its rows as dictionaries.

        The statement is `SELECT * FROM sp_name(argument => value, ...)`.
        A function declared `RETURNS TABLE` or `RETURNS SETOF` fits this
        statement. When that function returns no rows, the result is `[]`.
        Argument values are bound separately from the SQL text. The
        connection comes from the pool, which commits the transaction when
        the block ends normally and rolls it back when any error leaves the
        block, so the next caller is not handed a connection stuck in an
        aborted transaction. The three `call_sp_*` methods validate these
        dictionaries before a caller sees them.

        Args:
            sp_name: `name` or `schema.name` of the function to run.
            parameters: Argument names and values, in the order they should
                appear in the call.

        Returns:
            One dictionary per returned row, or an empty list.
        """
        statement, parameter_values = self._build_statement(
            sp_name=sp_name,
            parameters=parameters,
        )
        with self._connection_pool.connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(query=statement, params=parameter_values)
                rows = list(cursor.fetchall())
        return rows

    @overload
    @staticmethod
    def _validate_rows(
        *,
        sp_name: str,
        rows: list[dict[str, object]],
        row_model: type[RowT],
        allowed_count: Literal["one"],
    ) -> RowT: ...

    @overload
    @staticmethod
    def _validate_rows(
        *,
        sp_name: str,
        rows: list[dict[str, object]],
        row_model: type[RowT],
        allowed_count: Literal["one_or_none"],
    ) -> RowT | None: ...

    @overload
    @staticmethod
    def _validate_rows(
        *,
        sp_name: str,
        rows: list[dict[str, object]],
        row_model: type[RowT],
        allowed_count: Literal["many"],
    ) -> list[RowT]: ...

    @staticmethod
    def _validate_rows(
        *,
        sp_name: str,
        rows: list[dict[str, object]],
        row_model: type[RowT],
        allowed_count: Literal["one", "one_or_none", "many"],
    ) -> RowT | None | list[RowT]:
        """Check the row count and validate each dictionary into `row_model`.

        The three `call_sp_*` methods share this check so a new function
        call cannot skip it. `many` accepts any count, including zero.
        `one` requires exactly one row. `one_or_none` accepts zero or one.
        A list is validated with `TypeAdapter` so a bad row reports its index.

        Args:
            sp_name: The function the rows came from, used in the count error.
            rows: Column dictionaries from `_fetch_rows`.
            row_model: The Pydantic model for one row.
            allowed_count: How many rows this call accepts.

        Returns:
            One model, None, or a list of models, matching `allowed_count`.

        Raises:
            UnexpectedRowCount: The row count is outside `allowed_count`.
            ValidationError: A column does not match `row_model`.
        """
        if allowed_count == "many":
            row_list_adapter: TypeAdapter[list[RowT]] = TypeAdapter(
                type=list[row_model]
            )
            return row_list_adapter.validate_python(rows)
        row_count = len(rows)
        if allowed_count == "one":
            if row_count != 1:
                raise UnexpectedRowCount(
                    sp_name=sp_name,
                    allowed_count=allowed_count,
                    actual_count=row_count,
                )
            return row_model.model_validate(obj=rows[0])
        if row_count > 1:
            raise UnexpectedRowCount(
                sp_name=sp_name,
                allowed_count=allowed_count,
                actual_count=row_count,
            )
        if row_count == 0:
            return None
        return row_model.model_validate(obj=rows[0])

    def _build_statement(
        self,
        *,
        sp_name: str,
        parameters: dict[str, object],
    ) -> tuple[sql.Composed, list[object]]:
        """Build `SELECT * FROM function(name => %s, ...)` and the bound values.

        `sql.Identifier` quotes the function name and each argument name, so
        those strings cannot add extra SQL. Argument values stay as `%s`
        placeholders and are returned in the same order for `cursor.execute`.

        Args:
            sp_name: `name` or `schema.name` of the function to run.
            parameters: Argument names and values, in call order.

        Returns:
            The composed statement and the values for its placeholders.
        """
        assignments: list[sql.Composed] = []
        parameter_values: list[object] = []
        for parameter_name, parameter_value in parameters.items():
            self._require_identifier(identifier=parameter_name)
            assignments.append(
                sql.SQL("{parameter_name} => {parameter_value}").format(
                    parameter_name=sql.Identifier(parameter_name),
                    parameter_value=sql.Placeholder(),
                )
            )
            parameter_values.append(parameter_value)
        statement = sql.SQL("SELECT * FROM {function_name}({assignments})").format(
            function_name=self._function_identifier(sp_name=sp_name),
            assignments=sql.SQL(", ").join(assignments),
        )
        return statement, parameter_values

    def _function_identifier(self, *, sp_name: str) -> sql.Identifier:
        """Turn `name` or `schema.name` into a quoted function identifier.

        One part is the function name on the connection's search path. Two
        parts are schema and function, for a routine outside that path.
        Each part must be a plain identifier so a dot cannot hide extra SQL.

        Args:
            sp_name: The function name to quote.

        Returns:
            A quoted identifier psycopg can place in the statement.

        Raises:
            ValueError: The name has more than two parts or a part is not a
                plain identifier.
        """
        name_parts = sp_name.split(sep=".")
        if len(name_parts) > 2:
            raise ValueError(
                f"Function name must be name or schema.name, got {sp_name!r}"
            )
        for name_part in name_parts:
            self._require_identifier(identifier=name_part)
        return sql.Identifier(*name_parts)

    def _require_identifier(self, *, identifier: str) -> None:
        """Reject a name that is not a plain Postgres identifier.

        Only letters, digits, and underscores are allowed, and the name
        must start with a letter or underscore. `_build_statement` then quotes
        that name. A rejected name raises here, before the database sees it.

        Args:
            identifier: A function-name part or an argument name.

        Raises:
            ValueError: The name is empty or contains other characters.
        """
        if PLAIN_SQL_IDENTIFIER.fullmatch(identifier) is None:
            raise ValueError(f"Invalid SQL identifier: {identifier!r}")
