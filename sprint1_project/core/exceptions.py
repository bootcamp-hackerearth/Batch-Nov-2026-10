"""Custom exception hierarchy: the CLI catches RetError and shows a friendly message."""


class RetError(Exception):
    """Base class for every application error."""


class ValidationError(RetError):
    """Bad user input or bad source data."""


class NotFoundError(RetError):
    """A golden profile, segment, record or review item does not exist."""


class MergeError(RetError):
    """A merge / unmerge / review action is not allowed."""


class StorageError(RetError):
    """The storage layer could not read or write data."""
