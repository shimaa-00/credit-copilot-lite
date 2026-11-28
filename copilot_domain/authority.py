"""Approval authority (PM-2, PM-4).

Limits are checked against the recommended amount. The API layer must call
`ensure_can_approve` on the server; hiding a button is not a control.
"""

from decimal import Decimal

from copilot_domain.errors import AuthorityLimitExceeded
from copilot_domain.models import ApproverRole, Recommendation

# PM-2, lowest authority first.
AUTHORITY_LIMITS: dict[ApproverRole, Decimal] = {
    ApproverRole.CREDIT_OFFICER: Decimal("250000"),
    ApproverRole.SENIOR_CREDIT_OFFICER: Decimal("500000"),
    ApproverRole.HEAD_OF_CONSUMER_CREDIT: Decimal("1000000"),
}


def required_approver(recommendation: Recommendation, amount: Decimal | None) -> ApproverRole:
    """Lowest role allowed to approve this recommendation.

    Referred applications go to a Senior Credit Officer at least (PM-4).
    A decline has no amount, so any Credit Officer can confirm it.
    """
    roles = list(AUTHORITY_LIMITS)
    if recommendation == Recommendation.REFER:
        roles = roles[roles.index(ApproverRole.SENIOR_CREDIT_OFFICER) :]
    if amount is None:
        return roles[0]

    for role in roles:
        if amount <= AUTHORITY_LIMITS[role]:
            return role
    raise AuthorityLimitExceeded(f"No role may approve EGP {amount:,}")


def ensure_can_approve(role: ApproverRole, amount: Decimal) -> None:
    """Raise if `role` may not approve `amount` (PM-2: such an approval is invalid)."""
    limit = AUTHORITY_LIMITS[role]
    if amount > limit:
        raise AuthorityLimitExceeded(
            f"{role} may approve up to EGP {limit:,}; this recommendation is EGP {amount:,}"
        )
