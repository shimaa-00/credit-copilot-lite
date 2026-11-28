"""The bank's policy figures, transcribed from corpus/policy.

The rules read limits only from here, never from an LLM answer. Each value
names the clause it comes from so a reviewer can check it against the source.
"""

from datetime import date
from decimal import Decimal

from copilot_domain.models import PolicyEdition, PricingBand, PricingSegment, ProductLimits

CP_2024 = PolicyEdition(
    code="CP-2024",
    effective_from=date(2024, 1, 1),
    max_dbr=Decimal("0.50"),  # CP-4.1
    min_net_income=Decimal("8000"),  # CP-3.3
    min_employment_months=6,  # CP-3.2
    min_age_at_application=21,  # CP-3.4
    max_age_at_maturity=60,  # CP-3.5
    min_bureau_score=600,  # CP-3.6
    max_tenor_months=60,  # PS-3 and Circular 2024/07 C-1
)

CP_2025 = PolicyEdition(
    code="CP-2025",
    effective_from=date(2025, 3, 1),
    max_dbr=Decimal("0.45"),  # CP-4.1, Circular 2025/02 C-2
    min_net_income=Decimal("10000"),  # CP-3.3
    min_employment_months=6,  # CP-3.2
    min_age_at_application=21,  # CP-3.4
    max_age_at_maturity=60,  # CP-3.5
    min_bureau_score=600,  # CP-3.6
    # Circular 2025/02 allows 72, but CP-14 keeps PL-100 at 60 until the
    # product sheet is updated.
    max_tenor_months=60,
)

POLICY_EDITIONS = (CP_2024, CP_2025)

PERSONAL_LOAN = ProductLimits(
    code="PS-PL-100",
    min_amount=Decimal("20000"),
    max_amount=Decimal("1000000"),
    min_tenor_months=12,
    max_tenor_months=60,
)

# corpus/policy/pricing-table.csv (PT-2025-01, effective 1 January 2024)
PRICING_TABLE = (
    PricingBand(12, 36, PricingSegment.STANDARD, Decimal("0.22")),
    PricingBand(37, 60, PricingSegment.STANDARD, Decimal("0.24")),
    PricingBand(61, 72, PricingSegment.STANDARD, Decimal("0.26")),
    PricingBand(12, 36, PricingSegment.PAYROLL_TRANSFER, Decimal("0.20")),
    PricingBand(37, 60, PricingSegment.PAYROLL_TRANSFER, Decimal("0.22")),
    PricingBand(61, 72, PricingSegment.PAYROLL_TRANSFER, Decimal("0.24")),
)
