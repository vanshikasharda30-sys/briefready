"""One error shape for the whole API: {"error": {"code", "message"}}."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

log = logging.getLogger("briefready")


class AppError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message


def not_found(what: str) -> AppError:
    return AppError(404, "not_found", f"{what} not found.")


def conflict(code: str, message: str) -> AppError:
    return AppError(409, code, message)


def invalid(code: str, message: str) -> AppError:
    return AppError(422, code, message)


def _body(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message}}, status)


def install(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error(_: Request, e: AppError):
        return _body(e.status, e.code, e.message)

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, e: HTTPException):
        return _body(e.status_code, "http_error", str(e.detail))

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, e: RequestValidationError):
        first = e.errors()[0]
        field = " → ".join(str(p) for p in first["loc"] if p != "body")
        return _body(422, "invalid_input", f"{field}: {first['msg']}" if field else first["msg"])

    @app.exception_handler(Exception)
    async def unexpected(request: Request, e: Exception):
        log.exception("Unhandled error on %s %s", request.method, request.url.path)
        return _body(500, "server_error", "Something went wrong on our side. Nothing was changed. Please try again.")
