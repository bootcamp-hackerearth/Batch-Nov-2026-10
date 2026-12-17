"""One exception per HTTP status. Services raise them; app/errors.py turns them into JSON."""


class ApiError(Exception):
    status_code = 400

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class BadRequestError(ApiError):          # 400
    status_code = 400


class NotFoundError(ApiError):            # 404
    status_code = 404


class ConflictError(ApiError):            # 409
    status_code = 409


class UnprocessableError(ApiError):       # 422
    status_code = 422
