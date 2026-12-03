"""Database connection settings, separate from the Bedrock settings.

`AgentSettingsService` in `backend.agent.agent_config_service` requires the AWS variables.
`DbService` must open Postgres without a Bedrock token, so the
database connection values live on `DatabaseSettings` instead. The user,
password, and database name are the same `POSTGRES_*` variables that
`compose.yaml` gives the Postgres container and Flyway, so one `.env`
change updates every consumer. Flyway builds its own JDBC URL from those
variables inside `compose.yaml` and does not read this module.
"""

import os
from urllib.parse import quote

from dotenv import load_dotenv
from pydantic import BaseModel

DEFAULT_POSTGRES_HOST = "localhost"
DEFAULT_POSTGRES_PORT = 5432
REQUIRED_POSTGRES_VARIABLE_NAMES = (
    "POSTGRES_USER",
    "POSTGRES_PASSWORD",
    "POSTGRES_DB",
)


class DatabaseSettings(BaseModel):
    """The Postgres connection values `DbService` connects with.

    The URL is built from these parts in `database_url` rather than stored
    in `.env`, so the user, password, and database name cannot drift from
    the `POSTGRES_*` values the Postgres container was created with.
    """

    postgres_user: str
    postgres_password: str
    postgres_database: str
    postgres_host: str = DEFAULT_POSTGRES_HOST
    postgres_port: int = DEFAULT_POSTGRES_PORT

    @property
    def database_url(self) -> str:
        """The psycopg connection URL, `postgresql://user:password@host:port/database`.

        The user and password are percent-encoded with `quote`. A password
        containing `@`, `:`, or `/` would otherwise be read as part of the
        host or path, and psycopg would connect to the wrong place or fail.
        """
        encoded_user = quote(string=self.postgres_user, safe="")
        encoded_password = quote(string=self.postgres_password, safe="")
        return (
            f"postgresql://{encoded_user}:{encoded_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_database}"
        )

    @classmethod
    def load_from_env(cls) -> "DatabaseSettings":
        """Read the `POSTGRES_*` variables from the environment and a local `.env`.

        `load_dotenv()` copies `.env` into the process so a developer does
        not have to export the values by hand. `POSTGRES_USER`,
        `POSTGRES_PASSWORD`, and `POSTGRES_DB` are required and are the same
        variables `compose.yaml` reads. `POSTGRES_HOST` and `POSTGRES_PORT`
        are optional and default to the port Compose publishes on this
        machine. Every missing required variable is named in one error, so a
        developer fixes `.env` once instead of once per variable, and the
        failure happens here before psycopg connects.
        """
        load_dotenv()
        missing_variable_names = [
            variable_name
            for variable_name in REQUIRED_POSTGRES_VARIABLE_NAMES
            if not os.getenv(key=variable_name)
        ]
        if missing_variable_names:
            raise RuntimeError(
                f"Missing settings: {', '.join(missing_variable_names)}"
            )
        return cls(
            postgres_user=os.environ["POSTGRES_USER"],
            postgres_password=os.environ["POSTGRES_PASSWORD"],
            postgres_database=os.environ["POSTGRES_DB"],
            postgres_host=os.getenv(
                key="POSTGRES_HOST", default=DEFAULT_POSTGRES_HOST
            ),
            postgres_port=int(
                os.getenv(key="POSTGRES_PORT", default=str(DEFAULT_POSTGRES_PORT))
            ),
        )
