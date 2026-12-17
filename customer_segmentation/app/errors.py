"""Every failure becomes JSON: {"error": "message"}."""
from flask import jsonify
from werkzeug.exceptions import HTTPException

from app.exceptions import ApiError
from app.extensions import db


def register_error_handlers(app):
    @app.errorhandler(ApiError)
    def handle_api_error(e):
        db.session.rollback()                     # discard any half-finished work
        return jsonify(error=e.message), e.status_code

    @app.errorhandler(HTTPException)
    def handle_http_error(e):
        return jsonify(error=e.description or e.name), e.code

    if not app.testing:                           # in tests, let real bugs show a traceback
        @app.errorhandler(Exception)
        def handle_unexpected(e):
            db.session.rollback()
            app.logger.exception(e)
            return jsonify(error="Internal server error"), 500
