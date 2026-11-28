"""Named errors for the underwriting domain.

Each failure has its own type so callers (API, pipeline, tests) can react to
the exact problem instead of parsing error messages.
"""


class CreditCopilotError(Exception):
    """Base class for every error raised by the domain."""


class InvalidApplication(CreditCopilotError):
    """The application data is missing, of the wrong type or out of range."""
