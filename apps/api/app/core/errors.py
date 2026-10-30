"""Structured error responses: {"error": {code, message, details}, "request_id"}.

Unexpected exceptions return a generic 500 without internals, so stack traces,
paths and secrets never leak to clients.
"""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from genesis_x_core.errors import GenesisError

log = logging.getLogger("genesis_x.api")


def _body(request: Request, code: str, message: str, details: dict | None = None) -> dict:
    return {"error": {"code": code, "message": message, "details": details or {}}, "request_id": getattr(request.state, "request_id", None)}


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(GenesisError)
    async def genesis_error(request: Request, exc: GenesisError) -> JSONResponse:
        return JSONResponse(status_code=exc.http_status, content=_body(request, exc.code, exc.message, exc.details))

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [{"loc": list(e.get("loc", [])), "msg": e.get("msg"), "type": e.get("type")} for e in exc.errors()]
        return JSONResponse(status_code=422, content=_body(request, "invalid_request", "Request validation failed.", {"errors": errors}))

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, "http_error")
        return JSONResponse(status_code=exc.status_code, content=_body(request, code, str(exc.detail)))

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception) -> JSONResponse:
        log.exception("unhandled error", extra={"request_id": getattr(request.state, "request_id", None), "path": request.url.path})
        return JSONResponse(status_code=500, content=_body(request, "internal_error", "Internal server error."))
