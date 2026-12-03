"""Turns an exception that leaves an API route into one JSON error response.

FastAPI already answers `HTTPException` and a bad request body. This handler
covers every other exception. The response is a fixed sentence. The exception
text can name a database constraint, repeat the request body, or include a
full URL, so it stays in the log.
"""

import logging

from fastapi import Request
from fastapi.responses import JSONResponse

logger = logging.getLogger(name=__name__)

# Shown for every unexpected failure. The plans page reads `detail`, so the
# sentence is never empty, and it names nothing from the exception.
UNEXPECTED_ERROR_DETAIL = "Something went wrong. The details are in the server log."


async def unexpected_exception_handler(
    request: Request, exception: Exception
) -> JSONResponse:
    """Return a fixed 500 JSON body and log the traceback.

    The plans page reads `detail`. The exception text is logged with the
    request method and path, and is not sent to the browser.

    Args:
        request: The request that raised. Its method and path go into the log.
        exception: The exception that left the route.

    Returns:
        Status 500 with `detail` set to `UNEXPECTED_ERROR_DETAIL`.
    """
    logger.error(
        "Unhandled exception on %s %s",
        request.method,
        request.url.path,
        exc_info=exception,
    )
    return JSONResponse(
        status_code=500, content={"detail": UNEXPECTED_ERROR_DETAIL}
    )
