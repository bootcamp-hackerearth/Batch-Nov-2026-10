from flask import jsonify
from werkzeug.exceptions import HTTPException


class ApiError(Exception):
    """Base class: carries a message and an HTTP status code."""
    status_code = 400

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class NotFoundError(ApiError):
    status_code = 404


class ConflictError(ApiError):
    status_code = 409


class UnprocessableError(ApiError):
    status_code = 422


def register_error_handlers(app):
    @app.errorhandler(ApiError)
    def handle_api_error(error):
        return jsonify({"error": error.message}), error.status_code

    @app.errorhandler(HTTPException)
    def handle_http_error(error):                 # unknown URL (404), wrong method (405), ...
        return jsonify({"error": error.name}), error.code

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        if app.testing:
            raise error                           # let pytest show the real traceback
        app.logger.exception("Unexpected error")
        return jsonify({"error": "internal server error"}), 500