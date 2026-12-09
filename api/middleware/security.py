"""Security boundary middleware for parameter sanitization and validation.
Enforces ADR-0021 by forbidding client-supplied internal security keys (_*).
"""

from __future__ import annotations

import json

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response


class SecurityBoundaryMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        # Check for forbidden internal keys in JSON request bodies
        is_mutating = request.method in ("POST", "PUT", "PATCH")
        is_json = "application/json" in request.headers.get("content-type", "")

        if is_mutating and is_json:
            body_bytes = await request.body()
            if body_bytes:
                try:
                    payload = json.loads(body_bytes.decode("utf-8"))
                    if isinstance(payload, dict):
                        for key in payload.keys():
                            if key.startswith("_"):
                                return JSONResponse(
                                    status_code=422,
                                    content={
                                        "error": "ForbiddenParameter",
                                        "detail": f"Reserved internal key '{key}' is forbidden.",
                                        "status_code": 422,
                                    },
                                )
                except Exception:
                    pass  # Let FastAPI schema validation handle malformed JSON

        return await call_next(request)
