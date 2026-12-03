"""Application configuration loaded from environment variables.

`AgentSettingsService` is the single place that names every environment variable the
app depends on (AWS region, Bedrock bearer token, model ID). It loads a
local `.env` file when present and fails fast with a clear error if any
value is missing, so no code path runs with a half-configured client.
"""

import os

from dotenv import load_dotenv
from pydantic import BaseModel


class AgentSettingsService(BaseModel):
    """The AWS values `AgentService` needs to call Claude on Bedrock.

    Attributes:
        aws_region: The AWS region whose Bedrock runtime endpoint is called.
        aws_bearer_token_bedrock: The credential used to mint a short-lived
            Bedrock token.
        agent_model_id: The model id sent on every `messages.create`.
    """

    aws_region: str
    aws_bearer_token_bedrock: str
    agent_model_id: str

    @classmethod
    def load_from_env(cls) -> "AgentSettingsService":
        """Read the three required variables from the environment (and `.env`).

        `load_dotenv()` copies a local `.env` file into the process environment
        so a developer does not have to export variables by hand; real
        environment variables still win. All missing names are collected and
        reported in one `RuntimeError` so the developer fixes them in a single
        pass.

        Returns:
            The settings with every value filled in.

        Raises:
            RuntimeError: One or more of `AWS_REGION`,
                `AWS_BEARER_TOKEN_BEDROCK`, and `BEDROCK_MODEL_ID` is missing.
        """
        load_dotenv()
        values = {
            "aws_region": os.getenv("AWS_REGION"),
            "aws_bearer_token_bedrock": os.getenv("AWS_BEARER_TOKEN_BEDROCK"),
            "agent_model_id": os.getenv("BEDROCK_MODEL_ID"),
        }
        missing = [name for name, value in values.items() if not value]
        if missing:
            raise RuntimeError(f"Missing settings: {', '.join(missing)}")
        return cls(**values)
