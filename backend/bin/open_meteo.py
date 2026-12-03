"""The one place the app calls Open-Meteo's forecast API.

The weather chart needs a forecast. The HTTP call, its retries, and the
forecast horizon live here, apart from the chart, so the chart code only shapes
the result. The function remembers nothing between calls, so it stays at module
level. The caller passes the `httpx.Client`, which lets a test hand in a client
with a mock transport.
"""

import time

import httpx

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
# Open-Meteo serves 16 forecast days counting today, so the last date it
# accepts as `start_date` or `end_date` is today plus 15. A later date gets a
# 400 response, so callers compare against this number before they ask.
MAX_FORECAST_DAYS_AHEAD = 15
MAX_FETCH_ATTEMPTS = 3


def fetch_forecast_json(
    *, http_client: httpx.Client, query_params: dict
) -> tuple[dict, str | None]:
    """Call Open-Meteo with bounded retries; return the JSON or an error message.

    Connection failures and 5xx responses are transient, so they are retried up
    to `MAX_FETCH_ATTEMPTS` times with a doubling delay. A 4xx response means
    the request itself is wrong and would fail the same way again, so it
    returns immediately. The error is a message, not an exception, so each
    caller can turn it into its own kind of failure.

    Args:
        http_client: The client that sends the request.
        query_params: The Open-Meteo query, such as coordinates and variables.

    Returns:
        The parsed JSON and None on success, or an empty dict and a message.
    """
    delay_seconds = 0.5
    last_error = "forecast request failed"
    for attempt_number in range(MAX_FETCH_ATTEMPTS):
        is_last_attempt = attempt_number == MAX_FETCH_ATTEMPTS - 1
        try:
            response = http_client.get(url=FORECAST_URL, params=query_params)
        except httpx.TransportError:
            last_error = "forecast request timed out or failed to connect"
            if not is_last_attempt:
                time.sleep(delay_seconds)
                delay_seconds *= 2
            continue
        if response.status_code >= 500:
            last_error = f"provider status {response.status_code}"
            if not is_last_attempt:
                time.sleep(delay_seconds)
                delay_seconds *= 2
            continue
        if response.status_code >= 400:
            return {}, f"provider status {response.status_code}"
        return response.json(), None
    return {}, last_error
