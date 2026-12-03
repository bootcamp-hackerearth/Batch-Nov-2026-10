"""Central custom exception hierarchy for RET-CP-04 (W3D4)."""

from golden.unmerge import UnmergeError
from segments.export import EmptyExportError
from segments.rules import SensitiveAttributeError


class CustomerIdentityError(Exception):
    """Base domain exception for RET-CP-04."""


class ValidationError(ValueError, CustomerIdentityError):
    """Raised when input data violates business rules (e.g., R-01, R-05)."""


__all__ = [
    "CustomerIdentityError",
    "ValidationError",
    "SensitiveAttributeError",
    "UnmergeError",
    "EmptyExportError",
]