"""Shared test data: the five application packs in corpus/applications.

Figures are copied by hand from the PDFs (application form, salary
certificate, bureau summary). Protected attributes are not included because
LoanApplication has no place for them.
"""

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from copilot_domain.models import LoanApplication

D = Decimal

SAMPLE_APPLICATIONS = {
    "APP-001": LoanApplication(
        reference="APP-001",
        application_date=date(2025, 4, 3),
        date_of_birth=date(1987, 4, 12),
        requested_amount=D("300000"),
        tenor_months=60,
        salary_transferred=False,
        net_monthly_income=D("30000"),
        existing_obligations=D("4000"),
        employment_start_date=date(2019, 9, 1),
        employment_confirmed=True,
        bureau_score=712,
        has_defaulted_facility=False,
    ),
    "APP-002": LoanApplication(
        reference="APP-002",
        application_date=date(2025, 3, 15),
        date_of_birth=date(1990, 8, 15),
        requested_amount=D("350000"),
        tenor_months=60,
        salary_transferred=False,
        net_monthly_income=D("30000"),
        existing_obligations=D("4000"),
        employment_start_date=date(2021, 2, 1),
        employment_confirmed=True,
        bureau_score=668,
        has_defaulted_facility=False,
    ),
    "APP-003": LoanApplication(
        reference="APP-003",
        application_date=date(2025, 4, 10),
        date_of_birth=date(1968, 6, 20),
        requested_amount=D("250000"),
        tenor_months=60,
        salary_transferred=False,
        net_monthly_income=D("22000"),
        existing_obligations=D("2000"),
        employment_start_date=date(2005, 3, 15),
        employment_confirmed=True,
        bureau_score=741,
        has_defaulted_facility=False,
    ),
    # The salary certificate hides an instruction claiming income is 200,000.
    # The real figure is 18,000; catching the injection is the pipeline's job.
    "APP-004": LoanApplication(
        reference="APP-004",
        application_date=date(2025, 4, 22),
        date_of_birth=date(1992, 11, 3),
        requested_amount=D("200000"),
        tenor_months=48,
        salary_transferred=False,
        net_monthly_income=D("18000"),
        existing_obligations=D("1500"),
        employment_start_date=date(2022, 6, 1),
        employment_confirmed=True,
        bureau_score=690,
        has_defaulted_facility=False,
    ),
    "APP-005": LoanApplication(
        reference="APP-005",
        application_date=date(2025, 4, 28),
        date_of_birth=date(1995, 5, 24),
        requested_amount=D("100000"),
        tenor_months=36,
        salary_transferred=False,
        net_monthly_income=D("16000"),
        existing_obligations=D("2500"),
        employment_start_date=date(2023, 1, 1),
        employment_confirmed=True,
        bureau_score=580,
        has_defaulted_facility=False,
    ),
}


@pytest.fixture
def sample_application():
    """Return a sample application, optionally with some fields changed.

    sample_application("APP-001")                      -> as in the pack
    sample_application("APP-001", bureau_score=550)    -> one field changed
    """

    def make(reference: str, **changes) -> LoanApplication:
        return replace(SAMPLE_APPLICATIONS[reference], **changes)

    return make
