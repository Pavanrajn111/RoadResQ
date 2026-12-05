"""Centralized error handling and standard API error envelope."""

from __future__ import annotations

from typing import Any

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException


class AppError(Exception):
    """Domain or application error with structured code, message, and fields."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        fields: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.fields = fields if fields is not None else {}


def error_response(
    code: str,
    message: str,
    status_code: int,
    fields: dict[str, Any] | None = None,
):
    """Build the standard {"error": {"code", "message", "fields"}} response."""
    payload = {
        "error": {
            "code": code,
            "message": message,
            "fields": fields if fields is not None else {},
        }
    }
    return jsonify(payload), status_code


def _wants_json() -> bool:
    return request.path.startswith("/api/") or (
        request.accept_mimetypes.best_match(["application/json", "text/html"])
        == "application/json"
    )


def register_error_handlers(app: Flask) -> None:
    """Register global error handlers on the Flask application."""

    @app.errorhandler(AppError)
    def handle_app_error(err: AppError):
        if _wants_json():
            return error_response(err.code, err.message, err.status_code, err.fields)
        if err.status_code in {403, 404}:
            return render_template(f"errors/{err.status_code}.html"), err.status_code
        return error_response(err.code, err.message, err.status_code, err.fields)

    @app.errorhandler(HTTPException)
    def handle_http_exception(err: HTTPException):
        code_map = {
            400: "BAD_REQUEST",
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            405: "METHOD_NOT_ALLOWED",
            409: "CONFLICT",
            413: "PAYLOAD_TOO_LARGE",
            422: "VALIDATION_ERROR",
            429: "RATE_LIMIT_EXCEEDED",
        }
        code = code_map.get(err.code or 500, "HTTP_ERROR")
        if _wants_json():
            return error_response(code, err.description or err.name, err.code or 500)
        if err.code in {403, 404}:
            return render_template(f"errors/{err.code}.html"), err.code
        return err

    @app.errorhandler(Exception)
    def handle_unexpected_error(err: Exception):
        app.logger.exception("Unhandled exception: %s", err)
        if _wants_json():
            return error_response(
                "INTERNAL_SERVER_ERROR",
                "An unexpected error occurred.",
                500,
            )
        return render_template("errors/500.html"), 500
