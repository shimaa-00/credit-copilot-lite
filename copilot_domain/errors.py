"""Named errors for the underwriting domain.

Each failure has its own type so callers (API, pipeline, tests) can react to
the exact problem instead of parsing error messages.
"""


class CreditCopilotError(Exception):
    """Base class for every error raised by the domain."""


class InvalidApplication(CreditCopilotError):
    """The application data is missing, of the wrong type or out of range."""


class PolicyEditionNotFound(CreditCopilotError):
    """No policy edition was in force on the application date."""


class PricingNotFound(CreditCopilotError):
    """The pricing table has no rate for this tenor and segment."""


class AuthorityLimitExceeded(CreditCopilotError):
    """The approver's authority limit is below the recommended amount (PM-2)."""
