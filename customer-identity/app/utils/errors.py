from flask import jsonify
from werkzeug.exceptions import HTTPException


class ApiError(Exception):
    # notes: my own error. raise ApiError("message", 400) anywhere and Flask answers with JSON.
    def __init__(self, message, status_code=400, details=None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.details = details


def register_error_handlers(app):
    @app.errorhandler(ApiError)
    def handle_api_error(error):
        body = {"error": error.message}
        if error.details:
            body["details"] = error.details
        return jsonify(body), error.status_code

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        # covers Flask's own errors: 404 unknown url, 405 wrong method, 500 crash
        return jsonify({"error": error.description}), error.code