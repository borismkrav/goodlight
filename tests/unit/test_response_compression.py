"""Checks that the API gzips large responses and leaves small and image ones alone.

The plan list is hundreds of kilobytes of JSON, so `add_response_compression`
adds Starlette's `GZipMiddleware`. These tests build a small app, add the
middleware with the same function `backend.main` uses, and send requests through
`TestClient`. A missing or misconfigured middleware would send the whole list
uncompressed on every page load.
"""

from fastapi import FastAPI, Response
from fastapi.testclient import TestClient
from starlette.middleware.gzip import GZipMiddleware

from backend.main import GZIP_MINIMUM_SIZE_BYTES, add_response_compression
from backend.main import app as real_app

LARGE_PLAN_ROWS = [
    {"plan_id": index, "plan_name": f"Plan number {index}", "city": "Lisbon"}
    for index in range(500)
]
JPEG_BYTES = b"\xff\xd8\xff" + b"0" * 5_000


def build_app_with_compression() -> FastAPI:
    """Build an app with one large JSON route, one small one, and one JPEG route."""
    app = FastAPI()
    add_response_compression(app=app)

    @app.get("/large")
    def large_json() -> list[dict[str, object]]:
        """Return a list far above the compression minimum."""
        return LARGE_PLAN_ROWS

    @app.get("/small")
    def small_json() -> dict[str, str]:
        """Return a body below the compression minimum."""
        return {"detail": "ok"}

    @app.get("/image")
    def image() -> Response:
        """Return a large JPEG, which is already compressed."""
        return Response(content=JPEG_BYTES, media_type="image/jpeg")

    return app


def test_large_json_is_gzipped_when_the_client_accepts_gzip() -> None:
    """A large JSON body gets `Content-Encoding: gzip` and is much smaller."""
    client = TestClient(build_app_with_compression())

    uncompressed_response = client.get("/large", headers={"Accept-Encoding": "identity"})
    compressed_response = client.get("/large", headers={"Accept-Encoding": "gzip"})

    assert compressed_response.headers["content-encoding"] == "gzip"
    assert compressed_response.json() == LARGE_PLAN_ROWS
    compressed_size = int(compressed_response.headers["content-length"])
    assert compressed_size < len(uncompressed_response.content) / 3


def test_large_json_is_not_gzipped_when_the_client_does_not_accept_gzip() -> None:
    """A client that does not ask for gzip gets the plain body."""
    client = TestClient(build_app_with_compression())

    response = client.get("/large", headers={"Accept-Encoding": "identity"})

    assert "content-encoding" not in response.headers


def test_small_json_is_not_gzipped() -> None:
    """A body below the minimum size is sent as it is."""
    client = TestClient(build_app_with_compression())

    response = client.get("/small", headers={"Accept-Encoding": "gzip"})

    assert "content-encoding" not in response.headers


def test_jpeg_image_is_not_gzipped() -> None:
    """The plan hero and reference images are JPEG, so they are sent unchanged."""
    client = TestClient(build_app_with_compression())

    response = client.get("/image", headers={"Accept-Encoding": "gzip"})

    assert "content-encoding" not in response.headers
    assert response.content == JPEG_BYTES


def test_real_app_uses_the_compression_middleware() -> None:
    """`backend.main.app` has the gzip middleware with the agreed minimum size."""
    gzip_middlewares = [
        middleware
        for middleware in real_app.user_middleware
        if middleware.cls is GZipMiddleware
    ]

    assert len(gzip_middlewares) == 1
    assert gzip_middlewares[0].kwargs["minimum_size"] == GZIP_MINIMUM_SIZE_BYTES
