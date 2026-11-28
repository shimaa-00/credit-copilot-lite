"""Pick the policy edition and the interest rate for an application.

Both are decided by code from the application data (pipeline step 3), never
by the LLM: the wrong edition would silently change every limit.
"""

from collections.abc import Iterable
from datetime import date

from copilot_domain.errors import PolicyEditionNotFound, PricingNotFound
from copilot_domain.models import PolicyEdition, PricingBand, PricingSegment
from copilot_domain.policies import POLICY_EDITIONS, PRICING_TABLE


def select_policy_edition(
    application_date: date, editions: Iterable[PolicyEdition] = POLICY_EDITIONS
) -> PolicyEdition:
    """The edition in force on the date the application was received (CP-1).

    That is the latest edition whose effective date is on or before the
    application date; a later edition never applies retroactively.
    """
    in_force = [e for e in editions if e.effective_from <= application_date]
    if not in_force:
        raise PolicyEditionNotFound(f"No credit policy edition in force on {application_date}")
    return max(in_force, key=lambda e: e.effective_from)


def select_annual_rate(
    tenor_months: int,
    salary_transferred: bool,
    pricing_table: Iterable[PricingBand] = PRICING_TABLE,
) -> PricingBand:
    """The pricing band for this tenor; payroll customers get their own rates (PS-4)."""
    segment = PricingSegment.PAYROLL_TRANSFER if salary_transferred else PricingSegment.STANDARD
    for band in pricing_table:
        if (
            band.segment == segment
            and band.tenor_from_months <= tenor_months <= band.tenor_to_months
        ):
            return band
    raise PricingNotFound(f"No {segment} rate for a tenor of {tenor_months} months")
