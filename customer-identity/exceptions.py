class CustomerIdentityError(Exception):
    pass


class ValidationError(ValueError, CustomerIdentityError):
    pass


class InvalidMobileError(ValidationError):
    pass


class MatchRuleError(ValidationError):
    pass


class ScoreThresholdError(ValidationError):
    pass


class SensitiveAttributeError(ValidationError):
    pass


class UnmergeError(ValidationError):
    pass


class EmptyExportError(ValidationError):
    pass


__all__ = [
    "CustomerIdentityError",
    "ValidationError",
    "InvalidMobileError",
    "MatchRuleError",
    "ScoreThresholdError",
    "SensitiveAttributeError",
    "UnmergeError",
    "EmptyExportError",
]
