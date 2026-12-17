from flask import request

from app.exceptions import BadRequestError


def json_body() -> dict:
    """The request body must be a JSON object, otherwise HTTP 400."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise BadRequestError("Request body must be a JSON object")
    return data
