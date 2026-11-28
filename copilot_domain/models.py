"""Value objects of the underwriting domain.

Plain frozen dataclasses: they hold data, cannot be changed after creation,
and know nothing about databases, HTTP or LLMs.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

# --- Policy data ----------------------------------------------------------------


@dataclass(frozen=True)
class PolicyEdition:
    """One edition of the Consumer Credit Policy (CP-2024, CP-2025)."""

    code: str
    effective_from: date
    max_dbr: Decimal  # CP-4.1
    min_net_income: Decimal  # CP-3.3
    min_employment_months: int  # CP-3.2
    min_age_at_application: int  # CP-3.4
    max_age_at_maturity: int  # CP-3.5
    min_bureau_score: int  # CP-3.6
    max_tenor_months: int  # CP-14 (2025) / Circular 2024/07 C-1


@dataclass(frozen=True)
class ProductLimits:
    """Amount and tenor limits from the product sheet (PS-3)."""

    code: str
    min_amount: Decimal
    max_amount: Decimal
    min_tenor_months: int
    max_tenor_months: int


class PricingSegment(StrEnum):
    STANDARD = "standard"
    PAYROLL_TRANSFER = "payroll_transfer"


@dataclass(frozen=True)
class PricingBand:
    """One row of the pricing table (PT-2025-01)."""

    tenor_from_months: int
    tenor_to_months: int
    segment: PricingSegment
    annual_rate: Decimal  # fraction: 24% is Decimal("0.24")


# --- Application ----------------------------------------------------------------


@dataclass(frozen=True)
class LoanApplication:
    """The facts the rules need, after protected attributes are removed.

    There is deliberately no field for gender, religion, marital status or
    nationality: the rules cannot use what the type does not have (CP-9).
    """

    reference: str
    application_date: date
    date_of_birth: date
    requested_amount: Decimal
    tenor_months: int
    salary_transferred: bool
    net_monthly_income: Decimal
    existing_obligations: Decimal
    employment_start_date: date
    employment_confirmed: bool  # permanent, probation completed (CP-3.1)
    bureau_score: int
    has_defaulted_facility: bool  # CP-6


# --- Assessment result ----------------------------------------------------------


class RuleOutcome(StrEnum):
    PASS = "pass"
    FAIL = "fail"
    REFER = "refer"


class Recommendation(StrEnum):
    APPROVE = "approve"
    # DBR too high: offer the maximum eligible amount instead (CP-4.3).
    COUNTER_OFFER = "counter_offer"
    REFER = "refer"
    DECLINE = "decline"


class ApproverRole(StrEnum):
    CREDIT_OFFICER = "credit_officer"
    SENIOR_CREDIT_OFFICER = "senior_credit_officer"
    HEAD_OF_CONSUMER_CREDIT = "head_of_consumer_credit"


@dataclass(frozen=True)
class RuleResult:
    rule_id: str  # e.g. "CP-3.5"
    description: str
    outcome: RuleOutcome
    detail: str  # the figures behind the outcome
    citation: str  # e.g. "CP-2025 clause CP-3.5"


@dataclass(frozen=True)
class Calculation:
    annual_rate: Decimal
    monthly_installment: Decimal
    debt_burden_ratio: Decimal  # exact; round only for display
    max_eligible_amount: Decimal
    age_at_maturity: int


@dataclass(frozen=True)
class Assessment:
    application_reference: str
    policy_edition: str
    calculation: Calculation | None  # None when the tenor has no price
    rule_results: tuple[RuleResult, ...]
    recommendation: Recommendation
    recommended_amount: Decimal | None  # None when declined
    approval_required_from: ApproverRole
